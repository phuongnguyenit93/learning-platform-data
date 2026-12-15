# Return Types, `return`, and `void` Compatibility in Java Lambdas

A lambda is a way of implementing behavior for a **functional interface** (an interface with a single abstract method). When writing a lambda, you do not declare a return type as you would in a regular method: **the return type is determined by the abstract method of the target functional interface**, and the lambda body must be compatible with that type. Consequently, the same value-returning method call can be used in a `Function` lambda to **keep** the result or in a `Consumer` lambda to **discard** the result, depending on how it is written.

This lesson examines three directly related points: (1) how Java determines a lambda's return type via *target typing*; (2) how to use `return` in expression bodies and block bodies; and (3) what *void-compatible* and *value-compatible* mean, especially with expressions that return a value which gets discarded. These are rules from the Java Language Specification (JLS) that still apply in modern Java releases.

## 1. A Lambda Does Not Carry an Independent Return Type

General form:

~~~java
(parameters) -> expression
(parameters) -> { statements; }
~~~

`parameters` describes the parameters, while the part after `->` is either an expression (*expression body*) or a block of statements (*block body*). A lambda is assigned or passed to a **target type** that is a functional interface; the signature of the abstract method in that interface specifies the parameter count, parameter types, and result type that the lambda must match.

Examples of standard interfaces still widely used today:

| Target type | Functional method | Result the lambda must be compatible with | Usage example |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | `void` | Executing work without returning a result |
| `Consumer<T>` | `void accept(T value)` | `void` | Logging, sending notifications, updating an accumulator |
| `BiConsumer<T,U>` | `void accept(T t, U u)` | `void` | Accepting two values to perform an operation |
| `Supplier<T>` | `T get()` | A `T` value | Producing/fetching a value when called |
| `Function<T,R>` | `R apply(T t)` | An `R` value | Mapping data |
| `BiFunction<T,U,R>` | `R apply(T t, U u)` | An `R` value | Computing a result from two arguments |
| `Predicate<T>` | `boolean test(T t)` | `boolean` | Filter condition |
| `UnaryOperator<T>` | `T apply(T t)` | A value of the same type `T` | Transforming a value keeping the same type |
| `IntConsumer` | `void accept(int value)` | `void` | Accepting `int`, avoiding boxing when appropriate |
| `IntUnaryOperator` | `int applyAsInt(int value)` | `int` | Transforming `int` without boxing |

These types are merely examples; for custom functional interfaces, Java applies the exact same rules. `@FunctionalInterface` is an annotation that lets the compiler verify the interface satisfies the contract, though a lambda is compatible with any valid functional interface even if that annotation is omitted.

~~~java
Function<Integer, Integer> doubleValue = n -> n * 2;
Consumer<Integer> printValue = n -> System.out.println(n);
Supplier<String> status = () -> "READY";
Predicate<Integer> positive = n -> n > 0;
~~~

These are **illustrative snippets placed inside a method**; `import java.util.function.*` is required. On the first line, because `Function<Integer,Integer>` has `apply` returning `Integer`, `n * 2` is converted to `Integer` via boxing as needed. The second line must match `Consumer.accept` returning `void`; the third returns `String`; the last returns `boolean`.

**There is no syntax for declaring a return type on a lambda** such as `(int n) -> int { ... }`. To return a particular type from the functional interface, choose or define the corresponding target type. Similarly, you cannot write `var f = n -> n * 2;` standalone because `var` does not supply a functional interface target for inference.

## 2. Two Lambda Body Forms and How to Use `return`

### 2.1. Expression Body: The Result Is the Expression's Value

~~~java
Function<Integer, Integer> square = n -> n * n;
Predicate<String> notEmpty = s -> !s.isEmpty();
Supplier<String> message = () -> "OK";
~~~

For a value-returning target, the expression to the right of `->` is the result; **do not write `return` in an expression body**. In `n -> n * n`, Java automatically uses the computed value to satisfy `apply`.

To use `return`, switch to a block body:

~~~java
Function<Integer, Integer> square = n -> {
    return n * n;
};
~~~

Both ways have the same meaning in this example. The `;` after `}` terminates the variable assignment statement, not a `return` statement outside the lambda.

### 2.2. Block Body: Must Return Properly According to the Target Type

For a **value**-returning target, a block may contain multiple statements and conditional branches, but paths that can complete normally must not "fall off" the end of the block without a result. A branch may end with `return expression;` or throw an exception according to business logic.

~~~java
Function<Integer, String> grade = score -> {
    if (score >= 60) {
        return "PASS";
    }
    return "RETRY";
};
~~~

For a **`void`** target, the block can end naturally or use `return;` to exit the lambda early:

~~~java
Consumer<String> printIfPresent = input -> {
    if (input == null || input.isBlank()) {
        return;
    }
    System.out.println(input.trim());
};
~~~

Here `return;` returns no data. `isBlank()` is a Java 11+ API, so this snippet suits modern JDK 17+ applications; if a project is constrained to Java 8, choose a version-compatible string check. The rules for `return;` and `return expression;` themselves are Java 8 lambda rules and remain current.

**Important:** `return` inside a lambda **only ends that lambda invocation**, not the enclosing method. For example, in `list.forEach(x -> { if (skip(x)) return; process(x); })`, `return;` skips the remaining work of *one lambda invocation*; it does not return from the method containing `forEach`. Do not use a lambda's `return` to simulate a `return` from the enclosing method, and you cannot use `break`/`continue` inside a lambda to control a loop outside the lambda body.

## 3. Core Rules: `void-compatible` and `value-compatible`

JLS §15.27.2 classifies **lambda bodies** by shape, and §15.27.3 checks compatibility with the target method's return type.

### 3.1. Expression-Body Lambdas

If the target returns a **value** `R`, the expression body must produce a value convertible to `R`. For example, `n -> n + 1` fits `Function<Integer,Integer>`, while `() -> System.out.println("x")` does not fit `Supplier<String>` because `println` returns `void`.

If the target returns **`void`**, the expression body must be a **statement expression** permitted by Java to stand as a statement; when an expression in this group produces a result, **the result value is discarded**. Key statement expression forms include:

- Method invocations: `service.save(item)`, `list.add(item)`, `calculate(n)`.
- Assignments: `holder.value = n`.
- Increments/decrements: `counter.incrementAndGet()` is a method invocation; on suitable variables, `n++` or `--n` can be used.
- Object creation via `new Type(...)`.

**Not every value-producing expression is a statement expression.** For instance, the numeric literal `42`, addition `n + 1`, and comparison `n > 0` are not statement expressions merely because they produce a value.

~~~java
Consumer<String> consumeA = s -> System.out.println(s); // Valid: method invocation, returns void
Consumer<String> consumeB = s -> s.trim();              // Valid: method invocation, String result discarded
Consumer<String> consumeC = s -> s.isEmpty();           // Valid: method invocation, boolean result discarded
Function<String, String> mapA = s -> s.trim();           // Valid: keeps String
Predicate<String> check = s -> s.isEmpty();             // Valid: keeps boolean
~~~

These are illustrative declarations inside a method (import `java.util.function.*`). The subtle trap in `consumeB` and `consumeC`: **the compiler accepts them**, yet the business logic may have no effect because the result is discarded. To use the trimmed string, choose `Function<String,String>` or perform an explicit action.

Invalid examples, **not standalone runnable code**:

~~~java
Consumer<Integer> wrong = n -> n + 1;      // INVALID: addition is not a statement expression
Runnable wrong2 = () -> 42;                // INVALID: literal is not a statement expression
Supplier<String> wrong3 = () -> System.out.println("x"); // INVALID: expression returns void
~~~

If you want to compute and keep `n + 1`, use `Function<Integer,Integer> f = n -> n + 1;`. If you truly need an action, write a method call with a meaningful effect, such as `Consumer<Integer> c = n -> System.out.println(n + 1);`. Do not invent meaningless operations just to satisfy a `void` signature.

### 3.2. Block-Body Lambdas

Classification according to the JLS:

| Block body kind | Exact condition | Examples |
| --- | --- | --- |
| **Void-compatible** | Every `return` statement in the block has the form `return;` (there may also be no `return` at all). | `() -> { System.out.println("done"); }`, `() -> { return; }` |
| **Value-compatible** | The block **cannot complete normally** and every `return` statement inside it has the form `return expression;`. | `() -> { return 42; }`, `x -> { if (x > 0) return 1; return 0; }` |
| **Both** | Can satisfy both rules simultaneously, usually because the block always throws an exception or cannot terminate. | `() -> { throw new IllegalStateException(); }` |
| **Neither** | Both has a path that completes normally and has `return expression;`, or mixes invalid `return` forms. | `x -> { if (x > 0) return 1; System.out.println(x); }` |

Detailed explanation:

- A `void` block can complete normally. Having no `return` at all also satisfies "every return is `return;`".
- A value block must ensure execution cannot reach the end of the block without a result. Ending a path with `throw` is allowed; *every branch* does not necessarily need a `return` statement if the remaining branch throws an exception or does not terminate.
- For example, `() -> { throw new IllegalStateException(); }` is both void-compatible and value-compatible: it never completes normally and has no malformed `return`. **This does not mean the lambda produces a value at runtime**; when invoked, the exception is thrown.
- For a value-returning target, Java also checks whether the **type of each `return` expression** is compatible with the required return type. Having only the right block "shape" is not enough: `Supplier<Integer> f = () -> { return "text"; };` is a data-type error.

Remember to distinguish **block shape compatibility** from **overall compilability**. Parameter signatures, result types, checked exceptions, and call contexts must still be valid.

## 4. Choose Interfaces by Business Meaning, Not by Whether `return` Is Used

Suppose a method returns a number:

~~~java
static int twice(int n) {
    return n * 2;
}
~~~

Both lambdas below are syntactically and type-wise valid, yet have different contracts:

~~~java
Function<Integer, Integer> useResult = n -> twice(n);
Consumer<Integer> ignoreResult = n -> twice(n);
~~~

With `useResult.apply(5)`, the returned result is `10`. With `ignoreResult.accept(5)`, `twice(5)` is still called, but the result `10` is discarded. This works because of **statement expressions** (method invocations), not because `twice` itself becomes a `void` method.

If converting `ignoreResult` to a block form, distinguish carefully:

~~~java
Consumer<Integer> valid = n -> {
    twice(n);     // Result discarded as an expression statement
    return;       // Valid for void
};
~~~

**Invalid** example:

~~~java
Consumer<Integer> invalid = n -> {
    return twice(n); // INVALID: void target rejects return with an expression
};
~~~

Removing the block and writing `n -> twice(n)` becomes valid again because it is an **expression body** that is a statement expression. The two body shapes have different compatibility rules; you cannot mechanically copy `return` into a block body.

Conversely, `Function<Integer,Integer>` requires a result:

~~~java
Function<Integer, Integer> valid = n -> {
    return twice(n);
};
~~~

**Invalid** example:

~~~java
Function<Integer, Integer> invalid = n -> {
    twice(n); // INVALID: computes and discards result; block completes without returning a value
};
~~~

When writing APIs or processing Streams, choose `Consumer` when the meaning is "accept and perform an action", `Function`/`UnaryOperator` when genuinely transforming data, and `Predicate` when a boolean condition is required. Never use `Consumer` for a computation whose return value needs to be kept.

## 5. Complete Compilable/Runnable Program: `return` Forms and `void`

The program below runs on **Java 17+**, while using only basic lambda/function APIs available since Java 8. Its output has been verified by compiling and executing.

Save the file **`ReturnAndVoidDemo.java`**:

~~~java
import java.util.*;
import java.util.function.*;

public class ReturnAndVoidDemo {
    static int twice(int n) { return n * 2; }

    static void printMessage(String message) {
        System.out.println(message);
    }

    public static void main(String[] args) {
        // Expression body returning a value: Function.apply returns Integer
        Function<Integer, Integer> calculate = n -> twice(n);

        // Same twice call, but Consumer.accept returns void
        // so the result from twice(n) is not retained.
        Consumer<Integer> discardResult = n -> twice(n);

        // Void-compatible block body with return; for early exit
        Consumer<Integer> log = n -> {
            if (n > 0) {
                System.out.println("received=" + n);
                return;
            }
            System.out.println("not-positive");
        };

        // Value-compatible block body: every branch yields a result
        Function<Integer, String> grade = n -> {
            if (n >= 60) {
                return "PASS";
            }
            return "RETRY";
        };

        Supplier<String> state = () -> "READY";
        Runnable task = () -> printMessage("task-run");

        List<String> names = new ArrayList<>();
        // List.add(String) returns boolean, Consumer<String> discards that result.
        Consumer<String> addName = names::add;

        log.accept(10);
        discardResult.accept(10);
        System.out.println("twice=" + calculate.apply(10));
        System.out.println("grade=" + grade.apply(40));
        System.out.println("state=" + state.get());
        task.run();
        addName.accept("Lan");
        System.out.println("names=" + names);
    }
}
~~~

Run commands:

~~~bash
javac -encoding UTF-8 ReturnAndVoidDemo.java
java ReturnAndVoidDemo
~~~

Exact stdout:

~~~text
received=10
twice=20
grade=RETRY
state=READY
task-run
names=[Lan]
~~~

**Why do those lines appear?**

1. `log.accept(10)` takes the positive branch, prints `received=10`, and `return;` exits only the `log` lambda.
2. `discardResult.accept(10)` still computes `twice(10)` but prints nothing and returns no `Integer` to the caller.
3. `calculate.apply(10)` receives `20` through `Function`.
4. `grade.apply(40)` selects the `"RETRY"` branch; both branches of the block return `String`.
5. `state.get()` returns `"READY"` and `task.run()` calls the message-printing method.
6. `names::add` is a method reference targeting `List.add` which returns `boolean`, used as a `Consumer<String>` returning `void`; adding `"Lan"` still occurs, while the boolean is discarded. This is a practical example of **void compatibility discarding a return value**, not because `add` returns void.

**Side effects:** `Consumer` is commonly intended to produce side effects such as logging or adding elements to a collection; keep side effects deliberate and scoped. For data transformations that need testing and reuse, `Function` usually expresses intent more clearly.

## 6. `return`, Branches, and Exceptions: Error-Prone Paths

### 6.1. Missing `return` in a Value-Returning Function

The snippet below **does not compile**:

~~~java
Function<Integer, String> text = n -> {
    if (n > 0) {
        return "positive";
    }
    // n <= 0: returns nothing, block can complete normally
};
~~~

Fix by covering the remaining branch:

~~~java
Function<Integer, String> text = n -> {
    if (n > 0) return "positive";
    return "zero-or-negative";
};
~~~

Or if out-of-domain values are genuinely considered errors:

~~~java
Function<Integer, String> text = n -> {
    if (n > 0) return "positive";
    throw new IllegalArgumentException("n must be positive");
};
~~~

Both fixes are **illustrative snippets inside a method**, requiring `import java.util.function.Function;`. The second branch can throw an exception instead of returning, because the block does not complete normally along that path.

### 6.2. Distinguishing `return;` from `return expression;`

| Lambda body snippet | `void` target | Value target | Reason |
| --- | --- | --- | --- |
| `() -> { }` | Yes | No | Block can complete normally |
| `() -> { return; }` | Yes | No | Empty return |
| `() -> { return 7; }` | No | Yes, if type matches | Return with expression |
| `() -> { throw new IllegalStateException(); }` | Yes | Yes, by shape | Always throws an exception |
| `n -> n + 1` | No | Yes, if type matches | Addition is not a statement expression |
| `n -> Math.abs(n)` | Yes | Yes, if type matches | Method invocation is a statement expression and yields a result |
| `() -> System.out.println("hi")` | Yes | No | Invocation returns void, produces no value |
| `n -> { if (n > 0) return 1; }` | No | No | Has value return yet block can complete normally |

"Yes" in the value column also depends on the expression's return type and other typing constraints. For instance, `n -> n + 1` needs a target with a compatible numeric parameter; you cannot assign it to a function returning `String` just because the table says "Yes".

### 6.3. Checked Exceptions Must Still Follow the Contract

A lambda cannot arbitrarily throw checked exceptions beyond the `throws` declaration of the functional method. For example, `Runnable.run()` does not declare `IOException`, so `() -> Files.readString(path)` cannot be used directly in a `Runnable` without catching or translating the exception. Current options are catching the error at an appropriate boundary, using `UncheckedIOException` when wrapping `IOException` with context, or defining a functional interface with an appropriate `throws` clause. This is an exception-contract issue, not merely `void` vs. value type.

## 7. Return Type Compatibility, Generics, and Boxing/Unboxing

Even when a lambda body is **value-compatible**, the actual type of each `return` expression must also be compatible with the functional interface's return type:

~~~java
Supplier<String> a = () -> "READY";
Supplier<Object> b = () -> "READY";    // String is assignable to Object
IntSupplier c = () -> 42;              // Returns primitive int
Function<Integer, Long> d = x -> x.longValue();
~~~

For example, `Supplier<Integer> s = () -> 42;` is valid thanks to boxing from `int` to `Integer`. However, `Supplier<String> s = () -> 42;` is invalid because there is no valid assignment conversion from `int` to `String`. A block with `return null;` can match a reference return type, but cannot match a target returning `int`; if an *optionally absent* result needs modeling, consider explicit API contracts like `Optional<T>` or a domain result type rather than arbitrary nulls.

**Return type does not dictate argument types.** Both are evaluated together: arity (parameter count), parameter types, and return type of the functional method. For example, `Predicate<String>` takes `String` and returns `boolean`; `Function<String,Boolean>` takes `String` and returns `Boolean`. Both can be written `s -> s.isEmpty()`, yet they are distinct target types; choose based on the intended role (testing a condition vs. mapping to a `Boolean` object).

For method references, the same principle holds: `Consumer<String> c = System.out::println;` fits a void-returning invocation; `Consumer<String> c = names::add;` can discard the boolean returned by `add`. In complex overloads, choosing the target type can influence which method is selected; write explicit types on variables/arguments when needed.

## 8. Passing Lambdas to Overloaded Methods: Make the Target Type Clear

Lambdas participate in *overload resolution* (selecting among same-named methods by parameter types), so looking only at parameter count is not enough to determine whether a lambda must return a value or void. Suppose there are two overloads:

~~~java
static void execute(Runnable action) {
    action.run();
}

static void execute(Supplier<String> source) {
    System.out.println(source.get());
}
~~~

Illustrative calls inside another method of the same class:

~~~java
execute(() -> { System.out.println("run"); }); // Void-compatible block
execute(() -> { return "result"; });            // Value-compatible block
~~~

The block bodies above distinguish void-returning intent from `String`-returning intent. When a lambda body is a value-returning *method invocation*, an expression body shape may match both a void target and a value target, making overload selection unclear or dependent on Java's "most specific" rules. Do not rely on guessing the return type from the expression alone; to keep APIs easy to call and maintain, use distinct method names, declare an intermediate variable with an explicit target type, or cast to the intended functional interface at the right spot.

~~~java
Runnable sideEffect = () -> System.out.println("run");
Supplier<String> valueSource = () -> "result";
execute(sideEffect);
execute(valueSource);
~~~

A lambda with block `() -> { throw new IllegalStateException(); }` is an example of a block body that is **both void-compatible and value-compatible**. With overloads not otherwise disambiguated by other constraints, the code can become ambiguous; if you want to select a specific overload, express the target type explicitly. Do not read "both" as Java arbitrarily picking void or returning an empty value.

## 9. Encountering This Directly in Streams and Callbacks

In the Stream API, the target types of operations are clear from their method signatures:

| Operation | Accepted functional interface | What must be returned? |
| --- | --- | --- |
| `stream.filter(predicate)` | `Predicate<T>` | `boolean` to keep/drop elements |
| `stream.map(mapper)` | `Function<T,R>` | `R`, the transformed element |
| `stream.flatMap(mapper)` | `Function<T,Stream<R>>` | A `Stream<R>`; empty cases must be handled properly |
| `stream.forEach(action)` | `Consumer<T>` | `void`; action only, produces no result Stream |
| `stream.peek(action)` | `Consumer<T>` | `void`; mainly for limited observation/debugging |
| `stream.sorted(comparator)` | `Comparator<T>` | `int` expressing comparison order |

~~~java
List<String> normalized = Arrays.asList(" Lan ", " ", " An ")
    .stream()
    .map(String::trim)       // Function: KEEPS trimmed String
    .filter(s -> !s.isEmpty()) // Predicate: RETURNS boolean
    .toList();               // Java 16+, unmodifiable List
~~~

This snippet is used inside a method and requires `import java.util.*;`. The result is the list `["Lan", "An"]`. Using `forEach(s -> s.trim())` instead of `map(String::trim)` might **compile** because `trim` is a statement expression, yet every new string result is discarded and the pipeline produces no normalized list. This is a **syntactically valid but semantically wrong** error, especially common when learners confuse `Consumer` with `Function`.

For `void`-returning callbacks, express intentional actions. For data transformations, choose APIs accepting `Function` and use the return value. `forEach` does not mean "map and return a list"; a terminal operation can perform actions but does not create a new Stream to continue.

## 10. Common Mistakes When Writing Lambdas and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `Consumer<Integer> c = n -> n * 2;` fails to compile | Multiplication operator is not a statement expression | Use `Function<Integer,Integer>` to return the result, or perform a real action |
| `Supplier<String> s = () -> System.out.println("x");` fails to compile | `println` returns void, while `Supplier.get` needs `String` | Choose `Runnable`/`Consumer` for actions, or return a valid string |
| `Consumer<T> c = x -> { return f(x); };` fails to compile | Void block does not allow `return expression;` | Use `f(x); return;` if intentionally discarding, or switch to `Function` |
| `Function<T,R> f = x -> { doWork(x); };` fails to compile | Block can finish without returning `R` | Return `R` on all completing paths, or switch to a void target |
| `Function` has an `if` branch returning, other branch left empty | Block is not value-compatible | Add `return` for the remaining branch or handle with an appropriate `throw` |
| `forEach(x -> transform(x))` runs but data is unchanged | Transformed value is discarded | Use `map` and an appropriate terminal operation |
| Seeing a `boolean`-returning method and thinking it cannot work with `Consumer` | Confusing the callee's return type with the functional interface's return type | Call the method in an expression body/statement and discard the value if intended |
| Using `return;` in `Function` | Fails to provide a result for a value-returning target | Use `return expression;` or throw an intentional error |
| Using `return x;` in `Runnable` | Void target rejects returning a value | Omit the return expression, or use `Supplier<T>` |
| One lambda matches multiple overloads | Ambiguous target type; especially with method invocations/throw-only bodies | Split API names or explicitly declare/cast the functional interface |
| Mistaking a lambda's `return` for the enclosing method's `return` | A lambda is an independent invocation | Move enclosing-method exit logic into control flow outside the callback |

These conditions are current language semantics, not based on deprecated syntax. Differences between Java 8 and newer JDKs typically come from **APIs used inside the lambda body** (such as `String.isBlank()` from Java 11 or `Stream.toList()` from Java 16), not because void-compatible/value-compatible rules were replaced.

## 11. Self-Practice Questions

1. Why is `Consumer<String> c = s -> s.trim();` syntactically valid yet likely a logic bug? Write a version that returns the trimmed string.
2. Convert `Function<Integer,Integer> f = x -> x + 2;` into an equivalent block body without changing behavior.
3. Why is `Runnable r = () -> 10;` rejected, whereas `Runnable r = () -> Integer.valueOf(10);` fits the lambda shape? Analyze the discarded value.
4. Write a `Function<Integer,String>` classifying negative, zero, and positive integers using a block, ensuring no branch misses a `return`.
5. Compare `() -> { return; }`, `() -> { return 5; }`, and `() -> { throw new RuntimeException(); }` in terms of void-compatible and value-compatible.
6. Why does `return;` inside `list.forEach` not exit the outer method? Give a reasonable way to write it if you truly need to stop processing the entire list.
7. When `list.add(item)` returns boolean yet is passed as a `Consumer<T>`, what happens to the boolean value? Why does the side effect of adding the element still occur?
8. Can `Supplier<Integer>` return `"42"` or `null`? Explain in terms of type compatibility and boxing.

## Official References

- **Java Language Specification §15.27.2 – Lambda Body**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.2
- **Java Language Specification §15.27.3 – Type of a Lambda Expression**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.3
- **Java Language Specification §14.8 – Expression Statements**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.8
- **Java SE 17 `java.util.function`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html

Key takeaway: the **target functional interface** decides whether `void` or a value is expected; an **expression body** can discard a result when it is a statement expression; a **block body** must use the proper `return;` or `return expression;` form and satisfy the completion-path rules. Understanding these three points avoids both compilation errors and callbacks that compile yet silently discard needed results.
