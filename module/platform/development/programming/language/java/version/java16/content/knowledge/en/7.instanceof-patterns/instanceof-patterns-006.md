# Restrictions when a pattern requires an invalid type conversion

## 1. A type pattern must be compatible with the static type of the source expression

When writing pattern matching for `instanceof`, Java checks type validity at compile time. The static type of the source expression must be able to undergo reference conversion to the type written in the pattern according to Java's *casting conversion* rules. If no valid casting conversion exists, the program is rejected before running.

Valid example:

~~~java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

The source expression has static type `Object`. An object referenced through `Object` could be a `String`, so the check is meaningful and compiles. At runtime, the pattern matches only if the actual object is a string.

Conversely:

~~~java
Integer value = 16;

// Compile-time error: Integer cannot undergo reference casting conversion to String.
// if (value instanceof String text) {
//     System.out.println(text);
// }
~~~

`Integer` and `String` are two classes without an inheritance relationship that would allow an object to belong to both types. There is no valid casting conversion between the static type `Integer` and the pattern type `String`, so the compiler catches the error even if the code sits inside a branch that looks like it might never run.

## 2. Distinguishing compile-time errors from runtime non-matching cases

These are two different situations:

~~~java
Object value = Integer.valueOf(16);

if (value instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println("Value is not a String");
}
~~~

The snippet above **compiles**. The static type of `value` is `Object`, so a reference casting conversion to `String` can be valid. However, the actual object is an `Integer`, so the pattern returns `false` and the `else` branch runs.

Meanwhile, if the source is declared as `Integer`:

~~~java
Integer value = 16;

// Does not compile: static type Integer cannot match String.
// if (value instanceof String text) { ... }
~~~

The compiler does not wait until runtime to check a possibility already ruled out by the type system. Keep these cases distinct:

| Situation | Outcome |
| --- | --- |
| Source static type and pattern type have a valid casting conversion | Can compile; the actual object decides whether the pattern is true or false |
| No valid casting conversion | Compile-time error |
| Pattern is always true given the source static type | Compile-time error for `instanceof` type patterns |
| Source is `null` | Compiles if types are compatible; at runtime the pattern returns `false` |

A type pattern does not perform a blind cast and wait for `ClassCastException`. It checks the type safely and provides the pattern variable only when the condition matches.

## 3. Type relationships that determine possible conversions

### 3.1. Classes with an inheritance relationship

When the pattern type is a subclass of the source type, the check can be valid:

~~~java
Number value = Integer.valueOf(42);

if (value instanceof Integer number) {
    System.out.println(number.intValue());
}
~~~

`Integer` is a subclass of `Number`. A `Number` variable can refer to an `Integer` object, so the compiler permits the pattern. If the actual object is another subclass of `Number`, the condition simply evaluates to `false`.

If two classes have no feasible inheritance relationship, the check is rejected:

~~~java
Number value = Integer.valueOf(7);

// Compile-time error: Number and String cannot describe the same object.
// if (value instanceof String text) {
//     ...
// }
~~~

`String` is a `final` class and is not a subclass of `Number`. An object cannot simultaneously be an instance of both classes.

### 3.2. `final` classes and interfaces

A `final` class cannot have subclasses. Therefore, if that class does not implement an interface, there cannot exist any subclass that both extends that class and implements the interface:

~~~java
final class FixedValue {
}

interface RunnableTask {
    void run();
}

FixedValue value = new FixedValue();

// Compile-time error: FixedValue is final and does not implement RunnableTask.
// if (value instanceof RunnableTask task) {
//     task.run();
// }
~~~

Conversely, if the `final` class already implements the interface, the check can be valid:

~~~java
import java.io.Serializable;

Serializable value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

`String` is a `final` class, but it implements `Serializable`. The source type `Serializable` can refer to a string, so the pattern `String text` is valid. Having an interface on one side and a `final` class on the other does not automatically make the check invalid; you must check whether that class implements the interface.

### 3.3. Interfaces and non-`final` classes

An interface can match a non-`final` class if a subclass could extend that class while also implementing the interface:

~~~java
import java.util.AbstractList;

interface RunnableTask {
    void run();
}

class PatternCompatibilityDemo {
    static void inspect(RunnableTask task) {
        if (task instanceof AbstractList<?> list) {
            System.out.println("The object is also a list");
        }
    }
}
~~~

`AbstractList` is not a `final` class. A class can extend `AbstractList` and implement `RunnableTask`, so the two types are not mutually exclusive by name alone. The generic type in the pattern uses the wildcard `<?>` to keep the type runtime-checkable.

This example illustrates type compatibility. It does not claim that every `RunnableTask` object is a list; if the actual object does not belong to a subclass of `AbstractList`, the pattern returns `false`.

### 3.4. Interfaces and interfaces

Two interfaces may not extend each other, yet a class can still implement both:

~~~java
interface Readable {
    String read();
}

interface CloseableResource {
    void close();
}

class InterfacePatternDemo {
    static void inspect(Readable source) {
        if (source instanceof CloseableResource resource) {
            resource.close();
        }
    }
}
~~~

A class can implement both `Readable` and `CloseableResource`, so the check is valid. If the runtime object implements only `Readable`, the condition returns `false`.

## 4. Generic types can make a conversion invalid

Java erases generic type arguments at runtime (*type erasure*). Consequently, a pattern cannot check a specific non-*reifiable* parameterized type, such as `List<String>`.

~~~java
Object value = java.util.List.of("Java", "Pattern");

// Compile-time error: List<String> is not a reifiable type.
// if (value instanceof java.util.List<String> strings) {
//     ...
// }

// Valid: List<?> is a reifiable type.
if (value instanceof java.util.List<?> elements) {
    System.out.println(elements.size());
}
~~~

The pattern `List<?> elements` only confirms that the object is a `List`. When reading an element, the static type of the element is `Object`. To use an element as a `String`, check it individually:

~~~java
if (value instanceof java.util.List<?> elements) {
    for (Object item : elements) {
        if (item instanceof String text) {
            System.out.println(text.toUpperCase());
        }
    }
}
~~~

You cannot use a pattern with a concrete type argument merely because the program knows the data was created from a list of strings. An `instanceof` check must rely on a type identifiable at runtime, not on assumptions about erased generic arguments.

## 5. Array types are also subject to casting conversion rules

Arrays are reference types, so they can appear in type patterns. However, the array type relationship must be valid:

~~~java
Object value = new String[] { "A", "B" };

if (value instanceof Object[] elements) {
    System.out.println(elements.length);
}
~~~

`String[]` is a subtype of `Object[]` because `String` is a subtype of `Object`. The pattern above is valid.

Primitive arrays are not subtypes of `Object[]`:

~~~java
Object value = new int[] { 1, 2, 3 };

if (value instanceof int[] numbers) {
    System.out.println(numbers.length);
}

// Invalid: int[] cannot be reference-cast to Object[].
// if (value instanceof Object[] elements) { ... }
~~~

`int[]` is still an object and can match `Object`, `Cloneable`, or `java.io.Serializable`. However, it cannot match `Object[]`, because its elements are of a primitive type.

## 6. Java 16 type pattern syntax works with reference types

Type patterns standardized in Java 16 use a source expression and a pattern type belonging to the reference type system. A primitive variable is not automatically boxed to participate in the check:

~~~java
int count = 10;

// Compile-time error: count has primitive type int.
// if (count instanceof Integer number) {
//     ...
// }
~~~

If you want to check an object wrapping a primitive type, use the wrapper class:

~~~java
Object value = Integer.valueOf(10);

if (value instanceof Integer number) {
    int result = number + 1; // Unboxing when used in addition
    System.out.println(result);
}
~~~

In this example, the source expression has static type `Object` and the actual object is an `Integer`. The pattern variable `number` has static type `Integer`; unboxing occurs when the variable is used in the arithmetic operation, not during the pattern check.

## 7. Valid casting conversion, yet an always-true pattern

Not every pattern-related error is caused by a missing casting conversion. Sometimes two types are compatible, yet the pattern is always true given the static type of the source expression. Such a type pattern is also rejected by the compiler because no useful check remains:

~~~java
String title = "Java";

// Compile-time error: every String value is a CharSequence.
// if (title instanceof CharSequence chars) {
//     System.out.println(chars.length());
// }
~~~

Here, `String` implements `CharSequence`, so the conversion relationship is valid. However, the static type `String` already guarantees the condition is always true. Use the variable `title` directly.

Compare the two cases:

- **No casting conversion:** the source type and pattern type cannot describe the same object; the error is due to type incompatibility.
- **Always-true pattern:** the source type already guarantees the object belongs to the pattern type; the error is due to a redundant check.

Distinguishing these two causes helps you read compiler error messages and fix the code in the right place.

## 8. How to resolve type-conversion errors

When the compiler reports that a pattern is invalid, follow these steps in order:

1. Identify the static type of the source expression at the exact `instanceof` site, rather than looking only at its initialization value.
2. Identify the type written in the pattern and check the inheritance or interface implementation relationship.
3. If a `final` class is involved, check whether that class implements the target interface; a subclass cannot add an interface to a `final` class.
4. For generics, use a reifiable type such as `List<?>`, then check each element if a specific type is needed.
5. For arrays, distinguish reference arrays like `String[]` from primitive arrays like `int[]`.
6. If the pattern is always true, remove the check and use the source variable directly.

| Source expression | Pattern | Assessment |
| --- | --- | --- |
| `Object` | `String text` | Valid; runtime determines whether it matches |
| `Integer` | `String text` | No casting conversion; compile-time error |
| `Number` | `Integer number` | Valid; `Integer` is a subtype of `Number` |
| `String` | `CharSequence chars` | Always-true pattern; compile-time error |
| `Serializable` | `String text` | Valid; `String` implements `Serializable` |
| `Object` | `List<?> items` | Valid; reifiable pattern type |
| `Object` | `List<String> items` | Invalid; non-reifiable pattern type |
| `Object` | `Object[] items` with runtime value `int[]` | Compiles; does not match at runtime |

**Remember:** A type pattern compiles only when the static type of the source expression can undergo reference casting conversion to the pattern type and the pattern is not a forbidden always-true case. If compilation succeeds, the actual object determines the match result; if no valid type relationship exists, either the source type or the pattern type must be fixed before the program can run.
