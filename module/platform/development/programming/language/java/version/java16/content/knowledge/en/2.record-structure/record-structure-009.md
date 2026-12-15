# Declaring Generic Records and Component Type Bounds

## 1. Why Do Records Need Generics?

A record typically represents a set of values with a fixed structure. When a data type needs to carry values of different types, you can declare a generic record to reuse the same structure while preserving compile-time type checking.

For example, a pair of values can hold two different types:

~~~java
record Pair<L, R>(L left, R right) {}

Pair<String, Integer> result = new Pair<>("Created", 201);
System.out.println(result.left());  // Created
System.out.println(result.right()); // 201
~~~

**Pair<L, R>** declares two type parameters: **L** and **R**. The **left** component has type **L**; the **right** component has type **R**. When creating **Pair<String, Integer>**, the compiler substitutes **L** with **String** and **R** with **Integer** in the usage context.

Generic records are a stable language feature available from Java 16 onward. They combine record rules with Java's generic system: components still have accessors, a canonical constructor, and component-based equality semantics; concrete types are checked at compile time.

Lesson objectives:

- Declare type parameters on a record header.
- Use type parameters as component types.
- Declare multiple type parameters, nested generics, and wildcards.
- Place type bounds using extends, multiple bounds, and recursive bounds.
- Understand type inference, the diamond operator, and generic factory methods.
- Recognize limitations caused by type erasure and avoid raw types.

## 2. Syntax for Declaring Generic Records

General syntax:

~~~java
record RecordName<T>(T value) {}
~~~

The type parameter list goes **after the record name and before the record header**. Components are declared inside parentheses just like a regular record.

Examples:

~~~java
record Box<T>(T value) {}
record Pair<L, R>(L left, R right) {}
record Triple<A, B, C>(A first, B second, C third) {}
~~~

A record can have one or more type parameters. Each type parameter is a name standing for a concrete type to be supplied when the record is used.

Type parameter names commonly use a single uppercase letter following Java convention:

| Common Name | Common Meaning |
| --- | --- |
| **T** | Type, a general type. |
| **E** | Element, element type. |
| **K** | Key, key type. |
| **V** | Value, value type. |
| **N** | Number, numeric or number-related type. |
| **R** | Result or result type. |
| **S**, **U** | Additional type parameters. |

This is only a naming convention. You can use descriptive names such as **Payload**, **Key**, or **ResultType** if it makes the API easier to read.

### Generic Record with One Component

~~~java
record ApiResponse<T>(T data) {}

ApiResponse<String> message =
    new ApiResponse<>("Saved");

ApiResponse<Integer> count =
    new ApiResponse<>(25);
~~~

Here, the same **ApiResponse** type is used with two different component types. For **ApiResponse<String>**, the **data()** accessor has return type **String**; for **ApiResponse<Integer>**, the **data()** accessor has return type **Integer**.

### Generic Record with Multiple Components

~~~java
record Entry<K, V>(K key, V value) {}

Entry<Long, String> entry =
    new Entry<>(100L, "Java");

Long id = entry.key();
String label = entry.value();
~~~

Each component can use its own type parameter. The types passed when creating the record must match all corresponding usage positions.

## 3. Using Type Parameters as Component Types

A type parameter can appear directly as a component type:

~~~java
record Result<T>(boolean successful, T data, String message) {}

Result<String> textResult =
    new Result<>(true, "Completed", "Request succeeded");

Result<Long> idResult =
    new Result<>(true, 9001L, "Created");
~~~

In this example, **successful** and **message** have fixed types; **data** varies according to the type parameter **T**.

You can use a type parameter multiple times in the header to express type relationships between components:

~~~java
record SameTypePair<T>(T first, T second) {}

SameTypePair<String> names =
    new SameTypePair<>("An", "Binh");
~~~

Both components **first** and **second** must have the same type **T** in a single usage. If you need two type-independent components, declare two type parameters such as **Pair<L, R>**.

Java generic type arguments must be reference types; primitives cannot be used directly as type arguments. For example, **Pair<int, long>** is invalid. Use the corresponding wrappers such as **Pair<Integer, Long>**. If you need to optimize primitives and avoid boxing, declare dedicated primitive components in a non-generic record or combine primitive components with generic components.

### Components with Nested Generic Types

A component does not only take **T** directly; it can also be a generic type using **T**:

~~~java
import java.util.List;
import java.util.Map;

record Page<T>(List<T> items, int total) {}
record Lookup<T>(Map<String, T> values) {}

Page<String> page =
    new Page<>(List.of("record", "stream"), 2);

Lookup<Long> lookup =
    new Lookup<>(Map.of("customer-1", 100L));
~~~

Accessors return the exact declared types: **Page<String>.items()** has type **List<String>**, and **Lookup<Long>.values()** has type **Map<String, Long>**.

Component types can also contain wildcards:

~~~java
import java.util.List;

record ReadOnlyBatch<T>(List<? extends T> values) {}
record Sink<T>(List<? super T> values) {}
~~~

- **List<? extends T>** allows reading elements as **T** or a subtype of **T**.
- **List<? super T>** represents a list whose element type is **T** or a supertype of **T**; it is often useful for positions that accept/write values.

Wildcards live inside a parameterized type. You cannot use a wildcard as a standalone component type; the declaration **record Invalid(? value) {}** is a syntax error.

## 4. Supplying Types and Type Inference When Creating Generic Records

When creating an instance of a generic record, you can specify the type arguments explicitly:

~~~java
record Box<T>(T value) {}

Box<String> text = new Box<String>("Java");
Box<Integer> number = new Box<Integer>(16);
~~~

If the target type or arguments provide enough information, you can use the diamond operator **<>** so the compiler infers the type:

~~~java
Box<String> text = new Box<>("Java");
Box<Integer> number = new Box<>(16);

var dateBox = new Box<>(java.time.LocalDate.now());
~~~

With the declaration **Box<String> text**, the compiler infers **T** as **String**. With **var dateBox**, the compiler infers the variable type from the object creation expression, so the variable's type is **Box<LocalDate>**.

You can supply type arguments explicitly in an expression to make intent clear:

~~~java
var result = new Pair<String, Integer>("OK", 200);
~~~

The diamond operator does not remove type checking. If an argument type is incompatible with the target type, the compiler still reports an error.

### Generic Invariance and Type Conversions

Generics in Java are invariant. For example, **Box<Integer>** is not a subtype of **Box<Number>**, even though **Integer** is a subtype of **Number**.

~~~java
record Box<T>(T value) {}

Box<Integer> integerBox = new Box<>(10);

// Invalid: Box<Integer> is not a Box<Number>.
// Box<Number> numberBox = integerBox;
~~~

If you want to accept multiple subtypes, use a wildcard in the parameter position:

~~~java
static void printNumber(Box<? extends Number> box) {
    Number value = box.value();
    System.out.println(value);
}
~~~

**Box<? extends Number>** can accept **Box<Integer>**, **Box<Double>**, and other Boxes whose **T** is a subtype of **Number**. This wildcard belongs to the variable/method parameter type; it does not alter the original generic record declaration.

## 5. Type Bounds with `extends`

Not every generic component should accept arbitrary types. You can constrain a type parameter using **extends** to require passed types to satisfy a contract.

Example accepting only subtypes of **Number**:

~~~java
record NumericValue<T extends Number>(T value) {}

NumericValue<Integer> integer = new NumericValue<>(42);
NumericValue<Double> decimal = new NumericValue<>(3.14);

// Invalid: String does not extend Number.
// NumericValue<String> text = new NumericValue<>("42");
~~~

**T extends Number** allows **Number** and subtypes of **Number**, such as **Integer**, **Long**, **Double**, and **BigDecimal**. It does not allow **String**.

Once bounded, code can call methods declared in the bound:

~~~java
record NumericValue<T extends Number>(T value) {
    double asDouble() {
        return value.doubleValue();
    }
}
~~~

The compiler knows every **T** is **Number** or a subtype, so calling **doubleValue()** is valid.

Note: bounds check type relationships at compile time. They do not automatically validate business values such as negative numbers, null, or magnitude limits. Those conditions must be validated in the constructor.

## 6. Multiple Type Bounds and Intersection Types

A type parameter can be constrained by multiple bounds. The syntax uses the **&** symbol:

~~~java
record SortedValue<T extends Number & Comparable<T>>(T value) {}
~~~

In this example, **T** must both be a subtype of **Number** and implement **Comparable<T>**. As a result, you can call methods of both **Number** and **Comparable<T>**:

~~~java
record SortedValue<T extends Number & Comparable<T>>(T value) {
    boolean isGreaterThan(T other) {
        return value.compareTo(other) > 0;
    }

    double asDouble() {
        return value.doubleValue();
    }
}
~~~

When there are multiple bounds:

- If there is a class bound, it must come first.
- Interface bounds follow, separated by **&**.
- Any supplied type must satisfy all bounds.

Example with a class and two interfaces:

~~~java
record AuditedNumber<T extends Number
        & Comparable<T>
        & java.io.Serializable>(T value) {}
~~~

In the declaration above, **Number** is the class bound, while **Comparable<T>** and **Serializable** are interface bounds. Placing the class before interfaces is a rule of bound syntax.

You cannot write two independent class bounds in the same bound list. Java only permits a single direct superclass; additional contracts should be expressed using interfaces.

## 7. Recursive Bounds: Bounds Referencing the Type Parameter Itself

Another common bound pattern is a *recursive type bound*, where the type parameter appears inside its own bound:

~~~java
record ComparableValue<T extends Comparable<T>>(T value) {}
~~~

This requires **T** to be comparable with a value of the same type **T**. Examples:

~~~java
ComparableValue<String> text = new ComparableValue<>("Java");
ComparableValue<Integer> number = new ComparableValue<>(16);
~~~

**String** and **Integer** both implement **Comparable** with their corresponding type arguments.

You can use this bound to write comparison behavior:

~~~java
record OrderedPair<T extends Comparable<T>>(T first, T second) {
    boolean isOrdered() {
        return first.compareTo(second) <= 0;
    }
}
~~~

Recursive bounds often appear in general APIs that need to compare, sort, or combine values of the same type. Do not add bounds just because you can; bounds should reflect contracts actually used by the record's logic.

## 8. Generic Records Implementing Generic Interfaces

Generic records can implement generic interfaces just like regular classes.

~~~java
interface ValueProvider<T> {
    T value();
}

record ConstantValue<T>(T value) implements ValueProvider<T> {}
~~~

The **value()** accessor provided by the record satisfies **value()** in **ValueProvider<T>**. You do not need to rewrite the method when the signature already matches.

You can fix the type when implementing an interface:

~~~java
interface Identifier {
    String id();
}

record CustomerId(String id) implements Identifier {}
~~~

Or implement an interface with another type parameter:

~~~java
interface Mapper<S, R> {
    R map(S source);
}

record MappingRule<S, R>(String name) implements Mapper<S, R> {
    @Override
    public R map(S source) {
        throw new UnsupportedOperationException("Implement mapping policy");
    }
}
~~~

In the last example, **MappingRule<S, R>** retains two type parameters for the mapper contract. The **map** method must be implemented because a record does not derive conversion behavior solely from its components.

## 9. Constructors and Static Methods in Generic Records

The canonical constructor of a generic record uses the record's own type parameters. Do not redeclare a separate set of type parameters for the canonical constructor.

~~~java
import java.util.Objects;

record NonNullBox<T>(T value) {
    NonNullBox {
        value = Objects.requireNonNull(value, "value");
    }
}
~~~

The compact canonical constructor receives a **T** value and can validate or normalize data. If writing a full canonical constructor, parameters must match components and fields must be assigned according to record rules.

You can declare secondary constructors, provided they delegate to another constructor of the same record via **this(...)**:

~~~java
record Result<T>(T value, boolean successful) {
    Result(T value) {
        this(value, true);
    }
}
~~~

A static method cannot directly use the instance type parameter **T** of a generic record because a static context is not tied to any specific parameterization. If a static method needs generic types, declare its own type parameter:

~~~java
record Box<T>(T value) {
    static <U> Box<U> of(U value) {
        return new Box<>(value);
    }
}

Box<String> text = Box.of("Java");
Box<Long> id = Box.of(100L);
~~~

**U** is the static method's type parameter; it is independent of the record's **T**. This style creates a generic factory method that still supports type inference at call sites.

## 10. Type Erasure and Runtime Limitations

Java implements generics via *type erasure*. Most type parameter information is used for compile-time type checking and erased/transformed according to erasure rules in bytecode. Therefore, you cannot directly test a specific parameterized type with **instanceof** as if each parameterization were a separate runtime class.

Example:

~~~java
record Box<T>(T value) {}

Object value = new Box<String>("Java");

if (value instanceof Box<?> box) {
    System.out.println(box.value());
}
~~~

**Box<?>** is a reifiable type suitable for runtime checks: you know the object is a **Box**, without asserting that the type argument is **String**.

The following check is invalid:

~~~java
// Invalid: cannot check a specific parameterized type after erasure.
// if (value instanceof Box<String> box) { }
~~~

If the application needs to know the concrete data type at runtime, pass an extra **Class<T>**, metadata, or use an explicit schema. Do not assume type parameters persist as distinct classes per parameterization.

### Avoid Raw Types

Avoid using generic records as raw types whenever possible:

~~~java
record Box<T>(T value) {}

Box raw = new Box("Java"); // Raw type: loses type checking.
Box<String> typed = new Box<>("Java");
~~~

Raw types bypass the type-checking benefits of generics, typically produce compiler warnings, and can lead to **ClassCastException** at usage sites. Declare concrete type arguments or wildcards when the exact type is unknown:

- **Box<String>** when the component is known to be `String`.
- **Box<?>** when you only need to accept any `Box` and do not need to write values of a specific type.
- **Box<? extends Number>** when reading values whose type is a subtype of `Number`.

## 11. Complete Example: Generic API Result with Type Bounds

The following example combines generic records, bounds, compact constructors, and factory methods. Save to **Demo.java**:

~~~java
import java.util.Objects;

public class Demo {
    record ApiResult<T>(T data, String message, boolean successful) {
        ApiResult {
            message = Objects.requireNonNull(message, "message").strip();
            if (successful && data == null) {
                throw new IllegalArgumentException(
                    "Successful result requires data"
                );
            }
        }

        static <U> ApiResult<U> success(U data) {
            return new ApiResult<>(Objects.requireNonNull(data), "OK", true);
        }

        static <U> ApiResult<U> failure(String message) {
            return new ApiResult<>(null, message, false);
        }
    }

    record Metric<T extends Number & Comparable<T>>(String name, T value) {
        Metric {
            name = Objects.requireNonNull(name, "name").strip();
            Objects.requireNonNull(value, "value");
            if (name.isEmpty()) {
                throw new IllegalArgumentException("name is required");
            }
        }

        double asDouble() {
            return value.doubleValue();
        }

        boolean exceeds(T threshold) {
            return value.compareTo(threshold) > 0;
        }
    }

    public static void main(String[] args) {
        ApiResult<String> saved = ApiResult.success("customer-100");
        ApiResult<String> failed = ApiResult.failure("Customer not found");

        System.out.println(saved.data());        // customer-100
        System.out.println(saved.message());     // OK
        System.out.println(failed.successful()); // false

        Metric<Integer> activeUsers = new Metric<>("active-users", 120);
        System.out.println(activeUsers.asDouble()); // 120.0
        System.out.println(activeUsers.exceeds(100)); // true
    }
}
~~~

Compile and run with JDK 16 or later:

~~~bash
javac --release 16 Demo.java
java Demo
~~~

Points to observe:

1. **ApiResult<T>** reuses one result structure for multiple data types.
2. The static factory methods **<U>** declare their own type parameter rather than directly using the instance's **T**.
3. **Metric<T extends Number & Comparable<T>>** requires a type that is both a `Number` and comparable to itself.
4. The compact constructor validates values and normalizes the metric name; bounds do not replace business data validation.
5. Each component's accessor keeps its concrete type: **ApiResult<String>.data()** is **String**, **Metric<Integer>.value()** is **Integer**.

## 12. Common Mistakes and Fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Writing **record Box<T value> {}** | Missing header parentheses and component syntax. | Write **record Box<T>(T value) {}**. |
| Placing type parameters after the record header | Wrong position for type parameter declaration. | Place **<T>** after the record name, before **(...)**. |
| Passing `String` to **NumericValue<T extends Number>** | `String` does not satisfy the `Number` bound. | Choose a `Number` subtype or drop the bound if domain rules allow. |
| Assigning **Box<Integer>** to **Box<Number>** | Generic invariance. | Use an appropriate wildcard such as **Box<? extends Number>**. |
| Using **instanceof Box<String>** | Type argument is not reifiable after erasure. | Use **instanceof Box<?>** and metadata if deeper checks are needed. |
| Using raw type **Box** | Bypasses generic type checking. | Use **Box<T>**, **Box<?>**, or a concrete parameterized type. |
| Using **T** in a static method without declaring a type parameter | Static context has no instance **T**. | Declare a generic method, e.g. **static <U> Box<U> of(U value)**. |
| Thinking bounds automatically validate runtime data | Bounds only check type relationships at compile time. | Use constructors to validate `null`, value ranges, and business invariants. |

## 13. Practice Exercises

1. Declare **record Pair<L, R>(L left, R right)**. Create a **Pair<String, Long>** and read both components.
2. Write **record Box<T>(T value)** with a static factory method **of(U value)** having its own method type parameter.
3. Declare **record NumericBox<T extends Number>(T value)** and write a method returning **doubleValue()**.
4. Extend the bound to **T extends Number & Comparable<T>**. Explain why **Integer** is valid and **String** is invalid.
5. Declare **record Page<T>(List<T> items, int total)**. Create one page containing `String`s and one page containing `Integer`s.
6. Write a method accepting **Box<? extends Number>** and read the component as **Number**.
7. Explain why **instanceof Box<?>** is valid whereas **instanceof Box<String>** is invalid.
8. Add a compact constructor to a generic record to reject null components and explain why bounds do not replace this check.

## Key Takeaways

Generic records place type parameters after the record name and before the record header, such as **record Box<T>(T value) {}**. Components can use **T** directly, multiple type parameters, nested generic types, or wildcards inside parameterized types. Use **extends** to bound types; multiple bounds use **&**, with any class bound placed before interface bounds; recursive bounds fit types comparable to themselves. The diamond operator aids type inference, while static factory methods require declaring their own type parameters. Generics remain subject to type erasure: use **Box<?>** for general runtime checks, avoid raw types, and do not assume you can test **Box<String>** with **instanceof**. These rules are a stable part of Java generics and records, continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Type Parameters, Section 4.4](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.4)
- [Java Language Specification – Type Erasure, Section 4.6](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.6)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
