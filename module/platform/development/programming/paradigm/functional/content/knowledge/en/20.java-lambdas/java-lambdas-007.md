# Static Method, Instance Method, and Constructor References

## Learning Objectives

In Java, both **lambda expressions** and **method references** let you pass behavior as a value to higher-order functions, such as `Stream.map`, `Stream.filter`, `Optional.map`, or `List.forEach`. When a lambda merely delegates directly to an existing method with matching arguments, `::` syntax can express the intent more concisely and clearly.

This lesson focuses on the four common forms:

- **Static method reference:** `ClassName::staticMethod`.
- **Bound instance method reference:** `receiver::instanceMethod`.
- **Unbound instance method reference:** `ClassName::instanceMethod`, where the receiver object is supplied as an argument.
- **Constructor reference:** `ClassName::new` and `ElementType[]::new`.

After this lesson, you will be able to read and write all four forms accurately, choose the right **functional interface** (`Function`, `Predicate`, `Consumer`, `Supplier`, `BiFunction`, etc.), explain how Java maps arguments and infers types, distinguish a method reference from an actual method invocation, recognize cases where **a lambda cannot be replaced with `::`**, and anticipate the effects of overloading, `null`, checked exceptions, and side effects.

> Examples use Java 8 or later unless otherwise noted. The functional programming mindset here relies on higher-order functions, composition, and managing side effects; **using a method reference does not automatically turn the referenced method into a pure function**.

## 1. Why Does Java Need Method References?

Suppose you already have a method to normalize strings:

```java
static String normalize(String text) {
    return text.trim().toLowerCase(java.util.Locale.ROOT);
}
```

A pipeline can use a lambda:

```java
List<String> cleaned = names.stream()
    .map(name -> normalize(name))
    .collect(Collectors.toList());
```

Yet the lambda body merely **receives an argument and forwards it unchanged to an existing method**. You can write:

```java
List<String> cleaned = names.stream()
    .map(MyClass::normalize)
    .collect(Collectors.toList());
```

Here, `MyClass::normalize` is a **method reference**, not a `normalize(...)` call evaluated at the pipeline-building line. It is used where Java **expects a functional interface type**, such as `Function<String, String>`.

An important distinction:

```text
normalize(" An ")     : invokes the method immediately, returns a String

MyClass::normalize    : describes a behavior to be used as a Function
```

### 1.1. Lambdas and Method References Both Target a SAM

A **functional interface** has exactly one abstract method (*Single Abstract Method – SAM*), such as:

```java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
```

The following two expressions can express the same transformation:

```java
Formatter viaLambda = value -> normalize(value);
Formatter viaReference = MyClass::normalize;

System.out.println(viaLambda.format("  An  "));
System.out.println(viaReference.format("  An  "));
```

`Formatter.format` has signature `String → String`, compatible with the static method `normalize(String)`. Java turns the method reference into an object implementing the functional interface based on the **target type** in that context.

**Not every interface is a functional interface.** An interface with multiple independent abstract methods cannot serve as a target for a lambda or method reference. `default` methods and `Object` methods are not counted as independent abstract methods when determining the SAM.

### 1.2. Four Syntactic Forms in One Table

| Form | Example | Referenced behavior | Example target type |
| --- | --- | --- | --- |
| `ClassName::staticMethod` | `Integer::parseInt` | Calls static method with arguments from SAM | `Function<String, Integer>` |
| `receiver::instanceMethod` | `prefix::concat` | Invokes on a **fixed object** | `Function<String, String>` |
| `ClassName::instanceMethod` | `String::trim` | Uses the **first argument** as receiver, then invokes method | `Function<String, String>` |
| `ClassName::new` | `ArrayList::new` | Creates object via constructor | `Supplier<List<String>>` |
| `ElementType[]::new` | `String[]::new` | Creates array with size received from SAM | `IntFunction<String[]>` |

The third form is the easiest to confuse because it looks like the static method form. You must check **whether the method is declared static or instance** and inspect the **target type** to know how arguments are matched.

## 2. Target Typing Determines Whether a Method Reference Is Valid

A method reference is a **poly expression** in appropriate contexts: `String::trim` on its own does not have an arbitrarily inferred standalone type; the compiler needs to know whether you want a `Function`, `UnaryOperator`, or another compatible functional interface.

Example:

```java
Function<String, String> trim = String::trim;
UnaryOperator<String> trimAlso = String::trim;

System.out.println(trim.apply("  An  ")); // "An"
```

Both interfaces have a single-argument method taking `String` and returning `String`, so both are compatible with `String::trim`.

However, the following is invalid:

```java
// var trim = String::trim;
// COMPILE ERROR: no target type to infer the method reference.
```

Once given a target type, Java checks the method reference for **argument count, order, parameter compatibility, return type, and checked exceptions** against the SAM method. Compatibility can include boxing/unboxing conversions or suitable reference types, not just identical signature strings.

### 2.1. Common Functional Interfaces

The `java.util.function` package provides common interfaces:

| Interface | SAM method | When to use |
| --- | --- | --- |
| `Function<T, R>` | `R apply(T t)` | One input, one return value |
| `UnaryOperator<T>` | `T apply(T t)` | Transformation within the same type |
| `Predicate<T>` | `boolean test(T t)` | Testing a condition |
| `Consumer<T>` | `void accept(T t)` | Performing an action, returning no value |
| `Supplier<T>` | `T get()` | Supplying a value, taking no arguments |
| `BiFunction<T, U, R>` | `R apply(T t, U u)` | Two inputs, one result |
| `BiPredicate<T, U>` | `boolean test(T t, U u)` | Two inputs and a boolean result |
| `IntUnaryOperator` | `int applyAsInt(int operand)` | Using primitive `int` to avoid boxing |
| `IntFunction<R>` | `R apply(int value)` | One `int` argument, often used for array creation |

Examples:

```java
Predicate<String> nonNull = Objects::nonNull;
Consumer<String> printer = System.out::println;
Supplier<List<String>> makeList = ArrayList::new;
IntUnaryOperator absolute = Math::abs;
```

These examples require the appropriate imports such as `java.util.*` and `java.util.function.*`. Each line uses a **SAM method as its target**, rather than invoking the method at declaration time.

## 3. Static Method References: `ClassName::staticMethod`

A static method belongs to a **class**, requiring no specific receiver instance. The method reference uses the class name followed by `::` and the method name.

### 3.1. Example: Parsing Integers

```java
Function<String, Integer> parse = Integer::parseInt;

// Equivalent lambda in terms of computing the value:
Function<String, Integer> parseLambda =
    text -> Integer.parseInt(text);

System.out.println(parse.apply("42")); // 42
```

`Integer.parseInt(String)` has a shape close to `String → int`. When assigned to `Function<String, Integer>`, Java can **box** the `int` result into `Integer`.

Here, no `Integer` object acts as a receiver. The semantics are simply:

```text
parse.apply(text) → Integer.parseInt(text)
```

### 3.2. Example: Domain Utility Methods

```java
final class TextRules {
    private TextRules() {}

    static String normalize(String text) {
        return text.trim().toLowerCase(Locale.ROOT);
    }

    static boolean isLong(String text) {
        return text.length() >= 8;
    }
}

Function<String, String> normalize = TextRules::normalize;
Predicate<String> isLong = TextRules::isLong;
```

In a pipeline:

```java
List<String> normalized = names.stream()
    .map(TextRules::normalize)
    .filter(TextRules::isLong)
    .collect(Collectors.toList());
```

Both method references express "apply an existing rule" instead of repeating lambda bodies. One maintenance advantage is that changing the implementation of `TextRules.normalize` updates all reference sites consistently.

### 3.3. Static Methods with Multiple Arguments

```java
IntBinaryOperator maximum = Math::max;

int result = maximum.applyAsInt(12, 9); // 12
```

`Math.max` has overloads for `int`, `long`, `float`, and `double`. Since `IntBinaryOperator` expects `(int, int) → int`, the compiler selects the matching overload.

**There is no rule that "a method reference can only point to a single-parameter method."** Argument count depends on the SAM type; a static method can take zero, one, or multiple arguments.

### 3.4. Static Methods Can Still Throw Errors

```java
Function<String, Integer> parse = Integer::parseInt;

// parse.apply("abc") throws NumberFormatException.
```

A method reference **does not automatically convert exceptions into `Optional.empty()` or `Result.Err`**. It merely adapts the method invocation to a functional interface. When external input can be malformed, decide explicitly where to catch or model errors.

## 4. Bound Instance Method References: `receiver::instanceMethod`

A **bound instance method reference** already has a specific object on the left-hand side of `::`. That object serves as the **fixed receiver** for all subsequent calls.

Example:

```java
String prefix = "ID-";

Function<String, String> addPrefix = prefix::concat;

System.out.println(addPrefix.apply("100")); // "ID-100"
System.out.println(addPrefix.apply("101")); // "ID-101"
```

You can read it correspondingly as:

```text
prefix::concat

≈ argument -> prefix.concat(argument)
```

Here:

- `prefix` is an existing `String` object.
- `concat(String)` takes one argument.
- `Function<String, String>` accepts one `String` and returns a `String`.
- The receiver `prefix` is **not** passed as a parameter to `Function.apply`; it is already bound into the method reference.

### 4.1. Instance Methods Taking No Arguments

A bound instance method reference can fit `Supplier`:

```java
String label = "ready";

Supplier<Integer> labelLength = label::length;
Supplier<String> labelUpper = label::toUpperCase;

System.out.println(labelLength.get()); // 5
System.out.println(labelUpper.get());  // "READY"
```

Because `String.length()` and `String.toUpperCase()` take no arguments (in the selected overloads), the target type is a functional interface **with zero input parameters**.

### 4.2. Bound Receivers Are Evaluated When Creating the Reference

This is a detail **you must not overlook when refactoring a lambda into a method reference**.

```java
String maybeNull = null;

// Supplier<String> bound = maybeNull::toUpperCase;
// Throws NullPointerException immediately when evaluating the method reference expression.

Supplier<String> deferred = () -> maybeNull.toUpperCase();
// Lambda creation succeeds.
// deferred.get(); // Throws NullPointerException when get() is called.
```

Java evaluates the receiver expression to the left of `::` **at the moment the bound method reference is created** and requires the receiver to be non-`null`. In contrast, the lambda in this example only accesses `maybeNull` when `get()` is called.

**Conclusion:** `receiver::method` and `() -> receiver.method()` are generally equivalent in **value if both succeed**, yet can differ in **when the receiver is evaluated, when errors occur, or side effects**.

### 4.3. Not Every Method Reference Captures a Data Snapshot

```java
StringBuilder builder = new StringBuilder("A");
Supplier<String> readBuilder = builder::toString;

builder.append("B");

System.out.println(readBuilder.get()); // "AB"
```

The method reference holds the existing **receiver object**, without automatically snapshotting internal state inside that object. If the receiver is mutable, results can change with mutations.

This example shows that **`::` syntax does not guarantee purity or immutability**.

### 4.4. One Receiver, Multiple Invocations

```java
List<String> audit = new ArrayList<>();
Consumer<String> appendAudit = audit::add;

appendAudit.accept("A");
appendAudit.accept("B");

System.out.println(audit); // [A, B]
```

`List.add(E)` returns `boolean`, whereas `Consumer.accept` returns `void`; this is compatible because the return value can be discarded when targeting a void-compatible method.

However, `audit::add` **causes a side effect** by adding elements. It is a valid method reference, yet not a pure function. Place such callbacks at effect boundaries, avoiding them as pure transformations in pipelines relying on algebraic laws.

## 5. Unbound Instance Method References: `ClassName::instanceMethod`

This form is also called an **unbound instance method reference**. Unlike `prefix::concat`, **there is no pre-existing receiver**. Instead, **the first argument of the SAM method** becomes the receiver at invocation time.

### 5.1. One Receiver and Zero Explicit Method Arguments

```java
Function<String, String> trim = String::trim;
ToIntFunction<String> length = String::length;

System.out.println(trim.apply("  An  "));    // "An"
System.out.println(length.applyAsInt("An")); // 2
```

Reading:

```text
String::trim with Function<String, String>

≈ text -> text.trim()
```

In the expression `trim.apply("  An  ")`:

1. `"  An  "` is passed to the SAM method `apply`.
2. That value becomes the **receiver**.
3. Java invokes `receiver.trim()` and returns the result.

Because the receiver is not fixed ahead of time, the same reference can be called across different strings.

### 5.2. Receiver Plus Method Parameters

```java
BiFunction<String, Integer, String> suffixFrom =
    String::substring;

System.out.println(suffixFrom.apply("Functional", 4));
// "tional"
```

`String.substring(int beginIndex)` requires a `String` receiver and an `int` argument. The target `BiFunction<String, Integer, String>` supplies both:

```text
suffixFrom.apply(text, index)
→ text.substring(index)
```

Corresponding diagram:

```mermaid
flowchart LR
    A["SAM argument 1: String"] --> R["Receiver"]
    B["SAM argument 2: Integer"] --> P["substring(int)"]
    R --> M["receiver.substring(index)"]
    P --> M
    M --> C["String result"]
```

Using a two-parameter predicate works similarly:

```java
BiPredicate<String, String> sameIgnoringCase =
    String::equalsIgnoreCase;

System.out.println(
    sameIgnoringCase.test("Java", "JAVA")
); // true
```

### 5.3. Unbound Is Not Static

Compare:

```java
// Static:
Function<String, Integer> parse = Integer::parseInt;

// Unbound instance:
Function<String, String> lowercase = String::toLowerCase;

// Bound instance:
String fixed = "Hello";
Supplier<String> lowercaseFixed = fixed::toLowerCase;
```

Although both of the first two lines use `TypeName::method`, `Integer.parseInt` is **static**, whereas `String.toLowerCase` is an **instance** method. How the compiler maps parameters differs completely.

### 5.4. What If the SAM-Supplied Receiver Is Null?

```java
Function<String, String> trim = String::trim;

// trim.apply(null);
// Throws NullPointerException when apply is called.
```

Unlike `maybeNull::trim` (bound), `String::trim` has no receiver to check when creating the reference. The error occurs at **invocation time** when passed a `null` receiver.

That is a key distinction when reading and substituting code using method references.

## 6. Constructor References: `ClassName::new`

The form `ClassName::new` references a **constructor** without calling it immediately. The parameter count and types of the functional interface determine which constructor matches.

### 6.1. Zero-Argument Constructor

```java
Supplier<List<String>> makeNames = ArrayList::new;

List<String> first = makeNames.get();
List<String> second = makeNames.get();

first.add("An");

System.out.println(first);           // [An]
System.out.println(second);          // []
System.out.println(first == second); // false
```

`ArrayList::new` here means roughly:

```java
Supplier<List<String>> makeNamesLambda =
    () -> new ArrayList<>();
```

**Each call to `get()` executes the constructor** and creates a new object. Do not confuse `ArrayList::new` with `new ArrayList<>()`—the latter creates an object immediately.

### 6.2. One-Argument Constructor

A sample data class:

```java
final class Person {
    private final String name;
    private final int age;

    Person() {
        this("Unknown", 0);
    }

    Person(String name) {
        this(name, 0);
    }

    Person(String name, int age) {
        this.name = name;
        this.age = age;
    }

    String getName() {
        return name;
    }

    int getAge() {
        return age;
    }
}
```

You can select the `Person(String)` constructor:

```java
Function<String, Person> makePerson = Person::new;

Person an = makePerson.apply("An");
System.out.println(an.getName()); // "An"
System.out.println(an.getAge());  // 0
```

Because `Function<String, Person>` has one `String` parameter, the compiler matches the `Person(String)` constructor.

### 6.3. Two-Argument Constructor

```java
BiFunction<String, Integer, Person> makePersonWithAge =
    Person::new;

Person binh = makePersonWithAge.apply("Binh", 25);

System.out.println(binh.getName()); // "Binh"
System.out.println(binh.getAge());  // 25
```

Target `BiFunction<String, Integer, Person>` matches `Person(String, int)` via unboxing `Integer` to `int`.

A single method reference `Person::new` can thus refer to **different constructors**, depending on the target type at the declaration site. It does not possess a single standalone signature of its own.

### 6.4. Constructor References Do Not Guarantee Purity

Creating an object with `new` can be easy to reason about, yet a constructor can still read the clock, increment a static counter, write logs, create files, or throw exceptions. The `Person::new` syntax **does not eliminate those side effects**.

In FP design, prefer immutable value objects and deterministic constructors when the goal is reasoning about data; operations executing effects should be placed cleanly at appropriate boundaries.

## 7. Array Constructor References: `ElementType[]::new`

Java allows creating arrays via method references:

```java
IntFunction<String[]> stringArrayFactory = String[]::new;

String[] labels = stringArrayFactory.apply(3);

System.out.println(labels.length); // 3
```

The target type `IntFunction<String[]>` accepts an `int` size and returns a `String[]` array. Equivalent lambda:

```java
IntFunction<String[]> stringArrayLambda =
    size -> new String[size];
```

A common application is `Stream.toArray`:

```java
String[] values = Stream.of("An", "Binh", "Chi")
    .map(String::toUpperCase)
    .toArray(String[]::new);
```

`toArray(String[]::new)` supplies an array factory of the exact type `String[]` given the size requested by the Stream.

**Do not confuse with `ArrayList::new`:** one creates a list object; the other creates a sized array. `String[]::new` requires a functional interface taking an `int` (or compatible) length argument; `Supplier<String[]>` takes no arguments and therefore cannot directly match creating a one-dimensional sized array.

## 8. Overloading, Target Typing, and Generics: Which Method Does the Compiler Pick?

Java permits **overloading** methods and constructors. When writing `Math::max`, `System.out::println`, or `Person::new`, there may be more than one method with that name. The compiler relies on the **target type** and overload resolution rules to find a compatible method.

### 8.1. Same Overloaded Name, Different Target Types

```java
IntBinaryOperator maxInt = Math::max;
DoubleBinaryOperator maxDouble = Math::max;

System.out.println(maxInt.applyAsInt(3, 7));           // 7
System.out.println(maxDouble.applyAsDouble(3.1, 7.2)); // 7.2
```

`IntBinaryOperator` picks the `int` overload, while `DoubleBinaryOperator` picks the `double` overload.

Similarly:

```java
Consumer<String> printString = System.out::println;
IntConsumer printInt = System.out::println;

printString.accept("hello");
printInt.accept(42);
```

Both use a bound method reference (`System.out` is a `PrintStream` object), yet the SAM's parameter type identifies the overload.

### 8.2. Missing Target Type or Ambiguous Target Type

```java
// var p = System.out::println; // Does not compile.
// Object x = String::trim;     // Not a SAM target type.
```

A method reference must appear in a context where the compiler can infer a **concrete functional interface**. When **a callback-accepting method itself is overloaded**, the compiler may fail to resolve the target type; in that case use a **variable with an explicit type**, cast to an appropriate functional interface, or write a lambda with explicitly typed parameters.

Example:

```java
Function<String, Integer> parseInt = Integer::parseInt;

// Variable parseInt already has a concrete target type.
Integer value = parseInt.apply("100");
```

Explicitly specifying the type where multiple overloads intersect often improves readability and produces clearer compiler diagnostics.

### 8.3. Generics and Method References

```java
Function<String, String> id = Function.identity();

Function<String, String> clean = String::trim;

Function<String, String> pipeline = id.andThen(clean);

System.out.println(pipeline.apply("  Java  ")); // "Java"
```

`Function.identity()` is a generic helper returning the identity function for the corresponding target type. It does not use `::` syntax, yet pairs well with method references. In other cases, when a generic method is referenced, the compiler can infer type arguments from the matching SAM.

### 8.4. Return Types and Ignored Results

A method reference to a value-returning method can be assigned to a `void`-returning functional interface when compatible, if the call's return value is allowed to be discarded:

```java
List<String> list = new ArrayList<>();
Consumer<String> addItem = list::add; // add returns boolean

addItem.accept("A"); // Ignores boolean, yet list was mutated.
```

This does **not** mean any return type converts arbitrarily. Compatibility of a method reference expression depends on the SAM signature, overload matching, and Java language rules. When the compiler rejects one, examine parameter mapping and return types carefully rather than just checking whether two methods share a name.

## 9. Method References Cannot Always Replace Every Lambda

The `::` syntax is brief, yet should be used when it **accurately expresses behavior**. The following cases typically need a lambda.

### 9.1. Attaching a Fixed Non-Receiver Argument

Suppose you want to check for the prefix `"ERR"`:

```java
Predicate<String> startsWithError =
    value -> value.startsWith("ERR");
```

Unbound `String::startsWith` takes **two arguments**: the receiver and the prefix. It fits:

```java
BiPredicate<String, String> startsWith = String::startsWith;

System.out.println(startsWith.test("ERROR", "ERR")); // true
```

To bind the prefix `"ERR"` inside a `Predicate<String>`, the lambda `value -> value.startsWith("ERR")` is simple and clear. Method references do not provide arbitrary **partial application for non-receiver parameters**; the bound form only fixes the receiver.

### 9.2. Adding Logic Before or After the Call

```java
Function<String, Integer> safeLength =
    text -> text == null ? 0 : text.trim().length();
```

No single method reference here represents the `null` check, `trim`, and `length` together. You can extract named helper functions and compose them, yet you should not force a multi-step sequence into `::` if it harms readability.

### 9.3. Branching or Handling Exceptions

```java
Function<String, Integer> parseOrZero = text -> {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
};
```

`Integer::parseInt` on its own still throws errors. The lambda above contains a **fallback policy**; replacing it with `Integer::parseInt` changes behavior.

In applications that need to distinguish invalid inputs, returning a `Result` or `Optional` per contract is usually better than silently picking `0`. That is a domain decision, not something decided by method reference syntax.

### 9.4. Combining Two Functions

```java
Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

Function<String, String> normalized =
    trim.andThen(upper);

System.out.println(normalized.apply("  java  ")); // "JAVA"
```

Here each step has its own method reference; composition is expressed via `andThen`. If reversed:

```java
Function<String, String> upperThenTrim =
    upper.andThen(trim);
```

In this simple string example, the output might happen to coincide; in general, **composition is non-commutative**. `f.andThen(g)` runs `f` then `g`, whereas `f.compose(g)` runs `g` then `f`.

## 10. Method References in Streams: Transformation and Composition

A common use is passing method references as callbacks in the Stream API. For example, a list of names:

```java
List<String> rawNames = Arrays.asList(
    "  An  ",
    "   ",
    " Binh ",
    "Chi"
);

List<String> displayNames = rawNames.stream()
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(displayNames); // [AN, BINH, CHI]
```

Here:

- `String::trim` is an unbound instance reference: each element serves as receiver.
- The predicate `name -> !name.isEmpty()` requires logical negation; `String::isEmpty` alone means "empty," so it cannot be substituted directly without inverting the filter condition.
- `String::toUpperCase` is an unbound instance reference applied to each remaining string.
- `Collectors.toList()` gathers results in stream order when stream and collector conditions hold.

### 10.1. Using a Static Reference as a Filter

```java
List<String> nonNullNames = rawNames.stream()
    .filter(Objects::nonNull)
    .collect(Collectors.toList());
```

`Objects::nonNull` is a static reference, equivalent to `value -> Objects.nonNull(value)`. It has no instance receiver.

When followed by `String::trim`, filtering out `null` first prevents `NullPointerException` from a null receiver. If input data can contain nulls, step ordering must be intentional.

### 10.2. Using a Constructor Reference in `collect`

```java
List<String> copied = rawNames.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

`ArrayList::new` serves as a **Supplier** constructing the result container for the collector. It does not transform individual elements; rather, it supplies the accumulator container factory.

Collector factories may be invoked according to the collector's strategy (for example, per accumulator in parallel execution). Do not rely on how many times a constructor reference is called unless the API promises it.

### 10.3. Primitive Types in Streams

```java
int sumLengths = rawNames.stream()
    .filter(Objects::nonNull)
    .mapToInt(String::length)
    .sum();

System.out.println(sumLengths);
```

`mapToInt` expects `ToIntFunction<String>`, so `String::length` fits. Using `IntStream` can avoid boxing each `int` into `Integer` in some pipelines.

## 11. Method References in Optional and Comparator

### 11.1. `Optional.map` and Potentially Absent Data

```java
Optional<String> nickname = Optional.of("  An  ");

Optional<String> trimmed =
    nickname.map(String::trim);

System.out.println(trimmed.orElse("anonymous")); // "An"
```

`Optional.map` applies the callback only when a value is present; if `Optional.empty()`, the callback does not run. This reflects **Functor** thinking: applying an `A → B` function inside the `Optional<A>` context while preserving presence/absence semantics.

```java
Optional<String> missing = Optional.empty();

Optional<Integer> length = missing.map(String::length);
System.out.println(length.isPresent()); // false
```

If the mapper returns `null`, `Optional.map` produces `Optional.empty()` per Java's contract rather than storing `null` inside. If the mapper returns `Optional<B>` and you want to avoid nested layers, use `Optional.flatMap` with an appropriate function, not `map`.

### 11.2. `Comparator.comparing` with a Method Reference

Assuming `Person` with `getName()` from Section 6:

```java
Comparator<Person> byName =
    Comparator.comparing(Person::getName);

List<Person> people = new ArrayList<>();
people.add(new Person("Binh", 25));
people.add(new Person("An", 20));

people.sort(byName);

System.out.println(people.get(0).getName()); // "An"
```

`Person::getName` is an unbound instance reference: the comparator receives a `Person` and extracts the sort key from that receiver.

If names can be null, specify a policy with `Comparator.nullsFirst`/`nullsLast` or a normalization step before comparing. Method references do not handle nulls automatically.

### 11.3. When Is a Lambda Clearer?

Side by side:

```java
Comparator<Person> byName =
    Comparator.comparing(Person::getName);

Comparator<Person> byNormalizedName =
    Comparator.comparing(
        p -> p.getName().trim().toLowerCase(Locale.ROOT)
    );
```

The second option performs multiple key transformations; a lambda expresses the rule clearly. There is no need to force method references everywhere. **Readability** and **data-processing contracts** matter more than syntactic brevity.

## 12. Method References and Side Effects: Connection to Functional Programming

A method reference is syntax for passing behavior; it **does not change the nature** of the target method.

| Reference | Behavioral nature | Points to note |
| --- | --- | --- |
| `String::trim` | Transformation without mutating `String` receiver | Throws if receiver is null |
| `Math::abs` | Computation based on argument | Integer edge cases exist, such as `Integer.MIN_VALUE` |
| `Integer::parseInt` | Computes from string, yet can throw `NumberFormatException` | Not a total function for all strings |
| `System.out::println` | Writes to output | I/O side effect |
| `list::add` | Mutates mutable list | Side effect on receiver |
| `ArrayList::new` | Allocates new object | Instantiation behavior, not identical to a fixed value |
| `random::nextInt` | Reads/updates RNG state | Not determined solely by SAM arguments |

### 12.1. Do Not Confuse "Functional-Style Syntax" with "Pure Function"

```java
Consumer<String> logger = System.out::println;
```

`Consumer` is a functional interface; `System.out::println` is a method reference. Yet calling `logger.accept("x")` still writes to the external environment. It cannot be treated as equivalent to a pure function just because the syntax looks FP-like.

A purer example:

```java
Function<String, String> normalize =
    String::trim;

String result = normalize.apply("  An  ");
```

`String.trim` does not mutate its input and yields deterministic output for a given string, making it suitable to compose inside a data-processing core. If non-null strings are required, state that precondition clearly at the boundary.

### 12.2. Mutating Mutable Objects Can Break Reasoning

```java
List<String> history = new ArrayList<>();
Consumer<String> writeHistory = history::add;

writeHistory.accept("opened");
writeHistory.accept("closed");

// history has been mutated.
```

This usage can make sense in an I/O execution layer or a tightly controlled local mutation block. Yet if the callback is fed into a pipeline assuming purity, call ordering, iteration counts, or parallel execution can alter the outcome.

A pragmatic principle is to keep a **functional core** with transformation methods having clear inputs/outputs and place effectful `Consumer` callbacks in the **imperative shell** where appropriate.

### 12.3. Method References and Lambdas Can Differ in Side-Effect Timing

```java
Supplier<Logger> loggerFactory = () -> createLogger();

// Consumer<String> bound = createLogger()::log;
// createLogger() runs when creating the bound reference.

Consumer<String> deferred =
    msg -> createLogger().log(msg);
// createLogger() runs each time deferred.accept(msg) is called.
```

This example illustrates **evaluation timing**, with `Logger` and `createLogger` as hypothetical application components. It does not claim every method reference must have effects; it reminds you that switching to `::` can change when the receiver is created and how many times the left-hand expression runs.

To avoid this difference, keep the receiver as an already-existing object with a clearly managed lifecycle.

## 13. Checked Exceptions and Limits of Standard Functional Interfaces

Standard functional interfaces like `Function<T,R>` do not declare `throws IOException` on `apply`. Therefore, you cannot arbitrarily convert every method throwing a checked exception into a `Function`.

Example in Java 11 and later:

```java
// Function<Path, String> reader = Files::readString;
// Does not compile: Files.readString(Path) declares IOException,
// whereas Function.apply does not declare that checked exception.
```

One boundary approach is using a lambda to catch and translate the exception per application policy:

```java
Function<Path, String> reader = path -> {
    try {
        return Files.readString(path); // Java 11+
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
};
```

This converts a checked exception into an unchecked exception; it is not automatically the best choice in all cases. In systems that model errors as data, you can use a `Result<PathContent, ReadError>` type or a custom functional interface with `throws` to reflect the contract.

**Conclusion:** a method reference is valid only if the target method is compatible with the SAM's `throws` clause and type context. "Converting a lambda to `::`" never removes exception-management requirements.

## 14. Comprehensive Example: All Four Method Reference Forms in One Program

The following standalone snippet can be placed in `MethodReferencesDemo.java` and run on Java 8+. It shows the four main forms alongside common functional interfaces.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class MethodReferencesDemo {
    static String normalize(String text) {
        return text.trim().toLowerCase(Locale.ROOT);
    }

    static final class Person {
        private final String name;

        Person(String name) {
            this.name = name;
        }

        String getName() {
            return name;
        }
    }

    public static void main(String[] args) {
        // (1) Static method: ClassName::staticMethod
        Function<String, String> normalize =
            MethodReferencesDemo::normalize;

        // (2) Bound instance method: receiver::method
        String prefix = "user:";
        Function<String, String> withPrefix = prefix::concat;

        // (3) Unbound instance method: ClassName::method
        Function<String, String> trim = String::trim;

        // (4) Constructor: ClassName::new
        Function<String, Person> makePerson = Person::new;
        Supplier<List<String>> makeList = ArrayList::new;

        // (5) Array constructor: ElementType[]::new
        IntFunction<String[]> makeArray = String[]::new;

        String[] input = makeArray.apply(2);
        input[0] = "  AN  ";
        input[1] = "  BINH ";

        List<String> cleaned = Arrays.stream(input)
            .map(trim)
            .map(normalize)
            .map(withPrefix)
            .collect(Collectors.toCollection(ArrayList::new));

        List<String> copy = makeList.get();
        copy.addAll(cleaned);

        List<Person> people = copy.stream()
            .map(makePerson)
            .collect(Collectors.toList());

        for (Person person : people) {
            System.out.println(person.getName());
        }
        // user:an
        // user:binh

        // Unbound instance with receiver + separate parameter:
        BiFunction<String, Integer, String> fromIndex =
            String::substring;
        System.out.println(fromIndex.apply("Lambda", 2));
        // mbda
    }
}
```

### 14.1. Reading Each Layer of the Pipeline

```text
String[]
  → Arrays.stream(input)
  → map(trim)                  // String::trim
  → map(normalize)             // MethodReferencesDemo::normalize
  → map(withPrefix)            // prefix::concat
  → collect(ArrayList::new)    // Supplier<List<String>>
  → map(makePerson)            // Person::new
  → List<Person>
```

These references describe **transformation functions**; data is only processed when the stream is consumed by a terminal operation such as `collect`. In Java Streams, intermediate steps like `map` are lazy in element evaluation, though you should not assume all tasks or data sources in every API are lazy.

### 14.2. Verifying Equivalence

In the example above, you can try substituting each method reference with its corresponding lambda:

- `MethodReferencesDemo::normalize` → `s -> MethodReferencesDemo.normalize(s)`.
- `prefix::concat` → `s -> prefix.concat(s)`.
- `String::trim` → `s -> s.trim()`.
- `Person::new` → `s -> new Person(s)`.
- `String[]::new` → `size -> new String[size]`.

When conditions around receivers, overloading, checked exceptions, and side effects hold, the versions generally yield equivalent results. Still, a few passing examples do not prove that **every** conversion preserves exact evaluation timing or runtime observations.

## 15. Choosing Lambda vs. Method Reference: Decision Process

When looking at a callback, follow these steps:

1. **Identify the SAM:** how many arguments does the callback take and what type does it return? E.g., `Function<String, Integer>`, `Predicate<Person>`, or `Supplier<List<String>>`.
2. **Inspect the callback body:** if it only calls one existing method or constructor with matching arguments, consider `::`.
3. **Pick the right form:** static method, bound instance, unbound instance, or constructor.
4. **Check argument order:** for `ClassName::instanceMethod`, the receiver comes from the **first SAM argument**.
5. **Check overloading and generics:** does the compiler have a clear enough target type to pick the method?
6. **Check exceptions and side effects:** would substituting change when the receiver is read, objects are created, logs are written, errors are thrown, or shared state is touched?
7. **Prioritize readability:** if a lambda expresses the domain intent more clearly, keep the lambda; `::` is not an end in itself.

Comparison table:

| Lambda | Potentially matching method reference | Notes |
| --- | --- | --- |
| `s -> Integer.parseInt(s)` | `Integer::parseInt` | Static |
| `s -> s.trim()` | `String::trim` | Unbound instance |
| `s -> prefix.concat(s)` | `prefix::concat` | Bound instance; watch receiver |
| `() -> new ArrayList<String>()` | `ArrayList::new` | Zero-argument constructor |
| `s -> new Person(s)` | `Person::new` | One-argument constructor |
| `size -> new String[size]` | `String[]::new` | Array constructor |
| `s -> !s.isEmpty()` | No direct `::` equivalent | Involves negation |
| `s -> s.startsWith("ERR")` | No direct single-argument reference | Needs fixing a non-receiver argument |
| `s -> safeParseOrDefault(s)` | `MyClass::safeParseOrDefault` if extracted to a method | Only when contracts match |

## 16. Common Misconceptions

1. **"`ClassName::method` is always a static method."** False. `String::trim` references an instance method; the receiver comes from the SAM argument.
2. **"`receiver::method` and `ClassName::method` only differ syntactically."** False. A bound reference fixes the receiver; an unbound reference takes the receiver from the call.
3. **"Method references call the method immediately upon declaration."** False for the target method itself; it supplies behavior for later invocation. However, a **bound receiver expression** is evaluated immediately.
4. **"Method references infer their own type without context."** False. They generally need a concrete target functional interface; `var x = String::trim` is invalid.
5. **"`Person::new` always calls one fixed constructor."** False. The selected constructor depends on the SAM signature and overloading.
6. **"`String[]::new` is the same as `new String[0]`."** False. The reference receives the size from the SAM and allocates the array only when invoked.
7. **"`map(String::trim)` mutates the original strings."** False. `String` is immutable and `trim` returns a string; `map` produces output values in the pipeline.
8. **"Every lambda can be replaced by `::`."** False. Lambdas with extra logic, branching, omitted/reordered arguments, or error handling have no direct `::` counterpart.
9. **"Method references are pure functions."** False. `System.out::println`, `list::add`, and methods reading clocks/RNGs have side effects or depend on state.
10. **"`Integer::parseInt` turns bad input into `Optional.empty()`."** False. It can throw `NumberFormatException`.
11. **"You can ignore all checked exceptions when using `::`."** False. SAM `throws` restrictions still apply.
12. **"A bound reference always snapshots the receiver's state."** False. It holds the receiver, not an immutable copy of the object.
13. **"`String::substring` only needs a single-parameter SAM."** False. For an unbound instance reference and the `substring(int)` overload, the SAM takes a `String` receiver and an `int` index.
14. **"Streams execute immediately when `map` is called."** Not necessarily. In Java Streams, ordinary intermediate steps are evaluated on demand by the terminal operation.
15. **"Writing `::` more often always improves performance."** No general guarantee. Measure performance and prioritize semantics and readability.

## 17. Practice Exercises

**Exercise 1 — Identify the Syntax.** Classify each expression below as static, bound instance, unbound instance, object constructor, or array constructor reference:

```java
Integer::parseInt
String::trim
System.out::println
ArrayList::new
String[]::new
Math::max
```

For each expression, name an appropriate functional interface.

**Exercise 2 — Convert Lambdas to Method References.** Rewrite the following callbacks using method references where possible while preserving meaning:

```java
Function<String, Integer> a = s -> Integer.parseInt(s);
Function<String, String> b = s -> s.toUpperCase();
String suffix = ".txt";
Function<String, String> c = s -> s.concat(suffix);
Supplier<List<String>> d = () -> new ArrayList<>();
Predicate<String> e = s -> !s.isEmpty();
```

For `c`, explain why `suffix::concat` is **not** equivalent to `s -> s.concat(suffix)`.

**Exercise 3 — Bound or Unbound?** Given:

```java
String prefix = "ID-";
Function<String, String> f = prefix::concat;
BiFunction<String, String, String> g = String::concat;
```

Evaluate `f.apply("7")` and `g.apply("X", "Y")`. How many arguments do the two SAMs take? Where is the receiver?

**Exercise 4 — Null and Exception Timing.** Given `String text = null;`, predict what happens when creating `text::toUpperCase` for `Supplier<String>`, and when creating `() -> text.toUpperCase()` without calling `get()` yet.

**Exercise 5 — Constructors.** Given `Person` with a zero-argument constructor, `Person(String)`, and `Person(String,int)`, write a `Supplier<Person>`, a `Function<String,Person>`, and a `BiFunction<String,Integer,Person>` all using `Person::new`. Explain why the compiler picks three different constructors.

**Exercise 6 — Arrays.** Write an `IntFunction<Integer[]>` using a constructor reference, then invoke it to create an array of length `5`. Distinguish `Integer[]::new` from `ArrayList::new`.

**Exercise 7 — Streams.** Given `["  an ", null, " BINH ", " "]`, write a pipeline that removes `null`, trims, removes empty strings, and uppercases using appropriate method references. Which step still requires a simple lambda or an extra combinator to **negate** `isEmpty`?

**Exercise 8 — Checked Exceptions.** Why is `Function<Path, String> read = Files::readString` invalid when `readString` declares `throws IOException`? Give two design approaches to handle this.

**Exercise 9 — Purity.** Classify `String::trim`, `Math::abs`, `System.out::println`, `list::add`, and `random::nextInt` by whether they cause effects or depend on state. Explain why `::` syntax does not determine purity.

**Exercise 10 — API Design.** A library accepts `Function<Order, OrderView>` to produce display data. When should you use `OrderMapper::toView` (static), `mapper::toView` (bound), or `Order::toView` (unbound)? Describe the signature requirements for each option.

### Suggested Answers

- **Exercise 1:** `Integer::parseInt` static (`Function<String,Integer>`); `String::trim` unbound (`Function<String,String>`); `System.out::println` bound (`Consumer<String>`); `ArrayList::new` constructor (`Supplier<List<String>>`); `String[]::new` array constructor (`IntFunction<String[]>`); `Math::max` static (`IntBinaryOperator`).
- **Exercise 2:** a) `Integer::parseInt`; b) `String::toUpperCase`; c) keep the lambda, because `suffix::concat` computes `suffix.concat(s)` rather than `s.concat(suffix)`; d) `ArrayList::new`; e) keep the lambda or use `Predicate.not(String::isEmpty)` on Java 11+.
- **Exercise 3:** `f.apply("7") = "ID-7"`; `g.apply("X","Y") = "XY"`. Bound takes one argument since the receiver is fixed; unbound takes two, with the first argument as receiver.
- **Exercise 4:** `text::toUpperCase` throws `NullPointerException` upon creating the reference; the lambda succeeds in creation and throws only when `get()` is called.
- **Exercise 5:** `Supplier<Person> s = Person::new`; `Function<String,Person> f = Person::new`; `BiFunction<String,Integer,Person> b = Person::new`. The target SAMs have 0, 1, and 2 arguments respectively.
- **Exercise 6:** `IntFunction<Integer[]> make = Integer[]::new; Integer[] a = make.apply(5);`. One creates a sized array, the other creates a list.
- **Exercise 7:** `stream().filter(Objects::nonNull).map(String::trim).filter(s -> !s.isEmpty()).map(String::toUpperCase)`. Negation can be expressed with a lambda or an appropriate combinator.
- **Exercise 8:** `Function.apply` does not declare `IOException`. You can use a lambda that catches the error, or define a functional interface/result type describing permitted errors.
- **Exercise 9:** `String::trim` and `Math::abs` are generally deterministic computations on valid inputs; `println` performs I/O, `add` mutates a list, `nextInt` uses RNG state. Method references do not alter the effects of the target method.
- **Exercise 10:** Static takes `Order` as a parameter; bound uses receiver `mapper` and method `toView(Order)`; unbound uses receiver `Order` from the SAM argument and a zero-argument `toView()` method. All must match target `Function<Order,OrderView>`.

## Conclusion

**A method reference is a concise way to pass an existing method or constructor wherever a functional interface is expected.** The three method reference forms to distinguish are **static** (`ClassName::staticMethod`), **bound instance** (`receiver::instanceMethod`), and **unbound instance** (`ClassName::instanceMethod`); additionally, `ClassName::new` and `ElementType[]::new` describe object/array creation behavior. The key differences lie in **where the receiver comes from**, **how SAM arguments are mapped**, and **which overload the target type selects**.

Used in Java functional programming, `::` makes pipelines clearer and promotes reusing named transformations. However, method references do not automatically guarantee pure functions, do not handle exceptions on behalf of the caller, and can differ from lambdas in receiver evaluation timing. Choose between lambdas and `::` based on **exact semantics, data types, side effects, and readability**, not merely shorter syntax.
