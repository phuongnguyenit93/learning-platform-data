# Ambiguous Overloads with Multiple Functional Interfaces in Java

## 1. The Problem: One Lambda, Multiple Apparently Valid Target Types

Java supports **overloading**: multiple methods with the same name but different parameter type lists. Java also lets you represent behavior using **lambda expressions** and **method references**, compatible with a *functional interface* having exactly one functional abstract method (SAM). Combining these two features is very convenient, yet sometimes the compiler cannot decide which overload to invoke.

For example, consider two differently named contracts that both accept a `String` and return `boolean`:

~~~java
@FunctionalInterface
interface NameRule {
    boolean test(String name);
}

@FunctionalInterface
interface NameCheck {
    boolean check(String name);
}
~~~

And two overloads:

~~~java
static void evaluate(NameRule rule) { /* ... */ }
static void evaluate(NameCheck check) { /* ... */ }
~~~

The call below is **code intentionally designed not to compile**:

~~~java
evaluate(name -> name.length() >= 4);
// Error: the call evaluate(...) is ambiguous between the two overloads.
~~~

It is not that a lambda "has no type"; the issue is that a lambda gets its **target type** from context. Both `NameRule` and `NameCheck` have descriptors compatible with `(String) -> boolean`, so both overloads are valid candidates. Because they are two unrelated interfaces with no inheritance relationship, the compiler lacks a basis to choose a single method.

**Core takeaway of this lesson:** when multiple overloads accept functional interfaces, distinguish (1) **target-type compatibility** of each lambda/method reference, (2) **most-specific method selection rules**, and (3) **techniques to clarify caller intent**. Do not think Java "always picks the overload declared first" or "picks the interface name that looks closer to the lambda body".

Overloading with lambdas/method references has been present since Java 8 and still applies in Java 17+ and modern Java versions.

## 2. Reviewing the Lambda Target Typing Mechanism

A lambda in Java is usually a *poly expression*: the context in which the lambda appears determines the target functional type to check against. Example:

~~~java
java.util.function.Predicate<String> nonBlank =
        text -> text != null && !text.isBlank();

java.util.function.Function<String, Integer> length =
        text -> text.length();
~~~

With `Predicate<String>`, the compiler knows `text` has type `String`, and the body must match the `boolean` result type. With `Function<String,Integer>`, the compiler knows the input is `String` and the result must fit `Integer`; `text.length()` returns `int`, which can then be boxed into `Integer`.

`String.isBlank()` has been available since Java 11; programs using this API need a matching JDK. The target typing principle for lambdas itself is by no means an obsolete feature.

### A Lambda Is Not an Object with a "Default Interface Type"

There is no single default interface for the lambda `x -> x > 0`. Depending on context, it can target `Predicate<Integer>`, `IntPredicate`, or a custom interface with a compatible descriptor. The compiler does not choose based on variable names like `valid`, `check`, or `filter`, nor on business intent written in comments.

A lambda must be placed in a context that supplies a target type, such as a variable declaration, method call argument, cast expression, or a `return` statement with a known type.

### What Does a SAM Descriptor Mean?

For `Predicate<String>`, the descriptor is `(String) -> boolean`; for `Function<String,Integer>`, the descriptor is `(String) -> Integer` after generic type substitution. The two custom interfaces `NameRule` and `NameCheck` have different method names, yet both describe behavior mapping one `String` to `boolean`.

A single lambda **can be compatible with multiple descriptors**. This property is precisely what creates the conditions for ambiguous overloads.

## 3. Three Phases to Picture When Reading Overload Errors

You do not need to memorize the entire Java specification to handle most cases. You can reason through three questions:

1. **Which overloads share the same name and accept the right number of arguments?** Identify the candidate set. Inherited methods, generic variants, and varargs are considered when applicable.
2. **Is the lambda/method reference compatible with each functional interface parameter?** Consider SAM parameter count, inferred or explicitly written parameter types, body shape (value-returning vs. void), return type, checked exceptions, and target-type information.
3. **Is there a single most-specific overload under Java's rules?** Subtyping relationships and specificity rules for functional expressions can break ties. If multiple viable candidates remain without a unique winner, compilation fails due to an **ambiguous method call**.

This is a learning model, not a replacement for the JLS specification. Do not conclude "same parameter count and both take lambdas means ambiguous" — there are many cases where the compiler can pick one via parameter types, body shape, or interface relationships.

### Ambiguity Errors Are Compile-Time Errors

A call like `evaluate(s -> s.isEmpty())` when both `NameRule` and `NameCheck` are compatible is rejected **before the program ever runs**. It is not a runtime branch that varies with data. Running the same binary on another machine will not cause a different overload to be picked, because a binary only exists after successful compilation.

## 4. Complete Java Example 1: Two SAMs with the Same Signature and Three Ways to Resolve Ambiguity

Create the file **AmbiguousSamDemo.java**:

~~~java
public class AmbiguousSamDemo {

    @FunctionalInterface
    interface NameRule {
        boolean test(String name);
    }

    @FunctionalInterface
    interface NameCheck {
        boolean check(String name);
    }

    static String evaluate(NameRule rule) {
        return "rule=" + rule.test("Java");
    }

    static String evaluate(NameCheck check) {
        return "check=" + check.check("Java");
    }

    public static void main(String[] args) {
        // evaluate(s -> s.length() >= 4);
        // The line above is intentionally commented out because it is ambiguous.

        NameRule longEnough = s -> s.length() >= 4;
        NameCheck startsWithJ = s -> s.startsWith("J");

        System.out.println(evaluate(longEnough));
        System.out.println(evaluate(startsWithJ));

        System.out.println(evaluate(
                (NameRule) (s -> s.endsWith("a"))
        ));

        System.out.println(evaluate(
                (NameCheck) (s -> s.isBlank())
        ));
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac AmbiguousSamDemo.java
java AmbiguousSamDemo
~~~

Expected exact output:

~~~text
rule=true
check=true
rule=true
check=false
~~~

Explanation:

- `evaluate(longEnough)` selects the overload taking `NameRule` because **the variable already has type `NameRule`**.
- `evaluate(startsWithJ)` selects the overload taking `NameCheck`.
- The cast `(NameRule) (s -> ...)` provides an explicit target type and removes confusion.
- `"Java".isBlank()` is `false`, producing `check=false`; here the `String.isBlank()` API requires Java 11+.

### Valid Fixes

**Option A — Declare an explicitly typed variable**:

~~~java
NameRule rule = name -> name.length() >= 4;
evaluate(rule);
~~~

**Option B — Cast the lambda at the call site**:

~~~java
evaluate((NameRule) (name -> name.length() >= 4));
~~~

**Option C — Rename the API** if the two overloads actually have distinct business meanings, such as `evaluateRule(...)` and `evaluateCheck(...)`. This is usually the best option for public APIs where callers frequently pass lambdas.

Do not add arbitrary casts just to force the compiler to accept code without understanding which overload fits the contract.

## 5. `Supplier<T>` and `Callable<T>`: Different Checked Exceptions, Yet Lambdas Remain Ambiguous

Two standard interfaces:

~~~java
java.util.function.Supplier<String> supplier = () -> "hello";
java.util.concurrent.Callable<String> callable = () -> "hello";
~~~

Both have a SAM **taking no parameters and returning `String`** (after generic substitution). The main difference is that `Callable.call()` declares `throws Exception`, whereas `Supplier.get()` declares no checked exceptions.

Suppose we overload:

~~~java
static String fetch(Supplier<String> supplier) { /* ... */ }
static String fetch(Callable<String> callable) throws Exception { /* ... */ }
~~~

The following call, when both overloads exist, can be ambiguous:

~~~java
fetch(() -> "hello"); // Intentionally does not compile: ambiguous.
~~~

Because the lambda body throws no checked exceptions, it is **compatible with both** functional interfaces. The compiler does not prefer `Supplier` for being shorter, nor does it prefer `Callable` for having `throws`.

### Complete Java Example 2: Resolving via Target Type

Create the file **SupplierCallableOverloadDemo.java**:

~~~java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

public class SupplierCallableOverloadDemo {

    static String fetch(Supplier<String> supplier) {
        return "supplier:" + supplier.get();
    }

    static String fetch(Callable<String> callable) throws Exception {
        return "callable:" + callable.call();
    }

    public static void main(String[] args) throws Exception {
        // fetch(() -> "data"); // ambiguous: does not compile.

        Supplier<String> supplier = () -> "data";
        Callable<String> callable = () -> "data";

        System.out.println(fetch(supplier));
        System.out.println(fetch(callable));

        System.out.println(fetch((Supplier<String>) () -> "x"));
        System.out.println(fetch((Callable<String>) () -> "y"));
    }
}
~~~

Run commands:

~~~bash
javac SupplierCallableOverloadDemo.java
java SupplierCallableOverloadDemo
~~~

Stdout:

~~~text
supplier:data
callable:data
supplier:x
callable:y
~~~

**Distinguish the exception policy:** `main` declaring `throws Exception` is required by the `Callable` overload; it has no effect on selecting an overload for `fetch(() -> "data")`. With `Supplier`, a lambda cannot let an unhandled checked exception escape `get()`. With `Callable`, a lambda may throw/propagate matching checked exceptions; this is a contract difference to consider when designing APIs.

**Practical design:** if an API provides both `Supplier` and `Callable` variants, use two names indicating whether checked exceptions are allowed, or expect callers to pass an explicitly typed variable. Do not pressure users into casting every lambda.

## 6. Lambda Body Shape Can Eliminate Overloads

Not every overload involving functional interfaces is ambiguous. For a zero-parameter lambda, the body is classified by whether it is **compatible with a `void`-returning function** or **returns a value**.

Consider two overloads:

~~~java
static void perform(Runnable runnable) { /* ... */ }
static void perform(java.util.function.Supplier<String> supplier) {
    /* ... */
}
~~~

The following call picks `Runnable`:

~~~java
perform(() -> {
    System.out.println("running");
});
~~~

This block body completes normally without returning a value; it matches `void run()`, **not** `String get()`.

The following call picks `Supplier<String>`:

~~~java
perform(() -> "result");
~~~

The expression `"result"` is a **String literal**, not a *statement expression* allowed as a standalone Java statement. Therefore, this lambda returns a value suitable for `Supplier<String>` and is incompatible with `Runnable`.

### However, an Expression Body Can Be Both Void-Compatible and Value-Compatible

A **method invocation expression** such as `doSomething()` is allowed to stand alone as a statement in Java, even when it returns a value. The lambda:

~~~java
() -> computeText()
~~~

can be compatible with a SAM returning `void` (ignoring the result) **or** a SAM returning `String` (keeping the result), provided `computeText()` returns `String` and other parameter types match. When overloads include both `Runnable` and `Supplier<String>`, this can cause ambiguity.

To make intent explicit:

~~~java
perform(() -> {
    computeText(); // Void-compatible form: result is discarded
});
~~~

Or:

~~~java
perform(() -> {
    return computeText(); // Value-compatible form: returns String
});
~~~

The two examples using `perform` and `computeText` are **illustrative snippets**; the methods must be defined before running. This distinction is crucial: **"the inner called method has a return type" does not automatically guarantee overload selection picks the value-returning interface**.

### Rules for Block Lambdas

- `(x) -> { doWork(x); }` is void-compatible if the block can complete normally and has no `return value;`.
- `(x) -> { return transform(x); }` is value-compatible if every necessary path returns a compatible result.
- A block using `return;` without a value is only compatible with a `void` SAM in appropriate cases.
- In concise expressions, `x -> x.length()` is a method invocation expression; it can be adapted to discard the value when the SAM expects `void`, depending on the specific overload.

The compiler checks syntax and type compatibility; it does not "guess" the business purpose of the call.

## 7. Complete Java Example 3: Selecting Overloads by Lambda Shape

Create the file **LambdaBodyShapeDemo.java**:

~~~java
import java.util.function.Supplier;

public class LambdaBodyShapeDemo {

    static void perform(Runnable action) {
        System.out.print("runnable:");
        action.run();
    }

    static void perform(Supplier<String> supplier) {
        System.out.println("supplier:" + supplier.get());
    }

    static String compute() {
        return "value";
    }

    public static void main(String[] args) {
        perform(() -> {
            System.out.println("done");
        });

        perform(() -> "literal");

        perform(() -> {
            compute();
        });

        perform(() -> {
            return compute();
        });

        // perform(() -> compute());
        // The line above is commented out to avoid an ambiguous overload.
    }
}
~~~

Compile/run JDK 17+:

~~~bash
javac LambdaBodyShapeDemo.java
java LambdaBodyShapeDemo
~~~

Stdout:

~~~text
runnable:done
supplier:literal
runnable:supplier:value
~~~

**Explanation to read carefully:** The program actually makes **four** calls to `perform`: two `Runnable` calls and two `Supplier` calls. Because `perform(Runnable)` uses `System.out.print` before `action.run()`, `perform(() -> { compute(); })` only prints `runnable:` **without a newline**; immediately afterward, the fourth call's `Supplier` overload prints `supplier:value` on the same line. Hence stdout has the three lines shown above.

For easy tracing in production systems, avoid logging without newlines like in this example; here it highlights that stdout reflects the actual print statements, not the number of calls.

**Note on the ambiguous comment:** `() -> compute()` is an expression lambda with a method invocation, suitable for either discarding or using the returned `String`, which prevents the two overloads from yielding a unique best candidate.

## 8. Method References Also Depend on Target Types

Method references such as `String::trim`, `String::length`, or `Integer::parseInt` do not carry a single functional interface type in advance. When assigning:

~~~java
java.util.function.Function<String, String> trimmed =
        String::trim;
~~~

the compiler uses descriptor `(String) -> String` to interpret `String` as the receiver and `trim()` as returning `String`.

A method reference can also sometimes match multiple functional interfaces. For example, `String::trim` can fit a `Consumer<String>` whose SAM returns `void` (the `trim()` result is discarded), as well as `Function<String,String>` whose SAM returns `String`. Thus, an overload accepting two unrelated interfaces can be ambiguous if the method reference is passed directly.

~~~java
// Two hypothetical overloads:
static void handle(java.util.function.Consumer<String> action) { /*...*/ }
static void handle(java.util.function.Function<String,String> map) { /*...*/ }

// Can be ambiguous:
handle(String::trim);
~~~

This is an illustrative snippet, not a standalone program.

### How to Disambiguate a Method Reference

~~~java
java.util.function.Consumer<String> sideEffect = String::trim;
java.util.function.Function<String,String> transform = String::trim;

handle(sideEffect);
handle(transform);
~~~

**Pay attention to semantics:** Using `String::trim` as a `Consumer<String>` executes the trim and discards the resulting `String`; since `String` is immutable, it **does not modify the original string**. Most real normalization tasks should pick `Function<String,String>` and use the result, rather than using `Consumer` as if it were an "in-place mutation".

### Internal Method Reference Overloads Also Need Resolution

A type can declare multiple methods with the same name. For example, `Integer.valueOf` has overloads taking `String` and `int`. When assigning:

~~~java
java.util.function.Function<String,Integer> fromText =
        Integer::valueOf;
java.util.function.IntFunction<Integer> fromInt =
        Integer::valueOf;
~~~

The target type guides the compiler to the `valueOf` overload matching the parameter. When target type information is insufficient, a method reference can make an outer overloaded call ambiguous or inapplicable. Do not assume every method reference is completely resolved before the compiler examines the surrounding context.

## 9. Non-Ambiguous Cases: One Type Is a Subtype of the Other

For example, `UnaryOperator<T>` **extends** `Function<T,T>`; the two interfaces have an inheritance relationship. With matching signatures:

~~~java
static void process(java.util.function.Function<String,String> f) {
    /* ... */
}

static void process(java.util.function.UnaryOperator<String> f) {
    /* ... */
}
~~~

Because `UnaryOperator<String>` is a subtype of `Function<String,String>`, the overload accepting `UnaryOperator<String>` can be considered more specific when both apply. Do not assert that "having two functional interfaces is always ambiguous".

This is an illustrative snippet, not advice to create nearly identical overloads. Two parent/child overloads can still be hard to read, especially when extending the API later with more signatures or generics.

**Principle:** a subtyping relationship can provide precedence under overload selection rules. When two interfaces are unrelated and both compatible, the compiler typically lacks a unique choice.

### A Lambda Compatible with Only One Interface

Suppose we have:

~~~java
static void select(java.util.function.Predicate<String> rule) { /*...*/ }
static void select(java.util.function.Function<String,Integer> mapper) {
    /*...*/
}
~~~

The lambda `s -> s.isEmpty()` returns `boolean`, not `Integer`, so it is incompatible with `Function<String,Integer>` (in this context). The `Predicate<String>` overload is the compatible choice.

The lambda `s -> s.length()` returns `int`, which can be boxed into `Integer`, and does not fit `boolean`; therefore `Function<String,Integer>` is selected.

This example proves that **two overloads taking functional interfaces do not necessarily cause an ambiguity error**. Selection is determined by signatures and type convertibility, not because the compiler favors `Predicate` or `Function`.

## 10. Can Explicit Lambda Parameter Types Solve It?

Sometimes **yes**, sometimes **no**. Example overloads:

~~~java
@FunctionalInterface
interface TextConsumer {
    void accept(String s);
}

@FunctionalInterface
interface NumberConsumer {
    void accept(Integer n);
}

static void inspect(TextConsumer c) { /*...*/ }
static void inspect(NumberConsumer c) { /*...*/ }
~~~

When writing:

~~~java
inspect((String s) -> {
    System.out.println(s.length());
});
~~~

The explicit `String s` declaration eliminates the candidate taking `Integer`. This can resolve the overload. However, for `NameRule` and `NameCheck` in section 1, **both SAMs take `String`**, so writing:

~~~java
evaluate((String s) -> s.length() >= 4);
~~~

still cannot distinguish the two overloads. You need a cast to a **specific interface**, assignment to an explicitly typed variable, or an API rename.

### Should You Always Write Parameter Types in Lambdas?

No. Java infers types well when context is clear. Explicit types are beneficial when readability needs improvement or when distinguishing overloads with different parameter types. They **are not a substitute** for resolving interfaces that share the exact same functional descriptor.

Since Java 11, `var` syntax in lambda parameters is supported, e.g., `(var s) -> s.length()`, yet `var` does not turn an ambiguous overload call into an unambiguous one if both target types remain valid. In Java 8, `var` syntax in lambda parameters does not exist; the Java 17 examples here avoid `var` to prevent unnecessary constraints.

## 11. Avoid Confusing "Ambiguous Overload" with "Same Erasure"

Not every signature differing in generic type arguments forms two valid overloads.

Example **intentionally designed not to compile**:

~~~java
static void filter(java.util.function.Predicate<String> a) { }
static void filter(java.util.function.Predicate<Integer> b) { }
~~~

Both methods share the same name and the same parameter **erasure**, which is `Predicate`. Java forbids declaring both due to a **name clash** after type erasure. This is an overload declaration error, **not** an error choosing between two overloads at a lambda call site.

To distinguish a predicate for `String` from a predicate for `Integer`, you can:

- Rename the methods, such as `filterNames`, `filterNumbers`.
- Create a single generic method if the contract is genuinely unified.
- Add a parameter clearly identifying the type/contract when a single shared API is really needed, while avoiding verbose design.

**Specifically:** `Function<String,String>` and `Function<Integer,Integer>` also share the same erased type `Function`. Do not use different generic type arguments to "get around" Java's overloading rules.

### Overloading Only by Return Type Is Illegal

Two methods differing only in **return type** with the same name and parameter list cannot coexist:

~~~java
// Intentionally DOES NOT compile:
static String parse(String text) { return text; }
static Integer parse(String text) { return text.length(); }
~~~

The return type is not enough to define two distinct method signatures. Do not try to resolve overload ambiguity merely by changing the return types of two overloads.

## 12. Return-Type Preference and Cases Requiring Caution

Java's "most specific" rules include special cases for functional interface return types, primitive/reference types, and lambdas or method references. Therefore:

- You cannot conclude ambiguity solely from two interfaces **having no subtype relationship**.
- You cannot assert the compiler chooses an overload merely because one method returns `int` while the other returns `Integer`.
- You cannot predict a complex lambda call just by looking at functional interface names in isolation.
- When generic overloads, combined overloaded expressions, overloaded method references, or boxing/unboxing conversions are involved, test with the target JDK's compiler using a minimal example.

If analyzing a tricky case, build a small class keeping only the **two overloads**, the exact failing lambda/method reference, and the project's Java version, then compile it. The compiler gives more accurate diagnostics than guessing rules by intuition from a few simple examples.

**Do not use raw casts to bypass errors:** for instance, `(Predicate) lambda` erases generic information and can trigger unchecked warnings or runtime risk. Cast to a concrete **parameterized functional interface** when needed.

## 13. Safe Disambiguation: Choosing the Right Technique for the Context

| Situation | Preferred technique | Why |
| --- | --- | --- |
| Two unrelated SAMs with the same descriptor | Assign an interface-typed variable or cast the lambda | Supplies target type directly |
| An API you own has two very similar overloads | Rename the methods | Readable call sites, less casting burden |
| Two SAMs with different parameter types | Write explicit lambda parameter types if that selects one | Eliminates incompatible overloads |
| One `void` SAM, one value-returning SAM | Choose an appropriate void or value-returning block | Clarifies callback shape |
| Checked exceptions are needed | Design a checked-exception interface or choose `Callable` explicitly | Accurate error contract |
| Method reference matches multiple target types | Assign a typed variable before passing | Avoids overload guessing |
| Two overloads differ only in generic arguments with the same erasure | Rename or redesign the API | Invalid overload declaration |
| Many overloads constantly force callers to cast | Review the API instead of adding casts | Optimizes long-term usability |

### When Is a Cast Useful?

A cast is a local, transparent solution for a single call site:

~~~java
runTask((java.util.concurrent.Callable<String>) () -> "ok");
~~~

The snippet above assumes `runTask` has an overload accepting `Callable<String>`. It explicitly states the desire for the `Callable` contract. However, casting does not make the lambda body safe on its own, does not handle exceptions for the caller, and does not ensure the interface fits the business meaning.

### When Is a Typed Variable Better?

If the callback is used in multiple places or needs separate testing:

~~~java
java.util.function.Supplier<String> createMessage =
        () -> "hello";
String message = createMessage.get();
~~~

A named variable helps both human readers and the compiler understand the choice. For a single call, a cast can be concise; for complex public APIs, meaningful method names are usually better than both.

## 14. Checked Exceptions, `null`, and Edge Cases

### 14.1. Checked Exceptions Should Not Be Hidden by Overloads

`Runnable.run()` declares no checked exceptions, nor does `Supplier.get()`; `Callable.call()` declares `throws Exception`. A lambda containing an I/O operation that throws `IOException` may require a contract allowing checked exceptions or must handle the error inside the lambda.

Do not turn a lambda performing a fallible operation into a `Supplier` just to "reduce compiler errors" and then swallow `IOException` to return a dummy value. Define clearly what the API does on failure: propagate the exception, return a result type containing the error, retry per policy, or halt execution.

### 14.2. A `null` Argument Can Also Cause Overload Ambiguity

If two overloads both take unrelated interface reference types:

~~~java
static void evaluate(NameRule rule) { /*...*/ }
static void evaluate(NameCheck check) { /*...*/ }
~~~

Then:

~~~java
evaluate(null); // Ambiguous: null can convert to either reference type.
~~~

Casting `evaluate((NameRule) null)` lets the compiler pick an overload, yet if the method calls `rule.test(...)` it will **still throw NPE at runtime**. Casting resolves signature selection; it does **not** make `null` a valid callback.

If the API does not accept a null callback, check with `Objects.requireNonNull` at the boundary and document the contract clearly.

### 14.3. Methods with the Same Name but Different Parameter Counts

With `evaluate(NameRule)` and `evaluate(NameRule,String)`, a one-argument call is normally not ambiguous by parameter count. The overload scope is narrowed before examining the SAM type; do not blame every lambda error on "having two functional interfaces".

### 14.4. Constructor Method References

`ArrayList::new` can target `Supplier<ArrayList<T>>` (no-arg constructor) or `IntFunction<ArrayList<T>>` (constructor taking `int` capacity). Because the SAM types have different parameter counts, some overloads can be distinguished by how many parameters the callback requires.

When constructors are overloaded across multiple input types, method reference resolution still depends on the target type and can be complex. When clarity is needed, use a typed variable or a lambda with explicitly declared parameters.

## 15. Complete Java Example 4: Redesigning an API So Callers Don't Have to Cast

Sometimes the best solution is not fixing the lambda, but **naming methods by contract**.

Create the file **NamedCallbackApiDemo.java**:

~~~java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

public class NamedCallbackApiDemo {

    static String getUnchecked(Supplier<String> supplier) {
        return "unchecked:" + supplier.get();
    }

    static String getChecked(Callable<String> callable) throws Exception {
        return "checked:" + callable.call();
    }

    @FunctionalInterface
    interface TextValidator {
        boolean valid(String value);
    }

    static boolean validateText(
            String input, TextValidator validator) {
        return validator.valid(input);
    }

    static String transformText(
            String input, java.util.function.Function<String,String> mapper) {
        return mapper.apply(input);
    }

    public static void main(String[] args) throws Exception {
        System.out.println(getUnchecked(() -> "A"));
        System.out.println(getChecked(() -> "B"));

        System.out.println(
                validateText("Java", s -> s.length() >= 4)
        );
        System.out.println(
                transformText(" java ", String::trim)
        );
    }
}
~~~

Compile/run:

~~~bash
javac NamedCallbackApiDemo.java
java NamedCallbackApiDemo
~~~

Stdout:

~~~text
unchecked:A
checked:B
true
java
~~~

The names `getUnchecked` and `getChecked` are merely illustrative names for **different checked-exception contracts**, not a guarantee that running `Supplier` cannot encounter unchecked exceptions. `getUnchecked` can still throw `RuntimeException` or `Error` depending on the callback.

Separating `validateText` and `transformText` reflects two distinct behaviors: returning a validation check result versus producing new data. When method names are meaningful, client code rarely has to rely on cast tricks to pick the right overload.

## 16. Debugging Sequence for "reference to ... is ambiguous"

When the IDE or `javac` reports ambiguity with a lambda/method reference, proceed step by step:

1. **Record the exact call site** causing the error, including the lambda expression, method reference, and all other arguments.
2. **Find all candidate overloads** of the method name (in the same class, superclasses, and related places) and check arity, generics/varargs.
3. **Determine the target functional descriptor** of each candidate (parameter count, parameter types, return type, checked exceptions).
4. **Mark candidates compatible** with the expression. Remember that a method invocation expression can be both void-compatible and value-compatible.
5. **Check subtyping relationships and specificity**; do not assume two different interfaces are automatically ambiguous.
6. **Assign the lambda/method reference to a variable typed** as the desired overload, or cast explicitly and check the compiler.
7. **Run behavioral tests**, especially if the two overloads have different logic or exception rules.
8. **Review the API design**, especially public APIs forcing users to cast too often.
9. **Test with the target JDK**, without using syntax/API features newer than the project's version unless explicitly noted.

An example diagnostic typically looks something like:

~~~text
reference to evaluate is ambiguous
both method evaluate(NameRule) and method evaluate(NameCheck) match
~~~

This is an **illustrative message format**, with no guarantee of identical wording across JDKs or IDEs.

## 17. Common Mistakes and How to Avoid Them

| Misconception | Why it is wrong | Fix |
| --- | --- | --- |
| "Two functional interfaces with the same descriptor will be chosen by Java based on name." | SAM names do not create overload priority | Assign variable/cast or change API |
| "A lambda has a fixed type as soon as it is written." | Lambdas depend on target typing | Check context and overload signatures |
| "Having two functional interfaces is definitely ambiguous." | Compiler also checks compatibility and most-specific rules | Inspect each candidate |
| "`Supplier` always beats `Callable` because it has no throws." | Checked-exception declarations do not create priority by themselves | Choose contract explicitly |
| "`() -> methodReturningString()` can only be a Supplier." | A method invocation expression can be void-compatible | Use a block or typed variable |
| "`(String s) -> ...` always resolves ambiguity." | Does not help when both SAMs accept `String` | Cast to the interface |
| "`Predicate<String>` and `Predicate<Integer>` are two valid overloads." | Same erased signature | Rename or use a generic method |
| "Changing only the return type of an overload is enough." | Cannot overload by return type alone | Change parameters or name |
| "Casting a lambda also handles null/exceptions." | Casting only selects target type | Handle runtime contract separately |
| "Method references do not need target types." | Method references are also poly expressions | Supply a clear functional interface |
| "Compiler picks overloads by declaration order in the file." | Declaration order grants no priority | Rely on overload rules |
| "Different interfaces are always equivalent contracts." | Names/exceptions/business semantics can differ | Pick the right API by responsibility |

## 18. Practice Exercises

**Exercise 1 — Two equivalent SAMs.** Create interfaces `PositiveRule` and `PositiveCheck`, both with SAM `boolean ... (int n)`. Write two overloads `test(...)` and call `test(n -> n > 0)`. Predict the compile error, then solve it with a typed variable and with a cast. Explain why renaming the abstract method in the interface **does not** help choose an overload.

**Exercise 2 — `Supplier` and `Callable`.** Write two overloads taking `Supplier<Integer>` and `Callable<Integer>`. Test `() -> 42` and solve using a typed variable. Create a lambda with a checked `IOException` and consider which contract allows propagating the error to the caller. Do not turn an I/O error into `0` unless required.

**Exercise 3 — Lambda body shape.** With overloads `perform(Runnable)` and `perform(Supplier<String>)`, try in turn: `() -> "abc"`, `() -> System.out.println("x")`, `() -> compute()` when `compute()` returns `String`, `() -> { compute(); }`, `() -> { return compute(); }`. Classify void/value compatibility and identify which case can be ambiguous.

**Exercise 4 — Explicit parameter types.** Create two SAMs with parameters `String` and `Integer`. Write `(String s) -> System.out.println(s)` and explain which candidate remains compatible. Then change both SAMs to take `String` and check whether explicit parameter types can still distinguish them.

**Exercise 5 — Name clash.** Try declaring both `filter(Predicate<String>)` and `filter(Predicate<Integer>)`. Read the compiler error about erasure, then design a solution using a single generic method or different method names.

**Exercise 6 — Caller-friendly API.** You own a library with `onSuccess(Consumer<String>)` and `onSuccess(Function<String,String>)`. Analyze actual intent, propose names `observeSuccess` for side-effect callbacks and `mapSuccess` for transformations; verify whether the original overloads force users to cast method references.

**Exercise 7 — Most specific.** Compare `Function<String,String>` with its subtype `UnaryOperator<String>`. Explain why inheritance makes this different from the `Supplier<String>` and `Callable<String>` pair. Write and compile a minimal example to verify which overload is chosen.

## 19. Code Review Checklist

- Do methods with the same name have **functional interface parameters** with identical or nearly identical descriptors?
- Is it possible a lambda/method reference has more than one compatible target type?
- Do these interfaces have a subtyping relationship, or are they completely unrelated?
- Is the lambda body a method invocation that could be compatible with both `void` and value-return?
- Can a typed variable or parameterized interface cast be used without obscuring intent?
- Is this being confused with an erasure clash or return-type-only overloading?
- Have checked exceptions been factored into API design and proper error handling?
- Should the public API be renamed so callers do not need complex type reasoning?
- Do tests cover the behavior of the selected overload?
- Is the target JDK clear, and are all syntax/API features used still supported today?

## 20. Summary

- **Ambiguous overloads with multiple functional interfaces** occur when a lambda or method reference matches multiple signatures and the compiler cannot identify a unique most-specific overload.
- **Target typing** is the key: the same lambda can be analyzed against different SAM descriptors, and the interface name or abstract method name is not an overload selection criterion.
- Two unrelated SAMs with the same descriptor easily cause ambiguity; `Supplier<T>` and `Callable<T>` are a practical example. However, the compiler can disambiguate when body shape, parameter/return types, or subtyping relationships are clear enough.
- Local fixes are a **typed variable**, a **cast to a specific interface**, or **explicit lambda parameter types** when they actually eliminate candidates. The long-term fix for awkward APIs is **distinct method names** aligned with contracts.
- Always distinguish **ambiguous invocation** errors from **name clashes caused by type erasure**; never hide checked exceptions, `null`, or business intent merely to make code compile.
