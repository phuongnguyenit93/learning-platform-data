# Wrappers, Autoboxing, and Safe Unboxing

Java has eight primitive data types such as `int`, `long`, `double`, and `boolean`. When an API needs to work with objects, such as collections or generics, Java provides corresponding wrapper classes: `Integer`, `Long`, `Double`, `Boolean`, and the rest. The compiler can automatically convert between primitive values and wrapper objects via **autoboxing** and **unboxing**.

These conversions make source code shorter, but they can also hide object creation and value extraction. In particular, a wrapper can hold `null`, whereas a primitive type cannot. If a `null` wrapper is unboxed, the program throws `NullPointerException` (NPE). This lesson covers using wrappers in Java 27, recognizing implicit conversions, and handling `null` intentionally.

## 1. Java's eight wrapper classes

Each primitive type has a corresponding wrapper class in the `java.lang` package:

| Primitive type | Wrapper class | Method to get primitive value |
| --- | --- | --- |
| `boolean` | `Boolean` | `booleanValue()` |
| `byte` | `Byte` | `byteValue()` |
| `short` | `Short` | `shortValue()` |
| `char` | `Character` | `charValue()` |
| `int` | `Integer` | `intValue()` |
| `long` | `Long` | `longValue()` |
| `float` | `Float` | `floatValue()` |
| `double` | `Double` | `doubleValue()` |

These are the eight wrapper classes defined by the Java Language Specification for boxing and unboxing. `Void` is not a ninth wrapper class for a boxable primitive value; it represents the `void` type in certain reflection APIs.

Wrapper classes have important characteristics:

- They are reference types (`reference type`), so they can be stored in `Object` variables, collections, and generic constructs.
- They are `final` classes and wrapper objects are immutable: the contained value does not change after creation.
- They can accept `null`, because a wrapper variable stores an object reference.
- The numeric wrappers `Byte`, `Short`, `Integer`, `Long`, `Float`, and `Double` extend `Number`; `Boolean` and `Character` do not extend `Number`.
- Wrappers are value-based classes. Use their values for comparison, do not rely on object identity, and do not use them as synchronization locks.

For example, `int` cannot hold `null`, whereas `Integer` can:

```java
int quantity = 0;
Integer optionalQuantity = null;

quantity = 5;
optionalQuantity = 5;
```

This distinction is useful when `null` represents data that has not been provided, is unknown, or is not applicable. If the business domain always requires a valid number, a primitive type usually expresses intent better.

## 2. Boxing and autoboxing

**Boxing** is converting a primitive value into the corresponding wrapper object. When the compiler performs this conversion automatically, it is called **autoboxing**.

Example:

```java
int score = 95;
Integer boxedScore = score; // Autoboxing: int -> Integer
```

The compiler treats this equivalently to calling the appropriate factory to create or obtain a wrapper representing the value. It can be written explicitly using `Integer.valueOf`:

```java
int score = 95;
Integer boxedScore = Integer.valueOf(score);
```

Autoboxing also occurs when passing arguments to methods that take wrappers, returning wrappers, or adding elements to collections:

```java
import java.util.ArrayList;
import java.util.List;

public class BoxingExample {
    static void printScore(Integer score) {
        System.out.println(score);
    }

    static Integer defaultScore() {
        return 100;
    }

    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<>();
        scores.add(90);              // int -> Integer

        printScore(95);              // int -> Integer on method call
        Integer score = defaultScore();

        System.out.println(scores);
        System.out.println(score);
    }
}
```

Current generic types must use reference types. Therefore, `List<int>` is invalid; use `List<Integer>`:

```java
List<Integer> scores = new ArrayList<>();
scores.add(80); // Automatic boxing
scores.add(90);
```

When an API needs to store primitive values in a generic structure, wrappers are Java's standard representation.

## 3. Unboxing

**Unboxing** is extracting the primitive value from a wrapper object. When the compiler performs this conversion automatically, it is called **unboxing** or *auto-unboxing*.

```java
Integer boxedScore = Integer.valueOf(95);
int score = boxedScore; // Unboxing: Integer -> int
```

Written explicitly, the conversion is equivalent to:

```java
int score = boxedScore.intValue();
```

Unboxing can happen when assigning to a primitive variable, passing an argument to a method taking a primitive type, returning a result from a method, or evaluating an arithmetic expression:

```java
static int normalize(Integer value) {
    return value; // Unboxing when returning int
}

Integer quantity = 4;
int total = quantity + 6; // Unboxes quantity before addition
```

An example with a collection:

```java
List<Integer> scores = List.of(70, 80, 90);

int firstScore = scores.get(0); // Integer -> int
int total = scores.get(0) + scores.get(1);
```

`List.get` returns `Integer`; when assigning or adding to an `int` variable, Java unboxes the value. If an element is `null`, these expressions can throw NPE.

### Expressions that easily trigger unboxing

| Expression | Conversion that can occur |
| --- | --- |
| `int n = integerValue;` | `Integer` to `int` |
| `methodTakingInt(integerValue);` | `Integer` to `int` |
| `integerValue + 1` | Unbox before adding |
| `integerValue++` | Unbox, increment value, then box result |
| `if (booleanValue)` | `Boolean` to `boolean` |
| `switch (integerValue)` | Unbox the switch selector value |

Not every use of a wrapper triggers unboxing. For example, `System.out.println(integerValue)` can invoke the overload taking `Object`; it does not need to convert the wrapper to `int` just to print it.

## 4. Risk of NPE when unboxing null values

This is the most common bug when using wrappers. Under JLS 5.1.8, unboxing a `null` reference throws `NullPointerException`.

```java
Integer quantity = null;
int total = quantity; // Throws NullPointerException
```

The error does not necessarily happen on an assignment line. It can appear in an otherwise ordinary-looking expression:

```java
Integer stock = null;

int nextStock = stock + 1; // NPE when unboxing stock
stock++;                   // NPE when unboxing stock

Boolean enabled = null;
if (enabled) {              // NPE when unboxing enabled
    System.out.println("Enabled");
}
```

Comparison operators can also trigger unboxing:

```java
Integer retryCount = null;

if (retryCount > 0) { // NPE
    System.out.println("Retrying");
}
```

When a wrapper may be `null`, decide clearly what `null` means before using it in arithmetic or conditions.

## 5. Safe ways to unbox

### 5.1. Check for null before extracting the value

When `null` has a distinct meaning and needs business-branch handling, check for `null` before unboxing:

```java
Integer stock = findStock();

if (stock == null) {
    System.out.println("No inventory data yet");
} else {
    int available = stock;
    System.out.println("Quantity: " + available);
}
```

For a three-state `Boolean` (true, false, and unspecified), preserve all three states:

```java
Boolean approved = loadApproval();

if (approved == null) {
    System.out.println("No decision yet");
} else if (approved) {
    System.out.println("Approved");
} else {
    System.out.println("Rejected");
}
```

Only after the `approved == null` branch is the `else if (approved)` condition safe to unbox.

### 5.2. Use a default value when business rules permit

If `null` genuinely means using a default value, you can use the ternary operator:

```java
Integer requestedPageSize = loadPageSize();
int pageSize = requestedPageSize != null ? requestedPageSize : 20;
```

Or use `Objects.requireNonNullElse`:

```java
import java.util.Objects;

Integer requestedPageSize = loadPageSize();
int pageSize = Objects.requireNonNullElse(requestedPageSize, 20);
```

`requireNonNullElse` returns the first value if non-null; otherwise it returns the non-null default value. This method is suitable when replacing `null` with a default matches business rules. Do not automatically replace every `null` with `0` or `false`, as doing so can turn missing data into valid-looking but semantically wrong data.

### 5.3. Use Objects.requireNonNull when a value is mandatory

If a method requires receiving a wrapper with a value, validate immediately at the API boundary. `Objects.requireNonNull` raises an NPE with a clear message:

```java
import java.util.Objects;

static int calculateDiscount(Integer percent) {
    int checkedPercent = Objects.requireNonNull(
        percent,
        "percent must not be null"
    );

    return checkedPercent;
}
```

This makes the error appear close to where invalid data enters the program, rather than letting it propagate into another operation.

### 5.4. Use OptionalInt, OptionalLong, or OptionalDouble

When a numeric result may not exist and there is no need to retain a wrapper object, Java provides specialized types:

- `OptionalInt` for `int`.
- `OptionalLong` for `long`.
- `OptionalDouble` for `double`.

Example:

```java
import java.util.OptionalInt;

static OptionalInt findAge(String name) {
    if ("An".equals(name)) {
        return OptionalInt.of(28);
    }
    return OptionalInt.empty();
}

OptionalInt age = findAge("An");
int actualAge = age.orElse(-1);
```

`orElse` requires the program to supply a fallback value if the result is empty. If absence of a value is a state that needs separate handling, use `isPresent`, `ifPresent`, or `orElseThrow` as needed. `OptionalInt` does not accept `null`; it represents the state of having or not having an `int` value.

`Optional<Integer>` remains a valid type when an API needs to work with generics or compose with other reference types. Choose the Optional type based on the API contract and data semantics rather than mechanically converting every wrapper into a specialized Optional.

## 6. Comparing wrappers properly

### 6.1. `==` compares references when both operands are wrappers

For two `Integer` variables, the `==` operator checks whether they reference the same object. It is not a general value comparison.

```java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first == second);      // Not guaranteed true
System.out.println(first.equals(second)); // true
```

The result of `==` can vary depending on caching mechanisms and how wrappers are created. The JLS guarantees that certain boxing results for constants in specific ranges may reuse the same reference; `Integer.valueOf` always caches values from -128 to 127 and may cache additional values outside that range. Caching rules are not a basis for comparing data.

Use `equals` to compare values of two wrappers of the same type:

```java
Integer expected = 1000;
Integer actual = readValue();

if (expected.equals(actual)) {
    System.out.println("Values match");
}
```

If either reference may be `null`, use `Objects.equals`:

```java
import java.util.Objects;

Integer expected = null;
Integer actual = readValue();

if (Objects.equals(expected, actual)) {
    System.out.println("Both values are equal, including when both are null");
}
```

### 6.2. `==` can unbox if one operand is primitive

When one operand is a primitive type, Java may unbox the wrapper before comparing:

```java
Integer count = 10;
int expected = 10;

System.out.println(count == expected); // true: Integer is unboxed
```

However, if the wrapper is `null`, the comparison can throw NPE:

```java
Integer count = null;
System.out.println(count == 0); // NPE due to unboxing
```

For clarity, check for null first or use `Objects.equals` when comparing two reference values.

### 6.3. Wrappers of different types are not equal under equals

Wrapper classes only compare equal via `equals` to objects of the same class:

```java
Integer integerValue = 10;
Long longValue = 10L;

System.out.println(integerValue.equals(longValue)); // false
```

If you need to compare two different numeric types, convert them to a common type with appropriate range and precision. For example, for integers within `long` range:

```java
Integer integerValue = 10;
Long longValue = 10L;

boolean sameValue = integerValue != null
    && longValue != null
    && integerValue.longValue() == longValue.longValue();
```

Do not convert every value to `double` to compare large integers: `double` cannot represent every `long` value exactly. For decimals requiring exact calculation, such as currency, use `BigDecimal` with clearly defined scale and rounding rules.

## 7. Wrappers in collections, maps, and the Stream API

### 7.1. Collections can contain null wrappers

Generic collections use wrappers, and some collections allow `null` elements:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> measurements = new ArrayList<>();
measurements.add(12);
measurements.add(null); // Can represent missing data
measurements.add(18);
```

When iterating a collection, decide whether `null` is acceptable:

```java
for (Integer measurement : measurements) {
    if (measurement == null) {
        System.out.println("Skipping missing measurement");
        continue;
    }

    int value = measurement;
    System.out.println(value);
}
```

If a collection must not contain `null`, validate data when adding elements or when receiving data from external sources.

### 7.2. Be careful with Map.get

`Map.get(key)` can return `null` when there is no mapping; some Map implementations also allow storing keys with `null` values. Therefore, a `null` result can have two meanings: the key does not exist, or the key exists with a `null` value.

```java
Map<String, Integer> retryLimits = new HashMap<>();
retryLimits.put("payment", null);

Integer limit = retryLimits.get("payment");
if (retryLimits.containsKey("payment")) {
    // Key exists; limit may still be null.
} else {
    // Key does not exist.
}
```

If business logic needs to distinguish these two cases, use `containsKey` before unboxing. `getOrDefault` only returns the default value when the key has no mapping; if the key is mapped to `null`, the result can still be `null`.

### 7.3. Converting a wrapper Stream into a primitive stream

`Stream<Integer>` works with wrapper objects. When numeric computation is needed, `mapToInt`, `mapToLong`, and `mapToDouble` convert to specialized primitive streams:

```java
List<Integer> scores = List.of(70, 80, 90);

int total = scores.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

If the stream contains `null`, `Integer::intValue` will throw NPE. When `null` means missing data and business rules allow skipping it, filter before unboxing:

```java
List<Integer> scores = java.util.Arrays.asList(70, null, 90);

int total = scores.stream()
    .filter(java.util.Objects::nonNull)
    .mapToInt(Integer::intValue)
    .sum();
```

If `null` is invalid data, detect the error rather than silently dropping it:

```java
int total = scores.stream()
    .mapToInt(value -> java.util.Objects.requireNonNull(
        value,
        "score must not be null"
    ))
    .sum();
```

For numeric data that does not need `null`, using `int[]` with `IntStream` or `long[]` with `LongStream` avoids unnecessary boxing:

```java
int[] values = {10, 20, 30};
int total = java.util.Arrays.stream(values).sum();
```

## 8. Choosing primitive or wrapper

Choose the data type according to the meaning and usage of the data:

| Situation | Appropriate choice |
| --- | --- |
| Loop counters, internal computations that always have a value | `int`, `long`, `double` |
| Attributes that may not yet be provided or do not apply | Wrappers such as `Integer`, `Boolean` |
| Elements in generic `List`, `Set`, `Map` | Wrappers such as `Integer` |
| API returning a number that may not exist | `OptionalInt`, `OptionalLong`, `OptionalDouble`, or an Optional fitting the API contract |
| Large numeric arrays used for computation | `int[]`, `long[]`, `double[]` |
| Numeric computation pipelines on integers | `IntStream`, `LongStream` |
| Decimals requiring decimal precision | `BigDecimal` |

For example, in a loop processing many elements, use a primitive variable as the accumulator:

```java
int total = 0;
for (int score : primitiveScores) {
    total += score;
}
```

If the source is `List<Integer>`, validate `null` according to the data contract and convert to primitives before performing many calculations.

Autoboxing does not mean every conversion always allocates a new object: Java allows reusing certain wrapper values and the JVM can optimize at runtime. Even so, using wrappers in large loops can increase memory overhead, boxing/unboxing cost, and garbage collection pressure. When performance matters, measure with realistic workloads and prefer primitives in hot numeric paths.

Wrappers do not change the arithmetic rules of the underlying primitive types. For example, `Integer` still has the range of `int`; addition exceeding the range still overflows:

```java
int value = Integer.MAX_VALUE;
int overflowed = value + 1; // Overflows under int rules
```

If overflow detection is required, use `Math.addExact`, `Math.subtractExact`, or `Math.multiplyExact`:

```java
int safeTotal = Math.addExact(Integer.MAX_VALUE, 1); // ArithmeticException
```

## 9. Converting from String to wrapper

When reading data from files, environment variables, or requests, choose the parse method matching the desired result type.

```java
String text = "250";

int primitiveValue = Integer.parseInt(text);       // int result
Integer wrapperValue = Integer.valueOf(text);      // Integer result
```

`parseInt` is suitable when primitive arithmetic is needed. `valueOf` is suitable when an API needs a wrapper. If the string is `null`, empty, malformed, or outside the `int` range, these methods throw `NumberFormatException`. Validate input data and handle errors at the boundary where data is received.

For booleans:

```java
boolean enabled = Boolean.parseBoolean("true");
Boolean boxedEnabled = Boolean.valueOf("true");
```

`Boolean.parseBoolean` returns `true` when the string represents `true` case-insensitively; other strings return `false`. If the application needs to reject invalid values such as `"yes"` or `"on"`, validate the string against the application's input rules before converting.

Do not use wrapper constructors such as `new Integer(10)` or `new Boolean("true")` in new code. These constructors have been deprecated since Java 9. Use autoboxing, `valueOf`, or the corresponding `parse...` methods.

## 10. Comprehensive example: handling nullable wrappers

The following example models an API receiving an optional quantity. When no quantity is provided, the program reports missing data; when a value is present, the program validates the value range before computing.

```java
import java.util.Objects;
import java.util.OptionalInt;

public class SafeWrapperExample {
    static int calculateTotal(Integer quantity, int unitPrice) {
        int checkedQuantity = Objects.requireNonNull(
            quantity,
            "quantity must not be null"
        );

        if (checkedQuantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }

        return Math.multiplyExact(checkedQuantity, unitPrice);
    }

    static OptionalInt parseQuantity(String text) {
        if (text == null || text.isBlank()) {
            return OptionalInt.empty();
        }

        return OptionalInt.of(Integer.parseInt(text));
    }

    public static void main(String[] args) {
        Integer quantityFromRequest = 3; // Could be null in real data

        if (quantityFromRequest == null) {
            System.out.println("Request did not provide a quantity");
        } else {
            int total = calculateTotal(quantityFromRequest, 50);
            System.out.println("Total amount: " + total);
        }

        OptionalInt parsed = parseQuantity("4");
        int quantity = parsed.orElse(0);
        System.out.println("Parsed quantity: " + quantity);
    }
}
```

Key points to note:

1. `Integer` at the API boundary may be `null`, so the program checks before computing.
2. `Objects.requireNonNull` validates the mandatory value and provides a specific error message.
3. After validation, the program uses `int` for calculations.
4. `Math.multiplyExact` detects overflow rather than silently returning a wrong result.
5. `OptionalInt` represents a parse result that may or may not have a value without using `null` as an empty state.

## 11. Common errors and how to handle them

| Error | Cause | How to handle |
| --- | --- | --- |
| NPE at addition or assignment | A `null` wrapper was unboxed | Check for `null`, validate, or use a business-appropriate default |
| Using `==` to compare two wrappers | Compares reference identity | Use `equals` or `Objects.equals` |
| Comparing `Integer` with `Long` using `equals` | Two objects of different classes | Convert safely to a common numeric type before comparing |
| `List<int>` does not compile | Generics do not accept primitive types | Use `List<Integer>` |
| Stream throws NPE in `mapToInt` | A `null` wrapper element was unboxed | Validate or filter `null` based on data semantics |
| Using `new Integer(...)` | Wrapper constructors are deprecated | Use `valueOf`, `parseInt`, or autoboxing |
| Integer calculation yields negative or wrong result | `int`/`long` range overflow | Choose a sufficiently wide type or use `Math.*Exact` |
| Using a wrapper as a `synchronized` monitor | Wrappers are value-based classes; identity is not guaranteed | Use a dedicated lock object (`private final Object lock`) |

## 12. Practical guidelines

- Use primitive types for data that always requires a value and for frequent calculations.
- Use wrappers when storing values in generics, collections, or when `null` has business meaning.
- Recognize autoboxing/unboxing sites in assignments, method calls, arithmetic expressions, and conditionals.
- Check for `null` before every operation that can unbox; do not rely on implicit default values.
- Use `Objects.equals` to compare potentially null wrappers and `equals` to compare values of the same type.
- Do not use `==` to compare values of two wrappers and do not synchronize on wrappers.
- Use `OptionalInt`, `OptionalLong`, or `OptionalDouble` when you want to represent a potentially absent primitive result.
- Choose primitive streams for heavy numeric processing when retaining `null` is unnecessary.
- Avoid deprecated wrapper constructors; use Java's standard factories or conversions.
- Define overflow, precision, and default-value policies according to business requirements.

## References

- [Java Language Specification 27 — §5.1.7 Boxing Conversion and §5.1.8 Unboxing Conversion](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html)
- [Java SE 27 API — Integer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Integer.html)
- [Java SE 27 API — Character](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html)
- [Java SE 27 API — Boolean](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Boolean.html)
- [Java SE 27 API — Objects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html)
- [Java SE 27 API — OptionalInt](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalInt.html)
- [Java SE 27 API — IntStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html)
- [Java SE 27 API — Value-based Classes](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
