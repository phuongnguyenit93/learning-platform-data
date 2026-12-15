# Return Value When `Optional.orElseThrow()` Has Data

**Topic:** `Optional.orElseThrow` — Java 10 and later.

When an `Optional<T>` **has a value**, calling `orElseThrow()` returns **the contained value of type `T` itself**—it does not throw an exception, does not return another `Optional<T>`, does not substitute a default value, and does not create a copy of the object. This is the core behavior of the **no-parameter** overload added in **Java 10** and still used in modern Java.

This lesson progresses from the return rule, type inference, and object reference examples to comparisons with the `Supplier` overload, `map/flatMap/filter` pipeline handling, and common points of confusion with `orElse`, `orElseGet`, or `get`. All standalone programs below have been verified against Java 10 source compatibility using `javac --release 10`.

## 1. Exact Contract of `orElseThrow()`

The `java.util.Optional<T>` class describes the presence or absence of a **non-`null` value**. For the no-parameter overload:

~~~java
public T orElseThrow()
~~~

The rule is:

| State of `Optional<T>` | Result of `orElseThrow()` |
| --- | --- |
| Has value (*present*) | Returns the present value, with static type `T` |
| Empty (*empty*) | Throws `java.util.NoSuchElementException` |

Two shortest lines:

~~~java
String name = Optional.of("Java").orElseThrow(); // receives "Java"
String missing = Optional.<String>empty().orElseThrow(); // throws NoSuchElementException
~~~

These are **illustrative lines inside a method**, assuming `java.util.Optional` is imported. The second line does **not** assign `null` to `missing`: the exception occurs before the assignment completes.

**The returned value is `T`, not `Optional<T>`.** Therefore:

~~~java
Optional<String> wrapped = Optional.of("Java");
String unwrapped = wrapped.orElseThrow(); // valid
// Optional<String> wrong = wrapped.orElseThrow(); // compile-time error
~~~

The value does not need to be cast from an ambiguous `Object` type. The generic `T` of `Optional<T>` tells the compiler the return type: `Optional<String>` returns `String`, `Optional<Integer>` returns `Integer`, `Optional<List<String>>` returns `List<String>`.

`orElseThrow()` only **extracts the already-present value**; it performs no transformation or other business validation on that value. If you want to normalize or validate it, add steps before unwrapping, such as `map` and `filter`.

## 2. Return Value and Type Inference with `var`

With Java 10+, `var` infers the type of a **local variable** from its initializer expression. Since `orElseThrow()` returns `T`, the following code has equivalent static types:

~~~java
Optional<String> label = Optional.of("Java");

String explicit = label.orElseThrow();
var inferred = label.orElseThrow(); // inferred has type String
~~~

You can call `String` methods immediately afterward:

~~~java
int length = label.orElseThrow().length(); // length = 4
~~~

When type `T` is a different class, the result has that corresponding type:

~~~java
Integer boxed = Optional.of(42).orElseThrow(); // Integer
int count = Optional.of(42).orElseThrow();     // unboxing Integer -> int
~~~

In the `int count` example, `orElseThrow()` returns `Integer`; **autounboxing** converts it to `int` for assignment. `orElseThrow()` does not change the generic type into a primitive by itself.

If a method has return type `Optional<User>`, then `optionalUser.orElseThrow()` yields a `User`. It does **not** automatically invoke getters, convert to a string, or return a value inside a field of `User`. Any desired transformation must be stated explicitly.

## 3. Complete Program 1 — Receiving the Exact Value When Data Is Present

Save as file **`PresentOptionalDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public class PresentOptionalDemo {
    static Optional<String> findLabel(int id) {
        return id == 7 ? Optional.of("Java") : Optional.empty();
    }

    public static void main(String[] args) {
        Optional<String> found = findLabel(7);
        String label = found.orElseThrow();
        System.out.println("label=" + label);
        System.out.println("length=" + found.orElseThrow().length());
        System.out.println("present=" + found.isPresent());

        var original = new ArrayList<>(List.of("alpha"));
        Optional<List<String>> wrapped = Optional.of(original);
        List<String> unwrapped = wrapped.orElseThrow();
        System.out.println("same-reference=" + (original == unwrapped));
        unwrapped.add("beta");
        System.out.println("original-list=" + original);

        int count = Optional.of(42).orElseThrow();
        System.out.println("count=" + count);
    }
}
~~~

Compile and run with a modern JDK supporting `--release 10`:

~~~bash
javac --release 10 PresentOptionalDemo.java
java PresentOptionalDemo
~~~

**Exact stdout:**

~~~text
label=Java
length=4
present=true
same-reference=true
original-list=[alpha, beta]
count=42
~~~

Observations:

1. `findLabel(7)` returns `Optional.of("Java")`, so `orElseThrow()` returns `"Java"`.
2. `found.orElseThrow().length()` works because the returned value has type `String`. The line `present=true` confirms data presence, though you do not need to call `isPresent()` before `orElseThrow()` when you already accept the "throw if missing" rule.
3. `wrapped` holds a reference to `original`, a mutable `ArrayList`. `unwrapped` is **the exact same list object**, shown by `same-reference=true`.
4. Calling `unwrapped.add("beta")` causes the original list to contain `beta` as well. `Optional` does not deep-copy or make objects immutable.
5. `Optional.of(42).orElseThrow()` returns an `Integer`; assigning to `int` uses autounboxing.

A distinction to keep in mind: **do not rely on the object identity of `Optional` instances themselves as a contract** (it is a value-based class). However, retrieving the contained reference via `orElseThrow()` is standard; the `original == unwrapped` check illustrates that **the contained value is the same reference**, not the identity of the `Optional` wrapper.

## 4. When Data Is Present, the `Supplier` Overload Also Returns the Exact Value

In addition to the no-parameter overload, `Optional` has:

~~~java
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

This overload has existed since before Java 10 and lets you construct a **custom exception when empty**. On the **present branch**, however, it still returns the **present value `T`**.

~~~java
Optional<String> result = Optional.of("ready");
String text = result.orElseThrow(
        () -> new IllegalStateException("missing")); // text = "ready"
~~~

This is an illustrative snippet inside a method. More importantly: when `result` has data, **`exceptionSupplier` is not called**. The reason is that no exception needs to be created to be thrown.

This distinction matters if the Supplier constructs an exception with an expensive message/stack trace or side effects. We pass a Supplier so the exception object is created only when the Optional is empty:

~~~java
// CORRECT: the lambda only creates the exception when Optional is empty
result.orElseThrow(() -> new IllegalStateException("missing"));
~~~

The line above **is the proper lazy usage**: the lambda body executes only when `Optional` is empty. Creating the **lambda expression** itself does not instantiate the `IllegalStateException` inside it.

For readable code, constructor references are often used:

~~~java
String text = result.orElseThrow(IllegalStateException::new);
~~~

`IllegalStateException::new` is invoked only when data is missing. In both forms, when `result` contains `"ready"`, `"ready"` is returned and no error is thrown.

### Complete Program 2 — Verifying the Supplier Does Not Run When Present

Save **`ExceptionSupplierDemo.java`**:

~~~java
import java.util.NoSuchElementException;
import java.util.Optional;

public class ExceptionSupplierDemo {
    private static int calls;

    static IllegalStateException createError() {
        calls++;
        return new IllegalStateException("not-found");
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("ready");

        System.out.println("no-arg-present=" + present.orElseThrow());
        System.out.println("supplier-present=" +
                present.orElseThrow(ExceptionSupplierDemo::createError));
        System.out.println("calls-after-present=" + calls);

        try {
            Optional.<String>empty()
                    .orElseThrow(ExceptionSupplierDemo::createError);
        } catch (IllegalStateException expected) {
            System.out.println("supplier-empty=" + expected.getMessage());
        }

        System.out.println("calls-after-empty=" + calls);

        try {
            Optional.<String>empty().orElseThrow();
        } catch (NoSuchElementException expected) {
            System.out.println("no-arg-empty=" +
                    expected.getClass().getSimpleName());
        }
    }
}
~~~

Commands:

~~~bash
javac --release 10 ExceptionSupplierDemo.java
java ExceptionSupplierDemo
~~~

**Exact stdout:**

~~~text
no-arg-present=ready
supplier-present=ready
calls-after-present=0
supplier-empty=not-found
calls-after-empty=1
no-arg-empty=NoSuchElementException
~~~

Meaning:

- Both overloads return `"ready"` when present.
- `createError()` does not run when present; therefore the counter stays at 0.
- When empty, the Supplier overload invokes `createError()` once and throws `IllegalStateException("not-found")`.
- When empty, the **no-parameter** overload throws `NoSuchElementException`.
- The two overloads **differ in the empty branch**, not in the return value when data is present.

In business code, prefer the Supplier overload when you want to explain the failure with an appropriate domain exception, such as `new IllegalArgumentException("Unknown id")` or `new IllegalStateException("Missing configuration")`. If you simply want a "result must exist" rule without a custom message, the no-parameter overload is usually more concise.

## 5. `orElseThrow()` Always Retrieves the Value at the End State of the Pipeline

Key point: `orElseThrow()` reads only **the value of the Optional receiving the call**, meaning the result **after `map`, `flatMap`, or `filter` steps**. It does not recover the original value if the pipeline transformed or emptied the data.

Example:

~~~java
String normalized = Optional.of("  java  ")
        .map(String::trim)
        .map(String::toUpperCase)
        .orElseThrow();
~~~

Here the initial value is `"  java  "`, but the returned result is **`"JAVA"`** because it was transformed before unwrapping. Only when the final Optional holds a value does `orElseThrow()` return it.

- `map` applies the transformation when present and produces an `Optional` carrying the new value. If the mapper returns `null`, `Optional.map` yields **empty**.
- `filter` keeps the value if the predicate is true; if false, it returns `Optional.empty()`. Thus an initially present Optional can still become empty.
- `flatMap` is used when the mapper **already returns an Optional**, avoiding `Optional<Optional<T>>`; `orElseThrow()` then unwraps the result.
- When an Optional is already empty, normal transformation steps do not synthesize a new value; `orElseThrow()` will throw unless the pipeline has an appropriate fallback step earlier.

### Complete Program 3 — Returning a Transformed Value

Save **`OptionalPipelineDemo.java`**:

~~~java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;

public class OptionalPipelineDemo {
    static Optional<String> lookupAlias(String id) {
        return "7".equals(id) ? Optional.of("member") : Optional.empty();
    }

    public static void main(String[] args) {
        Map<String, String> labels = new HashMap<>();
        labels.put("7", "  alice  ");

        String normalized = Optional.ofNullable(labels.get("7"))
                .map(String::trim)
                .filter(text -> !text.isEmpty())
                .map(text -> text.toUpperCase(Locale.ROOT))
                .orElseThrow();
        System.out.println("normalized=" + normalized);

        String alias = Optional.of("7")
                .flatMap(OptionalPipelineDemo::lookupAlias)
                .orElseThrow();
        System.out.println("alias=" + alias);

        var missing = Optional.ofNullable(labels.get("404"));
        System.out.println("missing-present=" + missing.isPresent());
        System.out.println("missing-fallback=" + missing.orElse("guest"));

        try {
            Optional.of(" ")
                    .map(String::trim)
                    .filter(text -> !text.isEmpty())
                    .orElseThrow();
        } catch (NoSuchElementException expected) {
            System.out.println("blank=" + expected.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 OptionalPipelineDemo.java
java OptionalPipelineDemo
~~~

**Exact stdout:**

~~~text
normalized=ALICE
alias=member
missing-present=false
missing-fallback=guest
blank=NoSuchElementException
~~~

Explanation:

1. `Map.get("7")` returns a string with whitespace. `Optional.ofNullable(...)` creates a present Optional; `trim`, `filter`, and `toUpperCase` normalize it to `"ALICE"`. `orElseThrow()` returns the **new normalized value**.
2. `flatMap(OptionalPipelineDemo::lookupAlias)` turns the `Optional<String>` ID into an `Optional<String>` alias. Because it has a value, `orElseThrow()` returns `"member"`.
3. Key `"404"` is absent so `Map.get` returns null; `Optional.ofNullable` turns it into empty. `isPresent()` is false, while `orElse("guest")` supplies the default value.
4. A whitespace-only string becomes `""`, which `filter` removes. By the time execution reaches `orElseThrow()`, the Optional is empty, so `NoSuchElementException` is thrown.

**Practical takeaway:** "Initially having data" is not enough to guarantee data remains at the end of a pipeline. If `filter` is a mandatory validation step, throwing an exception at the end is often a way to signal "condition not satisfied."

## 6. Comparing Terminal Methods of `Optional`

| Method | When Present | When Empty | Key Point |
| --- | --- | --- | --- |
| `orElseThrow()` (Java 10+) | Returns value `T` | Throws `NoSuchElementException` | Clear "required to exist" intent |
| `orElseThrow(exceptionSupplier)` | Returns value `T`, **does not call supplier** | Calls Supplier and throws created exception | Use when custom message/exception type is needed |
| `get()` | Returns value `T` | Throws `NoSuchElementException` | Still exists, though Javadoc recommends preferring `orElseThrow()` for clarity |
| `orElse(defaultValue)` | Returns value `T` | Returns `defaultValue` | Argument expression is **evaluated before the call**, even when present |
| `orElseGet(supplier)` | Returns value `T`, does not call supplier | Calls Supplier to obtain fallback | Use when creating fallback is expensive or needs to be lazy |
| `ifPresent(consumer)` | Calls consumer with value | Does nothing | Returns `void`, not used to assign a `T` result |
| `ifPresentOrElse(action, emptyAction)` (Java 9+) | Calls action with value | Calls emptyAction | Returns `void`, suited for action-based two-branch handling |
| `or(supplier)` (Java 9+) | Returns a present `Optional<T>` | Obtains an `Optional<T>` from supplier | Does **not** unwrap to `T` |

Pattern when **data must exist**:

~~~java
User user = findUser(id).orElseThrow(
        () -> new IllegalArgumentException("Unknown user id"));
~~~

This is an **illustrative application snippet**, assuming `findUser` returns `Optional<User>`, and `id` and `User` exist. When the user is found, the call returns the `User` object itself from the Optional; no exception is created by the lambda. When not found, a contextual error is thrown.

Pattern when **absence of data is normal**:

~~~java
String displayName = optionalName.orElse("Guest");
~~~

This is a snippet inside a method, assuming `optionalName` has type `Optional<String>`. If a name exists, `displayName` equals the real name; otherwise, it receives `"Guest"` instead of throwing an exception.

Do not choose `orElseThrow()` for every Optional: sometimes the empty state is valid and should be handled via a fallback, `ifPresent`, or passing the `Optional` onward to another layer.

## 7. `orElseThrow` Does Not Call the Supplier When Present; `orElse` Differs

An important difference when writing programs is **argument evaluation**:

~~~java
Optional<String> existing = Optional.of("actual");

String a = existing.orElse(expensiveFallback());
String b = existing.orElseGet(() -> expensiveFallback());
String c = existing.orElseThrow(() -> new IllegalStateException());
~~~

This is an **illustrative snippet**, where `expensiveFallback()` is a hypothetical application method. With `existing` holding data:

- `a`, `b`, and `c` all evaluate to `"actual"`.
- However, **`expensiveFallback()` in `orElse(expensiveFallback())` is still invoked**, because Java evaluates method argument expressions before calling `orElse`.
- `orElseGet` calls the Supplier only when empty; `orElseThrow(exceptionSupplier)` likewise calls its Supplier only when empty.
- `orElseThrow()` has no parameters, so there is no fallback or exception supplier to evaluate.

### Complete Program 4 — Verifying Fallback Evaluation

Save **`FallbackEvaluationDemo.java`**:

~~~java
import java.util.Optional;

public class FallbackEvaluationDemo {
    private static int fallbackCalls;

    static String loadFallback() {
        fallbackCalls++;
        return "default";
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("actual");

        System.out.println("orElse=" + present.orElse(loadFallback()));
        System.out.println("calls-after-orElse=" + fallbackCalls);

        System.out.println("orElseGet=" + present.orElseGet(
                FallbackEvaluationDemo::loadFallback));
        System.out.println("calls-after-orElseGet=" + fallbackCalls);

        System.out.println("orElseThrow=" + present.orElseThrow());
        System.out.println("calls-after-orElseThrow=" + fallbackCalls);

        System.out.println("empty-orElseGet=" + Optional.<String>empty()
                .orElseGet(FallbackEvaluationDemo::loadFallback));
        System.out.println("calls-after-empty=" + fallbackCalls);
    }
}
~~~

Run:

~~~bash
javac --release 10 FallbackEvaluationDemo.java
java FallbackEvaluationDemo
~~~

Stdout:

~~~text
orElse=actual
calls-after-orElse=1
orElseGet=actual
calls-after-orElseGet=1
orElseThrow=actual
calls-after-orElseThrow=1
empty-orElseGet=default
calls-after-empty=2
~~~

The output shows that `orElse` invoked `loadFallback()` **even though the Optional had data**, whereas `orElseGet` and `orElseThrow` did not invoke the fallback in that case. `orElseThrow()` simply returns the existing value without computing anything for the empty branch.

**Note:** Do not intentionally rely on exception or fallback creation having side effects as part of business control flow; the counter example is purely for observing evaluation rules.

## 8. What Happens When Data Is Missing?

This topic focuses on the **present branch**, but understanding the empty branch prevents mistakenly inferring that `orElseThrow()` always returns a value.

Ways to create an Optional:

~~~java
Optional<String> a = Optional.of("hello");         // has data
Optional<String> b = Optional.ofNullable("hello"); // has data
Optional<String> c = Optional.ofNullable(null);    // empty
Optional<String> d = Optional.empty();             // empty
~~~

These lines are illustrative inside a method with `Optional` imported.

- `Optional.of(value)` requires `value` to be non-null; `Optional.of(null)` throws `NullPointerException` **upon creation**, without waiting for `orElseThrow()`.
- `Optional.ofNullable(value)` creates a present Optional if `value` is non-null, or empty if null.
- `Optional.empty()` always represents absence.
- `Optional<T>` does not represent a "present but contains `null`" state; when present, the value is non-null.
- `orElseThrow()` on an empty Optional throws `NoSuchElementException`; it does not return null, an empty string, or another `Optional.empty()`.

### Do Not Infer Post-Call State from the Initial Source

~~~java
var value = Optional.of("ok")
        .filter(s -> s.length() > 10)
        .orElseThrow(); // throws NoSuchElementException
~~~

Even though `Optional.of("ok")` initially had data, `filter` returns empty because the condition is false. Hence the final call still throws an exception.

If you need a domain error instead of the default `NoSuchElementException`, use the Supplier overload:

~~~java
var value = Optional.of("ok")
        .filter(s -> s.length() > 10)
        .orElseThrow(() -> new IllegalArgumentException("Too short"));
~~~

These are snippets inside a method. Neither can return a value on the empty branch; the second overload simply changes the exception type and message.

## 9. Writing Clear APIs Using `orElseThrow`

### When a Result Must Exist by Contract

~~~java
static String requiredSetting(Map<String, String> settings, String key) {
    return Optional.ofNullable(settings.get(key))
            .orElseThrow(() -> new IllegalStateException(
                    "Missing setting: " + key));
}
~~~

This is a **method declaration**; `Optional` and `Map` must be imported. When a value is present, the method returns that exact `String`. When absent, the error message including the key aids diagnosis.

There is no need to write:

~~~java
// Longer, introduces redundant branching:
if (maybeValue.isPresent()) {
    return maybeValue.get();
}
throw new NoSuchElementException();
~~~

This is an illustrative snippet; `maybeValue` is assumed to have type `Optional<T>` and the enclosing method returns `T`. If the intent is simply "return if present, otherwise throw", `return maybeValue.orElseThrow();` expresses it more directly. `get()` has not been removed from Java, but current API documentation recommends `orElseThrow()` for this clear intent.

### When You Want to Keep Working with `Optional`

If a method should not enforce a mandatory-data requirement, keep returning `Optional<T>`:

~~~java
Optional<String> maybe = findLabel(7);
maybe.ifPresent(System.out::println);
~~~

This is an illustrative snippet assuming `findLabel` is available as in section 3. If a fallback might be desired later, letting the caller decide is more flexible than throwing from the infrastructure layer when empty is still a normal state.

### When You Need to Transform Before Unwrapping

~~~java
String result = findLabel(7)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .orElseThrow();
~~~

The call returns **the final validated value**, not necessarily identical character-for-character to the initial value. This pattern fits when you have a processing pipeline where each step represents a clear condition.

## 10. Common Mistakes

| Misconception / Error | Reality | How to Avoid |
| --- | --- | --- |
| "`orElseThrow()` always throws an exception because `Throw` is in the name." | When present, it **returns the exact value `T`** without throwing | Read the present/empty contract of the API |
| "The result of `orElseThrow()` is `Optional<T>`." | The result is `T` | Assign to type `T` or use `var` for inference |
| "`orElseThrow()` extracts a copy." | It returns a reference to the contained value object | Make a separate defensive copy if the object is mutable |
| "If data existed initially, it will definitely still exist after `filter`." | `filter` can produce an empty Optional | Check the end state of the pipeline before unwrapping |
| "If `map` returns null, `orElseThrow()` returns null." | `Optional.map` turns a null result into empty | Avoid null-returning mappers or handle empty |
| "On the present branch, `exceptionSupplier` still runs to prepare a fallback error." | Supplier does not run when data is present | Use a lazy Supplier; do not pre-instantiate the exception |
| "`orElse(expensive())` only runs `expensive` when empty." | The argument expression is evaluated before the call | Use `orElseGet` when a lazy fallback is needed |
| "`Optional.of(null).orElseThrow()` will throw `NoSuchElementException`." | `Optional.of(null)` throws `NullPointerException` upon creation | Use `ofNullable` when the input may be null |
| "`get()` has been removed from Java." | `get()` still exists, though docs advise `orElseThrow()` for clarity | Prefer `orElseThrow()` when empty must throw |
| "`Optional.isEmpty()` works in Java 10." | `isEmpty()` was added in Java 11 | With `--release 10`, use `isPresent()` or handle Optional directly |

**A special note on mutable references:** `Optional.of(mutableObject).orElseThrow()` returns the original object. If the caller mutates that object, the state observed through other references can change as well. `Optional` models the presence or absence of data—**it is not an immutability or thread-safety mechanism**.

## 11. Code Review Checklist

When reviewing an `optional.orElseThrow()` call, ask yourself:

1. **Can the Optional be empty?** If that is a common state, is a default exception appropriate?
2. **What is the generic type `T`?** The return type is `T`, not Optional or some guessed type.
3. **Does the pipeline have `map`/`filter`/`flatMap`?** These steps can transform or empty the result.
4. **Is the value immutable or mutable?** If mutable, is receiving code accidentally mutating shared state?
5. **Is a custom exception type needed?** If so, use the `orElseThrow(exceptionSupplier)` overload.
6. **Does the exception supplier or fallback do expensive work?** `orElseThrow`'s Supplier does not run when present; `orElse(expensiveFallback())` still evaluates its argument.
7. **Could the source data be null?** `Optional.ofNullable` is better than `Optional.of` if null is a valid input state.
8. **What is the project's Java target level?** The no-parameter overload is from Java 10; `isEmpty` is from Java 11, so do not put it in Java 10 code.

There is no need to call `isPresent()` before `orElseThrow()` just to "be safer" once you have decided missing data is an error and should throw. If missing data can occur normally, use an empty-handling option like `orElse`, `orElseGet`, or keep the `Optional`.

## 12. Self-Check Questions

1. What type and value does `Optional.of("Java").orElseThrow()` return?
2. Given `Optional<Integer> n = Optional.of(42);`, does `n.orElseThrow()` return `Optional<Integer>`, `Integer`, or `int`?
3. When `Optional` has data, does `orElseThrow(() -> new IllegalStateException())` invoke the lambda?
4. With `Optional.empty().orElseThrow()`, which exception is thrown?
5. How does `Optional.ofNullable(null).orElseThrow()` differ from `Optional.of(null).orElseThrow()` in **timing and exception type**?
6. What string does `Optional.of("  a  ").map(String::trim).orElseThrow()` return?
7. Does `Optional.of("a").filter(s -> s.length() > 3).orElseThrow()` return `"a"`?
8. If `Optional<List<String>>` contains an `ArrayList`, does `orElseThrow()` create a new ArrayList automatically?
9. When an Optional is present, why can `orElse(expensiveFallback())` still incur cost while `orElseGet(() -> expensiveFallback())` does not?
10. Is `get()` deprecated/removed in modern Java, and what does the documentation recommend?

**Answers:** (1) returns `String` with value `"Java"`; (2) returns `Integer`, which may be unboxed when assigned to `int`; (3) no, the supplier runs only when empty; (4) `NoSuchElementException`; (5) `ofNullable(null)` creates an empty Optional and then `orElseThrow` throws `NoSuchElementException`, whereas `of(null)` throws `NullPointerException` immediately upon creation; (6) `"a"`; (7) no, `filter` returns empty so it throws; (8) no, the value is the same referenced object; (9) Java evaluates the `orElse` argument before the call, whereas `orElseGet` invokes the supplier conditionally; (10) `get()` still exists, and the Javadoc advises preferring `orElseThrow()` to express intent clearly.

## 13. Official Java Documentation Still Applicable Today

- **Oracle Javadoc — `Optional<T>` (Java SE 26):** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html
- **Oracle Javadoc — `Optional<T>` (Java SE 10, introducing `orElseThrow()` in Java 10):** https://docs.oracle.com/javase/10/docs/api/java/util/Optional.html
- **Oracle Javadoc — `NoSuchElementException`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/NoSuchElementException.html
- **Oracle Javadoc — `Supplier<T>`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html
- **JEP 286 — Local-Variable Type Inference (Java 10, relevant to `var` examples):** https://openjdk.org/jeps/286

**Conclusion:** When `Optional<T>` **has data**, `orElseThrow()` returns **the exact `T` value present in the Optional**; it does not throw, does not create a copy, and does not apply a fallback. The `Supplier` overload returns the same value **without invoking the Supplier** when present. Only when the Optional is **empty** does the call take the exception branch—`NoSuchElementException` for the no-parameter overload, or the exception created by the Supplier in the parameterized overload.