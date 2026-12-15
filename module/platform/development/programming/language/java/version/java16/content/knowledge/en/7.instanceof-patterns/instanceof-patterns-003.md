# Static type of the source expression and type of the pattern variable

## 1. Two different types in an `instanceof` expression

When reading a type pattern such as:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.length());
}
```

two concepts must be distinguished:

- **The static type of the source expression** (`value`) is the type the compiler knows at compile time. In this example, the static type is `Object`, because the variable is declared as `Object`.
- **The type of the pattern variable** (`text`) is the type written in the pattern. Here, `text` has static type `String`.

When the program runs, the actual object that `value` refers to is a `String`. The check verifies whether that object matches `String`. If it matches, the variable `text` refers to **that same object**, but is viewed by the compiler under the type `String`.

| Component | Example | Meaning |
| --- | --- | --- |
| Static type of source expression | `Object` | Type determined at compile time from declaration and expression |
| Pattern type | `String` | Type the check requires the object to match |
| Static type of pattern variable | `String` | Type used to check operations invoked on `text` |
| Actual runtime type | `String` | Actual class of the object currently referenced in the example |

Type patterns were standardized in Java 16 by JEP 394. Declaring a pattern variable does not create a copy of the object, does not convert its contents, and does not change the declared type of the source variable.

## 2. The static type of the source expression determines which patterns can be used

The compiler does not only look at the current value. It inspects the static type of the source expression to determine whether the check is feasible.

### 2.1. Source with a general type

```java
Object data = "Hello";

if (data instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

`data` has static type `Object`, so it can refer to a `String` object or many other reference types. The pattern `String text` is a specific case to check at runtime. If the actual object is a string, the pattern matches and `text` has type `String`.

### 2.2. Source with an interface type

```java
CharSequence content = new StringBuilder("Java");

if (content instanceof StringBuilder builder) {
    builder.append(" 16");
}
```

The static type of `content` is `CharSequence`, not `StringBuilder`. The `CharSequence` interface can be implemented by many classes, including `StringBuilder`. Therefore, the check is meaningful: only when the actual object is a `StringBuilder` is the `builder` variable provided.

### 2.3. Same object but different static types

```java
Object first = "Java";
var second = "Java"; // var infers type String

if (first instanceof String text) {
    System.out.println(text.length()); // Valid
}

// Invalid: the static type of second is already String,
// so the String pattern always matches.
// if (second instanceof String text) {
//     System.out.println(text.length());
// }
```

Two variables may refer to objects of the same class at runtime, yet have different static types. `first` is declared as `Object`, whereas `second` is inferred as `String`. It is this static type that affects whether the pattern is valid at compile time.

## 3. A pattern variable has the static type declared in the pattern

The type of the pattern variable is the type written directly after `instanceof`; it does not automatically become the most specific runtime class of the object.

### 3.1. Matching a superclass

```java
Object value = Integer.valueOf(16);

if (value instanceof Number number) {
    System.out.println(number.doubleValue());
}
```

The actual object is an `Integer`, but the pattern declares `Number number`, so the static type of `number` is `Number`. Methods declared in `Number`, such as `doubleValue()`, can be called.

If you need members specific to the subclass, check more specifically:

```java
if (value instanceof Integer integer) {
    System.out.println(integer.intValue());
}
```

Do not assume that the `number` variable in the first example automatically has type `Integer` just because the current value is an `Integer`. The compiler checks code based on the static type `Number`.

### 3.2. Matching an interface

```java
Object value = new StringBuilder("Pattern");

if (value instanceof CharSequence sequence) {
    System.out.println(sequence.length());
    System.out.println(sequence.charAt(0));
}
```

`sequence` has static type `CharSequence`. Therefore, the code can call `length()` and `charAt()`, which are methods of the interface. Even though the actual object is a `StringBuilder`, the code cannot call `append()` directly through `sequence`, because that method is not declared in `CharSequence`.

If you genuinely need behavior specific to `StringBuilder`, perform an additional check:

```java
if (value instanceof CharSequence sequence) {
    System.out.println(sequence.length());

    if (sequence instanceof StringBuilder builder) {
        builder.append("!");
    }
}
```

In the second check, `builder` has static type `StringBuilder`. Each pattern variable provides a concrete type view according to its corresponding pattern.

### 3.3. Pattern variables with arrays

```java
Object value = new int[] { 10, 20, 30 };

if (value instanceof int[] numbers) {
    System.out.println(numbers.length);
    System.out.println(numbers[0]);
}
```

`int[]` is an array reference type, even though the array's elements are of primitive type `int`. Thus, it can be used as a pattern type. The variable `numbers` has static type `int[]`.

## 4. Compatibility relationship between source type and pattern type

A pattern must be capable of matching values of the source expression's static type. If the two types cannot both describe the same object under Java's type rules, the compiler rejects the expression.

### 4.1. Pattern narrower than source type and able to match

```java
Number value = Integer.valueOf(42);

if (value instanceof Integer integer) {
    System.out.println(integer + 1);
}
```

`Integer` is a subclass of `Number`. An expression with static type `Number` can refer to an `Integer` object, so the check is valid. When it matches, the variable `integer` has static type `Integer`.

### 4.2. Always-true patterns are rejected

```java
String title = "Java";

// Invalid: every non-null value of String is a String.
// if (title instanceof String text) { ... }

// Also invalid: String always implements CharSequence.
// if (title instanceof CharSequence chars) { ... }
```

Since Java 16, the compiler rejects *unconditional* patterns relative to the static type of the source expression. If the source type already guarantees that the object always belongs to the pattern type, the check cannot produce a useful failure branch. Use the source variable directly in this case.

This rule also applies when the pattern is a broader type. For example, if a variable has static type `String`, every non-`null` value of that variable is an `Object`; the pattern `Object obj` is therefore also always true and cannot be used to re-check it.

### 4.3. Disjoint types that cannot intersect

```java
Number value = Integer.valueOf(7);

// Invalid: an object cannot be both a Number
// and a String; these two classes have no compatible inheritance relationship.
// if (value instanceof String text) { ... }
```

`Number` and `String` are two classes without an inheritance relationship that could produce a common object. `String` is a `final` class, so no subclass of `Number` can also be a `String`. The compiler can conclude that the pattern can never match and report an error.

With two unrelated interfaces, the check can still be valid if a class could implement both:

```java
interface Readable { }
interface CloseableResource { }

class ResourceInspector {
    static void inspect(Readable value) {
        if (value instanceof CloseableResource resource) {
            System.out.println("The object has both capabilities");
        }
    }
}
```

A class can implement both `Readable` and `CloseableResource`, so looking only at the two interface names is not enough to conclude they cannot match. The compiler evaluates type compatibility according to Java's rules, including class relationships, interfaces, and `final` classes.

## 5. Limitations of generic types in patterns

Java uses *type erasure*: type parameter information such as `String` in `List<String>` is not preserved completely enough to be checked directly at runtime. Therefore, the pattern type must be a runtime-checkable type (*reifiable type*).

```java
Object value = java.util.List.of("Java", "16");

// Invalid: List<String> is not a reifiable type.
// if (value instanceof java.util.List<String> strings) { ... }

// Valid: List<?> is a reifiable type.
if (value instanceof java.util.List<?> elements) {
    Object first = elements.get(0);
    System.out.println(first);
}
```

The static type of `elements` is `List<?>`. When reading an element through this type, the static type of the result is `Object`; methods specific to `String` cannot be called without checking the element first:

```java
if (value instanceof java.util.List<?> elements) {
    for (Object item : elements) {
        if (item instanceof String text) {
            System.out.println(text.toUpperCase());
        }
    }
}
```

The pattern `List<?> elements` confirms that the object is a list; it does not prove that every element is a string. The pattern inside the loop verifies each element individually.

## 6. Primitive types and wrapper classes

The operand of `instanceof` is an expression of a reference type. Therefore, patterns cannot be written with primitive types:

```java
Object value = Integer.valueOf(16);

if (value instanceof Integer number) {
    int primitive = number; // Unboxing from Integer to int
    System.out.println(primitive);
}
```

The pattern variable `number` has static type `Integer`, not `int`. When assigning it to an `int` variable, Java performs unboxing. If the source value is `null`, the pattern does not match so the `if` body does not run; there is no unboxing from `null` in this example.

## 7. How to read and design type patterns

When examining an `instanceof` expression with a pattern, determine in order:

1. **What is the static type of the source expression?** Look at the declared type, inferred type, or type of the expression at the usage site.
2. **What type does the pattern require?** The type written after `instanceof` is also the static type of the pattern variable.
3. **Are the two types compatible?** Java must allow the possibility that an object belongs to both types; always-true patterns and impossible-to-match patterns may both be rejected at compile time.
4. **Which members does the pattern variable allow calling?** Base this strictly on the static type of the pattern variable, not on guesses about the actual runtime class.

| Source static type | Pattern | Typical outcome |
| --- | --- | --- |
| `Object` | `String text` | Valid; checked at runtime |
| `Number` | `Integer number` | Valid; `number` has static type `Integer` |
| `CharSequence` | `StringBuilder builder` | Valid; the interface can be implemented by this class |
| `String` | `CharSequence chars` | Rejected because the pattern is always true |
| `Number` | `String text` | Rejected because the two classes cannot match |
| `Object` | `List<?> items` | Valid; `items` has static type `List<?> ` |

A type pattern does not change the static type of the source expression. It creates a new local variable with the type specified in the pattern, available only on paths where Java determines the match succeeded. Understanding both types helps predict which expressions compile, which methods the pattern variable can call, and when a more specific type check is needed.
