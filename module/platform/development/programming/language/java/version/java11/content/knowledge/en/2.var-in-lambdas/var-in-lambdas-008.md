# Capture, Effectively Final, and Lexical Scope in Lambdas (Java 11+)

**Context:** This lesson belongs to the topic `var in lambdas`. Lambdas were introduced in Java 8; Java 11 added `var` syntax for *lambda parameters* (JEP 323). Capture, `effectively final`, and lexical scope rules continue to apply in modern Java. All runnable examples below use Java 11-compatible syntax.

## 1. Three Variable Kinds to Distinguish

- **Lambda parameter**: a variable receiving an argument on each invocation, such as `n` in `(var n) -> n + 1`. The type of `n` is inferred from the *target type* (typically a functional interface).
- **Captured outer local variable**: a variable declared in the enclosing method/block and referenced in the lambda body, such as `offset` in `(var n) -> n + offset`. This kind of variable must be `final` or `effectively final`.
- **Instance/class field**: such as `this.prefix` or a `static` field. Lambdas can access fields according to normal access rules; the `effectively final` rule for captured local variables does not apply to fields themselves.

Short example:

```java
int offset = 3;
java.util.function.IntUnaryOperator add = (var n) -> n + offset;
System.out.println(add.applyAsInt(7)); // 10
```

`n` is a **lambda parameter** of type `int`; `offset` is a **captured local variable**. `var` does not create a dynamic data type: types are still checked at compile time.

## 2. What Is Capture Actually?

*Capture* (or *lexical closure*) occurs when a lambda uses the name of a variable located outside its own parameter declaration and body. A lambda may continue to be invoked after the method that created it has finished, so Java constrains the use of outer local variables with deterministic, stable rules.

For local variables of primitive types, the lambda uses the captured value. For local variables holding object references, the reference value is captured: the lambda and outer code can refer to **the same object**, rather than Java automatically creating a deep copy of that object.

### Complete Example: `CaptureDemo.java`

```java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

public class CaptureDemo {
    public static void main(String[] args) {
        int discount = 2;
        IntUnaryOperator minusDiscount = (var price) -> price - discount;
        System.out.println(minusDiscount.applyAsInt(12));

        var prefix = "ID-";
        Function<Integer, String> makeId = (var id) -> prefix + id;
        System.out.println(makeId.apply(42));

        StringBuilder builder = new StringBuilder("Java");
        Runnable appendVersion = () -> builder.append(" 11");
        appendVersion.run();
        System.out.println(builder);

        BiFunction<String, String, String> join =
                (final var a, final var b) -> a + ":" + b;
        System.out.println(join.apply("A", "B"));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 CaptureDemo.java
java CaptureDemo
```

Exact output:

```text
10
ID-42
Java 11
A:B
```

Explanation:

1. `discount` and `prefix` are never reassigned after initialization, so both are *effectively final* and legally captured.
2. `builder` is also *effectively final*: this variable still points to the same `StringBuilder`. Calling `append` **mutates the object's state**, rather than reassigning the `builder` variable. Replacing it with `builder = new StringBuilder(...)` would violate the capture rule.
3. `price`, `id`, `a`, and `b` are lambda parameters, not variables captured from the `main` method.
4. `final var a` and `final var b` are valid syntax on lambda parameters since Java 11; `final` prevents reassigning those parameters inside the lambda.

## 3. `final` and `effectively final`

- **Explicit `final`:** the author declares `final int base = 10;`; the variable can be assigned only once under Java's rules.
- **`effectively final`:** `final` is not written, yet in the code the variable is never reassigned after its initial valid assignment and is never incremented/decremented with `++` or `--`. Adding `final` to the declaration of an *effectively final* variable will not make a valid program invalid.
- **Definite assignment:** the variable must also be definitely assigned a value before being used inside the lambda.

Valid example (placed inside a method):

```java
int base;
base = 10; // First and only assignment
java.util.function.IntUnaryOperator addBase = (var n) -> n + base;
System.out.println(addBase.applyAsInt(5)); // 15
```

There is no need to mechanically put `final` on every captured variable. However, if a variable represents a business constant, an explicit `final` declaration helps readers understand the intent.

### Two Common Compile Errors

**Error 1 — modifying the variable before or after creating the lambda.** The following snippet illustrates an error and **does not compile**:

```java
int bonus = 5;
java.util.function.IntUnaryOperator addBonus = (var n) -> n + bonus;
bonus++; // bonus is no longer effectively final
```

Even when `bonus++` appears **after** the line creating the lambda, the compiler examines the entire relevant scope to determine whether it is *effectively final*. A lambda does not automatically snapshot an old version while the local variable continues to be reassigned.

**Error 2 — reassigning the variable inside the lambda.** The following snippet also **does not compile**:

```java
int total = 0;
Runnable update = () -> total++; // total is an outer local variable
```

Preferred approaches: pass values as parameters, return a new result, or use aggregation operations such as `map`/`reduce` when processing collections. If shared mutable state is truly needed, choose a state-holding object with appropriate synchronization rules; see Section 8.

**Note regarding `var`:** a `var` local variable declaration must have an initializer for type inference, so `var base;` is invalid. This differs from `int base; base = 10;` above.

## 4. Lexical Scope of Lambdas

A lambda uses the name scope of the location where it is written. It **does not create a new `this`/`super`** the way an anonymous class can:

- Inside an instance method, `this` within a lambda refers to the enclosing class's object.
- A lambda sees locals/parameters/fields within valid access scope at its declaration site, subject to the capture requirement for outer locals/parameters.
- Parameters and local variables declared inside a lambda exist only within their own scope; those names cannot be used outside the lambda.
- A lambda cannot redeclare the name of a local variable or parameter from an enclosing method scope while that name is still in scope. There is no separate naming layer that allows shadowing outer locals.

### Complete Example: `LexicalScopeDemo.java`

```java
import java.util.function.Function;

public class LexicalScopeDemo {
    private String prefix = "old-";

    void demonstrate() {
        String suffix = "!";
        Function<Integer, String> render =
                (var value) -> this.prefix + value + suffix;

        System.out.println(render.apply(7));
        this.prefix = "new-";
        System.out.println(render.apply(7));
    }

    public static void main(String[] args) {
        new LexicalScopeDemo().demonstrate();
    }
}
```

```bash
javac --release 11 LexicalScopeDemo.java
java LexicalScopeDemo
```

```text
old-7!
new-7!
```

`suffix` is a captured local, so it keeps the value `"!"`; `this.prefix` is a field read when the lambda runs and can change over time. `this` here is the `LexicalScopeDemo` instance itself. Inside a `static` method, there is no instance `this` to use.

Example that **does not compile** due to colliding with an outer local name:

```java
int count = 10;
java.util.function.IntUnaryOperator f = (var count) -> count + 1;
// Lambda parameter cannot redeclare outer local count
```

Conversely, if the class has a field named `count`, a lambda parameter also named `count` can shadow that **field**; `this.count` can be used to refer explicitly to the instance field. Distinguish the naming rules for locals/parameters from those for fields.

## 5. What Does `var` in Lambda Parameters Do in Java 11?

Java 11 allows the following forms once the target functional interface is known:

```java
java.util.function.IntUnaryOperator a = n -> n + 1;
java.util.function.IntUnaryOperator b = (var n) -> n + 1;
java.util.function.IntUnaryOperator c = (int n) -> n + 1;
```

All three have the same `int` parameter type and the same result. `var` here only adjusts parameter declaration syntax and allows adding annotations/modifiers; it **does not change** capture rules, variable lifetimes, or the lambda's return type.

Syntax rules to remember:

| Syntax | Result | Why |
| --- | --- | --- |
| `n -> n + 1` | Valid | Single implicitly typed parameter, parentheses optional |
| `(var n) -> n + 1` | Valid | Using `var` requires parentheses |
| `(var a, var b) -> a + b` | Valid with matching target type | Both parameters use `var` |
| `(var a, b) -> a + b` | Error | Do not mix `var` with untyped parameters |
| `(var a, int b) -> a + b` | Error | Do not mix `var` with explicit types |
| `var n -> n + 1` | Error | Missing parentheses around `var n` |

The snippets in the table are illustrative lambda **expressions**; to compile, place them in a compatible functional interface context. For example, `BiFunction<Integer, Integer, Integer> sum = (var a, var b) -> a + b;` is a valid declaration.

`var` **does not provide a target type on its own** for the lambda. Therefore, the following declaration is **invalid**:

```java
var function = (var n) -> n + 1; // No target type to infer the lambda
```

Use a functional interface, such as `IntUnaryOperator function = (var n) -> n + 1;`. This is the same type-checking principle used for method references and lambdas in modern Java.

### Annotations on `var` Parameters

A practical benefit of JEP 323 is allowing annotations or `final` on lambda parameters while still inferring types. The standalone example below creates a marker annotation and applies it to two parameters.

**`AnnotatedVarDemo.java`**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.function.BiFunction;

@Target(ElementType.PARAMETER)
@interface Marked {}

public class AnnotatedVarDemo {
    public static void main(String[] args) {
        BiFunction<String, String, String> join =
                (@Marked var left, @Marked var right) -> left + ":" + right;
        System.out.println(join.apply("L", "R"));
    }
}
```

```bash
javac --release 11 AnnotatedVarDemo.java
java AnnotatedVarDemo
```

```text
L:R
```

`@Marked` in the example is merely metadata/a marker. Java does not automatically run business checks or `null` constraints just because an annotation is placed on a parameter; specific effects depend on the annotation and the tool/framework using it.

## 6. Capture Inside Loops

A standard `for` loop control variable is incremented/decremented across iterations, so it is not *effectively final*:

```java
for (int i = 0; i < 3; i++) {
    // tasks.add(() -> System.out.println(i)); // Compile error
}
```

The common approach is creating a local copy for **each** iteration. A variable in an enhanced `for` loop is also treated as a separate variable per iteration, so it can be captured if not reassigned.

### Complete Example: `LoopCaptureDemo.java`

```java
import java.util.ArrayList;
import java.util.List;

public class LoopCaptureDemo {
    public static void main(String[] args) {
        List<Runnable> tasks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            var snapshot = i;
            tasks.add(() -> System.out.println(snapshot));
        }

        for (var label : List.of("A", "B")) {
            tasks.add(() -> System.out.println(label));
        }

        tasks.forEach(Runnable::run);
    }
}
```

```bash
javac --release 11 LoopCaptureDemo.java
java LoopCaptureDemo
```

```text
0
1
2
A
B
```

`snapshot` is recreated on each iteration, assigned only one value per turn, and then captured. The `label` variable of the enhanced `for` loop is also a distinct variable per iteration. `var` in those two declarations is **local variable** type inference (Java 10+), whereas `var` in a lambda parameter list is a Java 11 feature.

## 7. When a Lambda Parameter Is Reassigned

The capture rule **does not forbid every assignment inside a lambda body**. This example is valid because `input` is the lambda's own parameter and is not captured by a nested lambda/class inside:

```java
java.util.function.UnaryOperator<String> trim = (var input) -> {
    input = input.trim();
    return input;
};
System.out.println(trim.apply("  Java  ")); // Java
```

However, writing `(var input) -> input.trim()` is usually clearer. If declared `(final var input)`, reassigning `input` becomes a compile error. If a *nested* lambda captures parameter `input`, that parameter must in turn be `final` or *effectively final*, just like method parameters captured from outside.

## 8. Capture and Mutable Data: Pay Attention to Safety

`effectively final` protects **the local variable binding**; it is not synonymous with **immutable objects** or **multithreaded safety**.

Compilable example:

```java
int[] counter = {0};
Runnable increment = () -> counter[0]++;
increment.run();
System.out.println(counter[0]); // 1
```

Here `counter` is never pointed to another array, yet element `counter[0]` is modified. Do not treat the single-element array trick as a standard way to work around *effectively final*: it easily causes hard-to-track side effects, especially if the lambda runs concurrently across multiple threads.

- If only a computed result is needed, prefer a lambda that accepts inputs and **returns a value** rather than mutating an outer variable.
- If a counter shared across threads is genuinely needed, `AtomicInteger` can be used alongside proper synchronization design; `AtomicInteger` only guarantees the atomic operations provided by its API, and does not automatically make complex logic thread-safe.
- Being able to mutate fields does not guarantee other threads see changes immediately. *Happens-before* rules, `volatile`, or synchronization mechanisms may still be required.

## 9. Quick Self-Check Procedure

When reading a lambda, go in order:

1. **Identify the target type.** Which functional interface determines parameter types and the return type? If using `var`, do all parameters declare `var` and have parentheses?
2. **Classify each name.** Is it a lambda parameter, an outer local/parameter, or a field? Is there a duplicate declaration in lexical scope?
3. **Check outer locals.** Is each captured variable *definitely assigned* and `final`/*effectively final*? Are there any assignments, `++`, or `--` anywhere in the relevant scope?
4. **Check object state.** Is the lambda reading a stable value, mutating a referenced object, or accessing a field that can change over time? If multiple threads use it, are memory safety and synchronization handled?

### Practice Scenarios

**A.** `int x = 4; IntUnaryOperator f = (var n) -> n + x;` then add `x = 5;` on the next line. Is it valid?

**B.** `StringBuilder b = new StringBuilder("a"); Runnable r = () -> b.append("b");`. Is it valid?

**C.** `BiFunction<Integer, Integer, Integer> f = (var x, Integer y) -> x + y;`. Is it valid?

**Answers:** A **no**: `x` loses *effectively final* status even though the assignment comes after the lambda. B **yes**: `b` is not reassigned, only the object's state mutates (with a single thread in the example). C **no**: Java forbids mixing `var` with explicit types in the same lambda parameter list.

## 10. Core Takeaways

- `var` on **lambda parameters** is syntax supported since Java 11; parameter types are determined by the functional interface, not dynamic typing.
- **Outer** locals/parameters captured by a lambda must be `final` or *effectively final*, and must be definitely assigned before use.
- `final` on a reference variable does not make the object it points to immutable.
- Lambdas follow **lexical scope**, use `this` of the enclosing class, and cannot shadow an enclosing local/parameter using a parameter with the same name.
- Fields and mutable objects can change, so side effects and concurrent access require explicit design.
- `var` syntax must be consistent across the entire parameter list; annotations/`final` are key use cases of JEP 323.

## Official References

- [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323).
- [Java Language Specification §4.12.4 — `final` and `effectively final`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.4).
- [Java Language Specification §6.4 — Shadowing, and §6.5.6.1 — captured variable names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html).
- [Java Language Specification §15.27 — Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27).