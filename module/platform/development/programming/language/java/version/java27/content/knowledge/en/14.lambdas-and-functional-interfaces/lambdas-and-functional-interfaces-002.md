# Lambda Syntax, Target Types, and Effectively Final Variables in Java 27

In **Java 27**, a *lambda expression* is a concise way to supply behavior wherever a **functional interface** is expected. For example, instead of creating a separate class just to define a string-checking rule, you can write:

```java
import java.util.function.Predicate;

Predicate<String> nonBlank = text -> !text.isBlank();

System.out.println(nonBlank.test("Java")); // true
System.out.println(nonBlank.test("  "));   // false
```

Three key questions when reading this code are:

1. **Syntax:** How does `text -> !text.isBlank()` represent the input and the execution body?
2. **Target type:** Why does the compiler know `text` is a `String` and that the lambda works with `Predicate<String>`?
3. **Effectively final:** When a lambda uses an outer local variable, why are some variables allowed while others cause a compile-time error?

This lesson belongs to the **Lambdas and Functional Interfaces** chapter and presents stable rules in Java SE 27, without relying on deprecated APIs or preview features.

## 1. A lambda is a context-typed expression

General form:

```java
(parameters) -> body
```

Where:

- `parameters` is a parameter list, which may be empty; parameter types can be written explicitly or inferred.
- `->` separates the parameters from the lambda body.
- `body` is a single expression or a block of statements enclosed in `{ ... }`.

For example, given a functional interface that takes two numbers and returns their sum:

```java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> add = (a, b) -> a + b;

System.out.println(add.apply(3, 4)); // 7
```

A lambda **does not define an independent function type** that can be assigned directly to just any `Object`. In Java, a lambda is a *poly expression*: its type is determined from the **target type context** (*target typing*). In the example above, `BinaryOperator<Integer>` is the target type.

The object used to execute a lambda may be created or reused by the JVM in an implementation-specific manner; do not rely on generated class names, object identity, or bytecode details to reason about program semantics.

## 2. Lambda syntax forms to master

| Form | Example | Meaning |
| --- | --- | --- |
| No parameters | `() -> "READY"` | Returns a value when called |
| Single parameter, inferred type | `name -> name.length()` | Parentheses may be omitted for a single simple identifier parameter |
| Single parameter, with parentheses | `(name) -> name.length()` | Equivalent to the form immediately above |
| Single parameter, explicit type | `(String name) -> name.length()` | Parentheses are required |
| Two parameters, inferred types | `(a, b) -> a + b` | Parentheses are required for multiple parameters |
| Two parameters, explicit types | `(int a, int b) -> a + b` | Fits when the target method takes two `int`s |
| Expression body | `x -> x * 2` | The expression value can be used as the result |
| Block body | `x -> { return x * 2; }` | Can contain multiple statements |

Complete examples for common forms:

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.Supplier;

Supplier<String> status = () -> "READY";

Function<String, Integer> length = text -> text.length();

Consumer<String> print = (String text) -> System.out.println(text);

IntBinaryOperator sum = (int a, int b) -> a + b;

Function<Integer, Integer> doubleValue = x -> {
    int result = x * 2;
    return result;
};
```

These are **different functional interfaces**, so even when the lambda syntax looks similar, the parameter count, parameter types, and result type differ.

### 2.1. Inferred vs. explicit parameter types

When context is already clear, it is usually best to let the compiler infer types:

```java
Predicate<String> longText = text -> text.length() >= 5;
```

The type of `text` is `String` because the abstract method `Predicate<String>.test` takes a `String`.

If you prefer writing the type explicitly:

```java
Predicate<String> longText = (String text) -> text.length() >= 5;
```

Both snippets have the same meaning in this case. However, when writing explicit types, **the types must match the functional method's parameter types according to lambda compatibility rules**. You cannot arbitrarily replace `String` with `Object` merely because a `String` is an `Object`.

### 2.2. Using `var` for lambda parameters

Java 27 allows declaring lambda parameters with `var` when a type-inference context exists:

```java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> sum = (var left, var right) -> left + right;
```

Here, `var` **does not make the lambda dynamically or arbitrarily typed**: the actual types of `left` and `right` still come from `BinaryOperator<Integer>`. Using `var` is useful when you need to apply annotations to parameters or want a uniform declaration style.

You cannot mix declaration styles within the **same parameter list**:

```java
// COMPILE-TIME ERRORS:
// BinaryOperator<Integer> wrong1 = (var a, b) -> a + b;
// BinaryOperator<Integer> wrong2 = (int a, var b) -> a + b;
// BinaryOperator<Integer> wrong3 = (a, Integer b) -> a + b;
```

All parameters must be inferred without declared types, all declared with explicit types, or all declared with `var`. For a single parameter using `var`, parentheses are required: `(var text) -> ...`, not `var text -> ...`.

### 2.3. Unused parameters

Java 27 supports **unnamed variables** using the `_` symbol. When a lambda parameter does not need to be read, you can explicitly mark it as ignored:

```java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> reportCount =
        (_, count) -> System.out.println("Count: " + count);
```

The `_` token is not a variable name that can be referenced in the lambda body. Do not confuse this syntax with naming regular variables with an underscore: unnamed variables are a standard current feature of Java.

## 3. Expression bodies and block bodies

An expression lambda body does not need `return`:

```java
import java.util.function.Function;

Function<Integer, Integer> square = x -> x * x;
```

A block body follows the corresponding return rules:

```java
Function<Integer, Integer> square = x -> {
    int result = x * x;
    return result;
};
```

Semicolon notes:

- With an **expression body**, do not add `;` inside the body: `x -> x * x`.
- With a **block body**, statements inside use `;` normally.
- The `;` after the entire lambda in the examples terminates the **variable assignment** statement, not the lambda body itself.

### 3.1. `void`-returning functional methods

`Consumer<T>` and `Runnable` have functional methods returning `void`:

```java
import java.util.function.Consumer;

Consumer<String> print = text -> System.out.println(text);

Runnable task = () -> {
    System.out.println("Starting");
    System.out.println("Done");
};
```

A block-bodied lambda returning `void` can use a bare `return;` to exit early:

```java
Consumer<String> printNonBlank = text -> {
    if (text.isBlank()) {
        return;
    }
    System.out.println(text);
};
```

### 3.2. Value-returning functional methods

For a non-`void` return type, a block body that can complete normally must return a value along all required paths:

```java
Function<String, String> category = text -> {
    if (text.isBlank()) {
        return "EMPTY";
    }
    return "FILLED";
};
```

Missing a return value on a branch is invalid:

```java
// COMPILE-TIME ERROR: does not return a result on all required paths.
// Function<String, String> wrong = text -> {
//     if (text.isBlank()) {
//         return "EMPTY";
//     }
// };
```

The lambda body must be **compatible with the result type** of the functional method. Not every valid block of statements can be assigned to every functional interface.

### 3.3. `return` inside a lambda does not return from the enclosing method

```java
static void runExample() {
    Runnable task = () -> {
        System.out.println("Inside lambda");
        return; // Only terminates this lambda invocation
    };

    task.run();
    System.out.println("After lambda");
}
```

The `return;` statement inside the lambda exits the **lambda body**, not `runExample()`. If the lambda is never invoked, its body does not execute when declared either.

## 4. A functional interface is required to provide a target type

A **functional interface** is an interface with one abstract functional method according to the rules of the Java Language Specification. Typical declaration:

```java
@FunctionalInterface
interface TextFormatter {
    String format(String text);
}
```

Using it as a target type:

```java
TextFormatter normalize = text -> text.strip().toLowerCase();
System.out.println(normalize.format("  JAVA  ")); // java
```

The `@FunctionalInterface` annotation is **not mandatory** for an interface to be a valid target type, but it is strongly recommended when designing your own interface: the compiler will verify that it still satisfies functional interface requirements after every edit.

A functional interface can contain `default` and `static` methods; they do not increase the number of abstract functional methods:

```java
@FunctionalInterface
interface TextFormatter {
    String format(String text);

    default String formatTrimmed(String text) {
        return format(text.strip());
    }

    static TextFormatter identity() {
        return text -> text;
    }
}
```

Methods matching certain public methods of `Object` under JLS rules are also not counted as separate functional methods. Therefore, a more accurate phrasing than "an interface can have only one method" is: **an interface must have a single effective abstract functional method after inheritance and overriding rules are applied**.

Adding an unrelated abstract method like `int measure(String text);` to the interface above stops it from being a functional interface; the lambda assignment will then fail to compile.

## 5. Target typing: where does the compiler get the lambda's type?

The **target type** is the functional interface type that the context requires the lambda to match. The compiler uses the target type to determine:

1. How many parameters the lambda must take.
2. The type of each parameter when not written explicitly.
3. Whether the lambda body is valid and returns a compatible value.
4. Which checked exceptions are allowed to be thrown through the functional method.
5. Which lambda fits an overloaded or generic invocation.

For example:

```java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> countChars = text -> text.length();
Predicate<String> hasContent = text -> !text.isBlank();
```

Both lambdas take a `String`, yet one returns `Integer` and the other returns `boolean`. The parameter name `text` **carries no inherent type**; the target type decides.

### 5.1. Target type from assignment

```java
import java.util.function.Supplier;

Supplier<String> greeting = () -> "Hello Java 27";
```

Writing an explicit type on the left-hand side makes the code very readable. For lambdas with inferred parameters, this is also the source of parameter types.

### 5.2. Target type from a method parameter

```java
import java.util.List;
import java.util.function.Predicate;

static long countMatching(
        List<String> values, Predicate<String> condition) {

    return values.stream().filter(condition).count();
}

long result = countMatching(
        List.of("java", "", "lambda"),
        value -> !value.isEmpty()
);

System.out.println(result); // 2
```

In `countMatching(..., value -> !value.isEmpty())`, the second parameter of the method expects `Predicate<String>`. Thus `value` is inferred as `String` and the lambda body must yield a `boolean`.

This avoids declaring an intermediate `Predicate<String>` variable, though if the condition is long or reused, naming the predicate improves readability.

### 5.3. Target type from a method return type

```java
import java.util.function.Supplier;

static Supplier<String> createMessageSupplier() {
    String version = "Java 27";
    return () -> "Learning " + version;
}
```

The `Supplier<String>` return type declaration of the method also serves as the target type for the lambda after `return`. The variable `version` is captured and must obey the effectively final rule (see below).

### 5.4. Target type from a cast

```java
import java.util.function.Supplier;

Object action = (Supplier<String>) () -> "READY";
```

The cast provides the target type `Supplier<String>` for the lambda. After casting, the whole expression can be assigned to `Object`.

By contrast, the following expressions are invalid:

```java
// ERROR: Object is not a functional interface.
// Object action = () -> "READY";

// ERROR: var cannot infer a functional interface for a lambda on its own.
// var action = () -> "READY";
```

**A lambda needs a target type context.** It has no unique standalone type that `var` can infer solely from `() -> ...`.

## 6. Generics and type inference from target types

Java can combine generic method type inference with lambda target typing:

```java
import java.util.function.Function;

static <T, R> R convert(T input, Function<T, R> mapper) {
    return mapper.apply(input);
}

int length = convert("lambda", text -> text.length());
System.out.println(length); // 6
```

In the call above, the compiler has enough information to infer:

- `T` matches `String`.
- `R` matches the result of `text.length()` (which can be unboxed when assigned to `int`).
- The lambda parameter `text` is determined from `Function<T, R>`.

Avoid scattering explicit types everywhere just to force inference; let method and argument types express the contract cleanly. However, if the compiler reports that a type parameter cannot be inferred, you can extract a typed lambda variable, supply a type witness on the generic method, or clarify which overload is intended.

### 6.1. Boxing and primitive-specialized functional interfaces

`Function<Integer, Integer>` uses the `Integer` wrapper type, whereas `IntUnaryOperator` operates directly on `int`:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

Function<Integer, Integer> boxed = x -> x + 1;
IntUnaryOperator primitive = x -> x + 1;

System.out.println(boxed.apply(5));     // 6
System.out.println(primitive.applyAsInt(5)); // 6
```

The two lambdas look identical, but their target types and functional method signatures differ. In logic processing large quantities of integers, specialized interfaces can avoid unnecessary boxing. Do not optimize based solely on guesswork; evaluate the actual workload.

## 7. Overload resolution: the same lambda can be ambiguous

If two overloads accept different functional interfaces and a lambda matches both, Java may be unable to pick a target method automatically.

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

static void register(Supplier<String> supplier) {
    System.out.println("Supplier");
}

static void register(Callable<String> callable) {
    System.out.println("Callable");
}

// COMPILE-TIME ERROR: ambiguous method call.
// register(() -> "READY");
```

Both `Supplier<String>.get()` and `Callable<String>.call()` take no parameters and return `String`. In `register(() -> "READY")`, there is no single unambiguous target type.

First solution: **assign the lambda to a typed variable**.

```java
Supplier<String> supplier = () -> "READY";
register(supplier);
```

Second solution: **cast** to specify the target type.

```java
register((Callable<String>) () -> "READY");
```

In API design, avoid providing multiple overloads that take functional interfaces without a clear behavioral distinction. If the domain requires two different meanings, distinct method names are often better than forcing callers to cast repeatedly.

### 7.1. A lambda is not an independent overloaded method

```java
// Invalid under the assumption "auto-select by return value type":
// execute(() -> 42);
```

If `execute` has multiple overloads, the compiler must still apply overload resolution and target typing rules. Returning `42` in the lambda body does not automatically mean a number-returning interface is always preferred. Do not assume an overload will be chosen from a short lambda syntax when multiple target types could apply.

## 8. What is an effectively final variable?

A local variable is considered **effectively final** when it satisfies the Java Language Specification conditions to be treated as `final`, even though **the `final` keyword is not written**. Typically, that means a variable **assigned once and never reassigned**, including via `++`/`--`.

```java
import java.util.function.Supplier;

String prefix = "[INFO] ";
Supplier<String> label = () -> prefix + "Processed";

System.out.println(label.get()); // [INFO] Processed
```

`prefix` is not declared `final`, but once given a value it is never reassigned: this is an effectively final variable.

Writing `final` explicitly is also valid:

```java
final String prefix = "[INFO] ";
Supplier<String> label = () -> prefix + "Processed";
```

Key takeaway: **you do not need to add `final` to every variable captured by a lambda**, yet the compiler still requires them to remain effectively final.

### 8.1. Capturing local variables

When a lambda references a local variable or method parameter declared outside the lambda body, it **captures** that variable.

```java
static Runnable createPrinter(String message) {
    return () -> System.out.println(message);
}
```

The parameter `message` is not reassigned inside the method, so it can be captured. The lambda can still use that value when executed **after `createPrinter` has returned**.

Do not think of capture as a lambda grabbing a mutable local variable and holding a pointer to a stack slot from an old call frame. Under the language model, only local values meeting the capture conditions may be used; it does not depend on JVM-specific memory management details.

### 8.2. Reassignment before or after the lambda declaration violates the rule

```java
int threshold = 10;
threshold = 20;

// COMPILE-TIME ERROR: threshold is not effectively final.
// java.util.function.IntPredicate high = n -> n > threshold;
```

Even if the reassignment occurs **after** creating the lambda, the variable still fails the effectively final requirement:

```java
int threshold = 10;

// COMPILE-TIME ERROR if threshold is reassigned later:
// java.util.function.IntPredicate high = n -> n > threshold;

threshold++;
```

The compiler analyzes assignments to the variable across its scope, not only changes occurring **before** the lambda expression.

If you need both the initial configuration and a changing state, separate them into distinct variables:

```java
int threshold = 10;
java.util.function.IntPredicate high = n -> n > threshold;

int nextThreshold = threshold + 1; // New variable; threshold is not reassigned.
```

### 8.3. Assigning values in mutually exclusive branches

A variable without an initializer can still be effectively final if Java can prove every execution path assigns it exactly once before use:

```java
boolean debug = true;
String mode;

if (debug) {
    mode = "DEBUG";
} else {
    mode = "NORMAL";
}

java.util.function.Supplier<String> getMode = () -> mode;
System.out.println(getMode.get()); // DEBUG
```

Although two assignment statements appear in source code, only one branch executes, and `mode` is assigned once per path. The compiler also requires the variable to be **definitely assigned** before the lambda uses it.

You cannot use a variable that might not have a value:

```java
// COMPILE-TIME ERROR: value is not definitely assigned.
// int value;
// Runnable print = () -> System.out.println(value);
```

### 8.4. Method parameters are also subject to the effectively final rule

```java
static Runnable makeTask(int retries) {
    return () -> System.out.println("Retries: " + retries);
}
```

Valid because `retries` is not reassigned.

If you write `retries++` in that method and also capture `retries`, the program will no longer compile. This rule applies to local variables and parameters declared outside the lambda, not just primitive types.

## 9. Object mutability vs. reference variable finality

This is the most common source of confusion.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();

Consumer<String> collect = text -> messages.add(text);

collect.accept("Java");
collect.accept("Lambda");

System.out.println(messages); // [Java, Lambda]
```

The local variable `messages` is **never reassigned**, so it is effectively final. However, the `ArrayList` object it references is still **mutable**; calling `add` mutates the object's state.

Therefore:

- Effectively final constrains **reassignment of the local variable**, not deep immutability of the object.
- Writing `messages = new ArrayList<>()` after the lambda captures it destroys effective finality.
- Calling `messages.add(...)` does not reassign `messages`, so it is syntactically valid.
- Being syntactically valid does not mean it is good design in every context, especially when concurrency is involved.

### 9.1. Why not use a single-element array to "work around" effectively final?

```java
int[] counter = {0};
Runnable increment = () -> counter[0]++;

increment.run();
System.out.println(counter[0]); // 1
```

This compiles because `counter` itself is not reassigned. Yet using a single-element array as a **mutable box** solely to increment a variable outside a lambda tends to hide side effects and make logic harder to reason about and test.

Cleaner alternatives:

- If summing in a stream, use `sum()`, `reduce(...)`, or an appropriate collector.
- If processing sequentially, use a standard `for` loop with a clear counter variable.
- If sharing state across threads is a genuine requirement, choose an appropriate concurrent structure or synchronization mechanism. `AtomicInteger` can handle certain atomic counting operations, though it does not make an entire workflow thread-safe.

**Do not pick concurrency utilities just to bypass effectively final errors.** First check whether the algorithm can be expressed as a side-effect-free transformation.

## 10. Lambdas in loops: watch out for loop variable `i` vs. per-iteration variables

In a traditional `for` loop, the control variable is typically incremented or decremented:

```java
import java.util.ArrayList;
import java.util.List;

List<Runnable> tasks = new ArrayList<>();

// COMPILE-TIME ERROR because i changes on each iteration:
// for (int i = 0; i < 3; i++) {
//     tasks.add(() -> System.out.println(i));
// }
```

If you want three tasks each holding their iteration's index, create a new local variable per iteration:

```java
for (int i = 0; i < 3; i++) {
    int index = i; // Each iteration gets a fresh index, never reassigned.
    tasks.add(() -> System.out.println(index));
}

tasks.forEach(Runnable::run);
```

Output:

```text
0
1
2
```

With an *enhanced for* loop, the element variable is already a distinct variable per iteration:

```java
for (String name : List.of("Lan", "Minh")) {
    tasks.add(() -> System.out.println(name));
}
```

Capturing `name` in the lambda is valid as long as `name` is not reassigned within that iteration. Note that if `tasks` already contained tasks from the previous loop, the second loop appends new tasks to the same list; running them will print all captured values. When writing standalone examples, initialize a fresh list to avoid confusion.

**Takeaway:** Do not assume a lambda reads the "latest value of `i`" as an updatable memory slot. Java does not allow capturing a changing local variable in that way. Create a stable value for each task.

## 11. `this` and name scoping in a lambda body

Inside a lambda, `this` means the **enclosing instance** (when in an instance context), not a "lambda" object with its own `this` like a separate anonymous class.

```java
import java.util.function.Supplier;

class MessageFactory {
    private final String prefix = "[APP] ";

    Supplier<String> create(String text) {
        return () -> this.prefix + text;
    }
}
```

`this.prefix` refers to the field of `MessageFactory`, not an object implementing `Supplier`. Meanwhile, `text` is a method parameter and must be effectively final if captured.

This differs from `this` inside an **anonymous class**, where `this` is the instance of the anonymous class itself.

### 11.1. Instance fields may change and still be read in a lambda

```java
class CounterView {
    private int count;

    Runnable printer() {
        return () -> System.out.println(count);
    }

    void increase() {
        count++;
    }
}
```

The effectively final rule restricts capturing **local variables and parameters**, not reading or modifying instance fields from a lambda. However, the value of `count` may change after the lambda is created because it is state of the enclosing object.

If multiple threads read/write `count`, you must consider Java Memory Model rules and synchronization. **Effectively final does not guarantee thread safety.**

### 11.2. Lambda parameter names cannot shadow local names in the enclosing scope

```java
String name = "Lan";

// COMPILE-TIME ERROR: duplicates local name in enclosing scope.
// java.util.function.Function<String, String> f = name -> name.strip();
```

Rename the parameter:

```java
java.util.function.Function<String, String> f =
        value -> name + ": " + value.strip();
```

A lambda resolves names similarly to an enclosing code block rather than opening a separate lexical scope like a new class. Use descriptive variable names to avoid collisions and accidental shadowing of important data.

## 12. Checked exceptions in lambdas

The `throws` signature of the functional method directly governs which checked exceptions a lambda body may throw.

`Runnable.run()` **declares no** checked exceptions:

```java
import java.io.IOException;

// COMPILE-TIME ERROR: IOException is a checked exception.
// Runnable task = () -> {
//     throw new IOException("Read error");
// };
```

Meanwhile, `Callable<V>.call()` declares `throws Exception`:

```java
import java.io.IOException;
import java.util.concurrent.Callable;

Callable<String> task = () -> {
    throw new IOException("Read error");
};
```

The `task` declaration above is valid; **when calling `task.call()`**, the caller must handle or declare the exception as usual.

Do not catch every checked exception just to wrap it into `RuntimeException` without a clear design rule. If a custom API needs to express failure modes, define a functional interface with an appropriate `throws` clause:

```java
@FunctionalInterface
interface IOAction {
    void run() throws java.io.IOException;
}
```

Choosing `Runnable`, `Callable`, or a custom interface should stem from the operation's **error contract**, not simply from keeping the lambda expression short.

## 13. Commonly used standard functional interfaces

In most cases, you do not need to define a custom interface just to pass simple behavior.

| Interface | Functional method | Purpose | Example lambda |
| --- | --- | --- | --- |
| `Predicate<T>` | `boolean test(T value)` | Test a condition | `s -> !s.isBlank()` |
| `Function<T,R>` | `R apply(T value)` | Transform data | `s -> s.length()` |
| `Consumer<T>` | `void accept(T value)` | Perform an action | `s -> System.out.println(s)` |
| `Supplier<T>` | `T get()` | Create/supply a value | `() -> "READY"` |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | Transform two inputs | `(a, b) -> a + b` |
| `UnaryOperator<T>` | `T apply(T value)` | Transform while preserving type | `s -> s.strip()` |
| `BinaryOperator<T>` | `T apply(T a, T b)` | Combine two values of the same type | `(a, b) -> a + b` |
| `Runnable` | `void run()` | Task taking and returning nothing | `() -> System.out.println("OK")` |
| `Callable<V>` | `V call() throws Exception` | Task returning a value, may throw checked exceptions | `() -> "OK"` |

Example:

```java
import java.util.function.Function;
import java.util.function.Predicate;

Predicate<String> isUseful = s -> !s.isBlank();
Function<String, Integer> size = String::length;

if (isUseful.test("Java")) {
    System.out.println(size.apply("Java")); // 4
}
```

When the intent is a specific business behavior needing a meaningful name such as `PriceCalculator` or `PermissionRule`, a custom functional interface can express the contract more clearly than an opaque `Function<..., ...>`.

## 14. Lambda vs. method reference: which should you choose?

A method reference is syntax representing a call to **an existing method**, when its signature matches the target type.

```java
import java.util.function.Function;

Function<String, Integer> length1 = text -> text.length();
Function<String, Integer> length2 = String::length;
```

In this case, both expressions have the same behavior: take a `String` and return its length. Choose `String::length` when it is concise and clear.

When additional logic is needed, a lambda is easier to read:

```java
Function<String, String> normalize =
        text -> text.strip().toUpperCase(java.util.Locale.ROOT);
```

Common forms of method references:

- `String::length`: call an instance method on the input object.
- `Integer::parseInt`: call a static method.
- `System.out::println`: call an instance method on a fixed receiver.
- `StringBuilder::new`: reference a constructor matching the functional interface.

Both method references and lambdas require a **target functional interface**. Method references do not bypass target typing rules or checked exception contracts.

## 15. Lazy execution: creating a lambda vs. running a lambda

Assigning or passing a lambda as an argument **does not mean the lambda body has executed**.

```java
import java.util.function.Supplier;

Supplier<String> message = () -> {
    System.out.println("Generating content");
    return "READY";
};

System.out.println("Declared");
System.out.println(message.get());
```

Output:

```text
Declared
Generating content
READY
```

This mechanism explains why `Supplier<T>` is used in fallback or deferred-computation APIs. However, not all APIs accepting a lambda execute it at the same time:

- `list.forEach(action)` calls `action` while `forEach` executes.
- `stream.map(mapper)` sets up a pipeline transformation step; `mapper` typically runs when a terminal operation requests data.
- `optional.map(mapper)` calls `mapper` immediately during the `map` call if the `Optional` holds a value.
- `supplier.get()` actively triggers the computation.

Thus, **execution timing depends on the API receiving the lambda**, not on the `->` syntax alone. When a lambda captures variables and mutates object state, you must account for when it actually executes.

### 15.1. Capture and concurrency

```java
java.util.List<String> buffer = new java.util.ArrayList<>();
Runnable write = () -> buffer.add("x");
```

`buffer` is effectively final, but the mutable `ArrayList` object is **not thread-safe for concurrent updates**. If multiple threads invoke `write.run()` concurrently, proper synchronization must be designed.

Effective finality also does not turn a `Supplier` into a cache: if the supplier reads mutable fields, each `get()` call may observe different data; if the lambda body has side effects, those side effects can occur on every execution.

## 16. Complete example: target types, capture, and type inference

The following program uses one custom functional interface, several standard interfaces, lambdas with multiple body styles, method references, and an effectively final local variable. All operations use standard Java 27 APIs.

Create `LambdaTargetTypeDemo.java`:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class LambdaTargetTypeDemo {

    @FunctionalInterface
    interface TextFormatter {
        String format(String value);
    }

    static String applyFormatter(String value, TextFormatter formatter) {
        return formatter.format(value);
    }

    static <T, R> R convert(T value, Function<T, R> mapper) {
        return mapper.apply(value);
    }

    static Runnable printer(String prefix, String message) {
        return () -> System.out.println(prefix + message);
    }

    public static void main(String[] args) {
        // Target type for a lambda taking a single String parameter.
        TextFormatter upper =
                text -> text.strip().toUpperCase(Locale.ROOT);

        System.out.println(applyFormatter(" java 27 ", upper));

        // minLength is captured and never reassigned.
        int minLength = 4;
        Predicate<String> longEnough =
                text -> text.length() >= minLength;

        List<String> words = List.of("  java ", " ", "lambda", "jdk");

        List<String> labels = words.stream()
                .map(String::strip)
                .filter(longEnough)
                .map(upper::format)
                .toList();

        System.out.println(labels);

        // Method reference assigned to Function<String, Integer>.
        Function<String, Integer> length = String::length;
        System.out.println(convert("lambda", length));

        // Lambda taking no arguments, returning String.
        Supplier<String> status = () -> "READY";
        System.out.println(status.get());

        // printer returns a lambda capturing both prefix and message.
        Runnable log = printer("Status: ", status.get());
        log.run();
    }
}
```

Run with JDK 27:

```bash
javac -encoding UTF-8 LambdaTargetTypeDemo.java
java LambdaTargetTypeDemo
```

Output:

```text
JAVA 27
[JAVA, LAMBDA]
6
READY
Status: READY
```

Analysis:

1. `TextFormatter` is a functional interface with `format(String)`, so the lambda parameter `text` is inferred as `String`.
2. `upper` is passed to `applyFormatter` with an explicit target type. The `format` call runs when the method invokes it.
3. `minLength` is a local variable captured in `Predicate<String>` and is never reassigned, so it is effectively final.
4. `words.stream().map(String::strip)` transforms strings before filtering; `longEnough` receives the stripped values.
5. `upper::format` is a method reference to an instance method on an existing formatter.
6. `convert("lambda", length)` shows a generic method accepting `Function<String,Integer>`; the `Integer` result can be printed via `println`.
7. `Supplier<String>` and `Runnable` both have zero-argument functional methods but **different return types**, so they require appropriate target types.
8. `printer` captures two method parameters; after `printer` returns, the lambda can still use the captured values.

## 17. Common compile errors and misconceptions

| Syntax / Assumption | Problem | Fix |
| --- | --- | --- |
| `var action = () -> 42;` | No functional interface target type | Write `Supplier<Integer> action = () -> 42;` |
| `Object action = () -> 42;` | `Object` is not a functional interface | Use an appropriate target type or explicit cast |
| `(var x, y) -> ...` | Mixes `var` and undeclared inferred parameter | Use `(var x, var y)` or `(x, y)` |
| `(String x, y) -> ...` | Mixes explicit type and inferred type | Declare both or infer both |
| Block-bodied value lambda missing `return` | Incompatible with functional method return type | Provide `return` on all required paths |
| `() -> { return 1; }` assigned to `Runnable` | `Runnable.run` returns `void` | Use `Supplier<Integer>`/`Callable<Integer>` |
| Capturing a variable then reassigning with `=` or `++` | Variable is not effectively final | Use a non-reassigned local or a new variable |
| Using a variable not definitely assigned in a lambda | No guaranteed value to capture | Initialize on every path before capture |
| Capturing `i` in `for (int i...)` | `i` is modified on every iteration | Create `int index = i;` inside the loop body |
| Thinking `final List` is immutable | `final` only prevents reassigning the reference | Use an immutable collection when needed and control mutation |
| Sharing an `ArrayList` across parallel lambdas | Can cause race conditions | Use an appropriate concurrent design; avoid mutable shared state |
| Throwing a checked exception disallowed by the functional method | Violates the target type's `throws` contract | Handle the error or choose a compatible functional interface |
| Assuming declaring a lambda runs its body immediately | A lambda runs only when invoked via the target API | Check when `get`, `run`, `apply`, or terminal operations execute |
| Overloads accepting `Supplier` and `Callable` with `() -> "x"` | Invocation can be ambiguous | Assign to a typed variable or cast appropriately |
| Using lambda identity for business logic | Instance/creation mechanics are not a stable identity contract | Define keys/values by data, not lambda identity |

## 18. Checklist when writing or reading lambdas

1. **Where is the target type?** Check assignment, method argument, return type, cast, or generic context.
2. **Does the target interface have exactly one functional method?** Count by functional interface rules, not mistaking `default`/`static` methods.
3. **Do parameter count and return type match?** Verify void-compatible vs. value-compatible body rules.
4. **Are parameter types consistent?** Keep one style: all inferred, all explicit types, or all `var`.
5. **Does the lambda capture a local variable or method parameter?** That variable must be effectively final and definitely assigned before use.
6. **Is the variable reassigned after the lambda declaration?** Reassignment causes a compile error even if placed after the lambda expression.
7. **Is a mutable object accessed through a captured reference?** Evaluate side effects, lifecycle, and thread safety.
8. **Is there a loop with `i++`?** Capture a per-iteration value in a fresh local variable if needed.
9. **Are there overloads taking similar functional interfaces?** Disambiguate the target type via method naming, typed variables, or casts.
10. **Does the lambda body throw checked exceptions?** Verify the functional method's `throws` contract.
11. **When does the lambda run?** Find the exact API calling `run`/`get`/`apply`/`accept`/`test`, and check eager vs. lazy behavior.
12. **Would a method reference be simpler?** Use `Class::method` when it clearly expresses intent; keep a lambda when multiple steps are needed.

**Remember:** A lambda is an **expression requiring a target type**; the functional interface provides the input/output signature; local variables captured by a lambda must be **effectively final**. An effectively final reference can still point to a mutable object, so correctness and thread safety must still be designed explicitly.

## 19. Official Java SE 27 Documentation

- [Java Language Specification 27 — §15.27, Lambda Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27): syntax, lambda bodies, target typing, and runtime semantics.
- [JLS §15.27.1, Lambda Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27.1): inferred, explicit, `var`, and unnamed parameters.
- [JLS §15.27.2, Lambda Body](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27.2): expression/block bodies, `return`, and compatibility with the functional method.
- [JLS §15.27.3, Type of a Lambda Expression](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27.3): target types, type compatibility, and assignment/invocation/cast contexts.
- [JLS §4.12.4, `final` Variables](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.12.4): effectively final and variable reassignment rules.
- [JLS §9.8, Functional Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.8): definition of functional interfaces and determining the functional method.
- [JLS §9.6.4.9, `@FunctionalInterface`](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.4.9): annotation meaning and compiler validation.
- [`java.util.function` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/package-summary.html): `Function`, `Predicate`, `Consumer`, `Supplier`, and primitive variants.
- [`java.util.concurrent.Callable` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Callable.html): functional method with a return value and checked exception.
