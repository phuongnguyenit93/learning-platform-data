# Relationship between static type, runtime type, and pattern validity

When writing patterns in Java 21, it is essential to distinguish the type the compiler knows at compile time from the actual class of the object when the program runs. The static type determines whether a pattern is valid under language rules. If the pattern is valid, the object's actual value and runtime class determine whether the match succeeds.

This rule is especially important with generics. Java checks most generic type relationships at compile time, but type erasure prevents the JVM from storing full type arguments on each object. Therefore, a pattern is only permitted to request conversions that Java can guarantee to be safe according to its type rules.

## 1. Static type and runtime class

The **static type** is the type the compiler infers from a variable declaration, parameter, expression, or method return type. This type is used to check method calls, assignments, casts, and pattern validity.

The **runtime class** is the actual class of the referenced object at runtime. A variable whose static type is an interface or superclass can still reference an instance of an implementing class or subclass.

Example:

```java
interface Payment {}

record CardPayment(String cardNumber) implements Payment {}
record CashPayment(int amount) implements Payment {}

static void process(Payment payment) {
    if (payment instanceof CardPayment card) {
        System.out.println("Card: " + card.cardNumber());
    } else if (payment instanceof CashPayment cash) {
        System.out.println("Cash: " + cash.amount());
    }
}

static void runExample() {
    Payment payment = new CardPayment("1234");
    process(payment);
}
```

In this example, the static type of `payment` is `Payment`, while the runtime class of the created object is `CardPayment`. The static type `Payment` lets the compiler consider classes that may implement that interface. At runtime, `instanceof` inspects the actual object and initializes `card` only if the object matches `CardPayment`.

The static type does not necessarily reveal the exact runtime class. Conversely, the runtime class cannot make a pattern expression valid if it is invalid according to its static type. The compiler must verify type relationships before the program runs.

## 2. Static type conditions for a pattern to be valid

According to the Java Language Specification 21, a type pattern with a reference-type variable `U` is applicable at static type `T` if `T` is *checked cast convertible* to `U`. Record patterns have an additional condition: the static type must be checked cast convertible to the pattern's record type, and each component pattern must be applicable to the corresponding component type.

You can understand this rule through two questions:

1. Based on the type relationships known at compile time, is the conversion from the static type to the pattern type feasible without requiring an unchecked narrowing conversion?
2. If that conversion is feasible, does the actual value match the pattern at runtime?

For example, `Number` can reference an `Integer`, so the following pattern is valid:

```java
static void printNumber(Number value) {
    if (value instanceof Integer integer) {
        System.out.println(integer.intValue());
    }
}
```

The compiler knows `Integer` is a subclass of `Number`, so the check from `Number` to `Integer` can be performed with a runtime check. At runtime, the `if` branch executes only if the actual object is an `Integer`.

Similarly, an expression with static type `Object` can be tested against `String`:

```java
static int lengthOf(Object value) {
    if (value instanceof String text) {
        return text.length();
    }
    return 0;
}
```

Conversely, if the static type cannot be the pattern type due to inheritance and class declarations, the compiler reports an error. For example, `String` and `Integer` are two classes with no overlapping inheritance relationship:

```java
String value = "Java";

// Compile-time error: cannot convert String to Integer.
if (value instanceof Integer number) {
    System.out.println(number);
}
```

There is no need to wait until runtime to detect this case. No valid value of `value` can ever be an `Integer`, so the pattern has no valid type conversion to check.

## 3. Checked casts and unchecked conversions

*Checked cast convertible* means a type can be converted via casting conversion without requiring an unchecked narrowing reference conversion. With a checked conversion, the JVM can check the actual class at runtime when needed. With an unchecked conversion, missing type information prevents the JVM from fully verifying the correctness of type arguments.

Pattern matching requires that type conversions be safely checkable. This is why some casts can be written in Java, yet the corresponding pattern is rejected at compile time.

Example with non-generic types:

```java
Object value = "Java 21";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

Converting from `Object` to `String` requires a runtime class check, but does not require guessing any erased type arguments. If the object is not a `String`, the pattern simply returns `false`.

With generic types, type arguments must also be considered:

```java
import java.util.ArrayList;
import java.util.List;

static void inspect(List<Integer> values) {
    if (values instanceof ArrayList<Integer> arrayList) {
        System.out.println(arrayList.size());
    }
}
```

The pattern above is valid. The static type `List<Integer>` and pattern type `ArrayList<Integer>` share the same type argument `Integer`; the relationship between the two types allows a checked narrowing conversion. At runtime, the JVM checks whether the actual class is `ArrayList` or a suitable subclass.

The following two cases are invalid:

```java
static void invalidPatterns(List<Integer> values, Object object) {
    // Compile-time error: List<Integer> cannot be converted to ArrayList<String>.
    if (values instanceof ArrayList<String> strings) {
        System.out.println(strings);
    }

    // Compile-time error: Object -> List<String> requires an unchecked conversion.
    if (object instanceof List<String> strings) {
        System.out.println(strings);
    }
}
```

The first case is rejected because `Integer` and `String` are incompatible type arguments within the same generic hierarchy. The second case is rejected because from `Object`, the JVM can only check whether the object is a `List`; the JVM cannot verify that the object is a `List<String>`.

## 4. Type erasure and reifiable types

Java performs type erasure on generics. Type arguments such as `String` or `Integer` primarily serve compile-time type checking and are not stored as part of each object's runtime class.

For example, the following two variables can reference objects of the exact same runtime class:

```java
List<String> names = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();

System.out.println(names.getClass() == numbers.getClass()); // true
```

In both cases, the runtime class is `ArrayList`. The JVM cannot use `getClass()` or a type pattern to distinguish `ArrayList<String>` from `ArrayList<Integer>` based solely on type arguments.

A *reifiable* type is a type that retains enough information to be fully known to the JVM at runtime. Common forms include:

- Non-generic class or interface types, such as `String`, `Number`.
- Parameterized types in which all type arguments are unbounded wildcards, such as `List<?>`.
- Raw types, such as `List`.
- Arrays whose component type is reifiable, such as `String[]` or `List<?>[]`.

`List<String>` and `List<Integer>` are not reifiable types. By contrast, `List<?>` is reifiable because the wildcard does not require the JVM to verify a specific type argument.

Consequently, when the static type is only `Object`, the following pattern is valid:

```java
static void inspectList(Object value) {
    if (value instanceof List<?> list) {
        for (Object element : list) {
            System.out.println(element);
        }
    }
}
```

The pattern only confirms that the object is a `List`. The element type is treated as `Object` because the program does not have safer information about the type argument. If you need to process `String` elements, check each element individually:

```java
static void printStrings(Object value) {
    if (value instanceof List<?> list) {
        for (Object element : list) {
            if (element instanceof String text) {
                System.out.println(text.toUpperCase());
            }
        }
    }
}
```

This is the proper check for data known only at runtime: check the container first, then check the actual type of each element. Do not infer that `List<?>` has been confirmed as `List<String>`.

## 5. Generic record patterns and type argument inference

Record patterns are also subject to static type and checked cast conversion constraints. Java 21 adds type argument inference rules for generic record patterns: when a pattern omits type arguments, the compiler can deduce them from the type of the tested value and the record's type constraints.

```java
record Box<T>(T value) {}

static void printBox(Box<String> box) {
    if (box instanceof Box(var value)) {
        // value is inferred as String.
        System.out.println(value.toUpperCase());
    }
}
```

The static type of `box` is `Box<String>`. From that type, the compiler infers that the pattern `Box(var value)` corresponds to `Box<String>` and that the type of `value` is `String`. Inference happens at compile time, not because the JVM reads the `String` type argument from the object.

You can write explicit type arguments when the source type provides enough information:

```java
static void printBoxExplicit(Box<String> box) {
    if (box instanceof Box<String>(String value)) {
        System.out.println(value.toUpperCase());
    }
}
```

If the source only has a raw type, demanding a concrete type argument is unsafe:

```java
static void invalidRawBox(Box box) {
    // Compile-time error: raw Box cannot prove Box<String>.
    if (box instanceof Box<String>(var value)) {
        System.out.println(value);
    }
}
```

In this case, the compiler cannot deduce or verify `String` from the raw type. Do not use casts or `@SuppressWarnings` to mask the issue and assume the pattern has verified the generic contents; keep concrete generic types in APIs and at data creation sites.

Nested record patterns follow the same rules. Component types are determined from the record pattern type after generic inference; each component pattern must be checked cast convertible from that component type.

```java
record Payload<T>(T data) {}
record Message<T>(String id, Payload<T> payload) {}

static void inspectMessage(Message<String> message) {
    if (message instanceof Message(var id, Payload(var data))) {
        // id and data both have type String.
        System.out.println(id + ": " + data.toUpperCase());
    }
}
```

## 6. Distinguishing compile-time errors from runtime non-matches

Not every failed pattern match is an error. You need to identify at which stage an issue occurs:

| Scenario | Stage detected | Outcome |
| --- | --- | --- |
| Static type is not checked cast convertible to pattern type, e.g., `String` to `Integer` | Compile time | Compiler reports an error; program does not compile successfully. |
| Static type is `Object`, pattern is `String`, but actual object is `Integer` | Runtime | Pattern does not match; `instanceof` returns `false`. |
| Tested value is `null` in an `instanceof` expression | Runtime | Result is `false`; pattern variable is not initialized. |
| Generic type requires an unchecked narrowing conversion, e.g., raw `List` to `List<String>` | Compile time | Pattern is rejected because the JVM cannot verify type arguments. |
| Generic static type is compatible, but runtime class is not the pattern type, e.g., `List<Integer>` referencing `LinkedList<Integer>` and pattern is `ArrayList<Integer>` | Runtime | Pattern does not match; `instanceof` returns `false`. |
| Generic record pattern can infer type arguments from source type | Compile time and runtime | Compiler infers component types; at runtime, the record and its components must still match the pattern. |

Example of a case where the static type is valid but the runtime value does not match:

```java
static void checkList(List<Integer> values) {
    if (values instanceof ArrayList<Integer> arrayList) {
        System.out.println("ArrayList: " + arrayList.size());
    } else {
        System.out.println("Another List type");
    }
}

static void runCheckList() {
    checkList(new java.util.LinkedList<>(List.of(1, 2, 3)));
}
```

The static type `List<Integer>` is checked cast convertible to `ArrayList<Integer>`, so the code is valid. However, the passed object is a `LinkedList`, so the pattern evaluates to `false` and the program executes the `else` branch.

## 7. Type relationships in `switch` patterns

`case` labels using type patterns or record patterns must also be compatible with the selector's static type. For instance, a selector of type `Object` can be tested with `String` and `Integer` patterns:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        case null -> "null";
        default -> "Other type";
    };
}
```

In addition to type relationship validity, `switch` has its own rules for exhaustiveness and dominance. A general label can dominate a more specific label placed after it and render the switch invalid. Therefore, when diagnosing switch errors, inspect the selector type, the convertibility of each pattern, the branch ordering, and value coverage.

## 8. Process for determining whether a pattern is valid

When encountering a complex pattern, you can check step by step:

1. Determine the static type of the expression or selector. Do not use a sample value seen in a debugger as a substitute for the type information the compiler sees.
2. Identify the pattern type and the inheritance/implementation relationship between the source type and target type.
3. Check whether the conversion is a checked cast conversion or requires an unchecked narrowing conversion.
4. For generic types, compare type arguments and keep type erasure in mind. `List<?>` does not prove `List<String>`.
5. For generic record patterns, identify explicit type arguments or those the compiler can infer from the source type.
6. If the code compiles, examine the runtime class and component values to determine whether the pattern matches.
7. For `switch`, also check dominance and exhaustiveness.

The practical principle is to keep concrete generic types across APIs and avoid raw types and unchecked casts. When only data with unknown type arguments is available, use wildcards like `List<?>`, then check each element with a separate pattern if business logic requires a concrete type.

## 9. Official references

- [Java Language Specification, Java SE 21 — §14.30 Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): applicability of type patterns and record patterns; runtime matching behavior.
- [Java Language Specification, Java SE 21 — §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.20.2): static type conditions and runtime test results.
- [Java Language Specification, Java SE 21 — §5.5 Casting Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.5): checked cast compatibility and checked cast convertibility.
- [Java Language Specification, Java SE 21 — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.7): types that can be fully determined at runtime.
- [Java Language Specification, Java SE 21 — §18.5.5 Record Pattern Type Inference](https://docs.oracle.com/javase/specs/jls/se21/html/jls-18.html#jls-18.5.5): type argument inference rules for generic record patterns.
- [Oracle Java 21 — Pattern Matching for the `instanceof` Operator](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-instanceof.html): type pattern examples, type relationships, and pattern variable scope.
- [Oracle Java 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): generic record patterns, type inference, and rejected unchecked conversion cases.
- [Oracle Java 21 — Pattern Matching for `switch`](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): exhaustiveness and dominance of switch pattern labels.
