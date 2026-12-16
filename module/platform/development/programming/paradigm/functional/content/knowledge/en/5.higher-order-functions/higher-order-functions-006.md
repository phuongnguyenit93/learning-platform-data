# Capturing Values, Capturing References, and the Impact of Mutable Data

Imagine a retail application with a function that creates a price-threshold filter. We create the filter when the threshold is 100, and later the threshold in the UI changes to 200. When the filter runs, should it use **100** or **200**? If the filter holds an immutable integer, the result is typically stable; if it holds a reference to a mutable configuration object, the answer can vary over time.

This is the issue of **capturing values and references** in **higher-order functions**, particularly **closures**, lambdas, method references, and callbacks. A higher-order function can accept a function as an argument or return a function. The passed/returned function can **use variables from the lexical scope where it was created**. Those variables or objects can outlive a single execution of the function that created the callback.

If we do not clearly distinguish **value at creation time**, **reference to changing data**, **local variables**, **object fields**, and **when the callback is invoked**, we can easily write logic that looks pure yet depends on external state. Bugs can surface in lazy Streams, UI events, caches, asynchronous processing, and parallel code.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module. In functional programming thinking, *purity*, immutable data, and the ability to replace an expression with its value (*referential transparency*) let us compose and reason about functions. The topic here is not "avoid every lambda," but knowing **what a callback captures, which objects still have permission to mutate that data, and how that binding affects outcomes**.

The primary examples use **Java 17**. Some sections compare **JavaScript/TypeScript** to highlight that variable-capture mechanisms depend on the language. Code declaring a class with `main` is designed to run standalone; short snippets merely illustrate assuming corresponding variables/functions exist in context.

## Learning Objectives

After this lesson, you can:

1. Distinguish **higher-order functions**, lambdas, closures, and *lexical scope*.
2. Explain how **captured primitive values** and **captured reference values** differ in Java.
3. Understand why Java requires local variables/parameters captured by a lambda to be **`final` or `effectively final`**.
4. Distinguish **reassigning a reference variable** from **mutating the state of the referenced object**.
5. Distinguish capturing **local variables** from accessing **instance fields**, `this`, and static fields.
6. Understand evaluation timing for **bound method references**, lambdas accessing dynamic fields, and snapshot-taking closures.
7. Explain why two callbacks with the same `Function<T,R>` signature can still be **impure**.
8. Analyze the impact of mutable data in `Predicate`, `Supplier`, `Comparator`, `Stream`, and callback-creating functions.
9. Spot risks when callbacks run **late, multiple times, never, or concurrently**.
10. Use **immutable snapshots**, value objects, explicit parameters, and **ownership** to clarify data contracts.
11. Understand **data races, visibility, atomicity, and safe publication** with asynchronous callbacks.
12. Accurately compare the semantics of **Java closures** with **JavaScript `let`/`const`/`var`**.
13. Design business examples following **functional core / imperative shell**, writing reproducible unit tests.
14. Evaluate when intentionally using **live state** is appropriate and how to document it in the API.

## 1. How Do Higher-Order Functions, Lambdas, and Closures Relate?

A **higher-order function** is a function that can **accept a function as a parameter**, **return a function**, or both.

```java
import java.util.function.Function;

static int applyTwice(
    int input,
    Function<Integer, Integer> transform
) {
    return transform.apply(transform.apply(input));
}

int answer = applyTwice(3, x -> x + 1);
System.out.println(answer); // 5
```

Here:

- `applyTwice` is a higher-order function because it accepts a callable behavioral argument.
- `x -> x + 1` is a lambda representing a transformation.
- The lambda **does not need to capture** outer variables: every piece of data needed comes from `x` and the constant in the expression.

When a lambda uses a value from an **outer scope**, it exhibits **closure** properties:

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addBy(int amount) {
    return x -> Math.addExact(x, amount);
}

IntUnaryOperator addFive = addBy(5);
System.out.println(addFive.applyAsInt(10)); // 15
```

`addBy` has already returned before `addFive` is called, yet `addFive` still has the data `amount = 5`. In Java, the value of local variable `amount` is captured by the callback for later use.

### 1.1. Lexical Scope Is Not Temporal Scope

`amount` is declared in the **callback-creating function**. The lambda may be invoked at a different time and from a different function. One way to picture it:

```text
addBy(5) is called
      |
      v
  amount = 5
      |
      v
  create callback x -> x + amount
      |
  addBy has returned
      |
      v
  call callback(10) later
      |
      v
  still has data amount = 5
      |
      v
     15
```

A `closure` is not an "automatic snapshot of everything around it." It only uses the variables/values the expression needs, and **exact capture mechanics depend on the language**.

### 1.2. Closures Alone Do Not Imply Immutable Data

Two callbacks both have type `IntUnaryOperator`:

```java
IntUnaryOperator pure =
    x -> x + 5;

IntUnaryOperator withExternalState =
    x -> x + settings.currentBonus();
```

The second is a snippet: `settings` is an object in the application. It can change `currentBonus()` over time. The `IntUnaryOperator` type does not prove purity; you must inspect the **state the callback actually reads**, not just the signature.

### 1.3. Three Points in Time to Distinguish

| Point in time | What happens? | Inspection question |
| --- | --- | --- |
| **Closure creation** | The lambda/method reference expression is created | What data is captured at this point? |
| **Environment mutation** | Caller or another thread changes state | Who still holds a mutating alias? |
| **Callback invocation** | The function executes | Does the callback use an old snapshot or read current state? |

Failing to distinguish these three moments is a primary cause of "same callback, different results" bugs.

## 2. Local Variables in Java: Capturing Values When the Lambda Is Created

In Java, a lambda referencing a **local variable** or **parameter** from an enclosing scope is valid only when that variable is **`final` or `effectively final`**.

*Effectively final* means the variable **is never reassigned after valid assignment/initialization**, even without writing the `final` keyword.

### 2.1. Capturing a Primitive Value

```java
import java.util.function.IntUnaryOperator;

public class PrimitiveCaptureDemo {
    static IntUnaryOperator addOffset(int offset) {
        // offset is a parameter used without being reassigned.
        return x -> x + offset;
    }

    public static void main(String[] args) {
        IntUnaryOperator plusTen = addOffset(10);
        IntUnaryOperator plusTwenty = addOffset(20);

        System.out.println(plusTen.applyAsInt(3));    // 13
        System.out.println(plusTwenty.applyAsInt(3)); // 23
    }
}
```

Each call to `addOffset` creates a callback with a corresponding **parameter value**. Creating another closure later with a different argument does not alter previously created callbacks.

Semantically, understand it as: `int offset` is not a mutable cell that another callback can change after the factory returns. The lambda captures **the value needed to execute**. Do not assume Java must allocate a separate closure object with a specific memory layout: the JIT and runtime may optimize implementation details as long as semantics are preserved.

### 2.2. Explicit `final` and Effectively Final

```java
import java.util.function.IntPredicate;

final int thresholdA = 10;
IntPredicate aboveA = x -> x > thresholdA;

int thresholdB = 20; // effectively final.
IntPredicate aboveB = x -> x > thresholdB;

System.out.println(aboveA.test(15)); // true
System.out.println(aboveB.test(15)); // false
```

Both variables here qualify for capture. The `final` keyword can make intent clearer, yet it is **not the sole requirement**: the compiler's requirement is effectively final or `final` per language rules.

### 2.3. Reassigning a Local Variable Makes Capture Invalid

```java
// Pattern that does not compile:
//
// int threshold = 10;
// IntPredicate above = x -> x > threshold;
// threshold = 20;
//
// Error: local variable referenced from a lambda
// expression must be final or effectively final.
```

The compiler disallows the callback from capturing local variable `threshold` in this example because it is **reassigned** afterward.

This does not mean the compiler will automatically take a snapshot if we need to change the threshold. We must **design it explicitly**:

```java
int editableThreshold = 10;
final int capturedThreshold = editableThreshold;

IntPredicate snapshotPredicate =
    x -> x > capturedThreshold;

editableThreshold = 20;
System.out.println(snapshotPredicate.test(15)); // true
```

`capturedThreshold` holds `10`. After `editableThreshold` changes to `20`, the callback still uses **10** because it no longer reads the editable variable.

### 2.4. Effectively Final Does Not Require Assignment at Declaration

```java
import java.util.function.Supplier;

int selected;
if (usePrimary) {
    selected = 10;
} else {
    selected = 20;
}

Supplier<Integer> read = () -> selected;
```

This is a snippet: `usePrimary` is an existing boolean. Java can treat `selected` as effectively final when **every path assigns it exactly once before use**, with no subsequent reassignment. Distinguish this from code that may assign a second time after initialization; that code does not qualify for capture.

## 3. For Objects, Java Captures the **Reference Value**, Not a Deep Copy of Data

This is the most subtle point:

> When a Java lambda uses a reference-typed local variable, it holds the **reference value** to the object. It does not automatically create a copy of that object's state.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class ReferenceCaptureDemo {
    public static void main(String[] args) {
        List<String> names =
            new ArrayList<>(List.of("An"));

        Supplier<Integer> count = () -> names.size();

        System.out.println(count.get()); // 1
        names.add("Bình");
        System.out.println(count.get()); // 2
    }
}
```

`names` is never **reassigned**, so it is effectively final. Yet the `ArrayList` it points to **is allowed to mutate**. The callback holds the same reference to the list and reads the current `size()` on each call.

```text
  local names ─────────┐
                       │
                       ▼
                ArrayList ["An"]
                       ▲
                       │
  Supplier count ──────┘

  names.add("Bình")
        |
        v
  ArrayList ["An", "Bình"]
        |
  count.get() == 2
```

### 3.1. Distinguish Three Actions

| Action | Allowed for a local captured by a lambda? | Effect on callback |
| --- | --- | --- |
| `names = otherList` | **No**, breaks effectively final | Java rejects at compile-time |
| `names.add("B")` | **Yes**, variable `names` is not reassigned | Callback uses the same mutated object |
| `names.get(0)` | **Yes** | Callback simply reads current data |

Being effectively final does **not** mean the object is immutable, nor does it guarantee thread safety.

### 3.2. A Closure Can Write into a Shared Object

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> history = new ArrayList<>();
Consumer<String> append = value -> history.add(value);

append.accept("A");
append.accept("B");

System.out.println(history); // [A, B]
```

This callback has a side effect: it **mutates state for which the caller holds an alias**. That can be intentional in a sequential processor, yet it must not be called a pure function merely because it is written as a lambda.

### 3.3. Why Capturing a Reference Is Not Capturing a "Mutable Reference Variable"?

In Java:

```java
// Compiles validly: this is a bound method reference,
// not a lambda using local original inside its body:
//
// List<String> original = new ArrayList<>();
// Supplier<Integer> count = original::size;
// original = new ArrayList<>();
```

When `original` is a local variable used inside a regular lambda, reassigning it violates effectively final. For a bound method reference `original::size`, the receiver expression before `::` is evaluated when creating the method reference; **reassigning the local afterward can have different semantics than a lambda**. This difference is analyzed precisely in Section 7; do not assume identical capture rules for two different syntaxes.

### 3.4. Two Different Lists Can Still Share Mutable Elements

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final class MutableScore {
    int points;
    MutableScore(int points) {
        this.points = points;
    }
}

MutableScore score = new MutableScore(10);
List<MutableScore> first = new ArrayList<>(List.of(score));
List<MutableScore> second = new ArrayList<>(first);

Supplier<Integer> readFirst =
    () -> first.get(0).points;

second.get(0).points = 99;
System.out.println(readFirst.get()); // 99
```

`first` and `second` are **two distinct List objects**, yet both reference `score`. Shallow copying copies only element references. A lambda reading `first` still observes mutations performed through `second`.

## 4. Snapshot Capture vs. Live Reference Capture

Two callbacks can share the same type and parameters while maintaining **different relationships to data**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class SnapshotVsLiveDemo {
    public static void main(String[] args) {
        List<String> editable =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> live = editable::size;

        List<String> frozen = List.copyOf(editable);
        Supplier<Integer> snapshot = frozen::size;

        editable.add("B");

        System.out.println(live.get());     // 2
        System.out.println(snapshot.get()); // 1
    }
}
```

`live` holds a reference to the current mutable list; `snapshot` holds a reference to an independent **structural snapshot** per the `List.copyOf` contract.

### 4.1. Snapshotting a Primitive Parameter

```java
import java.util.function.IntPredicate;

int activeMin = 18;
final int minAtCreation = activeMin;
IntPredicate eligible = age -> age >= minAtCreation;

activeMin = 21;
System.out.println(eligible.test(19)); // true
```

This is "capturing the threshold when the callback is created" by **value**.

### 4.2. Snapshotting a Field at Callback Creation Time

```java
import java.util.function.IntPredicate;

final class Limits {
    private int minAge = 18;

    IntPredicate captureNow() {
        int snapshot = minAge;
        return age -> age >= snapshot;
    }

    IntPredicate readCurrent() {
        return age -> age >= minAge;
    }

    void changeMinAge(int value) {
        minAge = value;
    }
}

Limits limits = new Limits();
IntPredicate oldRule = limits.captureNow();
IntPredicate liveRule = limits.readCurrent();

limits.changeMinAge(21);
System.out.println(oldRule.test(19));  // true
System.out.println(liveRule.test(19)); // false
```

`captureNow` captures the **value of `minAge`** into a local variable. `readCurrent` accesses the **field through the instance** when the callback runs. Both pieces of code are valid, yet their **temporal contracts differ**.

### 4.3. Selection Table

| Need | Design approach | Property |
| --- | --- | --- |
| Fixed rule for an entire processing session | Capture immutable primitive/value object | Calls use the same data |
| Always apply current configuration | Callback reads live config at execution time | Output depends on external state/time |
| Store data for replay/testing | Capture versioned immutable snapshot | Reproducible results |
| Intentionally mutable state | Pass state as parameter or via owned state holder | Avoids hidden dependencies |
| Sharing data across multiple threads | Immutable snapshot + safe publication | Reduces races from writers mutating shared objects |

**Live state is not always wrong.** A UI button displaying "latest unread notifications" may intentionally read live data. The mistake is **not documenting** whether a callback uses a snapshot or live state and then reasoning about it as pure.

## 5. Do Higher-Order Functions Hide or Clarify Dependencies?

Consider a helper taking a predicate:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> input,
    Predicate<? super T> predicate
) {
    return input.stream()
        .filter(predicate)
        .toList();
}
```

The signature shows `select` **accepts checking behavior**. Yet it does not tell whether the predicate captures a mutable list, clock, database, or counter.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

List<String> blocked =
    new ArrayList<>(List.of("X"));
Predicate<String> allowed =
    sku -> !blocked.contains(sku);

List<String> input = List.of("X", "Y");
System.out.println(select(input, allowed)); // [Y]

blocked.clear();
System.out.println(select(input, allowed)); // [X, Y]
```

The input list and callback reference did not change; **the state read by the callback** changed via the `blocked` alias. To make the functionality pure/reproducible, turn dependent data into an **explicit value**.

### 5.1. Factory Capturing a Snapshot

```java
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

static Predicate<String> allowExcept(Set<String> blocked) {
    Set<String> fixed = Set.copyOf(blocked);
    return sku -> !fixed.contains(sku);
}
```

`Set.copyOf` yields a structural snapshot of the `String` key set, provided the source is stable during copying and elements obey `Set` contracts. It also deduplicates under set semantics, so it fits only when **membership**—not multiplicity or order—is what matters.

### 5.2. Or Pass Context as a Parameter

```java
import java.util.Set;

static boolean isAllowed(String sku, Set<String> blocked) {
    return !blocked.contains(sku);
}
```

`isAllowed` needs no captures. When the caller supplies an immutable snapshot, the result is determined by the two input values. This style is often easier to test and audit for dependencies than a predicate reading static global state.

### 5.3. The Choice Is Not Merely Syntax

Both designs can be valid:

```java
Predicate<String> rule = allowExcept(blockedSnapshot);
boolean a = rule.test("X");
boolean b = isAllowed("X", blockedSnapshot);
```

A factory is handy when handing a callback to an API requiring `Predicate`, while passing context explicitly works well when you control the whole API. **What matters is not hiding a mutable alias as an undeclared dependency.**

## 6. Local Variables vs. Object Fields and `this`

The effectively final rule applies only to **captured local variables and parameters**; it does not mean Java forbids a lambda from reading a mutating **instance field**.

```java
import java.util.function.IntPredicate;

public class FieldCaptureDemo {
    private int threshold = 10;

    IntPredicate currentRule() {
        return value -> value > threshold;
    }

    void setThreshold(int threshold) {
        this.threshold = threshold;
    }

    public static void main(String[] args) {
        FieldCaptureDemo config = new FieldCaptureDemo();
        IntPredicate predicate = config.currentRule();

        System.out.println(predicate.test(15)); // true
        config.setThreshold(20);
        System.out.println(predicate.test(15)); // false
    }
}
```

`currentRule` does not capture a local variable `threshold`; rather, the lambda body accesses the **field via the enclosing instance**, conceptually equivalent to `this.threshold`. Because `config` remains alive and its field is mutated, the callback reads the new value.

### 6.1. Capturing `this` Can Extend the Whole Object's Lifetime

```java
import java.util.function.Supplier;

final class Dashboard {
    private String title = "Orders";

    Supplier<String> titleReader() {
        return () -> this.title;
    }

    void rename(String next) {
        this.title = next;
    }
}
```

The callback `titleReader()` uses `this`, so wherever the callback is stored, by reference relationships it also retains an access path to `Dashboard`. In apps storing listeners/callbacks long-term, this can cause **longer-than-expected lifetimes** (for example, a UI component not being reclaimed because an event bus still holds the listener). Java GC can collect unreachable cycles, yet if a long-lived event bus remains reachable to the callback and dashboard, the object can still be retained.

If only the title at registration time is needed, capture a `String` snapshot:

```java
Supplier<String> fixedTitleReader() {
    String titleAtRegistration = title;
    return () -> titleAtRegistration;
}
```

### 6.2. `this` in Lambdas and Anonymous Classes Is Not the Same

```java
public class ThisScopeDemo {
    private final String id = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.id);
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String id = "inner";

            @Override
            public void run() {
                System.out.println(this.id);
            }
        };
    }

    public static void main(String[] args) {
        ThisScopeDemo demo = new ThisScopeDemo();
        demo.lambda().run();    // outer
        demo.anonymous().run(); // inner
    }
}
```

Inside a lambda, `this` retains the meaning of the **enclosing instance** in lexical scope. Inside an anonymous class, `this` refers to the **anonymous class instance**. This difference matters when callbacks access instance state, loggers, or methods.

### 6.3. Static Fields Are Global Dependencies, Not Local Snapshots

```java
import java.util.function.Supplier;

final class GlobalFlag {
    static boolean enabled = false;

    static Supplier<Boolean> liveReader() {
        return () -> enabled;
    }
}
```

The lambda reads the current static field. With multiple threads, if state changes must be observed, proper **visibility/atomicity** must also be designed; do not assume a mutable static value is automatically visible consistently across threads.

### 6.4. Getters Can Return Ephemeral Values or Expose Mutable Aliases

```java
// Two types of dependency with different meanings:
//
// return () -> settings.getLimit();       // reads live field/state
// int fixed = settings.getLimit();
// return () -> fixed;                     // integer snapshot
```

Although both return `Supplier<Integer>`, the first can yield different results across calls; the second preserves the value read when the callback was created. For getters with I/O or exceptions, **when errors occur** also shifts when moving from read-at-execution to snapshot-at-creation.

## 7. Method References: **Bound Receivers** Are Chosen at Creation; Fields May Be Read Late

Java method references have several forms:

| Form | Example | When is the receiver chosen? |
| --- | --- | --- |
| `expression::instanceMethod` | `list::size` | Expression `list` is evaluated **when creating** the method reference |
| `Type::instanceMethod` (unbound) | `String::length` | Receiver comes from the **argument at invocation time** |
| `Type::staticMethod` | `Integer::parseInt` | No instance receiver |
| `Type::new` | `ArrayList::new` | Invokes constructor when callback runs |

A common trap: the fact that Java **forbids reassigning a local captured by a lambda** does not mean every syntax mentioning a local name is a local-variable capture.

### 7.1. A Bound Method Reference Can Be Created and the Local Reassigned

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class BoundReferenceDemo {
    public static void main(String[] args) {
        List<String> chosen =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> originalSize = chosen::size;

        // Valid: the method reference already grabbed the receiver object
        // when the chosen::size expression was evaluated.
        chosen = new ArrayList<>(List.of("X", "Y", "Z"));

        System.out.println(originalSize.get()); // 1
        System.out.println(chosen.size());       // 3
    }
}
```

`originalSize` retains the **old list** receiver and does not switch to the new list simply because local `chosen` was reassigned.

### 7.2. A Lambda Capturing a Reassigned Local Like That Is Invalid

```java
// Does not compile:
//
// List<String> chosen = new ArrayList<>(List.of("A"));
// Supplier<Integer> originalSize = () -> chosen.size();
// chosen = new ArrayList<>(List.of("X", "Y", "Z"));
```

Here the lambda body references the local variable `chosen` and the variable is reassigned, violating effectively final.

### 7.3. Bound Reference on a Field vs. Lambda Reading a Field

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class ReceiverTimingDemo {
    private List<String> current =
        new ArrayList<>(List.of("A"));

    Supplier<Integer> fixedReceiver() {
        return current::size;
    }

    Supplier<Integer> currentField() {
        return () -> current.size();
    }

    void replace(List<String> next) {
        current = new ArrayList<>(next);
    }

    public static void main(String[] args) {
        ReceiverTimingDemo state = new ReceiverTimingDemo();

        Supplier<Integer> fixed = state.fixedReceiver();
        Supplier<Integer> live = state.currentField();

        state.replace(List.of("X", "Y", "Z"));

        System.out.println(fixed.get()); // 1
        System.out.println(live.get());  // 3
    }
}
```

`fixedReceiver` evaluates `current` when creating the reference and keeps the **old list object**. `currentField` reads the `current` field on every call, so it follows the **new list object**.

If we **mutate the old list** via another alias, `fixed` still observes mutations on the old list; "fixed receiver" does not mean "fixed content."

### 7.4. Null Receiver: Exception Timing Differs

```java
import java.util.List;
import java.util.function.Supplier;

List<String> missing = null;

// Supplier<Integer> bound = missing::size;
// The bound form can throw NullPointerException right when
// this method reference expression is evaluated.

Supplier<Integer> deferred = () -> missing.size();
// Only throws NullPointerException when deferred.get() is called.
```

This is an **observable difference in error timing**, not merely syntax. When converting a lambda to a method reference to make "shorter code," check the receiver, `null` values, and evaluation time.

### 7.5. Method References Do Not Create Immutable Snapshots

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> data = new ArrayList<>(List.of("A"));
Supplier<Integer> count = data::size;

data.add("B");
System.out.println(count.get()); // 2
```

This shows a bound receiver **still reading new mutable state** of the old object. Keep two questions separate: **which receiver?** and **is that receiver still mutable?**

## 8. Closures in Loops: Per-Iteration Value or One Shared Variable?

When creating multiple callbacks inside a loop, we usually want each callback to keep **the value for that specific iteration**.

### 8.1. Java: Create a Separate Local Variable per Iteration

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

public class LoopCaptureDemo {
    public static void main(String[] args) {
        List<IntSupplier> callbacks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            int indexAtThisIteration = i;
            callbacks.add(() -> indexAtThisIteration);
        }

        System.out.println(callbacks.get(0).getAsInt()); // 0
        System.out.println(callbacks.get(1).getAsInt()); // 1
        System.out.println(callbacks.get(2).getAsInt()); // 2
    }
}
```

Each iteration creates a fresh `indexAtThisIteration` local satisfying effectively final; each callback captures that value. There is no need to abuse a mutable array just to "get past" the compiler.

### 8.2. Directly Capturing Loop Variable `i` Is Invalid

```java
// Does not compile:
//
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
```

Because `i++` **reassigns** `i` across iterations, it is not effectively final.

### 8.3. Enhanced `for` Has a Per-Iteration Variable with Fitting Semantics

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<Supplier<String>> callbacks = new ArrayList<>();
for (String name : List.of("An", "Bình", "Chi")) {
    callbacks.add(() -> name);
}

System.out.println(callbacks.get(0).get()); // An
System.out.println(callbacks.get(1).get()); // Bình
System.out.println(callbacks.get(2).get()); // Chi
```

In an enhanced `for` loop, the per-iteration element variable can be captured if not reassigned in the body; this behavior differs from the index variable `i` of a basic `for` loop updated via `i++`.

### 8.4. Do Not Use a Mutable Box Unless Live State Is Truly Needed

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger current = new AtomicInteger(0);
IntSupplier callback = current::get;

current.set(2);
System.out.println(callback.getAsInt()); // 2
```

`AtomicInteger` holds **mutable state**, rather than giving each iteration its own fixed value. It fits when a "live counter" with specific concurrency semantics is needed; if each callback needs a fixed index, a local snapshot is simpler and clearer.

## 9. JavaScript/TypeScript: Capturing **Bindings** and `var`/`let` Loops

Do not apply Java's effectively final rule verbatim to JavaScript. In JavaScript, a closure can capture a **lexical binding** whose value is reassigned later.

### 9.1. `let`: Callbacks Observe the New Binding Value

```js
let threshold = 10;
const eligible = age => age >= threshold;

console.log(eligible(15)); // true
threshold = 20;
console.log(eligible(15)); // false
```

The JS lambda reads the same **`threshold` binding** on every run. This is a **live binding** at the variable level, unlike Java's effectively final local capture rule.

### 9.2. Capturing a Snapshot Value in JS

```js
let threshold = 10;
const atCreation = threshold;
const eligible = age => age >= atCreation;

threshold = 20;
console.log(eligible(15)); // true
```

`atCreation` holds the number `10`. Using `const` prevents reassigning that binding, though it has nothing to do with deep object immutability since the data here is a primitive number.

### 9.3. `var` in Loops: Callbacks All Read One Binding

```js
const callbacks = [];
for (var i = 0; i < 3; i++) {
  callbacks.push(() => i);
}

console.log(callbacks.map(fn => fn())); // [3, 3, 3]
```

`var` here creates a binding shared across the function/global scope, so when callbacks run after the loop, `i` is already `3`.

### 9.4. `let` in Loops Creates a Separate Per-Iteration Binding

```js
const callbacks = [];
for (let i = 0; i < 3; i++) {
  callbacks.push(() => i);
}

console.log(callbacks.map(fn => fn())); // [0, 1, 2]
```

`let` in a JS `for` loop creates a **per-iteration binding** per language semantics, so callbacks keep the expected results. This differs from Java, where we typically declare an effectively final local `int index = i` to achieve the same intent.

### 9.5. `const` Does Not Make Objects Immutable

```js
const config = { threshold: 10 };
const eligible = age => age >= config.threshold;

config.threshold = 20;
console.log(eligible(15)); // false
```

`config` cannot be reassigned, yet the object it references can still be mutated. Like `final List` in Java: **constraining the name/reference does not constrain the object's state**.

### 9.6. TypeScript `readonly` Is Primarily a Type Constraint

```ts
type Rules = { readonly minAge: number };

const editable = { minAge: 18 };
const readonlyView: Rules = editable;
const eligible = (age: number) => age >= readonlyView.minAge;

editable.minAge = 21;
console.log(eligible(19)); // false
```

`readonlyView.minAge = 21` would be rejected by the type checker, yet `editable` remains a mutable alias to the runtime object. TypeScript `readonly` does not deep-freeze objects. For stable callbacks, control ownership or snapshot into a value object.

### 9.7. Do Not Turn Language Differences into Dogma

| Scenario | Java 17 | JavaScript/TypeScript |
| --- | --- | --- |
| Capture local primitive then reassign local | Lambda **invalid** if effectively final is broken | Closure can read updated `let` binding |
| Capture local reference to mutable object | Keeps reference value; object can mutate | Keeps binding/object reference; object can mutate |
| Basic `for` loop variable updated via `i++` | Cannot capture `i` directly | `var` shares binding; `let` has per-iteration binding |
| `final`/`const`/`readonly` | Does not automatically freeze objects | Does not automatically freeze objects |
| Wanting a snapshot | Create final/effectively-final value or immutable copy | Create snapshot value/copy or immutable representation |

To reason accurately about a closure, know the **language's scope/capture rules** and the **data's mutability contract**, not just `=>` vs. `->` syntax.

## 10. Lazy Streams: Pipeline Creation Time Differs from When Callbacks Read State

Java Streams execute **intermediate operations** like `map`, `filter`, and `peek` **lazily**. A callback may be created while state is `A` yet invoked only when a **terminal operation** runs after state has become `B`.

### 10.1. Changing Configuration Before the Terminal Operation

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public class LazyCaptureDemo {
    public static void main(String[] args) {
        AtomicInteger minimum = new AtomicInteger(10);
        List<Integer> input = List.of(5, 15, 25);

        Stream<Integer> pipeline = input.stream()
            .filter(value -> value >= minimum.get());

        minimum.set(20);

        System.out.println(pipeline.toList()); // [25]
    }
}
```

`minimum` is **an object referenced by the lambda**. `filter` does not run when `pipeline` is constructed; when `toList` consumes it, it calls `minimum.get()` and reads the updated value `20`.

`AtomicInteger` provides atomic reads/writes with clear cross-thread visibility semantics, yet **does not make the callback pure**. Even on a single thread, output still depends on when configuration is mutated.

### 10.2. Taking a Snapshot Before Building the Pipeline

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger minimum = new AtomicInteger(10);
List<Integer> input = List.of(5, 15, 25);

final int fixedMinimum = minimum.get();
Stream<Integer> pipeline = input.stream()
    .filter(value -> value >= fixedMinimum);

minimum.set(20);
System.out.println(pipeline.toList()); // [15, 25]
```

This time the callback uses the **value `10`** read when building the pipeline. That keeps results consistent with the **processing session's rule**, provided inputs are also stable.

### 10.3. Do Not Mutate the Source Collection While a Stream Uses It

```java
// Anti-pattern:
//
// List<String> source = new ArrayList<>(List.of("A", "B"));
// Stream<String> pipeline = source.stream().map(String::strip);
// source.add("C"); // Interfering with source before terminal op.
// List<String> result = pipeline.toList();
```

Streams require callbacks to be **non-interfering** and not mutate the source during traversal. Mutating the source after creating a Stream involves late-binding and fail-fast details depending on source/operation, yet **you must never rely on specific output as an optimization contract**. Snapshot the input if consistency is required, or create and consume the Stream only once the source is stable.

### 10.4. `count()` May Skip Unnecessary Callbacks

```java
import java.util.List;

long n = List.of("A", "B", "C").stream()
    .map(value -> {
        System.out.println("mapped: " + value);
        return value.toLowerCase();
    })
    .count();

System.out.println(n); // 3
```

With a sized source and a `map` that does not alter element count, `count()` **can compute the size without invoking the mapper**. Therefore:

- Lambdas are not a promise to **run exactly once** per element.
- Putting audit logs, emails, or DB writes in `map` can cause them to be skipped.
- Capturing mutable references also makes side effects depend on execution timing **if the callback runs at all**.

**Reason from the terminal operation's guaranteed result, not intermediate callback invocation counts.**

### 10.5. Short-Circuiting Changes How Often Live State Is Read

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

boolean any = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(value -> {
        calls.incrementAndGet();
        return value == 2;
    });

System.out.println(any); // true
```

In a sequential pipeline, `anyMatch` only needs to inspect up to the first matching element. In a parallel pipeline, predicates may run across different elements, so **do not use `calls` as an execution-mode-independent business metric**. `AtomicInteger` only protects the increments that actually occur; it does not ensure every callback runs.

## 11. `Predicate`, `Function`, `Supplier`, and `Consumer` Have Different Capture Pitfalls

Java's standard functional interfaces turn behavior into parameters, yet **do not guarantee pure behavior**.

| Interface | Role | Example state that may be captured | Risk |
| --- | --- | --- | --- |
| `Predicate<T>` | Condition check | Threshold, blocked SKU set | Filter outcomes vary over time |
| `Function<T,R>` | Value transformation | Exchange rate, configuration | Mapper returns shifting values or causes side effects |
| `Supplier<T>` | Supplies value per call | List, clock, cache | Same zero-arg call returns different values |
| `Consumer<T>` | Performs action | Accumulator, logger, repository | Mutation/I/O, ordering, and errors |
| `Comparator<T>` | Ordering comparison | Mutable weights/rankings | Comparison relation shifts mid-sort |
| `UnaryOperator<T>` | Same-type transformation | Counter state, configuration | No longer a pure transformation |

### 11.1. `Supplier` Can Be a "Live Reader"

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> messages = new ArrayList<>();
Supplier<Integer> unreadCount = messages::size;

messages.add("hello");
System.out.println(unreadCount.get()); // 1

messages.clear();
System.out.println(unreadCount.get()); // 0
```

This is valid behavior if the API means "read the current count." But if calculating a **last-month report snapshot**, a callback reading this live list is an unwanted dependency.

### 11.2. `Function` Can Hold Mutable Configuration Values

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

AtomicInteger multiplier = new AtomicInteger(2);
IntUnaryOperator scale = x -> x * multiplier.get();

System.out.println(scale.applyAsInt(10)); // 20
multiplier.set(3);
System.out.println(scale.applyAsInt(10)); // 30
```

Type-wise, `scale` is a unary function; behavior-wise, **the same argument `10` does not yield the same result over time**. For pure calculation, pass an immutable multiplier into a factory or as an explicit input.

### 11.3. `Consumer` Is Where Shared Mutation Appears Most Often

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> output = new ArrayList<>();
Consumer<String> add = output::add;

add.accept("A");
add.accept("B");
```

This is a **mutable accumulator**. In a sequential step with clear ownership, it can make sense; in a parallel pipeline, multiple callbacks calling `ArrayList.add` concurrently creates a data-race hazard.

### 11.4. `Comparator` Must Stay Consistent During Sorting

```java
import java.util.Comparator;
import java.util.Map;

Map<String, Integer> priorities = Map.of(
    "A", 1,
    "B", 2
);

Comparator<String> byPriority =
    Comparator.comparingInt(priorities::get);
```

With `Map.of` holding immutable data, the comparator maintains a stable ordering for known keys. If swapped for a mutable `HashMap` modified mid-sort, the comparator can read different values across comparisons. That violates **comparator consistency** and can produce unpredictable sort output or exceptions depending on input/algorithm.

Do not "patch" it by catching exceptions in the comparator and returning `0`: treating two elements as equal may violate business logic. Snapshot the weights or freeze the source for the duration of the sort.

### 11.5. `andThen`/`compose` Do Not Eliminate Side Effects

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> plusThree = x -> x + 3;

Function<Integer, Integer> pipeline =
    doubleIt.andThen(plusThree);

System.out.println(pipeline.apply(5)); // 13
```

For two pure functions, reasoning is easy: \(5\mapsto 10\mapsto 13\). If one stage reads a mutable reference or logs/writes to a DB, composition remains type-legal yet **does not create purity automatically**.

```java
// Anti-pattern when treating composition as freely reorderable:
// f.andThen(g) is not always equivalent to g.andThen(f).
// If f/g have side effects, reordering also alters effect timing.
```

## 12. Capturing Mutable State in Callbacks Can Break Referential Transparency

Consider two functions:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

IntUnaryOperator fixed = x -> x + 1;

AtomicInteger bonus = new AtomicInteger(1);
IntUnaryOperator dynamic = x -> x + bonus.get();
```

With `fixed`, considering integer arithmetic within the required non-overflowing range, the same input always yields the same output. With `dynamic`, the output also depends on `bonus` at runtime.

### 12.1. Memoization Is Safe Only When Keys Capture All Data Affecting the Result

```java
// Wrong if bonus can change:
// Map<Integer, Integer> cache = new HashMap<>();
// int run(int x) {
//     return cache.computeIfAbsent(x, dynamic::applyAsInt);
// }
```

Results are cached by `x`, yet the calculation also depends on `bonus`. When `bonus` changes, the cache silently returns stale values. The cache isn't "broken"; **the key does not model enough semantics**.

### 12.2. Caching by Data Version

```java
import java.util.Objects;
import java.util.function.IntUnaryOperator;

record PricingRule(long version, int bonus) {
    PricingRule {
        if (version < 0) {
            throw new IllegalArgumentException("Negative version");
        }
    }
}

static IntUnaryOperator forRule(PricingRule rule) {
    Objects.requireNonNull(rule, "rule");
    return x -> Math.addExact(x, rule.bonus());
}
```

When `PricingRule` is an immutable record, the callback is created for a **specific rule version**. A cache can key on `(version,input)` when each version fully determines the calculation inputs. If currency, catalog, or time windows also affect the formula, include them in the key/policy too.

### 12.3. Do Not Mistake Captured Reference Identity for a Cache Key

Two value objects with distinct references yet identical fields can yield the same result; one mutable object with the same reference yet modified fields can yield different results. **Reference identity does not automatically make a semantically valid cache key.** Rely on value immutability and explicit versions when needed.

## 13. Capturing in Async Processing: A Callback Can Run Many Business Steps Later

When calling `CompletableFuture.supplyAsync`, a callback is passed as a behavioral object; **work may run later on a different worker thread**. Thus you must decide whether to use **data at scheduling time** or **latest data at execution time**.

### 13.1. Snapshot Facts Before Scheduling

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AsyncSnapshotDemo {
    record Request(String id, List<String> tags) {
        Request {
            tags = List.copyOf(tags);
        }
    }

    static CompletableFuture<Integer> countTags(Request request) {
        // Captures a value frozen inside the record.
        Request fixed = request;
        return CompletableFuture.supplyAsync(
            () -> fixed.tags().size()
        );
    }

    public static void main(String[] args) {
        Request request = new Request(
            "R-1",
            List.of("A", "B")
        );
        System.out.println(countTags(request).join()); // 2
    }
}
```

This example uses `List<String>` with immutable `String`s. `Request`'s compact constructor copies the list, so within this scope the callback does not depend on a mutable `ArrayList` the caller could still alter. **Naming it `fixed` does not make a mutable object immutable**; safety here comes from **`Request`'s design**.

### 13.2. Avoid Capturing a Mutable Buffer the Caller Still Mutates

```java
// Anti-pattern lacking ownership boundaries:
//
// List<String> mutable = new ArrayList<>();
// CompletableFuture<Integer> task =
//     CompletableFuture.supplyAsync(mutable::size);
// mutable.add("A");
//
// Result depends on when the task runs and may suffer
// visibility issues without proper synchronization.
```

Nothing in `supplyAsync`'s contract guarantees the callback reads the list **before** or **after** the calling thread's `mutable.add`; behavior depends on scheduling and publication/synchronization. With `ArrayList`, concurrent reads and writes are unsafe.

### 13.3. Callbacks Can Run Multiple Times on Retries

```java
// Application-layer retry sketch:
// for (int attempt = 0; attempt < maxAttempts; attempt++) {
//     try {
//         return callback.get();
//     } catch (TransientFailure e) {
//         // Retry.
//     }
// }
```

If the callback captures a mutable counter or sends an email, retries can make increments/emails happen **other than once**. For safe retries, separate **pure decision logic** from **effects with idempotency keys**, or define explicit at-least-once/exactly-once semantics at the boundary.

### 13.4. Callbacks May Never Run Due to Cancellation or Upstream Failure

In an async pipeline, a stage may be canceled, fail upstream, or not be scheduled as expected. Never place mandatory actions (such as releasing out-of-scope resources or auditing) inside a callback merely because "it sits at the end of the chain" if the framework contract does not guarantee execution on every path.

For Java resources, `try-with-resources` or dedicated lifecycle hooks are clearer places to guarantee cleanup; for transaction audits, use mechanisms with matching durability guarantees.

## 14. Capturing and Concurrency: A Fixed Reference Does Not Prevent Data Races

An effectively final local reference does not make the underlying mutable object thread-safe.

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(x -> values.add(x));
```

In this code, `values` is still effectively final, so the lambda compiles. Yet multiple callbacks can invoke `ArrayList.add` concurrently on the **same object**. `ArrayList` provides zero thread-safety guarantees for unsynchronized concurrent writers: data loss, corrupted state, or exceptions can occur.

### 14.1. Data Races, Visibility, and Atomicity Are Related but Distinct

- **Data race:** multiple threads access the same shared mutable data without proper synchronization, with at least one write.
- **Visibility:** when one thread writes, does another thread observe the new value within memory model guarantees?
- **Atomicity:** is a multi-step operation observed as an indivisible unit without interleaving?

A `final` reference alone solves none of these. `AtomicInteger` provides atomic reads/writes/updates for **the single value it manages**, yet does not make a multi-field state unit atomically consistent.

### 14.2. Replace Side-Effect Accumulation with Contracted Collectors

```java
import java.util.List;

List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(x -> x * x)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
```

For a `List` source with encounter order, `toList` preserves element ordering as contracted. The framework manages result collection; no shared `ArrayList` mutated via `forEach` is needed.

### 14.3. Even "Reading Live State" Can Produce an Inconsistent Snapshot

```java
// Anti-pattern when two fields must belong to the same version:
//
// int min = config.minAge();
// int max = config.maxAge();
// return age -> age >= min && age <= max;
```

If a writer updates `config` between the two reads, `min` and `max` can come from **two different versions**. Both local variables are effectively final afterward, yet **the input snapshot is already inconsistent**.

The fix is grouping related fields into **one immutable value object**, safely published via a single contracted reference/transaction, and reading that one snapshot.

### 14.4. Publishing an Immutable Version with `AtomicReference`

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.IntPredicate;

record AgeRange(int min, int max) {
    AgeRange {
        if (min < 0 || max < min) {
            throw new IllegalArgumentException("Invalid range");
        }
    }
}

final class LiveAgeRules {
    private final AtomicReference<AgeRange> current =
        new AtomicReference<>(new AgeRange(18, 65));

    void replace(AgeRange next) {
        current.set(Objects.requireNonNull(next, "next"));
    }

    IntPredicate snapshotRule() {
        AgeRange range = current.get();
        return age ->
            age >= range.min() && age <= range.max();
    }

    IntPredicate liveRule() {
        return age -> {
            AgeRange range = current.get();
            return age >= range.min() && age <= range.max();
        };
    }
}
```

Both callbacks read **one complete `AgeRange`** for each predicate evaluation. `snapshotRule` freezes the version when creating the callback; `liveRule` fetches the version when called. `AtomicReference` gives visibility and atomic reference swaps, without automatically turning multiple external commits into a transaction.

**Subtlety:** `liveRule` calls `current.get()` **per invocation**. If a stream processes 100 records, different records may be checked against **different versions** if the rule updates mid-stream. If an entire batch needs **one version**, call `snapshotRule()` before starting.

### 14.5. Safe Publication of Closures Must Also Be Checked

If you create a callback holding references to state and pass it to another thread **through an unsynchronized mechanism**, you need **safe publication** so the receiving thread observes properly initialized fields. Tools like `ExecutorService.submit`, `CompletableFuture`, and `AtomicReference` provide contracted memory-consistency guarantees; publishing references via plain unsynchronized mutable fields can cause visibility bugs.

Even after safe publication, if the captured object **is still mutated unsynchronized by writers**, mutations must still be controlled via immutable snapshots, synchronization, or atomic state. **Safe publication ≠ future object immutability.**

### 14.6. `updateAndGet` and Re-Invoked Callbacks

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<AgeRange> current =
    new AtomicReference<>(new AgeRange(18, 65));

current.updateAndGet(old ->
    new AgeRange(old.min() + 1, old.max())
);
```

Updaters should be transformations **without mandatory side effects**: under CAS contention, they can be re-evaluated. Never send emails, record payments, or increment external counters inside an updater assuming it runs once.

## 15. Designing Callback APIs: Clarify Data, Timing, and Call Counts

An API accepting `Function` or `Supplier` should not document only input/output types. If callbacks can carry state, document **when and how many times** they may execute.

### 15.1. Three Designs with Different Contracts

```java
import java.util.function.Supplier;
import java.util.function.Function;

// A: Pass needed values directly into calculation.
static int calculate(int amount, int bonus) {
    return Math.addExact(amount, bonus);
}

// B: Build callback fixed for a given bonus.
static Function<Integer, Integer> fixedBonus(int bonus) {
    return x -> Math.addExact(x, bonus);
}

// C: Read bonus from supplier on every call.
static Function<Integer, Integer> liveBonus(
    Supplier<Integer> bonus
) {
    return x -> Math.addExact(x, bonus.get());
}
```

**A** puts dependencies directly in parameters. **B** packages a fixed dependency inside a closure. **C** is a **live** policy: the same `x` can yield different results if `supplier` returns different numbers across calls.

Never treat C as an equivalent refactor of B when the domain requires an immutable rule for an entire session.

### 15.2. Callbacks Can Be Called 0, 1, or Many Times

```java
import java.util.function.Supplier;

static <T> T tryTwice(Supplier<T> action) {
    try {
        return action.get();
    } catch (IllegalStateException firstFailure) {
        return action.get();
    }
}
```

This function **may call `supplier` once or twice**, retrying only `IllegalStateException`. It is an intentionally simple illustration, **not a production retry policy**. If `supplier` has side effects, outcomes depend on whether the first attempt failed before or after performing the effect.

If a library accepts a callback and states it "will retry on contention," the callback should be **pure or idempotent under the appropriate policy**.

### 15.3. Define When Configuration Is Sampled

Three business options:

- **Snapshot at registration:** callback is created with a fixed policy version used for its entire lifetime.
- **Snapshot per request:** each request picks a policy version at request start; every item in the request uses the same policy.
- **Live per item:** each callback invocation fetches current configuration, which can cause one batch to mix versions.

No single option fits every system. For example, **customer price quotes** usually need one consistent version for explainability; **operational threshold alerts** might intentionally read live state. Document the distinction in the contract.

### 15.4. Capturing a Mutable Object Can Even Alter Error Semantics

```java
// Sketch: supplier might itself perform I/O and throw:
// Function<String, Integer> f =
//     input -> input.length() + remoteSettings.currentBoost();
```

If you move `currentBoost()` from execution time to closure creation time as an optimization, **exceptions can surface earlier**, and I/O call counts change too. This is not merely a performance tweak; specify **when failures are allowed to occur**.

### 15.5. A HOF Cannot Enforce Purity Through `Function<T,R>` Alone

```java
import java.util.function.Function;

static <A, B, C> Function<A, C> chain(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    return value -> second.apply(first.apply(value));
}
```

This helper defines **invocation order**; yet if `first` or `second` has side effects, the helper cannot make them pure. In real APIs, use documentation, code reviews, domain type wrappers, immutable inputs, or contract tests to express and verify expectations.

## 16. Java 17 Case Study: Session-Consistent Discount Policy in Quoting

### 16.1. Business Problem

A store defines discount policies in **basis points**:

- `1000` basis points = **10%**.
- `2000` basis points = **20%**.
- Each line item has `sku`, unit price in cents, and quantity.
- One quote must apply **the exact same policy** to all lines, even if an admin updates configuration mid-operation.
- The quote must retain the **version**, produce immutable output data, and ensure exact totals per published rules.
- Discount cents are computed **per line**, rounded down to whole cents via integer division by `10000`.
- All `long` multiplications/additions check overflow via `Math.multiplyExact`/`Math.addExact`; overflowing inputs must fail rather than return wrong numbers.
- No database writes, clock reads, or notifications inside the quoting function.

**Trap to avoid:** creating a `Function<Line,PricedLine>` closing over a changing `AtomicReference` and calling `current.get()` for **each line**. When rules update between callback invocations, one quote can end up applying **two different versions**.

### 16.2. Good Flow: Snapshot the Policy Once

```text
               PolicyStore
              current: v=7
                    |
           one atomic get()
                    |
                    v
        PricingPolicy(version=7)
                    |
          create lineCalculator
                    |
           input snapshot lines
                    |
             map / calculate
                    |
                    v
          Quote(policyVersion=7)
          immutable priced lines
                    |
        PolicyStore may advance to v=8
        yet Quote v=7 stays unchanged
```

### 16.3. Standalone Program Runnable on Java 17

Create file `PricingCaptureDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

public final class PricingCaptureDemo {
    private PricingCaptureDemo() {}

    record Policy(long version, int discountBps) {
        Policy {
            if (version < 0 ||
                discountBps < 0 || discountBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record PricedLine(
        String sku,
        long originalCents,
        long discountCents,
        long payableCents
    ) {
        PricedLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                originalCents < 0 ||
                discountCents < 0 ||
                payableCents < 0 ||
                Math.addExact(discountCents, payableCents)
                    != originalCents) {
                throw new IllegalArgumentException(
                    "Invalid priced line"
                );
            }
        }
    }

    record Quote(
        long policyVersion,
        List<PricedLine> lines,
        long totalPayableCents
    ) {
        Quote {
            if (policyVersion < 0) {
                throw new IllegalArgumentException(
                    "Invalid policy version"
                );
            }
            lines = List.copyOf(lines);

            long actual = 0L;
            for (PricedLine line : lines) {
                actual = Math.addExact(
                    actual, line.payableCents()
                );
            }
            if (actual != totalPayableCents) {
                throw new IllegalArgumentException(
                    "Total does not match priced lines"
                );
            }
        }
    }

    static final class PolicyStore {
        private final AtomicReference<Policy> current =
            new AtomicReference<>(new Policy(7L, 1_000));

        Policy snapshot() {
            return current.get();
        }

        void replace(Policy next) {
            current.set(Objects.requireNonNull(next, "next"));
        }
    }

    // Higher-order function: returns a Function
    // capturing the exact Policy value object.
    static Function<Line, PricedLine> calculatorFor(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        // Capture the specific primitive value.
        final int discountBps = policy.discountBps();

        return line -> {
            long original = line.amountCents();
            long scaled = Math.multiplyExact(
                original, (long) discountBps
            );
            long discount = scaled / 10_000L;
            long payable = Math.subtractExact(
                original, discount
            );

            return new PricedLine(
                line.sku(), original, discount, payable
            );
        };
    }

    static Quote quote(
        PolicyStore store,
        List<Line> source
    ) {
        Objects.requireNonNull(store, "store");
        List<Line> input = List.copyOf(source);

        // Decision point for this quote's policy version.
        Policy policyAtStart = store.snapshot();
        Function<Line, PricedLine> calculator =
            calculatorFor(policyAtStart);

        List<PricedLine> priced = input.stream()
            .map(calculator)
            .toList();

        long total = 0L;
        for (PricedLine line : priced) {
            total = Math.addExact(
                total, line.payableCents()
            );
        }
        return new Quote(
            policyAtStart.version(), priced, total
        );
    }

    public static void main(String[] args) {
        PolicyStore store = new PolicyStore();
        List<Line> basket = new ArrayList<>();
        basket.add(new Line("BOOK", 1_000L, 2));
        basket.add(new Line("PEN", 250L, 2));

        // Version 7: 10% off each line.
        Quote first = quote(store, basket);
        System.out.println(first.policyVersion());    // 7
        System.out.println(first.totalPayableCents()); // 2250

        // Live configuration changes to version 8.
        store.replace(new Policy(8L, 2_000));

        // Caller also mutates basket, yet the old Quote stays stable.
        basket.add(new Line("ERASER", 100L, 1));
        Quote second = quote(store, basket);

        System.out.println(second.policyVersion());    // 8
        System.out.println(second.totalPayableCents()); // 2080
        System.out.println(first.totalPayableCents());  // 2250
        System.out.println(first.lines().size());       // 2

        try {
            first.lines().clear();
            throw new AssertionError("Quote should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Output List is unmodifiable.
        }

        System.out.println("PASS");
    }
}
```

### 16.4. Explaining Each Capture Boundary

1. `PolicyStore` holds the **live policy** inside `AtomicReference`: new requests can read new versions.
2. `quote` calls `store.snapshot()` **once** to get the `Policy` for that single quote.
3. `Policy` is a record of primitive fields with no mutable child objects; the chosen version's values cannot be mutated via another alias.
4. `calculatorFor` builds a `Function` capturing the **primitive `discountBps`**. Every line uses the same rate.
5. `List.copyOf(source)` preserves structure and line order at copy time, assuming the source stays stable during copying; `Line` is also a record containing only immutable values.
6. `stream().map(calculator).toList()` computes results using the same callback; no live config reads occur inside the mapper.
7. `Quote` checks the sum and freezes the list. Old quotes do not change when `basket` or `PolicyStore` updates after the call completes.

### 16.5. Why Does the Pricing Formula Still Have Limits?

`Math.multiplyExact(original, discountBps)` can throw `ArithmeticException` **on the intermediate multiplication**, even when the final mathematical discount fits in `long`. This is an **intentional overflow policy in the example**: refuse to proceed if the intermediate product overflows. In large-scale monetary domains, `BigInteger`/`BigDecimal` with explicit scale/rounding rules can be used.

With `discountBps=1000`, `BOOK` is `2000` cents, discount `200`, payable `1800`; `PEN` is `500`, discount `50`, payable `450`; total `2250`. With version 8 at 20% off, three lines including `ERASER` at `100` cents give an original total of `2600` and payable `2080`.

### 16.6. Mistake of Capturing `store` and Reading Policy per Item

```java
// Anti-pattern:
//
// Function<Line, PricedLine> liveCalculator = line ->
//     calculatorFor(store.snapshot()).apply(line);
//
// List<PricedLine> priced = input.stream()
//     .map(liveCalculator)
//     .toList();
```

If an admin updates the policy between mapper calls, **earlier and later lines** can be priced under different policies. Saying "every line uses the current policy" is **insufficient** to define an atomic quote; specify **current as of when**.

### 16.7. Limitations of the Example

- The example simulates a **pure pricing core and in-JVM policy snapshot**, without DB writes or event emission.
- `List.copyOf(source)` does not resolve concurrent source mutations from other threads during copying; callers must keep the source stable or apply ownership/synchronization.
- `AtomicReference` provides a snapshot of one reference at one point in time; it **does not** combine multiple external systems into a transaction.
- `version` is simply a supplied field; a real system must ensure every meaningful change increments versions consistently.
- The rule **per-line discount, integer division** differs from discounting the final total and rounding; never reorder arithmetic merely for performance optimization.
- Price and quantity are validated by constructors, yet totals and products can still overflow; the code fails per its exact-arithmetic policy.

## 17. Testing Capture by **Point in Time**, Not Just One Callback Call

A good test must distinguish these cases:

- **Same callback and input, unchanged state:** matching results.
- **Same callback and input, live state changed:** behavior may change if contract is live.
- **Snapshot callback and old input:** results must stay identical even when external state mutates.
- **Callback invoked late or on another thread:** ownership/visibility still hold.
- **Callback skipped or retried:** mandatory effects do not depend on implicit execution counts.

### 17.1. Testing Local Capture vs. Mutable Objects

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class CaptureContractTest {
    public static void main(String[] args) {
        int threshold = 10;
        java.util.function.IntPredicate fixed =
            x -> x > threshold;

        List<String> mutable =
            new ArrayList<>(List.of("A"));
        Supplier<Integer> live = mutable::size;

        List<String> snapshot = List.copyOf(mutable);
        Supplier<Integer> frozen = snapshot::size;

        if (!fixed.test(12) ||
            live.get() != 1 ||
            frozen.get() != 1) {
            throw new AssertionError("Initial state wrong");
        }

        mutable.add("B");
        if (live.get() != 2 || frozen.get() != 1) {
            throw new AssertionError("Capture contract wrong");
        }

        System.out.println("PASS");
    }
}
```

### 17.2. Testing Pricing Policy Versions

Place the following test in the **same package** as `PricingCaptureDemo`:

```java
import java.util.List;

public class PricingVersionTest {
    public static void main(String[] args) {
        var store = new PricingCaptureDemo.PolicyStore();
        var line = new PricingCaptureDemo.Line("A", 1_000L, 1);

        var first = PricingCaptureDemo.quote(
            store, List.of(line)
        );
        store.replace(new PricingCaptureDemo.Policy(8L, 2_000));
        var second = PricingCaptureDemo.quote(
            store, List.of(line)
        );

        if (first.policyVersion() != 7L ||
            first.totalPayableCents() != 900L ||
            second.policyVersion() != 8L ||
            second.totalPayableCents() != 800L) {
            throw new AssertionError("Policy leaked between quotes");
        }
        System.out.println("PASS");
    }
}
```

This test compares **two versions on the same input**; it does not depend on worker-thread timing or logs. An additional test can pass a mutable source and append a line **after the call** to confirm the prior report stays intact.

### 17.3. Testing Behavior at Error Boundaries

```java
// Contract checks:
// - Policy(-1, 1000) must be rejected.
// - Policy(1, 10001) must be rejected.
// - Line("A", -1, 1) must be rejected.
// - Line("A", Long.MAX_VALUE, 2).amountCents()
//   must throw ArithmeticException.
// - Quote with mismatched total must be rejected.
```

These tests protect **data semantics**, not just capture timing. If an "optimization" swaps exact currency arithmetic for signed wraparound multiplication, the contract is broken even if it runs faster.

### 17.4. Coordinated Async Testing Without `Thread.sleep` "Luck"

When verifying that a callback uses the **snapshot from scheduling time**, use `CountDownLatch` / test-controlled executors to enforce event ordering instead of spawning threads, sleeping a few milliseconds, and hoping timing lines up. Design the test so it:

1. Creates policy snapshot `A`.
2. Creates a callback capturing `A`.
3. Updates live state to `B`.
4. Lets the callback run.
5. Asserts it used `A` if snapshot-contracted, or `B` if live-contracted and read occurred after the update.

This also clarifies that the test verifies **data-selection timing**, not an accidental result under one thread schedule.

### 17.5. Property-Based Testing for Pure Factories

For valid `Policy` and non-overflowing `Line` values, generate seeded random data and assert:

- `discountCents + payableCents == originalCents`.
- `0 <= discountCents <= originalCents`.
- Every line of the same quote uses the same `policyVersion` per quote-level snapshot.
- A quote does not change when `PolicyStore` updates after creation.
- Input stays untouched, and output rejects mutations via `Quote.lines()`.

Random tests do not prove every state; they **complement** value-object invariants and reasoning about capture timing.

## 18. Misconceptions That Lead to Closure Bugs

| Misconception | Accurate understanding |
| --- | --- |
| "Lambdas automatically snapshot all surrounding variables." | Only needed items are captured; semantics depend on language and data types. |
| "Java capturing an object means copying the object." | It holds the **reference value**, not a deep copy of the object. |
| "`final` means the object cannot change." | `final` only fixes the variable/field reference per rules; mutable objects can still be modified. |
| "Effectively final bans all mutation." | It forbids reassigning captured locals/parameters, not calling `list.add`. |
| "Same callback reference and argument always yield the same output." | False if the callback reads mutable state or I/O. |
| "Closures used after the creating function returns lose local variables." | Closures retain what they need to execute after the creating scope ends. |
| "Capturing a local and reading an instance field are identical." | Locals must be effectively final; fields can change and are read when the callback runs. |
| "`this` inside a lambda is the new lambda object." | In Java lambdas, `this` is the enclosing instance; anonymous classes differ. |
| "`list::size` is identical to `() -> list.size()` in every case." | Bound references evaluate the receiver on creation; lambdas read locals/fields by their own semantics. |
| "Reassigning a local after `list::size` is always forbidden." | Bound method references evaluate the receiver on creation; the local can be reassigned afterward. |
| "Method references snapshot list contents." | They retain the receiver; the receiver's contents may still be mutable. |
| "Converting a lambda to a method reference preserves exception timing." | A `null` bound receiver can throw upon creation instead of upon invocation. |
| "Capturing `i` in Java's basic `for` works like JS `let`." | Java `i++` breaks effectively final; JS `let` has per-iteration bindings. |
| "JS `var` in loops gives each callback its own value." | In the classic pattern, callbacks share one binding and see the final value. |
| "JS `const` makes objects immutable." | `const` forbids reassigning the binding, not mutating object properties. |
| "TypeScript `readonly` freezes objects at runtime." | Mainly a type constraint; mutable aliases may still exist. |
| "`AtomicInteger` makes a lambda pure." | It gives atomic state access; results can still vary between calls. |
| "`List.copyOf` deep-copies every element." | Structural snapshot only; references to mutable elements remain shared. |
| "Streams start executing when `map` or `filter` is called." | Intermediate operations are lazy; terminal operations consume when needed. |
| "Callbacks in `map` are guaranteed to run for every item." | `count()` can skip traversal/mappers if unnecessary to determine size. |
| "`parallelStream` letting workers add into an `ArrayList` is safe." | Shared `ArrayList` does not support unsynchronized concurrent writers. |
| "Atomic state on one field guarantees multi-field consistency." | Use one shared snapshot/transaction when multiple fields form a unit. |
| "If a closure captures an object, safe publication isn't needed." | Cross-thread handoff still requires memory visibility per contract. |
| "Snapshotting at request start makes DB commits atomic." | Snapshots guide decisions; commits still need version checks or transactions. |
| "A callback in a retry loop runs at most once." | Retries/CAS can re-invoke; side effects need idempotency policies. |
| "Higher-order functions are automatically pure functions." | They merely accept/return functions; callbacks can depend on state. |
| "Capturing live config is always wrong." | Can be right for intentional UI/monitoring; document contract and synchronization. |
| "Capturing a snapshot is always best." | Can cause stale policy if business logic wants live reads; pick the right timing. |
| "Caching solely by argument works for any lambda." | Must include captured data, versions, or invalidation policies. |
| "Logging every callback run gives exact business counts." | Callbacks can be skipped, short-circuited, or run in parallel; use results or boundary metrics. |
| "A lambda without explicit fields holds no objects." | It can retain a receiver/closure via references, extending object lifetimes. |
| "Once a callback is registered, it is guaranteed to run." | Cancellation, upstream errors, lifecycle, or library policy can prevent invocation. |

## 19. Data Design to Avoid Hidden Mutable Captures

Depending on requirements, pick one of these strategies:

### 19.1. Pass Data as Pure Parameters

```java
static int payable(int original, int fixedDiscount) {
    return Math.subtractExact(original, fixedDiscount);
}
```

All facts affecting the output live in inputs. This is simple to test and cache by complete keys.

### 19.2. Build Closures from Immutable Policies

```java
import java.util.function.IntUnaryOperator;

record Discount(int cents) {
    Discount {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative discount");
        }
    }
}

static IntUnaryOperator withDiscount(Discount value) {
    return original ->
        Math.subtractExact(original, value.cents());
}
```

The closure has a fixed dependency on a value object. If non-negative totals must be enforced, add domain validation; do not treat this subtraction snippet as full payment logic.

### 19.3. Copy Mutable Inputs at Boundaries

```java
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

static Predicate<String> allowed(Set<String> blocked) {
    Set<String> snapshot = Set.copyOf(blocked);
    return sku -> !snapshot.contains(sku);
}
```

`Set.copyOf` detaches the **structure** of the key set. With immutable `String`s, this is an appropriate value snapshot. If the source contains mutable child objects, consider deeper conversion. `Set.copyOf` rejects `null`, so document nullability policies too.

### 19.4. Encapsulate Mutable State in a Clear Owner

Snapshots are not always needed. For instance, a real-time counter:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

final class EventCounter {
    private final AtomicLong total = new AtomicLong();

    void eventArrived() {
        total.incrementAndGet();
    }

    LongSupplier liveCount() {
        return total::get;
    }
}
```

Here the public API **intentionally** returns a live reader; concurrency for the counter itself is handled by `AtomicLong`. The callback is impure, yet `liveCount`'s contract is clear, and state stays encapsulated in its owner instead of letting callers mutate `total` directly.

### 19.5. Use Immutable Snapshots for Multiple Related Values

```java
record FeatureRules(long version, boolean enabled, int limit) {
    FeatureRules {
        if (version < 0 || limit < 0) {
            throw new IllegalArgumentException("Invalid rules");
        }
    }
}
```

Instead of letting callbacks read `enabled` and `limit` sequentially from two mutable fields that can change independently, fetch one atomically published `FeatureRules` at the start of the operation. This guarantees the components read belong to the **same snapshot**, provided the publisher maintains invariants.

### 19.6. Do Not Hold Resource Handles Beyond Allowed Lifetimes

```java
// Anti-pattern:
//
// Supplier<String> readLine;
// try (BufferedReader reader = Files.newBufferedReader(path)) {
//     readLine = () -> reader.readLine(); // also checked IOException issue
// }
// readLine.get(); // reader closed before callback is called.
```

Besides `readLine()` throwing checked `IOException` incompatible with `Supplier.get()`, the callback keeps a reference to an **already-closed resource**. This shows capture does not own resource lifecycles.

To return data after closing a file, read and return a **value snapshot**. For lazy streaming, the API must clarify who owns and closes the resource, handles exceptions, and cancels.

### 19.7. Ownership and Callback Lifetimes

A callback registered on an event bus can outlive the screen that created it. If the callback captures `this`, the whole screen or a large object graph can stay reachable. Consider:

- Is there an `unsubscribe`/`close` API?
- Who is responsible for unregistering the listener?
- Does the callback only need a few immutable values, or is it retaining an entire service/view model?
- Does the event bus hold callbacks strongly or weakly per contract?
- When the callback is no longer needed, are registry entries and resources released?

This is a trade-off between **closure convenience** and **resource lifecycle management**, not a reason to ban callbacks.

## 20. Reasoning Flowchart Before Passing a Callback Through an API

```text
         A HOF accepts a callback
                   |
                   v
       What data does the callback read?
              /          \
        parameters      external
            |               |
            v               v
     Same semantics?   What data is captured?
            |           /            \
            |        value         reference
            |          |               |
            |     immutable?        mutable?
            |          |               |
            |       Yes/No      Who else has aliases?
            |                          |
            |                Is a snapshot needed?
            |                          |
            +------------+-------------+
                         |
                         v
              When is the callback called?
               /       |         \
             now     later    in parallel
               \       |         /
                v      v        v
          errors/visibility/identity
                         |
                         v
               Are there side effects?
                  /           \
                 No           Yes
                  |            |
           verify values   define counts,
             and laws      order, retry/errors
                  \            /
                   v          v
                 Test the contract
```

### 20.1. Pre-Code-Review Questions

1. Does the callback-creating function read a **current field** into a local, or will the callback **read the field on every run**?
2. For local references, is the underlying object still mutable? Who else holds aliases?
3. Can the callback run after source/config changes?
4. If every item needs the same version, is **one batch/request-level snapshot** captured?
5. If the callback runs in parallel, is captured state safe for concurrency?
6. If the callback is retried or short-circuited, will business side effects break?
7. If callback results are cached, are captured state/versions part of the key or invalidation policy?
8. If the callback is retained long-term, does it unnecessarily pin receivers/services/resources?
9. Can a test prove behavior **before and after external mutation**?
10. When using method references, when is the receiver evaluated and when could `null` fail?

### 20.2. Rule of Thumb: Snapshot vs. Live

| Goal | Choice | Reason |
| --- | --- | --- |
| Fixed quote for one session | Immutable policy snapshot | All lines follow the same version |
| Send email from approved template | Template snapshot/version | Explains and reproduces exact content |
| Current clock on screen | Live source per invocation | Changing time is the requirement |
| Current online user count | Live metric with concurrency contract | Latest value is what matters |
| Replay a historical event | Immutable event payload + metadata | Avoids reading current state |
| Per-request authorization | Snapshot or live per security needs | Must pick explicit effective timing |
| Sort a batch by weights | Snapshot comparator weights | Guarantees consistent ordering relation |
| Parallel computation over data | Immutable inputs, pure mapper | Easy to split and verify |
| Registering a long-lived listener | Minimal capture + lifecycle cleanup | Avoids retaining whole object graphs |

### 20.3. Snapshots Do Not Replace Transactions

Suppose a callback decides "order accepted" from stock snapshot version 7. After computing, stock might advance to version 8. To reserve stock, storage must still **check version/conditions at commit time** or return a conflict. Snapshots make decisions pure, yet never let you skip consistency/atomicity when updating external state.

## 21. Practice Exercises with Solutions

### Exercise 1 — Identifying Higher-Order Functions

```java
static int compute(
    int input,
    java.util.function.IntUnaryOperator operation
) {
    return operation.applyAsInt(input);
}
```

**Question:** Is this a higher-order function? Why?

**Answer:** Yes. `compute` accepts a value representing a function (`IntUnaryOperator`) and invokes it. Presence of `IntUnaryOperator` does not guarantee `operation` is pure; the callback can still read or mutate external state.

### Exercise 2 — Capturing a Local Primitive

```java
int bonus = 5;
java.util.function.IntUnaryOperator f = x -> x + bonus;
System.out.println(f.applyAsInt(10));
```

**Answer:** Prints `15`. `bonus` is an effectively final local and the callback captures `5`.

### Exercise 3 — Reassigning a Local After Capture

```java
int bonus = 5;
java.util.function.IntUnaryOperator f = x -> x + bonus;
bonus = 7;
```

**Question:** Does the code compile?

**Answer:** No. `bonus` is reassigned, so it is not effectively final. To keep a callback fixed at `5`, declare `final int capturedBonus = bonus` and capture `capturedBonus`; afterward `bonus` can be changed.

### Exercise 4 — Capturing a Reference to a Mutable List

```java
List<String> data = new ArrayList<>(List.of("A"));
Supplier<Integer> count = data::size;
data.add("B");
System.out.println(count.get());
```

**Answer:** Prints `2`. `count` retains the list receiver; the list is mutated through the `data` alias. This is not a size snapshot.

### Exercise 5 — Does `final` Prevent Object Mutation?

```java
final List<String> data = new ArrayList<>();
data.add("A");
```

**Answer:** `data.add("A")` is valid. `final` prevents reassigning variable `data`, not mutating `ArrayList`. Used in parallel callbacks, `final` also provides no thread safety.

### Exercise 6 — Distinguishing Snapshot and Live

```java
List<String> source = new ArrayList<>(List.of("A"));
Supplier<Integer> live = source::size;
List<String> saved = List.copyOf(source);
Supplier<Integer> fixed = saved::size;
source.add("B");
```

**Question:** What do `live.get()` and `fixed.get()` return?

**Answer:** `2` and `1`. `saved` detaches collection structure from source mutations. This is safe for size; `List.copyOf` does not deep-copy mutable elements.

### Exercise 7 — Dynamic Field vs. Local Snapshot

An instance has `int threshold = 10`. Callback A is `x -> x > threshold`; callback B is created after `int captured = threshold` as `x -> x > captured`. Then the field increases to `20`. For `x=15`, what do A and B return?

**Answer:** A returns `false` because it reads the updated field `20`; B returns `true` because it holds `10`. If modified from another thread, visibility/synchronization is also required. This is a difference in value-selection timing, not callback signature.

### Exercise 8 — `this` Inside a Lambda

```java
final class Counter {
    int value = 7;

    Runnable reader() {
        return () -> System.out.println(this.value);
    }
}
```

**Question:** What does `this` point to?

**Answer:** The enclosing `Counter` instance. Storing the lambda long-term can extend that instance's lifetime. In an anonymous class, `this` would point to the anonymous class instance instead of `Counter`.

### Exercise 9 — Bound Method Reference and Local Reassignment

```java
List<String> chosen = new ArrayList<>(List.of("A"));
Supplier<Integer> length = chosen::size;
chosen = new ArrayList<>(List.of("X", "Y"));
System.out.println(length.get());
```

**Question:** Does this compile, and what does it print?

**Answer:** Yes. A bound method reference evaluates and grabs the old list receiver upon creation. Reassigning local `chosen` does not swap the captured receiver; `length.get()` prints `1`. Changing `chosen::size` to `() -> chosen.size()` in the same code fails local capture due to reassignment.

### Exercise 10 — Bound Receiver Does Not Freeze Contents

```java
List<String> a = new ArrayList<>(List.of("A"));
Supplier<Integer> size = a::size;
a.add("B");
```

**Answer:** `size.get()` is `2`. The receiver is still the old list object, yet that object's state changed. To keep `1`, capture `int n = a.size()` or snapshot the collection.

### Exercise 11 — Method References and NPE Timing

```java
List<String> absent = null;
// Supplier<Integer> bound = absent::size;
Supplier<Integer> delayed = () -> absent.size();
```

**Question:** How do they differ regarding `null` errors?

**Answer:** The bound expression `absent::size` can throw `NullPointerException` **immediately when the method reference is created**, because the receiver expression is evaluated there. The lambda `() -> absent.size()` constructs normally and fails only when `delayed.get()` is called. This is a shift in error-timing semantics during refactoring.

### Exercise 12 — Java Basic `for`

```java
// Does not compile:
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
```

**Answer:** `i` is incremented via `i++` and thus not effectively final. Use `int snapshot = i` inside the body and `callbacks.add(() -> snapshot)` so each callback captures that iteration's index.

### Exercise 13 — Java Enhanced `for`

```java
List<Supplier<String>> callbacks = new ArrayList<>();
for (String name : List.of("A", "B", "C")) {
    callbacks.add(() -> name);
}
```

**Answer:** The callbacks return `"A"`, `"B"`, `"C"` in stored order. Each iteration's element variable can be captured validly as long as it is not reassigned in the body.

### Exercise 14 — JavaScript `var` in Loops

```js
const functions = [];
for (var i = 0; i < 3; i++) {
  functions.push(() => i);
}
console.log(functions.map(f => f()));
```

**Answer:** `[3, 3, 3]`. Callbacks read the shared `var` binding `i` after the loop ends.

### Exercise 15 — JavaScript `let` in Loops

```js
const functions = [];
for (let i = 0; i < 3; i++) {
  functions.push(() => i);
}
console.log(functions.map(f => f()));
```

**Answer:** `[0, 1, 2]`. `let` in a basic `for` loop creates per-iteration bindings. Do not blindly assume this applies to a Java local updated via `i++`.

### Exercise 16 — JavaScript `const` and Object Aliasing

```js
const policy = { rate: 10 };
const fee = price => price * policy.rate / 100;
policy.rate = 20;
console.log(fee(100));
```

**Answer:** `20`. `const` only prevents reassigning the `policy` binding, not mutating properties. For a snapshot, capture number `const fixedRate = policy.rate` and build `fee` from `fixedRate`.

### Exercise 17 — TypeScript `readonly`

```ts
type Rules = { readonly min: number };
const mutable = { min: 10 };
const rules: Rules = mutable;
const matches = (x: number) => x >= rules.min;
mutable.min = 20;
```

**Answer:** `matches(15)` is `false`. `readonly` is checked through `rules` at compile time, yet `mutable` still mutates the same runtime object. Type annotations do not create deep immutable snapshots.

### Exercise 18 — Lazy Streams and Live Config

```java
AtomicInteger minimum = new AtomicInteger(10);
Stream<Integer> s = List.of(5, 15, 25).stream()
    .filter(x -> x >= minimum.get());
minimum.set(20);
List<Integer> result = s.toList();
```

**Answer:** `result` is `[25]` in this single-threaded program because the predicate is evaluated when the terminal operation consumes the Stream, after `minimum` was set to `20`. To get `[15,25]`, capture `int fixed = minimum.get()` before the update.

### Exercise 19 — `count()` and Side Effects in `map`

```java
long n = List.of("A", "B", "C").stream()
    .map(x -> {
        sendAudit(x);
        return x;
    })
    .count();
```

**Question:** Is `sendAudit` guaranteed to run three times?

**Answer:** No. `count()` can determine source size without calling the mapper because `map` does not change element count. `sendAudit` here is an illustrative application function. Mandatory audits must run in a dedicated effect-orchestration path with explicit count, error, and idempotency contracts.

### Exercise 20 — `Predicate` Relying on a Mutable Set

```java
Set<String> blocked = new HashSet<>(Set.of("A"));
Predicate<String> allowed = id -> !blocked.contains(id);
blocked.clear();
```

**Answer:** `allowed.test("A")` returns `true` after `clear()`. The callback captured a reference to a mutable `Set`. For a fixed rule, snapshot `Set.copyOf(blocked)` at rule creation time and capture that snapshot.

### Exercise 21 — Nested Aliases Despite Copying the List

```java
record Label(String name) {}
// Contrast with a MutableLabel class with a mutable name field:
// List<MutableLabel> copy = List.copyOf(source);
// source.get(0).name = "changed";
```

**Question:** Why is `List.copyOf` not enough?

**Answer:** Because it only protects the List structure and does not deep-copy mutable elements. If the source contains `MutableLabel`, another alias can still mutate the same inner object. Use a `Label` record or copy/convert elements into immutable values.

### Exercise 22 — Parallel Streams and Captured `ArrayList`

```java
List<Integer> shared = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .forEach(shared::add);
```

**Answer:** Risks data races/lost updates because `ArrayList` is not designed for unsynchronized concurrent writers. An effectively final `shared` or bound method reference **does not fix** thread safety. To produce a result list, use `map(...).toList()` or an appropriate `Collector`.

### Exercise 23 — Consistency of a Field Pair

A callback sequentially reads `config.minAge()` and `config.maxAge()` from a mutable object while a writer updates it. Do both numbers always belong to the same version?

**Answer:** No. Updates can interleave between the two reads. Capturing them into two effectively final locals does not fix an already inconsistent snapshot. Publish an immutable value object like `AgeRange(min,max)` via an atomic reference/transaction and snapshot it **once**.

### Exercise 24 — Does `AtomicInteger` Make a Callback Pure?

```java
AtomicInteger value = new AtomicInteger(1);
IntSupplier f = value::get;
value.set(2);
```

**Answer:** `f.getAsInt()` reads `2`. `AtomicInteger` guarantees specific atomic operations and visibility, yet the callback still depends on live state. **Thread-safe** does not mean **pure** or **same input yields same output**.

### Exercise 25 — Input-Only Cache Missing Version

A program caches `calculate(amount)` keyed only by `amount`, while the calculation reads mutable `discountPercent`. What happens when the discount changes?

**Answer:** The cache can return stale results from the old version because **actual inputs are `(amount, policy)`**, not `amount` alone. Include snapshot/policy version in the key, implement proper invalidation, or pass policy explicitly.

### Exercise 26 — CAS Callbacks and Retries

`AtomicReference.updateAndGet` uses a lambda to compute new state. Can you send an email inside the lambda and trust it sends exactly once?

**Answer:** No. The updater may be re-evaluated if CAS fails under contention. Keep state transitions pure, and move emails/audits to an effect path with explicit idempotency and policies.

### Exercise 27 — Memory Leaks via Captured `this`

A UI screen registers a listener on a singleton event bus. The listener is a lambda calling `this.render()`. Why might the screen fail to be garbage-collected after closing?

**Answer:** The event bus retains a reference to the callback, which keeps an access path to the screen's `this`, leaving the screen reachable. Fix: properly `unsubscribe` per lifecycle, capture only needed data, or redesign subscriptions. Do not rely on a `final` keyword to solve retention.

### Exercise 28 — Choosing Policy Timing for a Quote

A 100-line cart is priced while an admin might switch a promo from 10% to 20%. When should the policy be captured if each quote must be consistent?

**Answer:** Take **one immutable policy snapshot** at the start of quoting and build a calculator for that snapshot; all lines use that same policy/version. Do not call `store.current()` per item. At commit time for price/inventory, still enforce validity rules, transactions, or version checks per domain.

### Exercise 29 — Comparing Two Ways to Build a Callback from a State Holder

```java
Supplier<Integer> first = holder.currentList()::size;
Supplier<Integer> second =
    () -> holder.currentList().size();
```

**Question:** What differs when `holder` swaps its underlying list?

**Answer:** `first` evaluates `holder.currentList()` **when creating the bound reference**, pinning that list receiver. `second` calls `holder.currentList()` **on every invocation**, so it follows the new list. Both can still observe mutations inside whichever list each callback actually reads. `holder` is a hypothetical object with a matching getter.

### Exercise 30 — Writing a Capture Contract Test

Design a test for `Function<Line,PricedLine>` that must use a fixed policy version and receive input from a mutable source.

**Suggested solution:**

1. Create `Policy(version=7, discountBps=1000)` and build the callback from the factory.
2. Price a `1000`-cent line under version 7, expecting payable `900`.
3. Create a new policy version 8 (20% off) without mutating version 7's object.
4. Re-invoke the old callback with the same line; it must still return `900`.
5. Build a new callback for version 8; payable must be `800`.
6. For collection inputs, mutate the source after quoting completes and assert the old quote retains its original data.
7. Check `null`/overflow, unchanged inputs, unmodifiable outputs, and preserved version.

This test verifies the **capture-timing contract** by values, without using `Thread.sleep` or log-line counts as ground truth.

## 22. Checklist When Designing and Evaluating Closures and Callbacks

### 22.1. Scope and Capture Semantics

1. **Which scope creates the callback?** Which variables come from enclosing scopes?
2. **Are Java local variables `final`/effectively final?** Are they reassigned after capture?
3. **Is captured data a primitive value or an object reference?** Never confuse capturing a reference with deep copying.
4. **Does the callback use an instance field or a local snapshot?** Fields may be re-read at invocation time.
5. **Is `this` captured?** Long-lived callbacks can retain the instance and large object graphs.
6. **Is a bound method reference or lambda used?** Method reference receivers are evaluated on creation, whereas lambdas can read fields at invocation time.
7. **Can the receiver be `null`?** Refactoring between `obj::method` and `() -> obj.method()` can shift NPE timing.
8. **Do callbacks in loops capture per-iteration values?** Java basic `for`, enhanced `for`, and JS `var`/`let` behave differently.
9. **Are you applying the wrong language's capture rules?** Java effectively final differs from JS `let` live bindings.

### 22.2. Mutability and Ownership

10. **Is the captured object still mutable?** `final`/`const` do not freeze objects.
11. **Who else holds a mutating alias?** Callers, caches, listeners, repositories, other threads?
12. **Is there nested mutable data?** `List.copyOf` does not deep-copy elements.
13. **Do you need a structural snapshot or deep copy?** Choose the right abstraction instead of copying blindly.
14. **Can mutable objects be replaced with immutable value objects?** Records of primitive/immutable components are easier to reason about.
15. **Is a mutable accumulator kept local and frozen before returning?** Never leak builders outside.
16. **Does a snapshot need to preserve order or duplicates?** `Set.copyOf`/`Map.copyOf` have different semantics from `List`.
17. **Is ownership documented?** Is the callback allowed to retain references after the call returns?
18. **Are resource handles captured?** Ensure streams/connections/files are not closed before callback execution.

### 22.3. Timing, Invocation Count, and Purity

19. **Does the callback run immediately, later, or only when a terminal consumes?** Stream intermediate operations are lazy.
20. **Can the API skip calling the callback?** Short-circuiting, cancellation, errors, or optimization skipping.
21. **Can the API call the callback multiple times?** Retries, CAS updaters, collectors/comparators may re-evaluate per contract.
22. **Does the callback have mandatory side effects?** Never put audits/emails/payments where call counts are not guaranteed.
23. **Does the callback read live state or use a snapshot?** Document temporal semantics explicitly.
24. **Does a batch require a single version?** Snapshot the policy once for the batch rather than reading per item.
25. **Does the same input guarantee the same output?** Check clocks, RNG, I/O, and captured mutable references.
26. **Do hidden dependencies break memoization?** Keys must include all relevant inputs/versions or invalidation policies.
27. **If replacing a lambda with a method reference, do errors/receivers change?** Do not treat every syntax refactor as behaviorally identical.

### 22.4. Concurrency and Observability

28. **Can the callback run on multiple workers?** Avoid shared unsynchronized `ArrayList`/`HashMap`.
29. **Is captured state safely published?** Do not rely on unsynchronized mutable fields.
30. **Are there data races on captured objects?** Effectively final references do not fix races.
31. **Do multiple fields need to be read from the same version?** Use an immutable snapshot object rather than separate reads.
32. **Is an atomic commit needed after snapshot decisions?** Prevent TOCTOU / lost updates.
33. **Are `AtomicInteger`/`AtomicReference` being mislabeled as purity?** They give concurrency semantics, not immutable state.
34. **Do CAS updaters have side effects?** They can re-run under contention.
35. **Are per-item Stream logs used as business record counts?** Callbacks may be skipped; do not use them as business metrics.

### 22.5. Testing, APIs, and Operations

36. **Is the callback tested before and after mutable state changes?** Distinguish snapshot from live.
37. **Are bound method references tested when fields/locals are reassigned?** Verify when the receiver is chosen.
38. **Are nested aliases and getters returning mutable references tested?** Prevent boundary regressions.
39. **Are outputs and exceptions tested per contract?** Do not test only that a callback ran.
40. **Is concurrency tested with controlled synchronization?** Avoid single runs or lucky `Thread.sleep` waits.
41. **Do long-lived listeners have cleanup?** `unsubscribe`/`close` when the owner's lifecycle ends.
42. **Does the API document snapshot vs. live, thread safety, and retries?** Never leave callers guessing.
43. **Are copy costs vs. live-state complexity balanced?** Benchmark only alternatives with identical contracts.
44. **Is the code clear enough for others to reason about?** HOFs shine when data dependencies are explicit.
45. **When domain config updates, when does the new version take effect?** Define creation time, request start, per item, or commit time.

## 23. Summary of Key Ideas and Conclusion

### 23.1. Four Sentences to Remember

**First:** Java lambdas can capture **final/effectively-final local variable values**; for reference-typed locals, that value is the **object reference**, not a copy of the object.

**Second:** an unchanging reference does **not** prevent the underlying object from changing via another alias. `final List`, records holding mutable Lists, `const`, and TypeScript `readonly` each have their own limits.

**Third:** when a callback uses an **instance field or a mutable state holder**, it can read the **current value at invocation time**, not the value at creation time. Bound method references select their receiver at creation time, yet do not freeze the receiver's state.

**Fourth:** callbacks may run **late, repeatedly, never, or in parallel**. Thus side effects, memoization, and data consistency must be designed around **contracts for timing, invocation count, and ownership**.

### 23.2. Closing Diagram

```text
       Callback factory
             |
        needed data
          /      \
         /        \
  immutable value   mutable object reference
        |                  |
        v                  v
  capture snapshot    remaining aliases/writers?
        |               /       \
        |              No       Yes
        |               |          |
        |         stable per   read live or
        |         contract     snapshot/ownership
        |                          |
        +------------+-------------+
                     |
             Callback invoked
             /      |       \
           now    later   parallel
                    |
              results / errors /
            side effects explicitly
                 verified
```

### 23.3. A Practical Decision Pattern at Work

Suppose you see:

```java
List<Result> results = inputs.stream()
    .map(callback)
    .toList();
```

Do not ask only "does `callback` have type `Function<Input,Result>`?". Ask:

- Does `callback` capture **immutable values** or **mutable references**?
- If something else updates policy right before or during the terminal operation, are results allowed to change?
- If `stream()` changes to `parallelStream()` one day, is `callback` still non-interfering and thread-safe?
- If logging is added inside `callback`, are log line counts part of the contract?
- If results must be replayed, can the **input version/snapshot** be persisted?

Once these questions have clear answers, higher-order functions cease to be "variable-hiding magic" and become **a clear tool for expressing dependencies and composition**.

**Conclusion:** functional programming thinking does not demand banning callbacks or banning all mutable state. It requires knowing **what is a value**, **what is a reference to mutable state**, and **where those changes are observable**. Choose snapshot capture when stable results are needed, choose live readers when business logic genuinely wants current state, use immutable value objects or ownership to control aliases, and keep mandatory effects at boundaries with explicit error, retry, and transaction contracts. That way, lambdas and higher-order functions remain both concise and safe to reason about, test, reuse, and scale.
