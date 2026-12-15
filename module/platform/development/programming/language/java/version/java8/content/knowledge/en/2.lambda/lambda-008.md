# Capturing `final` or `effectively final` Variables in Java Lambdas

## 1. What Is Capture and Why Understand It?

When a lambda uses a variable declared in an enclosing scope rather than receiving it through its own parameter list, that is called **variable capture**. This mechanism lets you pass behavior while carrying along the necessary context.

Example:

~~~java
int minimumScore = 70;
java.util.function.IntPredicate isPassed =
        score -> score >= minimumScore;
~~~

The lambda takes parameter `score`, while also using `minimumScore` declared outside. `minimumScore` is a **captured local variable**; `score` is a **lambda parameter**, not a captured variable.

Capture is very helpful when building callbacks, filters, transformers, deferred tasks, or functions that return other functions. However, Java enforces an important rule: **a local variable or method parameter captured by a lambda must be `final` or `effectively final`.** This rule has existed since Java 8 and continues to apply in modern Java releases.

This requirement applies to **local variables**, including locals declared inside a method or block, and parameters. It **does not prevent a lambda from reading or writing object fields or static fields**. Nor does it mean every captured object is immutable.

## 2. Distinguishing `final` and `effectively final`

| Concept | Condition | Example |
| --- | --- | --- |
| `final` | Has the `final` keyword; the variable cannot be assigned a new value after valid initialization. | `final int limit = 70;` |
| `effectively final` | Not declared `final`, yet in practice never reassigned after its initial assignment. | `int limit = 70;` with no reassignment of `limit` |
| Not effectively final | Reassigned or incremented/decremented in the same scope, even if the reassignment occurs after the lambda. | `limit = 80;`, `limit++;` |

Valid example:

~~~java
final int fixedMinimum = 70;
int currentMinimum = 60;

java.util.function.IntPredicate first =
        score -> score >= fixedMinimum;
java.util.function.IntPredicate second =
        score -> score >= currentMinimum;
~~~

`currentMinimum` is still captured despite lacking the `final` keyword, because it is **effectively final**. The compiler analyzes assignments within the variable's scope to verify this rule.

Example **intentionally failing to compile**:

~~~java
int minimum = 70;
java.util.function.IntPredicate passed = score -> score >= minimum;
minimum = 80; // Compilation error: minimum is no longer effectively final
~~~

You cannot argue that "the lambda was created before changing the variable" to allow the snippet above: the effectively final requirement applies across the **entire local variable**. Likewise, `minimum++`, `minimum += 10`, or reassigning a captured parameter violates the condition.

Under Java's **definite assignment** rules, a local variable can be declared first and assigned once before being used in a lambda. For instance:

~~~java
int threshold;
threshold = 70; // Initial single assignment
java.util.function.IntPredicate eligible = value -> value >= threshold;
~~~

The snippet above is valid. The key is that the variable definitely has a value when used and is never reassigned. The `final` keyword states intent explicitly; `effectively final` reduces syntactic boilerplate while enforcing the same constraint for capture.

### Method Parameters Must Also Be Effectively Final

A method returning a lambda:

~~~java
static java.util.function.IntPredicate greaterThan(int limit) {
    return value -> value > limit;
}
~~~

`limit` is a parameter of `greaterThan` and is captured. After `greaterThan` returns, the callback can still use the `limit` value from the call that created it. If `greaterThan`'s body contains `limit++` or `limit = ...`, the capture becomes invalid.

## 3. Complete Runnable Example: Filtering Data and Returning a Capturing Lambda

Create the file **CaptureBasicsDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class CaptureBasicsDemo {
    static final class Student {
        private final String name;
        private final int score;

        Student(String name, int score) {
            this.name = name;
            this.score = score;
        }

        String getName() {
            return name;
        }

        int getScore() {
            return score;
        }
    }

    static Predicate<Student> passingAtLeast(int threshold) {
        return student -> student.getScore() >= threshold;
    }

    public static void main(String[] args) {
        int minimumScore = 70; // effectively final
        final String label = "Pass: "; // explicitly final

        List<Student> students = Arrays.asList(
                new Student("An", 85),
                new Student("Binh", 60),
                new Student("Chi", 70)
        );

        List<String> passed = students.stream()
                .filter(student -> student.getScore() >= minimumScore)
                .map(student -> label + student.getName())
                .collect(Collectors.toList());

        System.out.println(passed);

        Predicate<Student> higherThreshold = passingAtLeast(80);
        System.out.println(
                higherThreshold.test(new Student("Dung", 82))
        );
    }
}
~~~

Compile and run with JDK 17+; all features used in the example have been available since Java 8:

~~~bash
javac CaptureBasicsDemo.java
java CaptureBasicsDemo
~~~

Output:

~~~text
[Pass: An, Pass: Chi]
true
~~~

Detailed analysis:

1. `minimumScore` is used inside the lambda passed to `filter`; it is never reassigned, so it is effectively final. `label` is used inside the lambda passed to `map`; it is explicitly declared `final`.
2. Both lambdas accept their own parameter `student`. Only `minimumScore` and `label` are captured from the outer scope.
3. `passingAtLeast(80)` returns a `Predicate<Student>` that has captured the `threshold` parameter. The callback still runs after the `passingAtLeast` call finishes.
4. `filter` and `map` are intermediate Stream operations; they execute when the terminal operation `collect` consumes the pipeline. Creating the lambdas alone does not trigger filtering.

**Why can the lambda still use `threshold` after `passingAtLeast` returns?** The needed local value is carried along by the behavior object. It does not depend on a local variable slot on the old method's stack frame remaining alive. Do not build logic on the runtime class or object identity generated by the JVM for the lambda; rely instead on the lambda's type and behavioral contract.

## 4. Capturing a Variable's Value vs. Object Immutability

This is a very easy point to confuse.

- For **primitives** like `int`, capture uses the value of the local variable in the creation context. The local variable cannot be reassigned once captured.
- For **references** like `List<String>`, `StringBuilder`, or custom objects, the local reference must be final/effectively final. Nevertheless, **the internal state of the referenced object can still change** if the object is mutable.
- `final` on a reference variable forbids pointing the variable to a different object; it does not make the referenced object immutable.

Illustrative snippet:

~~~java
final java.util.List<String> messages =
        new java.util.ArrayList<>();

Runnable addMessage = () -> messages.add("done");
addMessage.run();

System.out.println(messages); // [done]
~~~

This snippet is valid. `messages` is never reassigned; only the **contents of the ArrayList** change. A lambda accessing the same object can observe later changes, though there is no automatic thread-safety guarantee under concurrent execution.

Conversely, an example **intentionally failing to compile**:

~~~java
java.util.List<String> messages = new java.util.ArrayList<>();
Runnable addMessage = () -> messages.add("done");
messages = new java.util.ArrayList<>(); // Assigning a new reference: invalid
~~~

For fields, the rules differ:

~~~java
class RequestCounter {
    private int requests;

    Runnable incrementAction() {
        return () -> requests++;
    }
}
~~~

This is an **illustrative snippet** with no `main`. The lambda accesses the `requests` field through the current instance; fields are not subject to the effectively final constraint like local variables. However, `requests++` is not atomic in a multithreaded environment, so coordinate synchronization or use appropriate concurrent data structures when concurrent access occurs.

### Snapshot vs. Reading the Latest State

Suppose `Config` is an object with a mutable `timeout` field:

~~~java
int snapshot = config.timeout;
Runnable a = () -> useTimeout(snapshot);
Runnable b = () -> useTimeout(config.timeout);
~~~

The snippet above is **illustrative code requiring a context with `config` and `useTimeout`**, not a standalone program.

- `a` uses the `snapshot` value at the time the local variable was assigned.
- `b` reads the object's `timeout` state when the callback runs.
- Both are valid as long as the local reference `config` is not reassigned.

This is an important design decision: does the callback need a stable snapshot or the latest state? If multiple threads are involved, reading the latest value also depends on Java Memory Model visibility and synchronization rules.

## 5. Loops: Why Traditional `for` Variables Usually Cannot Be Captured

In a traditional `for` loop, the index variable `i` is usually incremented on every iteration. Because `i++` makes it not effectively final, the following snippet **intentionally fails to compile**:

~~~java
java.util.List<Runnable> actions = new java.util.ArrayList<>();
for (int i = 0; i < 3; i++) {
    actions.add(() -> System.out.println(i)); // Invalid
}
~~~

Fix: create a **fresh local variable per iteration** and never reassign it:

~~~java
java.util.List<Runnable> actions = new java.util.ArrayList<>();
for (int i = 0; i < 3; i++) {
    final int index = i;
    actions.add(() -> System.out.println(index));
}
~~~

Each iteration creates a distinct `index`; the three callbacks retain 0, 1, and 2. You can omit the `final` keyword if `index` is never reassigned, since it is then effectively final.

In an **enhanced for** loop, the loop variable is treated as a separate variable per iteration for capture purposes. You can write:

~~~java
java.util.List<java.util.function.Supplier<String>> actions =
        new java.util.ArrayList<>();
for (String name : new String[]{"An", "Binh"}) {
    actions.add(() -> name);
}
~~~

Calling the two suppliers in turn yields `An` and `Binh`. Even though the loop runs multiple iterations, each iteration's `name` variable is not reassigned, making it valid.

### Complete Runnable Example: Callbacks Running After a Loop and Mutable Objects

Create the file **CaptureLoopDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;
import java.util.function.Supplier;

public class CaptureLoopDemo {
    static final class Counter {
        int value;
    }

    public static void main(String[] args) {
        int offset = 10;
        List<IntSupplier> calculations = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            int index = i; // effectively final for each iteration
            calculations.add(() -> offset + index);
        }

        List<Integer> results = new ArrayList<>();
        for (IntSupplier calculation : calculations) {
            results.add(calculation.getAsInt());
        }
        System.out.println(results);

        List<Supplier<String>> deferredNames = new ArrayList<>();
        for (String name : new String[]{"An", "Binh"}) {
            deferredNames.add(() -> name);
        }
        System.out.println(
                deferredNames.get(0).get()
                + " / " + deferredNames.get(1).get()
        );

        final Counter counter = new Counter();
        Runnable increment = () -> counter.value++;
        increment.run();
        increment.run();
        System.out.println(counter.value);
    }
}
~~~

Run with JDK 17+ (the example uses APIs already present in Java 8):

~~~bash
javac CaptureLoopDemo.java
java CaptureLoopDemo
~~~

Exact output:

~~~text
[10, 11, 12]
An / Binh
2
~~~

In the first part, `offset` and each `index` are effectively final; even after the loop finishes, the `IntSupplier` instances still return results based on the captured values. The next part illustrates enhanced for. The final part shows that `counter` is a **final reference**, yet its `value` field still changes after each `increment.run()`. The example runs sequentially; do not infer that incrementing `value` is safe if multiple threads execute concurrently.

## 6. Variable Name Scope and `this` Inside a Lambda

A lambda uses the **lexical scope** of the surrounding code. It does not introduce a scope in which you can freely shadow local variables already in the outer scope, contrary to some intuitions carried over from anonymous inner classes.

Example **intentionally failing to compile**:

~~~java
int value = 5;
Runnable action = () -> {
    int value = 6; // Cannot redeclare an enclosing local variable name
    System.out.println(value);
};
~~~

Use a different name, or use the outer variable directly if appropriate.

In an **instance method**, `this` inside a lambda refers to the enclosing object, not to a separate callback object. For example:

~~~java
class LabelPrinter {
    private String label = "ready";

    Runnable printer() {
        return () -> System.out.println(this.label);
    }
}
~~~

This is an illustrative snippet without `main`. If `label` is modified before invoking the callback, `this.label` reads the object's field at invocation time. That differs from capturing a local `final String snapshot = label;` and using `snapshot`. `this` cannot be used in a static context because there is no enclosing object.

`return` in a block lambda body only returns from the lambda; it does not make the method containing the lambda declaration return early. Understanding scope prevents mistakenly assuming a callback can directly control the caller's execution flow.

## 7. Capture When Callbacks Run Later or on Another Thread

Capture appears frequently in APIs taking `Runnable`, `Supplier<T>`, `Predicate<T>`, `Function<T,R>`, and `Consumer<T>`. For example:

~~~java
String requestId = "req-42";
Runnable audit = () -> System.out.println("Audit " + requestId);
// Behavior created only. Callback has not run yet.
audit.run(); // Audit req-42
~~~

If `audit` is submitted to an executor, execution timing and thread depend on the executor. The effectively final rule ensures the local binding does not change after lambda creation, **but it does not make a mutable object behind a reference thread-safe**.

Things to verify:

1. **Thread safety of captured objects**: if multiple callbacks mutate the same `ArrayList`, `HashMap`, or ordinary field, data races and inconsistent results can occur.
2. **Visibility**: if one thread updates state and another reads it, proper communication/synchronization mechanisms are needed, such as handoff via an executor, `volatile` where appropriate, locks, or concurrent structures. `final` on a local reference does not synchronize mutable fields automatically.
3. **Atomicity**: `count++` consists of multiple steps; `volatile` alone does not make this increment atomic. When an independent multithreaded counter is needed, `AtomicInteger.incrementAndGet()` is an option; for multi-field invariants, broader synchronization design is required.
4. **Lifetime**: callbacks stored in queues or listeners may retain references to large objects or expired resources. Capture minimal data, manage listener unregistration, and close resources according to their lifecycle.
5. **Meaning of values**: if processing should follow a fixed request configuration, capture an immutable snapshot; if up-to-date values over time are genuinely needed, design an explicitly synchronized state-reading path.

Do not use `int[] counter = {0}`, `AtomicInteger`, or a mutable holder **just to bypass the effectively final restriction** for sequential algorithms. For simple computations, you can usually use `map`, `reduce`, collectors, or an ordinary method; when true concurrency exists, pick state types and synchronization mechanisms for business reasons, not merely to make the lambda compile.

## 8. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "To capture, you must write `final`." | Writing the keyword is optional; effectively final is enough. |
| "Reassigning the variable after creating the lambda is fine." | Still disallowed: the compiler checks the local variable across its scope. |
| "If the reference isn't reassigned, the object is immutable." | The object may still be mutable; `list.add`, `builder.append`, and field writes can still be valid. |
| "Capturing an `int` means the lambda reads a live local slot on the stack." | The callback carries the needed value with it; it can be invoked after the creating method returns. |
| "The `i` variable in `for (int i...; i++)` can always be captured." | Not if `i` changes; create a local snapshot per iteration. |
| "`final` automatically makes every operation in the lambda thread-safe." | No; mutable data, visibility, and atomicity must still be analyzed. |
| "A lambda runs immediately when declared." | It only runs when the callback is invoked by an API or a SAM call occurs. |
| "Changing a field causes an effectively final error." | That rule applies to captured locals/parameters; fields can change, though safety and contracts must be evaluated. |

Red flags to refactor right away: a very long lambda existing just to mutate outer fields; a mutable counter inside `Stream.forEach` used to collect results; a long-lived `Runnable` accidentally retaining an entire large object; or a callback taking parameters without a clear timing/invocation-count contract.

## 9. Practice Exercises

**Exercise 1 — Predict compilation.** For each snippet below, explain which variable is a captured local, which is only a lambda parameter, and which snippet fails to compile:

~~~java
// A
int base = 5;
java.util.function.IntUnaryOperator f = x -> x + base;

// B (placed independently of A)
int base = 5;
java.util.function.IntUnaryOperator f = x -> x + base;
base = 6;

// C (placed independently of A and B)
final java.util.List<String> words = new java.util.ArrayList<>();
Runnable r = () -> words.add("A");
~~~

Check hint: A is valid; B is invalid because `base` is reassigned; C is valid because only the object's contents are modified. Each snippet is an illustrative fragment in its own method, not meant to be concatenated verbatim with duplicate local names.

**Exercise 2 — Per-iteration snapshot.** Create five `IntSupplier` instances inside `for (int i = 0; i < 5; i++)` so that when called after the loop finishes, they return `0, 1, 4, 9, 16` respectively. Explain why a separate per-iteration local variable is required.

**Exercise 3 — Factory-built predicate.** Write `static IntPredicate betweenInclusive(int low, int high)` returning a lambda checking `low <= value && value <= high`. Test using the predicate after `betweenInclusive` has returned; describe how `low` and `high` are captured.

**Exercise 4 — Snapshot vs. current state.** A `Settings` object has a `maxRetries` field that changes over time. Propose one callback that uses the value captured at creation time and another callback that reads the field at execution time. State the expected behavior and synchronization requirements if the callbacks run on another thread.

## 10. Takeaways

- A lambda **captures** outer local variables/parameters outside its own parameter list when it uses them in its body.
- Java requires captured locals/parameters to be `final` or **effectively final**; explicit `final` is optional if the variable is never reassigned.
- **Not reassigning a reference variable** is different from **not mutating an object's state**. `final`/effectively final does not turn mutable objects immutable and does not create thread safety on its own.
- Callbacks can outlive the method that created them. In traditional loops, create a per-iteration local snapshot if the index changes; enhanced for has a separate loop variable per iteration.
- In deferred or concurrent callbacks, consider snapshots, lifetimes, visibility, atomicity, and execution contracts. These are practical issues of modern Java, independent of whether the code uses Java 8 or a newer JDK.
