# Lambda Syntax and Expression or Block Bodies

A **lambda expression** in Java is a concise way to write a behavior that can be passed to another function, stored in a variable, or used to configure data processing. Instead of always creating an anonymous class just to implement a single method, you can directly describe the **parameters** and the **computation body** of that behavior.

In **Functional Programming**, lambdas are especially useful when working with **higher-order functions**, `map`, `filter`, `reduce`, and function composition. However, **having lambda syntax does not mean a function is pure**: the code inside can still mutate objects, write files, throw exceptions, or make network calls. To use them safely, you need to understand the exact syntax, target types, return values, and variable scoping rules.

This lesson focuses on **lambda syntax in Java**, specifically the two forms of lambda bodies: **expression body** and **block body**. The examples mainly use capabilities available since **Java 8**; newer syntax such as `var` in a lambda parameter list will have its version explicitly noted.

## Learning Objectives

After this lesson, you will be able to:

1. Read and write lambda syntax in the form `(parameters) -> body`.
2. Choose the right syntax for zero-parameter, single-parameter, or multi-parameter lambdas; understand when parentheses and parameter types can be omitted.
3. Distinguish how an **expression body** and a **block body** return results, especially for lambdas with a `void` result.
4. Explain **functional interface**, **SAM** (*single abstract method*), and **target typing**.
5. Use lambdas with `Predicate`, `Function`, `Consumer`, `Supplier`, `Comparator`, and the Stream API.
6. Avoid common mistakes involving `return`, type declarations, capturing external variables (*capture*), `this`, and *checked exceptions*.

## 1. General Shape of a Lambda

A Java lambda expression generally has the form:

```java
(param1, param2, ...) -> expression

(param1, param2, ...) -> {
    // Multiple statements.
}
```

Where:

- The part **to the left of `->`** declares the parameter list.
- The **`->`** token separates the parameter list from the body.
- The part **to the right of `->`** is **an expression** or **a block of statements** enclosed in curly braces `{ }`.
- The result type of the lambda is inferred from the target type context and how the lambda body is written; you do **not** declare a return type before `->` as in a regular method.

Example:

```java
import java.util.function.IntUnaryOperator;

class Example {
    public static void main(String[] args) {
        IntUnaryOperator square = x -> x * x;
        System.out.println(square.applyAsInt(4)); // 16
    }
}
```

`x -> x * x` says "take `x` and compute `x * x`". The `int` type of `x` and the result are determined by `IntUnaryOperator`, a functional interface that accepts and returns `int`.

### 1.1. A Lambda Is an Expression, Not a Declared Method

```java
import java.util.function.Function;

class Names {
    static String normalize(String value) {
        return value.trim().toLowerCase();
    }

    static void demo() {
        Function<String, String> f = text ->
                text.trim().toLowerCase();
    }
}
```

In this example:

- `normalize` is a named **method**.
- `text -> text.trim().toLowerCase()` is a **lambda expression**.
- `f` is a variable holding an object that can be invoked via `Function`'s `apply` method.

You should not think of a lambda as a "free-standing method" outside Java's type system. A lambda must have a **compatible target type**, typically a functional interface.

## 2. Parameter List Syntax

### 2.1. Zero-Parameter Lambdas

With **0 parameters**, the parentheses `()` are required:

```java
import java.util.function.Supplier;

Supplier<String> greeting = () -> "Hello";

String text = greeting.get(); // "Hello"
```

The expression `() -> "Hello"` fits `Supplier<String>` because its abstract method `get()` takes no arguments and returns `String`.

```java
Runnable task = () -> System.out.println("Running");

task.run(); // Prints: Running
```

`Runnable.run()` takes no arguments and returns `void`, so the body can be a method invocation compatible with the `void` return type.

### 2.2. Single-Parameter Lambdas

If the parameter's type is **inferred** and there is only **one parameter**, the parentheses can be omitted:

```java
import java.util.function.Predicate;

Predicate<String> isBlank = s -> s.isBlank();
```

You can keep the parentheses with the exact same result:

```java
Predicate<String> isBlankAgain = (s) -> s.isBlank();
```

When **explicitly declaring the type**, parentheses are required:

```java
Predicate<String> isEmpty = (String s) -> s.isEmpty();

// INVALID:
// Predicate<String> invalid = String s -> s.isEmpty();
```

`String.isBlank()` was introduced in **Java 11**. If targeting Java 8, you can use another condition, such as `s.trim().isEmpty()`, keeping in mind that the two approaches are not strictly identical for all Unicode characters.

### 2.3. Lambdas with Two or More Parameters

If there are multiple parameters, parentheses are **required**:

```java
import java.util.function.BinaryOperator;
import java.util.function.BiPredicate;

BinaryOperator<Integer> add = (a, b) -> a + b;
BiPredicate<String, String> same =
        (left, right) -> left.equals(right);

int total = add.apply(2, 3);         // 5
boolean equal = same.test("a", "a"); // true
```

Writing explicit types is also valid:

```java
BinaryOperator<Integer> addExplicit =
        (Integer a, Integer b) -> a + b;
```

However, **do not mix explicitly typed parameters and type-inferred parameters** in the same list:

```java
// INVALID:
// BinaryOperator<Integer> bad =
//         (Integer a, b) -> a + b;
```

Choose **all type-inferred** or **all explicitly typed**. This consistency lets the compiler parse the parameter list deterministically.

### 2.4. Using `var` in Lambda Parameters (Java 11 and Later)

Since Java 11, you can use `var` for lambda parameters:

```java
BinaryOperator<Integer> addWithVar =
        (var left, var right) -> left + right;
```

This is still **type inference from the target type**, not dynamic typing. You must use `var` **for all parameters in the same list** if you choose this form:

```java
// INVALID:
// BinaryOperator<Integer> bad =
//         (var left, right) -> left + right;

// INVALID:
// BinaryOperator<Integer> bad2 =
//         (var left, Integer right) -> left + right;
```

`var` is often useful when you need to attach an annotation to an inferred-type parameter. It is not mandatory; in many short lambdas, `(a, b) -> ...` is easier to read.

### 2.5. Quick Reference Table

| Parameter count | Valid syntax | Notes |
|---|---|---|
| 0 | `() -> 42` | Parentheses required |
| 1, inferred type | `x -> x + 1` | Parentheses can be omitted |
| 1, inferred type | `(x) -> x + 1` | Parentheses can be kept |
| 1, explicit | `(int x) -> x + 1` | Parentheses required |
| 2, inferred type | `(a, b) -> a + b` | Parentheses required |
| 2, explicit | `(int a, int b) -> a + b` | All parameters have types |
| 2, `var` | `(var a, var b) -> a + b` | Java 11 and later |

## 3. Expression Body

An **expression body** writes a single expression directly after `->`, without wrapping it in `{ }`:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.IntUnaryOperator;

IntUnaryOperator doubleIt = n -> n * 2;
Function<String, Integer> length = s -> s.length();
Predicate<Integer> positive = n -> n > 0;
```

When the target type has an abstract method that returns a value, **the value of the expression becomes the result** of the lambda. Do not write `return` in this form:

```java
IntUnaryOperator valid = n -> n + 1;

// INVALID: return is a statement, not an expression.
// IntUnaryOperator invalid = n -> return n + 1;
```

In an expression body, you also **do not add a semicolon** to terminate a statement inside the body. The `;` at the end is typically used to **terminate the entire variable declaration or call**:

```java
IntUnaryOperator increment = n -> n + 1;
//                                   ^^^^^ expression
//                                         ^ ; ends the declaration
```

### 3.1. Value-Returning Expressions vs. Statements with Side Effects

Java has a category of expressions allowed to be used as **statement expressions**, such as:

- Method invocations: `System.out.println("Hi")`, `list.add("x")`.
- Assignments: `counter = 3`.
- Increment/decrement: `i++`, `--i`.
- Object creation with `new`.

A lambda **returning `void`** can use an appropriate *statement expression* as its expression body:

```java
import java.util.function.Consumer;

Consumer<String> printer = text -> System.out.println(text);
printer.accept("Hello"); // Prints: Hello
```

However, not every expression is valid for a functional interface returning `void`:

```java
Consumer<Integer> printDouble = n ->
        System.out.println(n * 2); // Valid.

// INVALID: n + 1 is not a statement expression.
// Consumer<Integer> invalid = n -> n + 1;
```

For `Function<Integer,Integer>` or `IntUnaryOperator`, the expression `n + 1` is valid because that functional interface **requires a return value**.

### 3.2. A Value-Returning Method Call Can Still Be Used for `void`

This is a common point of confusion in Java: a method call is a *statement expression*, so its **return value can be discarded** when the target type expects `void`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;

Consumer<List<String>> addOnly = list -> list.add("new");
Function<List<String>, Boolean> reportChange =
        list -> list.add("new");

List<String> items = new ArrayList<>();
addOnly.accept(items);                       // Ignores the boolean.
boolean changed = reportChange.apply(items); // Captures the boolean.
```

`List.add` returns a `boolean`, but inside `Consumer` that result is ignored. The **target type** determines whether the lambda is used under a value-returning or `void` contract; it does not depend solely on the subexpression's type.

A note on functional programming: `list.add` **mutates an existing array/list**, so even though it is written as a lambda, this is **not a pure transformation**.

## 4. Block Body

When you need multiple statements, local variable declarations, branching, or exception handling, use curly braces:

```java
import java.util.function.Function;

Function<String, String> normalize = text -> {
    String trimmed = text.trim();
    String lower = trimmed.toLowerCase();
    return lower;
};
```

A block body is a **Java block**. When the target type requires a value, you need an **explicit `return`** on every normal completion path as required by the compiler:

```java
Function<Integer, String> classify = value -> {
    if (value > 0) {
        return "positive";
    }
    if (value < 0) {
        return "negative";
    }
    return "zero";
};
```

Conversely, a lambda with a `void` result **must not return a value**:

```java
Consumer<String> logger = message -> {
    if (message.isEmpty()) {
        return; // Allowed: exits the void lambda early.
    }
    System.out.println(message);
};

// INVALID for Consumer<String>:
// Consumer<String> bad = s -> { return s.length(); };
```

### 4.1. A Block Body Must `return` the Right Kind

Comparing the forms:

| Target type | Expression body | Block body |
|---|---|---|
| `Supplier<Integer>` | `() -> 42` | `() -> { return 42; }` |
| `IntUnaryOperator` | `n -> n + 1` | `n -> { return n + 1; }` |
| `Runnable` | `() -> System.out.println("Hi")` | `() -> { System.out.println("Hi"); }` |
| `Consumer<String>` | `s -> System.out.println(s)` | `s -> { System.out.println(s); }` |

Some **invalid** ways to write them:

```java
import java.util.function.Supplier;

// Does not return a value when target type expects Integer:
// Supplier<Integer> noReturn = () -> {
//     int x = 4;
// };

// "return;" does not return an Integer:
// Supplier<Integer> emptyReturn = () -> { return; };

// Returning a value does not match void-returning Runnable.run():
// Runnable wrongValue = () -> { return 5; };
```

**Practical rule:** when converting `x -> expression` to `x -> { ... }` for a **value-returning** function, remember to add `return expression;`, except in cases where the block completes abruptly, such as always throwing an exception.

### 4.2. Semicolons `;` in a Block Body

The snippet below shows **two roles** of semicolons:

```java
Function<Integer, Integer> plusOne = n -> {
    int result = n + 1;   // Ends the local declaration statement.
    return result;        // Ends the return statement.
};                        // Ends the declaration of variable plusOne.
```

Do not forget the `;` after `}` when the entire lambda is the **initializer expression of a variable**. If the lambda is inside a method call, the terminating syntax depends on that call:

```java
List<String> names = new java.util.ArrayList<>();
names.forEach(name -> {
    System.out.println(name);
});
```

### 4.3. When to Use a Block Body?

An expression body is usually appropriate when the transformation is **short and clear**:

```java
Function<String, Integer> length = text -> text.length();
```

A block body is appropriate when you need to **name intermediate results**, branch, or lay out multiple operations for readability:

```java
Function<String, Integer> parseNonNegative = text -> {
    int parsed = Integer.parseInt(text.trim());
    if (parsed < 0) {
        throw new IllegalArgumentException("Value must be >= 0");
    }
    return parsed;
};
```

The snippet above can throw `NumberFormatException` or `IllegalArgumentException`. **Using a block does not automatically turn exceptions into a `Result` value**, nor does it make it a pure function if it interacts with external state.

## 5. Void-Compatible Blocks and Value-Compatible Blocks

Java has formal rules to check whether a lambda block body is compatible with the functional interface's return type:

- **Void-compatible block**: every `return` statement in the block, if any, has the form `return;` without a value.
- **Value-compatible block**: the block cannot complete normally, and every `return` statement returns an **expression**.

Example:

```java
Runnable r = () -> {
    System.out.println("Done");
};

java.util.function.Supplier<Integer> s = () -> {
    return 42;
};
```

A `void` block does not need a `return` statement. A value-returning block typically has at least one `return expression;` statement, and all relevant paths must produce a value, except paths that throw an exception.

You cannot **mix** both kinds of `return` in the same block body:

```java
// INVALID:
// java.util.function.Function<Integer, Integer> invalid = n -> {
//     if (n < 0) return;
//     return n + 1;
// };
```

### 5.1. Do Not Confuse an Expression-Body Lambda with a Single-Statement Block

The following two forms represent an equivalent computation in the pure-function case:

```java
IntUnaryOperator a = x -> x + 1;
IntUnaryOperator b = x -> { return x + 1; };
```

However, the following is **not an equivalent syntax** to an expression body:

```java
// INVALID because x + 1 is not a standalone Java statement:
// IntUnaryOperator c = x -> { x + 1; };
```

Inside a block, a standalone arithmetic operation like `x + 1;` is not accepted by Java as a statement expression. If you need a result, use `return x + 1;`.

### 5.2. Special Case: An Expression Can Fit Both Kinds

A value-returning **method invocation** can be compatible with both `void` and value-returning types, depending on the functional interface:

```java
import java.util.function.Function;
import java.util.function.Consumer;

Function<String, String> asValue = s -> s.trim();
Consumer<String> ignoreValue = s -> s.trim();
```

In `asValue`, `String.trim()` supplies a `String` value. In `ignoreValue`, the result is discarded. The second lambda is usually not useful because `trim()` does not modify the original string. This is an example showing that **valid syntax does not guarantee a meaningful design**.

## 6. Functional Interfaces as Target Types for Lambdas

A **functional interface** is an interface that has **exactly one abstract method to implement** (*single abstract method*, SAM) according to Java's rules. `default` and `static` methods do not break that property; methods with signatures matching public methods of `Object` are not counted as independent abstract methods increasing the count.

Example:

```java
@FunctionalInterface
interface Rule {
    boolean test(int value);

    default String label() {
        return "rule";
    }

    static Rule greaterThan(int threshold) {
        return value -> value > threshold;
    }
}

class RuleDemo {
    static void run() {
        Rule positive = value -> value > 0;
        Rule aboveTen = Rule.greaterThan(10);

        System.out.println(positive.test(3)); // true
        System.out.println(aboveTen.test(9)); // false
    }
}
```

The `@FunctionalInterface` annotation helps the compiler catch accidental contract breakage caused by adding an incompatible abstract method. It is **not required** for an interface to qualify as a functional interface.

### 6.1. Common Functional Interfaces

| Interface | SAM method | Meaning | Lambda example |
|---|---|---|---|
| `Predicate<T>` | `boolean test(T t)` | Tests a condition | `n -> n > 0` |
| `Function<T,R>` | `R apply(T t)` | Transforms a value | `s -> s.length()` |
| `Consumer<T>` | `void accept(T t)` | Consumes a value | `s -> System.out.println(s)` |
| `Supplier<T>` | `T get()` | Supplies a value | `() -> "ok"` |
| `BiFunction<T,U,R>` | `R apply(T t,U u)` | Transforms two arguments | `(a,b) -> a+b` |
| `UnaryOperator<T>` | `T apply(T t)` | Type-preserving transformation | `s -> s.trim()` |
| `BinaryOperator<T>` | `T apply(T a,T b)` | Combines two values of the same type | `(a,b) -> a+b` |
| `Comparator<T>` | `int compare(T a,T b)` | Compares ordering | `(a,b) -> a.length()-b.length()` |
| `Runnable` | `void run()` | Performs an action | `() -> work()` |

Note: `Comparator` examples must uphold the **comparison contract**. For string lengths, you should use `Integer.compare(a.length(), b.length())` instead of direct subtraction to avoid overflow in general `int` domains.

### 6.2. When Can a Lambda Not Be Used?

An interface with multiple independent abstract methods is not a SAM:

```java
interface PairOperations {
    int add(int a, int b);
    int multiply(int a, int b);
}

// INVALID: PairOperations is not a functional interface.
// PairOperations p = (a, b) -> a + b;
```

A lambda cannot decide on its own which of those two methods it is implementing.

## 7. Target Typing and Type Inference in Java

In Java, a lambda is a **type-context-dependent expression** (*poly expression*). The compiler needs to know the **target type** to determine the parameter types, the expected result type, and the matching functional interface.

```java
import java.util.function.Predicate;
import java.util.function.Function;

Predicate<String> nonEmpty = s -> !s.isEmpty();
Function<String, Integer> size = s -> s.length();
```

With the same identifier `s`, the compiler infers the type `String` via `Predicate<String>` or `Function<String,Integer>`.

### 7.1. A Lambda Does Not Have a Standalone Type to Assign to `var`

```java
// INVALID: missing target type for the lambda.
// var f = x -> x + 1;

java.util.function.IntUnaryOperator f = x -> x + 1;

// Valid: a cast provides the target type for the lambda expression.
var g = (java.util.function.IntUnaryOperator)
        (x -> x + 1);
```

Do not assume "lambdas are like JavaScript functions, so assigning to `var` is enough." In Java, a compatible functional interface must be present where required.

### 7.2. The Target Type Can Come from a Method Parameter

```java
import java.util.List;
import java.util.function.Predicate;

class Selection {
    static <T> long countMatching(
            List<T> items,
            Predicate<? super T> predicate
    ) {
        return items.stream().filter(predicate).count();
    }

    static void demo() {
        long count = countMatching(
                List.of("A", "", "B"),
                text -> !text.isEmpty()
        ); // 2
    }
}
```

In the `countMatching` call, the method signature indicates that the second argument must be compatible with `Predicate<? super T>`. From that, the compiler infers the lambda parameter and checks the body.

### 7.3. Overloading Can Cause Ambiguity

If two overloads take two functional interfaces with the same parameter and result shape, the same lambda can match both:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class OverloadExample {
    static void use(Callable<String> action) {}
    static void use(Supplier<String> action) {}

    static void demo() {
        // Ambiguous because both overloads match:
        // use(() -> "ready");

        // Provide an explicit target type:
        use((Supplier<String>) () -> "ready");
    }
}
```

Do not try to resolve ambiguity by adding `var` to lambda parameters. You need to clarify the target functional interface, such as declaring a typed variable, casting appropriately, or designing less confusing method names.

## 8. Practicing with the Stream API

The Stream API shows how lambdas are used to **pass behavior** into higher-order operations. Responsibilities are separated:

- `filter` takes `Predicate<T>` to select elements.
- `map` takes `Function<T,R>` to transform elements.
- `forEach` takes `Consumer<T>` to perform an action on elements.
- `reduce` takes an appropriate combining operation to aggregate values.

Example:

```java
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

class StreamExample {
    static List<String> normalizedNames(List<String> names) {
        return names.stream()
                .map(name -> name.trim())
                .filter(name -> !name.isEmpty())
                .map(name -> name.toLowerCase(Locale.ROOT))
                .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<String> result = normalizedNames(
                List.of("  Lan  ", " ", "AN ")
        );
        System.out.println(result); // [lan, an]
    }
}
```

In this case:

- `name -> name.trim()` is an **expression-body** lambda yielding `String`.
- `name -> !name.isEmpty()` is an **expression-body** lambda yielding `boolean`.
- `name -> name.toLowerCase(Locale.ROOT)` is a string-to-string transformation.

The `map` and `filter` steps **do not mutate the input `String` objects** because `String` is an immutable type. The function returns a new result list created by `collect`. However, the new list is not immutable by default; if immutability guarantees are needed, you must choose the appropriate type or collector.

### 8.1. Block-Body Lambdas in `map`

If the logic is conditional:

```java
List<String> labels = List.of(2, -1, 0).stream()
        .map(n -> {
            if (n > 0) {
                return "positive";
            }
            if (n < 0) {
                return "negative";
            }
            return "zero";
        })
        .collect(Collectors.toList());

// [positive, negative, zero]
```

Read the type of the `map` call: this is an **`Integer -> String`** function, so the block body must return a `String` on the appropriate paths.

### 8.2. Do Not Put Arbitrary Side Effects in `map`

```java
// Discouraged when you only want to transform data:
List<String> result = names.stream()
        .map(name -> {
            System.out.println("Processing: " + name);
            return name.trim();
        })
        .collect(Collectors.toList());
```

Syntactically, the snippet is valid. But it **couples logging to data transformation**. Some consequences:

- Adding or removing steps in the pipeline can change how many times the log is invoked.
- With parallel streams, the order and execution threads of side effects may differ from expectations.
- Stream intermediate operations are **lazy**: the lambda is not necessarily invoked merely when building the pipeline; it executes when an appropriate terminal operation runs, and optimizations can affect invocation counts.

**Lambda syntax is a tool; purity is a design discipline.** When the goal is to transform values, use transformations that do not mutate external state; place I/O and logging at clearly managed boundaries.

## 9. Variable Scope and "Effectively Final"

A lambda can **capture** local variables from the enclosing scope, but local variables used this way must be **`final` or effectively final**: once assigned a value, the variable is not reassigned.

```java
import java.util.function.IntUnaryOperator;

int factor = 3;
IntUnaryOperator multiply = value -> value * factor;

System.out.println(multiply.applyAsInt(4)); // 12
```

`factor` is not declared `final` yet is never reassigned, so it is considered *effectively final*.

```java
int factor = 3;
IntUnaryOperator multiply = value -> value * factor;

// INVALID if uncommented:
// factor = 4;
```

If `factor` is reassigned, the compiler prevents the lambda from capturing it.

### 9.1. Effectively Final Does Not Make an Object Immutable

This restriction applies to the **captured local variable**, and does not necessarily protect the internal state of the object the variable references:

```java
import java.util.ArrayList;
import java.util.List;

List<String> messages = new ArrayList<>();
Runnable addMessage = () -> messages.add("done");

addMessage.run();
System.out.println(messages); // [done]
```

The `messages` variable does not have its **reference reassigned**, but the referenced `ArrayList` object can still be mutated. Therefore, the lambda above has a side effect.

In functional style, whenever possible **return new data** rather than mutating an existing structure:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.UnaryOperator;

UnaryOperator<List<String>> appendDone = existing -> {
    List<String> copy = new ArrayList<>(existing);
    copy.add("done");
    return copy;
};

List<String> previous = List.of("start");
List<String> next = appendDone.apply(previous);

// previous: [start]
// next: [start, done]
```

The function above makes a copy before adding an element. Returning a new list does not automatically guarantee **deep immutability** if elements are mutable objects, though for this example containing `String`, reusing string values is safe with respect to their contents.

### 9.2. `this` in a Lambda Differs from an Anonymous Class

In a lambda, `this` (when used in an instance context) refers to the **enclosing object**, not a "lambda object" with its own `this`:

```java
class Greeter {
    private final String prefix;

    Greeter(String prefix) {
        this.prefix = prefix;
    }

    Runnable task() {
        return () -> System.out.println(this.prefix + " Hello");
    }
}
```

With an **anonymous class**, `this` inside the implemented method refers to the **anonymous class instance**. Therefore, when converting from an anonymous class to a lambda, check any code relying on `this`, `super`, or variable name shadowing.

## 10. Lambdas Do Not Handle Checked Exceptions Automatically

Java has **checked exceptions**: exceptions declared in `throws` usually must be caught or permitted to be declared onward. Many functional interfaces in `java.util.function` **do not declare checked exceptions**, so lambdas used with them cannot freely throw `IOException` outward.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// INVALID if reading the file throws IOException
// without catching or adapting:
// Function<Path, String> reader =
//         path -> Files.readString(path);
```

Here `Function.apply` does not declare `throws IOException`. There are several design options:

### 10.1. Catch Errors at the Boundary and Return a Typed Result

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

record ReadResult(String content, IOException error) {
    boolean isSuccess() {
        return error == null;
    }
}

Function<Path, ReadResult> safeRead = path -> {
    try {
        return new ReadResult(Files.readString(path), null);
    } catch (IOException ex) {
        return new ReadResult(null, ex);
    }
};
```

`record` became official in **Java 16**. The example uses a minimal result type for illustration; in application libraries, choose an explicit `Result` union-like type to avoid invalid states where both `content` and `error` are `null`.

### 10.2. Use a Functional Interface with `throws`

```java
import java.io.IOException;

@FunctionalInterface
interface CheckedReader<T, R> {
    R read(T input) throws IOException;
}

CheckedReader<java.nio.file.Path, String> readFile =
        path -> java.nio.file.Files.readString(path);
```

This is a valid option when the calling API needs to **propagate checked exceptions** through its contract. However, `CheckedReader` cannot directly substitute for `Function<T,R>` in Stream API calls; the two functional interfaces have abstract methods with different exception declarations.

**Common takeaway:** lambdas do not change Java's checked exception rules. Error handling must be chosen explicitly at the API boundary.

## 11. Lambdas and Method References

When a lambda merely forwards a call to an existing method, Java often supports **method reference** syntax:

```java
import java.util.function.Function;
import java.util.function.Consumer;

Function<String, Integer> length1 = s -> s.length();
Function<String, Integer> length2 = String::length;

Consumer<String> print1 = s -> System.out.println(s);
Consumer<String> print2 = System.out::println;
```

Both forms in each pair are equivalent in applying the method to appropriate values. Method references can be concise and clear when the method name already describes the behavior well.

Common forms of method references:

| Syntax | Meaning | Example |
|---|---|---|
| `ClassName::staticMethod` | Forward to static method | `Integer::parseInt` |
| `object::instanceMethod` | Invoke on a known object | `System.out::println` |
| `ClassName::instanceMethod` | Invoke on object supplied by parameter | `String::trim` |
| `ClassName::new` | Invoke constructor | `ArrayList::new` |

Do not force every lambda into a method reference. Lambdas with a **block body**, conditionals, or multi-step combinations are often more readable when written explicitly.

## 12. Common Syntax Errors and Fixes

| Mistake | Invalid or misleading example | Fix |
|---|---|---|
| Omitting parentheses with 0 parameters | `-> "ok"` | `() -> "ok"` |
| Omitting parentheses with multiple parameters | `a, b -> a+b` | `(a,b) -> a+b` |
| Writing type without parentheses | `int n -> n+1` | `(int n) -> n+1` |
| Mixing inferred and explicit types | `(int a,b) -> a+b` | `(int a,int b) -> a+b` or `(a,b) -> a+b` |
| Using `return` directly in expression body | `n -> return n+1` | `n -> n+1` or `n -> { return n+1; }` |
| Not returning a value in value-returning block | `n -> { n+1; }` | `n -> { return n+1; }` |
| Returning a value in `void` block | `() -> { return 1; }` for `Runnable` | `() -> { return; }` or `() -> { }` |
| Lambda without target type | `var f = n -> n+1` | `IntUnaryOperator f = n -> n+1` |
| Reassigning a captured local variable | `factor = 4` after capturing `factor` | Do not reassign; pass configuration explicitly |
| Using a callback that throws a checked exception in `Function` | `p -> Files.readString(p)` | Catch error or use an interface declaring `throws` |

### 12.1. Checking with Three Questions

When the compiler reports an error near `->`, check in order:

1. **Is there a valid target type?** Does the target type have exactly one compatible abstract method?
2. **Is the parameter list valid?** Are parentheses, parameter count, explicit/inferred types, and `var` rules satisfied?
3. **Does the body match the return contract?** Does the lambda return `void` or require a value; is it an expression or block body; are all `return` branches valid?

If all three are correct, next check variable scoping, generic inference, checked exceptions, and possible overload ambiguity.

## 13. Designing Readable and Testable Lambdas

Brevity is not the only criterion. When writing code, you can choose based on the role of the computation:

**Prefer expression bodies for short, pure transformations:**

```java
Function<String, String> normalized = s -> s.trim();
Predicate<String> hasText = s -> !s.isBlank();
```

**Prefer dedicated methods when a transformation has multiple steps and a clear domain name:**

```java
static String normalizeSku(String sku) {
    String trimmed = sku.trim();
    return trimmed.toUpperCase(java.util.Locale.ROOT);
}

Function<String, String> normalizer = sku -> normalizeSku(sku);
// Can be written more concisely: Function<String, String> normalizer = ClassName::normalizeSku;
```

**Prefer blocks when branching or handling errors is needed**, not merely out of habit of adding braces:

```java
Function<Integer, String> display = n -> {
    if (n == 0) {
        return "Zero";
    }
    return n > 0 ? "Positive" : "Negative";
};
```

**Isolate side effects at boundaries:** instead of stuffing logging, database updates, or email sending into `stream.map`, separate data transformation from I/O orchestration. Lambdas can still perform I/O when that is their explicit purpose, such as a `Consumer` in a notification-sending step.

### 13.1. Lambdas Do Not Guarantee Immutability or Thread Safety

```java
List<Integer> results = new java.util.ArrayList<>();

// DO NOT: update a shared ArrayList from parallelStream.
// numbers.parallelStream().forEach(n -> results.add(n * 2));
```

`ArrayList` is not synchronized for concurrent updates like that. For a transformation pipeline, a better approach is using `map` followed by an appropriate collector:

```java
List<Integer> doubled = java.util.List.of(1, 2, 3)
        .parallelStream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
```

Here the transformation `n -> n * 2` does not mutate external state. The code is easier to reason about, though **parallelism is not automatically faster**: small datasets, coordination overhead, and operation characteristics still affect performance.

### 13.2. Clarify the Java Version When Teaching or Publishing APIs

| Feature | Version milestone to note |
|---|---|
| Lambda expressions, functional interfaces, Stream API | Java 8 |
| `List.of(...)` | Java 9 |
| `String.isBlank()`, `var` in lambda parameters | Java 11 |
| Official `record` | Java 16 |

When working on older codebases, do not take a Java 17 example and assume all syntax runs on Java 8. This lesson distinguishes examples that use only Java 8 from those requiring newer Java versions.

## 14. Self-Check Exercises

**Question 1.** Write a zero-parameter lambda returning `"ready"` with type `Supplier<String>`. Is the syntax `-> "ready"` valid?

**Question 2.** Write two equivalent ways to increment by one: one **expression body**, one **block body**. Both have type `IntUnaryOperator`.

**Question 3.** Why is `Consumer<Integer> c = n -> n + 1;` invalid, while `Consumer<Integer> c = n -> System.out.println(n + 1);` is valid?

**Question 4.** Fix the invalid lambda `(String a, b) -> a + b` so it can be assigned to `BinaryOperator<String>`.

**Question 5.** Write a `Predicate<String>` lambda checking that a string is non-empty after `trim`, using Java 8. Does this lambda need a block?

**Question 6.** A `Function<Integer,String>` uses a block to return `"even"` for even numbers and `"odd"` for odd numbers. Write the correct body with `return` on the branches.

**Question 7.** Why is `var f = x -> x * 2;` invalid? Provide a declaration with an explicit target type.

**Question 8.** A variable `factor` is captured by a lambda, then reassigned `factor = 10` on a later line. Why is that a compile error? If `factor` is a reference to an `ArrayList` and you mutate the list's contents, will the compiler still reject it under the same rule?

**Question 9.** Convert `s -> s.trim()` into the corresponding method reference and state an appropriate target type.

**Question 10.** Why should you avoid `parallelStream().forEach(x -> sharedList.add(x))` with a shared `ArrayList`? Write a better approach when you only want to produce a new list.

**Question 11.** Why can the lambda `path -> Files.readString(path)` usually not be assigned directly to `Function<Path,String>`? Give two ways to handle it.

<details>
<summary>Suggested Answers</summary>

1. `Supplier<String> s = () -> "ready";`. No; 0 parameters require `()`.
2. `IntUnaryOperator a = n -> n + 1;` and `IntUnaryOperator b = n -> { return n + 1; };`.
3. `n + 1` is not a statement expression so it does not fit a `void`-returning lambda; `System.out.println(...)` is a method call, which can be used as a statement expression.
4. `(String a, String b) -> a + b` or `(a, b) -> a + b` with target type `BinaryOperator<String>`.
5. `Predicate<String> p = s -> !s.trim().isEmpty();`. No block needed.
6. `n -> { if (n % 2 == 0) return "even"; return "odd"; }`.
7. A lambda needs a target functional interface. For example, `IntUnaryOperator f = x -> x * 2;`.
8. Captured local variables must be final/effectively final. If the reference to `ArrayList` is not reassigned, the list contents can still be modified; that is a side effect and is not prevented by the effectively final rule.
9. `String::trim`; for example `Function<String,String> trim = String::trim;`.
10. A shared `ArrayList` is not protected against concurrent updates. You can use `numbers.parallelStream().map(x -> x * 2).collect(Collectors.toList())`.
11. `Files.readString` can throw checked `IOException`, whereas `Function.apply` does not declare that exception. You can catch it and convert it into a typed error value, or define a suitable functional interface with `throws IOException`.

</details>

## Key Takeaways

- Java lambdas have the form **`(parameters) -> expression`** or **`(parameters) -> { statements }`**.
- An **expression body** uses the expression's value as the result when the target type expects a value; **do not use `return`** directly to the right of `->`.
- A **block body** requires `return value;` on the corresponding paths when the target type expects a result; for `void`, you may use `return;` or omit `return`.
- **Zero parameters** require `()`; a **single inferred-type parameter** can omit parentheses; **multiple parameters** require parentheses; do not mix explicit and inferred types in the same list.
- Lambdas require a **functional interface (SAM)** as their **target type**, and can capture local variables only when they are `final` or *effectively final*.
- Lambdas help express higher-order functions and pipelines, but **lambda syntax does not automatically guarantee pure functions, immutable data, parallel safety, or exception handling**.
