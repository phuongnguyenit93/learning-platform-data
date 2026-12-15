# Lambdas in Java: Expression Bodies and Block Bodies

When writing a lambda, the part **after the `->` token** is the *lambda body*: the work executed each time the functional interface's abstract method is invoked. Java supports two forms of lambda bodies from Java 8 through modern Java versions:

1. **Expression body:** a single expression, written concisely and usually well-suited for transformations, comparisons, checks, or method invocations.
2. **Block body:** a block enclosed in `{ }`, containing statements, local variable declarations, conditionals, exception handling, and explicit `return` statements.

Both forms serve the same lambda model. Which one to choose depends on the **return contract of the functional interface** and the complexity of the behavior, not a rule that every lambda must fit on one line.

## 1. Looking at the Position and Role of the Body

General syntax:

```java
(parameters) -> expression
(parameters) -> {
    statements;
}
```

This is an **illustrative syntax pattern**, not standalone runnable code. The left side of `->` declares parameters; the right side defines behavior. A lambda needs a *target type* that is a functional interface, such as `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, or `Runnable`.

```java
Function<Integer, Integer> square = n -> n * n;
Function<Integer, Integer> squareBlock = n -> {
    int result = n * n;
    return result;
};
```

These are **illustrative snippets** that require `import java.util.function.Function;` and placement in an appropriate method or declaration site. Both have type `Function<Integer,Integer>`: taking an integer and returning its square. A lambda body does not run immediately upon assignment to a variable; it runs when `square.apply(4)` or `squareBlock.apply(4)` is called.

Several easily confused syntax details:

- `n -> n * n`: there is no `;` **inside** the expression body; the `;` at the end of the line terminates the declaration/assignment statement.
- `n -> { return n * n; }`: the `;` sits **after** `return` because `return` is a Java statement.
- One inferred parameter may be written `n -> ...` or `(n) -> ...`; multiple parameters use parentheses `(a, b) -> ...`; zero parameters use `() -> ...`.
- Parentheses around an expression like `n -> (n * n)` do not turn the expression into a block; only `{ }` creates a block body.

## 2. Expression Body: One Expression, Implicitly Returned Result

An expression body consists of **exactly one expression** after `->`. When the functional interface requires returning a value, the expression's value is used as the lambda call's result, so the `return` keyword is not written.

```java
Function<String, Integer> length = text -> text.length();
Predicate<Integer> positive = number -> number > 0;
Supplier<String> greeting = () -> "Xin chào";
BinaryOperator<Integer> sum = (left, right) -> left + right;
```

These are **illustrative snippets**; `import java.util.function.*;` is required. `length.apply("Java")` returns `4`; `positive.test(5)` is `true`; `greeting.get()` returns the string; `sum.apply(3, 4)` returns `7`. The target type specifies which result type the expression value must be compatible with.

An expression body can also invoke a `void`-returning method in a functional interface that returns `void`:

```java
Consumer<String> print = text -> System.out.println(text);
Runnable task = () -> System.out.println("Đã chạy");
```

These are **illustrative snippets**; `import java.util.function.Consumer;` is required. A subtle point: for a `void` target, the expression body can also be a *statement expression* that produces a result, such as a method call returning `boolean`; that return value is discarded. For example, `Consumer<String> append = text -> list.add(text);` can be valid if `list` is a suitable list. This capability comes from lambda compatibility rules; it does **not** mean every value-producing expression can be used for `Consumer`.

Expression bodies should be preferred when the behavior is simple and the method/expression clearly conveys intent. If intermediate variables, multiple steps, or `if` branches containing statements are needed, switch to a block body.

## 3. Block Body: Multiple Statements, Local Scope, and Explicit Return

A block body allows ordinary Java statements:

```java
Predicate<String> nonBlank = value -> {
    if (value == null) {
        return false;
    }
    String cleaned = value.trim();
    return !cleaned.isEmpty();
};
```

This is an **illustrative snippet** requiring `import java.util.function.Predicate;`. The block checks `null` first, creates an intermediate variable `cleaned`, and returns the result. Variables declared inside the block are scoped to the block; they cannot be accessed outside the lambda.

A block with just a single statement is also completely valid:

```java
Function<Integer, Integer> plusOne = n -> {
    return n + 1;
};
```

**Important rule:** In a value-returning block body, you must write `return expression;` along every execution path that can complete normally. Curly braces do **not** turn the last expression into an implicit return value. Thus, `n -> { n + 1; }` fails both for using addition as a standalone statement and for missing a `return`.

A block body is useful when:

- Multiple statements are needed to validate data, normalize it, and compute a result.
- `if`/`else` or `switch` branches produce different return paths.
- `try`/`catch` is needed to translate errors into an intentional handling rule.
- Logging or timing is needed before returning a result; however, side effects must be controlled.

Do not convert every lambda into a block just to add lines: an unusually long body may be a sign to extract a clearly named method and pass it via a method reference.

## 4. Distinguishing Value-Returning Lambdas from Void-Returning Lambdas

The **target type**, not merely code appearance, decides whether a lambda must return `void` or a value. Here is a practical rules table:

| Body kind | Value-returning functional interface | `void`-returning functional interface |
| --- | --- | --- |
| Expression | Expression must produce a compatible value, such as `n -> n + 1` | Only valid if it is a valid *statement expression*, such as `x -> System.out.println(x)` |
| Block | Every completing path must return via `return value;` | May complete normally or use `return;`, never `return value;` |
| Throw-only block | Can be compatible since no path completes normally | Can also be compatible |

Syntactically standalone examples (illustrative only; require imports and declaration context):

```java
// Returns a value: valid
Function<Integer, Integer> f1 = n -> n + 1;
Function<Integer, Integer> f2 = n -> { return n + 1; };

// Returns void: valid
Consumer<String> c1 = s -> System.out.println(s);
Consumer<String> c2 = s -> {
    System.out.println(s);
    return; // valid, though not required
};
```

With a value-returning block body, an `if` without an `else` is valid only if there is a final return path:

```java
Function<Integer, String> classify = score -> {
    if (score >= 80) {
        return "Giỏi";
    }
    return "Cần luyện tập";
};
```

The example above is an **illustrative snippet** requiring `import java.util.function.Function;`. Removing `return "Cần luyện tập";` leaves the `score < 80` path without a return value. The compiler reports an error.

According to the Java Language Specification, a **void-compatible block** only has value-less `return;` statements (if any); a **value-compatible block** must not be able to complete normally and every `return` must have an expression. A block that always throws an exception can be compatible with both; this rule is especially useful when explaining compiler errors or overloads, though intentionally throwing-only blocks should not be abused in API design.

## 5. Common Compilation Errors and Fixes

Snippets marked **INVALID** below are only for recognizing errors—do **not** put them into a compiling program.

### Error 1: Adding `return` to an Expression Body

```java
// INVALID: return is a statement, not an expression here
Function<Integer, Integer> f = n -> return n + 1;

// VALID: expression
Function<Integer, Integer> a = n -> n + 1;

// VALID: block with return
Function<Integer, Integer> b = n -> { return n + 1; };
```

### Error 2: Having Braces Without Returning a Value

```java
// INVALID: addition expression cannot stand alone as a statement;
// also fails to return an Integer
Function<Integer, Integer> f = n -> { n + 1; };

// VALID
Function<Integer, Integer> g = n -> {
    int result = n + 1;
    return result;
};
```

### Error 3: Returning a Value for a `void` Target

```java
// INVALID: Consumer.accept returns void
Consumer<String> c = s -> { return s.length(); };

// VALID: perform an action without returning a value
Consumer<String> a = s -> { System.out.println(s.length()); };

// VALID: change target to receive a result
Function<String, Integer> f = s -> s.length();
```

### Error 4: Is Every Expression Valid for `Consumer`?

```java
// INVALID: addition is not a statement expression
Consumer<Integer> c = n -> n + 1;

// VALID: use Function when a result is needed
Function<Integer, Integer> f = n -> n + 1;

// VALID: use a method/action under Consumer
Consumer<Integer> print = n -> System.out.println(n + 1);
```

A *statement expression* is a Java expression that can stand as a statement, such as a method invocation, assignment, increment/decrement, or object creation. `n + 1` is a computation expression, **not** a statement expression, so it cannot be used directly as the expression body of a `void` target.

### Error 5: Missing `return` on One Branch

```java
// INVALID: when n <= 0 the block finishes without returning a value
Function<Integer, Integer> f = n -> {
    if (n > 0) {
        return n;
    }
};

// VALID: all paths produce a result
Function<Integer, Integer> g = n -> {
    if (n > 0) {
        return n;
    }
    return 0;
};
```

Additionally, do not arbitrarily mix `return;` and `return value;` in the same block: they represent two different return contracts.

## 6. Variable Scope, `return`, and Side Effects in a Lambda Body

A block body looks syntactically like a method body, so it is crucial to understand **what it returns from**:

- `return` inside a lambda returns from that lambda invocation, **not** from the enclosing method that created the lambda.
- `this` inside a lambda refers to the same object as in the enclosing scope; a lambda does not create a new `this` like an anonymous class.
- Local variables from the outer scope used by a lambda must be `final` or *effectively final*: assigned once and never reassigned.
- Methods can be called on an object referenced by an effectively final variable, but mutating shared state must be evaluated carefully, especially when callbacks run asynchronously or in parallel Streams.
- Exceptions can be thrown inside a body, but checked exceptions must be declared in the abstract method's contract or caught/translated appropriately.

Capture example (illustrative snippet):

```java
int threshold = 10;
Predicate<Integer> isLarge = n -> n > threshold;
// threshold = 20; // if uncommented, the variable is no longer effectively final
```

Block-local variable example:

```java
Function<String, String> normalize = input -> {
    String trimmed = input.trim();
    return trimmed.toLowerCase(java.util.Locale.ROOT);
};
// trimmed exists only inside the lambda, not here
```

Distinguish application lambdas from side-effect-heavy callbacks. When a block writes data, mutates state, and computes a result all at once, it is harder to test than separating responsibilities into dedicated methods.

## 7. Complete Runnable Example: Placing Both Bodies Side by Side

The program uses an expression body to double a number, a block body to double a number using an intermediate variable, a block checking a condition, and two Consumers performing actions. It also demonstrates a `boolean`-returning method invocation validly used in a `Consumer` with its result discarded.

Save as **`LambdaBodyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;

public class LambdaBodyDemo {
    public static void main(String[] args) {
        IntUnaryOperator doubleExpression = n -> n * 2;

        IntUnaryOperator doubleBlock = n -> {
            int result = n * 2;
            return result;
        };

        Predicate<String> hasText = value -> {
            if (value == null) {
                return false;
            }
            String trimmed = value.trim();
            return !trimmed.isEmpty();
        };

        Consumer<String> showExpression =
                text -> System.out.println("expr: " + text);

        Consumer<String> showBlock = text -> {
            String cleaned = text.trim();
            System.out.println("block: " + cleaned);
        };

        List<String> tags = new ArrayList<>();
        Consumer<String> saveTag = tag -> tags.add(tag);

        System.out.println(doubleExpression.applyAsInt(5));
        System.out.println(doubleBlock.applyAsInt(6));
        System.out.println(hasText.test("  Java  "));
        System.out.println(hasText.test("   "));
        showExpression.accept("hello");
        showBlock.accept("  world  ");
        saveTag.accept("Lambda");
        System.out.println(tags);
    }
}
```

Compile and run on JDK 17 or later:

```bash
javac LambdaBodyDemo.java
java LambdaBodyDemo
```

**Standard output:**

```text
10
12
true
false
expr: hello
block: world
[Lambda]
```

Explanation:

1. `IntUnaryOperator` has `applyAsInt(int)` returning `int`, so the expression body yields `n * 2` and the block body explicitly returns `result`.
2. `Predicate<String>` has `test(String)` returning `boolean`; every path in the `hasText` block returns `true` or `false`. The `null` check prevents calling `trim()` on an absent value.
3. Both `Consumer<String>` lambdas return `void`; the expression body calls `println` while the block body uses a local variable and a print statement.
4. `List.add` returns `boolean`, yet `tag -> tags.add(tag)` still fits `Consumer` because a method invocation is a *statement expression*; the `boolean` value is ignored. `tags` is not reassigned, so it is captured by the lambda; the list contents can be mutated. In this scenario execution is sequential, so there is no thread contention.

You can replace `showExpression` with the method reference `System.out::println` if the `expr: ` prefix is not needed. Choose whichever expression makes intent clearest.

## 8. How to Decide in Real Code

| Need | Recommended Choice | Why |
| --- | --- | --- |
| Single clear operation or call | Expression body | Concise, minimal syntax |
| `null` check then computing with local variables | Block body | Explicit conditions and `return` paths |
| Only logging/writing a result | Expression body with method call, or method reference | Fits `void` target |
| Multiple result branches | Block body or extracted method | Makes all return paths visible |
| Long lambda body, deep nesting, multiple responsibilities | Extract a named method and call/pass method reference | Readable, reusable, and testable |
| Many side effects on shared state | Review processing structure and synchronization | Avoids bugs and unpredictability in parallel execution |

**Checklist when reviewing a lambda body:**

- Does the functional interface expect `void` or a result type? Is the body compatible?
- If it is an expression body, is there exactly one expression and no `return`?
- If it is a value-returning block, does every valid execution path have `return expression;`?
- If it is a `void`-returning block, does it avoid `return value;`?
- Are outer variables effectively final? Does the body unexpectedly mutate shared state?
- Is the body genuinely simple, or should it be extracted into a named method?

### Quick Practice

1. Convert `Function<Integer,Integer> increment = x -> x + 1;` to a block body, preserving behavior.
2. Write a `Predicate<String>` using a block to return `false` when the string is `null` and `true` when it starts with `"J"`.
3. Explain why `Consumer<Integer> a = n -> n * 2;` does not compile, whereas `Consumer<Integer> b = n -> System.out.println(n * 2);` is valid.
4. Explain the difference between `return` inside a lambda and `return` in the enclosing method.

Suggested solutions: Exercise 1: `x -> { return x + 1; }`. Exercise 2: `s -> { if (s == null) return false; return s.startsWith("J"); }`. Exercise 3: pure multiplication is not a statement expression; the `println` method call is a statement expression. Exercise 4: `return` only ends the execution of the lambda itself.

### Official Documentation

- [Java Language Specification, §15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27)
- [Java Language Specification, §15.27.2 Lambda Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.2)
- [Java Language Specification, §15.27.3 Type of a Lambda Expression](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.3)
- [Java SE 25, java.util.function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html)
