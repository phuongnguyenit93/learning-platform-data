# Closures: Functions with Their Captured Environment

A higher-order function can take a function as an argument or return a new function. But what happens when the new function **uses a variable declared in an outer scope**, even after the scope that created it has ended? The answer is a **closure**: a function value bundled with the bindings from the lexical environment that the function needs to operate.

Closures appear in Java lambdas, method references, callbacks, filter builders, event handlers, and APIs such as `Stream.map`, `Predicate.and`, or `Function.compose`. They are very convenient for **packaging configuration into a function**, building specialized transformations, and composing algorithms. However, the captured environment may hold **mutable references**, keep objects alive longer than expected, or cause state contention when shared across threads. A closure **does not automatically equate to a pure function**.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content helps build functional programming thinking from a language-model perspective: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and reasoning about side effects along with trade-offs when implementing in Java. The main examples use **Java 17**; a few comparisons with JavaScript/TypeScript are included to separate the closure principle from Java's syntactic constraints.

**Learning objectives:** Distinguish parameters, local variables, free variables, and lexical environments; explain how closures are formed; use lambdas to create preconfigured functions and partial application; understand the `final/effectively final` rule in Java; distinguish stateful closures from pure closures; control lifetime, memory retention, and concurrency; write tests covering both return values and side effects.

> **Key takeaway:** A closure can be understood as **a behavior + its captured context**. The context may consist of immutable values, object references, or access paths to state. It lives long enough for the function to keep operating. To reason about purity, one must examine **what the closure reads and writes**, not just the signature of the functional interface.

## 1. What Is a Closure?

Suppose a function creates a new function:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addBy(int amount) {
    return x -> x + amount;
}
~~~

~~~java
IntUnaryOperator addTen = addBy(10);
IntUnaryOperator addFive = addBy(5);

System.out.println(addTen.applyAsInt(7));  // 17
System.out.println(addFive.applyAsInt(7)); // 12
~~~

Once `addBy(10)` has finished, the `amount` parameter of that call is no longer present as a parameter of the `applyAsInt(7)` call. Yet the returned lambda still **uses amount=10**. That is closure behavior.

This can be depicted as:

~~~text
addBy(10)
    |
    +--> behavior code: x -> x + amount
    |
    '--> captured environment: amount = 10
                 |
                 v
           closure addTen
                 |
                 +-- applyAsInt(7) -> 17
                 '-- applyAsInt(2) -> 12
~~~

Two closures with the same lambda expression but **different contexts** can produce different results. We can think of each closure as a function that has been preconfigured in advance.

At the mathematical model level, suppose a function expression has an input `x` and environment bindings `e`:

\[
\operatorname{closure}=(\operatorname{code},\operatorname{environment})
\]

and the function invocation uses the environment attached to the closure:

\[
\operatorname{apply}(\operatorname{closure},x)
=\operatorname{evaluate}(\operatorname{code},x,\operatorname{environment}).
\]

This is a **semantic model**, not a guarantee that the JVM will always represent a lambda as a physical object containing a field named `amount`. The JVM/JIT is free to optimize storage or instantiation as long as it preserves the specified behavior.

## 2. Free Variables and the Lexical Environment

In the expression:

~~~java
x -> x * multiplier + offset
~~~

`x` is declared as a parameter of the lambda. If `multiplier` and `offset` are declared in an outer scope, they are **free variables with respect to the lambda expression** that must be resolved from the environment where the lambda was created.

Example:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator transform(
        int multiplier,
        int offset
) {
    return x -> x * multiplier + offset;
}
~~~

Each call to `transform` creates a valid environment for those two free names. The environment of `transform(2,3)` has `multiplier=2` and `offset=3`; the environment of `transform(4,0)` is different.

Names can belong to several scopes:

| Name used in lambda | Source | Is it an environment dependency? |
| --- | --- | --- |
| `x` in `x -> x + 1` | Lambda parameter | No; passed at invocation time |
| `amount` in `x -> x + amount` | Local/parameter in outer scope | Yes; captured according to Java rules |
| `this.base` | Field of the current receiver | Yes; lambda may retain `this` |
| `SomeClass.CONSTANT` | Class constant | Depends on class definition; does not necessarily require capturing an object |
| `sharedCounter.get()` | Reference to external state | May observe changing state at invocation time |

**A closure does not necessarily have to capture any variable** in the implementation model. The lambda `x -> x * 2` uses no bindings from an outer scope, so it is often called a *non-capturing lambda*. It is still a function value usable with higher-order functions.

## 3. Lexical Scope Differs from Dynamic Scope

With **lexical scope**, an external variable of a closure is determined by its declaration location in the source code, **not by whichever function is calling the closure**.

~~~java
import java.util.function.Supplier;

static Supplier<String> makeGreeting(String prefix) {
    return () -> prefix + " chào bạn";
}
~~~

~~~java
Supplier<String> greeting = makeGreeting("Xin");

static String invoke(Supplier<String> callback) {
    String prefix = "Tạm biệt";
    return callback.get();
}

System.out.println(invoke(greeting)); // Xin chào bạn
~~~

The local variable `prefix` inside `invoke` **does not replace** the `prefix` that the closure created by `makeGreeting` captured. This remains true even though both variables have the same name. The lambda is resolved according to the lexical position where it appears, not according to the runtime call stack.

~~~text
makeGreeting("Xin")        invoke(greeting)
      |                         |
      v                         v
capture "Xin"         local prefix="Tạm biệt"
      |                         |
      +----------+--------------+
                 |
           greeting.get()
                 |
                 v
          "Xin chào bạn"
~~~

This property makes code easier to reason about: to know what `prefix` refers to inside a lambda, you only need to look at the code scope where it is defined, without tracing back through all callers.

## 4. Why Does a Closure Persist After the Function That Created It Has Returned?

A common misconception is: "once the local variable goes out of scope, the closure will lose its data." That is **semantically incorrect**.

~~~java
import java.util.function.Function;

static Function<String, String> suffix(String tail) {
    return head -> head + tail;
}

Function<String, String> addDotCsv = suffix(".csv");

System.out.println(addDotCsv.apply("report"));
// report.csv
~~~

The call `suffix(".csv")` has returned, yet the closure continues to hold enough context to operate. The lifetime **of the bindings needed by the closure** can outlive the lifetime of the original stack frame.

Do not assume that the JVM is forced to keep the **entire stack frame** or every local variable alive forever. Only what is needed for the captured behavior may become state living alongside the closure; how it is stored is an implementation detail.

**Consequence:** If a closure captures a large object or a receiver holding many resources, keeping the closure in a cache or long-lived scheduler may keep that object alive longer than expected. The lessons on *lifetime* in later sections therefore relate directly to performance and resources.

## 5. Java Lambdas Capture Locals: `final` or `effectively final`

Java requires that local variables referenced from a lambda be **`final` or `effectively final`**. *Effectively final* means the variable is not reassigned after initialization according to the compiler's analysis rules, even without writing the `final` keyword.

Valid:

~~~java
import java.util.function.IntUnaryOperator;

int rate = 3; // Not reassigned after this.

IntUnaryOperator scale = x -> x * rate;

System.out.println(scale.applyAsInt(7)); // 21
~~~

Also valid when written explicitly:

~~~java
final int rate = 3;
IntUnaryOperator scale = x -> x * rate;
~~~

Invalid:

~~~java
// Does not compile:
//
// int rate = 3;
// IntUnaryOperator scale = x -> x * rate;
// rate = 4; // Variable rate is no longer effectively final.
~~~

This rule avoids a model where a local variable mutates over time while a lambda has to access it through a memory slot of an already-finished stack frame. It also makes local capture semantics in Java clearer.

**Important distinction:** The *effectively final* rule only constrains **the captured local variable**; it **does not make the object that the variable points to immutable**.

## 6. Capturing Primitive Values vs. Capturing Object References

Primitive example:

~~~java
int threshold = 50;

java.util.function.IntPredicate qualifies =
        score -> score >= threshold;
~~~

The value `threshold` is captured under the local capture rules. Nothing inside the lambda mutates the outer scope's local variable `threshold`.

But with an object:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> names =
        new ArrayList<>(List.of("Lan"));

Supplier<Integer> size = () -> names.size();

System.out.println(size.get()); // 1

names.add("Minh");

System.out.println(size.get()); // 2
~~~

The local variable `names` is effectively final **by reference**, but the `ArrayList` remains mutable. The closure holds the **reference value** pointing to the same object, so it observes the changing element count through the alias.

~~~text
 local names --------------+
                           |
                           v
                       Mutable ArrayList
                           ^
                           |
 closure size -------------+

The local reference does not change; the object's contents can change.
~~~

**Do not call this "Java automatically deep-copies the environment."** A closure does not copy the entire object graph. If you need a stable value, proactively snapshot the contents according to the domain.

## 7. Creating an Immutable Snapshot Before Capturing

If a callback must always process **a fixed list**, copy it before creating the closure:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

static Supplier<String> fixedSummary(
        List<String> original
) {
    List<String> snapshot = List.copyOf(original);

    return () -> String.join(", ", snapshot);
}
~~~

~~~java
List<String> mutable =
        new ArrayList<>(List.of("A", "B"));

Supplier<String> summary = fixedSummary(mutable);

mutable.add("C");

System.out.println(summary.get()); // A, B
~~~

Key points:

1. `List.copyOf` cuts the alias to the **mutable List structure**.
2. `String` elements are immutable, so no further deep copying is needed.
3. The closure holds `snapshot` rather than holding the source List.
4. The callback's result does not change when the caller modifies the original List **after the snapshot has been successfully created**.

However, `List.copyOf` is a **shallow copy**. If the snapshot holds a `List<MutableItem>`, the elements can still be mutated. And if another thread modifies the source List **at the exact moment of copying**, this operation does not automatically guarantee an atomic snapshot; an appropriate synchronization protocol is required.

## 8. Capturing Local Variables vs. Capturing Fields and `this`

A lambda inside an instance method can read `this.field`:

~~~java
import java.util.function.IntUnaryOperator;

final class PricingService {
    private int bonus;

    PricingService(int bonus) {
        this.bonus = bonus;
    }

    IntUnaryOperator makeCalculator() {
        return amount -> amount + this.bonus;
    }

    void updateBonus(int nextBonus) {
        this.bonus = nextBonus;
    }
}
~~~

~~~java
PricingService service = new PricingService(10);
IntUnaryOperator calculator = service.makeCalculator();

System.out.println(calculator.applyAsInt(100)); // 110

service.updateBonus(20);

System.out.println(calculator.applyAsInt(100)); // 120
~~~

The lambda can hold a reference to the receiver `this`; the field is **read when the callback runs**. Therefore, two calls with the same `amount` can produce different results when the field changes. The effectively final rule for locals does not prohibit mutating a field.

To snapshot the field at callback creation time:

~~~java
IntUnaryOperator makeFixedCalculator() {
    int capturedBonus = this.bonus;
    return amount -> amount + capturedBonus;
}
~~~

Now each closure uses the `capturedBonus` value from creation time. However, if `this.bonus` is updated concurrently without synchronization, **reading the value to capture it** must still obey the Java Memory Model and the concurrency contract.

### Lambdas and Anonymous Inner Classes Have Different `this`

In Java:

- `this` inside a lambda **refers to the enclosing instance** with lexical `this`.
- `this` inside an anonymous class **refers to the anonymous class instance**.

Do not confuse the two models when converting an anonymous class to a lambda; this difference matters if the callback accesses the receiver or calls instance methods.

## 9. A Closure Does Not Imply a Pure Function

Consider two callback-creating functions:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;
import java.util.function.IntSupplier;

// Pure closure over a stable value environment:
static IntUnaryOperator addFixed(int delta) {
    return x -> Math.addExact(x, delta);
}

// Stateful closure:
static IntSupplier makeCounter() {
    AtomicInteger state = new AtomicInteger();

    return state::incrementAndGet;
}
~~~

With `addFixed(4)`, the same `x` gives the same output within the valid domain. With `makeCounter()`, calls to `getAsInt()` return increasing values: the closure reads and mutates the captured state.

~~~java
IntSupplier counter = makeCounter();

System.out.println(counter.getAsInt()); // 1
System.out.println(counter.getAsInt()); // 2
System.out.println(counter.getAsInt()); // 3
~~~

`AtomicInteger` guarantees that the increment operation is atomic according to its contract; it **does not turn the callback into a pure function**. If the callback is used concurrently across multiple threads, the value assigned to each request also depends on scheduling.

A closure can capture an immutable snapshot and **still be impure** if the lambda body calls the clock, random generator, I/O, logs, or mutates other state:

~~~java
// Impure: depends on the clock at invocation time.
java.util.function.Supplier<java.time.Instant> now =
        () -> java.time.Instant.now();
~~~

**Checking purity requires inspecting both what is captured and the behavior of the callback**, not just the `Supplier<T>` type or the presence of the `final` keyword.

## 10. Stateful Closures: Modeling State Explicitly

A counter callback can be written as a pure state-transition function:

~~~java
record CounterStep(int value, int nextState) {}

static CounterStep increment(int state) {
    int next = Math.addExact(state, 1);
    return new CounterStep(next, next);
}
~~~

~~~java
CounterStep one = increment(0);
CounterStep two = increment(one.nextState());

System.out.println(one.value()); // 1
System.out.println(two.value()); // 2
~~~

This is a pure computation: the same old state returns the same pair `(value, new state)`, with no mutable cell captured. An **orchestration layer** can hold the state and call `increment`, then commit the new state using a transaction/atomic update according to the system contract.

With FP types like `State<S,A>` or the state monad, state passing can be modeled as a composable value. This does not eliminate the system's real state, but it **separates the state-transition rule from the update effect**.

## 11. Closures as Configuration for Higher-Order Functions

A reporting application needs to create a filter based on a configured threshold:

~~~java
import java.util.function.Predicate;

record Invoice(String id, long totalCents) {}

static Predicate<Invoice> minimumTotal(long limitCents) {
    if (limitCents < 0) {
        throw new IllegalArgumentException("Negative threshold");
    }

    return invoice -> invoice.totalCents() >= limitCents;
}
~~~

~~~java
import java.util.List;

List<Invoice> invoices = List.of(
        new Invoice("A", 5_000),
        new Invoice("B", 30_000),
        new Invoice("C", 60_000)
);

Predicate<Invoice> large = minimumTotal(25_000);

List<Invoice> selected = invoices.stream()
        .filter(large)
        .toList();

System.out.println(selected);
// [Invoice[id=B, totalCents=30000], Invoice[id=C, totalCents=60000]]
~~~

`minimumTotal` is a **higher-order function** because it returns `Predicate<Invoice>`. `large` is a closure because it retains `limitCents=25000` from the creation environment. It expresses a specialized business rule without needing to create a subclass for each threshold value.

**Design benefit:** a preconfigured filter can be passed into `Stream.filter`, combined via `Predicate.and`/`or`, or swapped for another filter in tests.

## 12. Partial Application: Fixing Part of the Arguments Up Front

*Partial application* transforms a multi-argument function into a function with fewer arguments by **fixing some arguments in advance**.

Suppose we need to compute a total amount after applying a fixed fee:

~~~java
import java.util.function.LongUnaryOperator;

static long addFee(long amountCents, long feeCents) {
    return Math.addExact(amountCents, feeCents);
}

static LongUnaryOperator withFee(long feeCents) {
    return amountCents -> addFee(amountCents, feeCents);
}
~~~

~~~java
LongUnaryOperator domestic = withFee(2_000);
LongUnaryOperator international = withFee(15_000);

System.out.println(domestic.applyAsLong(50_000)); // 52000
System.out.println(international.applyAsLong(50_000)); // 65000
~~~

The function `addFee(amount,fee)` takes two values. `withFee(2000)` captures `fee=2000` and returns a function that only needs `amount`. This is a way of **manufacturing specialized functions with closures**, avoiding repeating the same configuration on every call.

Mathematically:

\[
f:(A,B)\rightarrow C,
\qquad
\operatorname{bindB}(b):A\rightarrow C,
\qquad
\operatorname{bindB}(b)(a)=f(a,b).
\]

**Important property:** If the bound parameter is an immutable value and the underlying computation is pure, the resulting closure can be pure. If the parameter is a reference to a mutable config or an I/O service, "binding up front" does not turn that dependency into an immutable value.

## 13. Currying and Nested Closures

*Currying* represents a multi-argument function as a chain of single-argument functions. At each step, a closure can capture the preceding arguments.

~~~java
import java.util.function.Function;

static Function<Integer, Function<Integer, Integer>>
curriedAdd() {
    return a -> b -> Math.addExact(a, b);
}
~~~

~~~java
Function<Integer, Function<Integer, Integer>> add =
        curriedAdd();

Function<Integer, Integer> addFive = add.apply(5);

System.out.println(addFive.apply(7)); // 12
System.out.println(add.apply(10).apply(3)); // 13
~~~

~~~text
add
  |
  +-- apply(5) -> closure holding a=5
                     |
                     '-- apply(7) -> 12
~~~

In Java, currying can make types like `Function<A,Function<B,C>>` long and hard to read if overused. When the number of arguments grows or the business concept has clear names, a `record Config` or domain class can be easier to understand.

Distinction:

| Concept | Definition | Relationship to closures |
| --- | --- | --- |
| Closure | Function together with its captured environment | Mechanism/semantics of a function value |
| Partial application | Fixing some arguments in advance | Often creates a closure to remember arguments |
| Currying | Converting a multi-argument function into a chain of single-argument functions | Each layer can create a closure |
| Higher-order function | Takes or returns a function | May create/use closures, though not required |
| Composition | Combining functions into a new function | Implementation may hold references to component functions |

A closure is **how a function remembers its environment**, not a single technique for every operation involving functions.

## 14. Composing Configured Closures

A callback can serve as the input to another higher-order function:

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

static UnaryOperator<String> prefix(String value) {
    return text -> value + text;
}

static UnaryOperator<String> suffix(String value) {
    return text -> text + value;
}
~~~

~~~java
UnaryOperator<String> withPrefix = prefix("pre-");
UnaryOperator<String> withSuffix = suffix(".txt");

Function<String, String> filename =
        withPrefix.andThen(withSuffix);

System.out.println(filename.apply("report"));
// pre-report.txt
~~~

In this case:

- `withPrefix` retains the environment `value="pre-"`.
- `withSuffix` retains the environment `value=".txt"`.
- `filename` is a composed function that behaviorally uses the two configured functions.

`andThen(g)` means **apply the current function first, then apply `g`**. `Function.compose(g)` executes `g` first and then the current function.

\[
(f\operatorname{.andThen}(g))(x)=g(f(x)).
\]

If both closures are pure and total over their respective domains, the composed function is also straightforward to reason about as pure. If a callback logs, calls an API, or mutates state, composition **carries those effects along**; looking solely at the `Function<T,R>` type is not enough to guarantee purity.

## 15. Closures Passed Around as Callbacks

Not every closure is invoked immediately upon creation:

~~~java
import java.util.function.Predicate;

static Predicate<String> longerThan(int minimum) {
    return text -> text.length() > minimum;
}
~~~

~~~java
Predicate<String> rule = longerThan(3);

// rule can be stored and invoked elsewhere:
boolean a = rule.test("AB");      // false
boolean b = rule.test("ABCDEF");  // true
~~~

Common APIs that accept callbacks include:

- `Stream.map` / `filter` / `flatMap`.
- `Optional.map` / `orElseGet`.
- `CompletableFuture.thenApply` / `thenCompose`.
- `Comparator.comparing`.
- Listeners and event registries.
- Application-defined higher-order functions: `withRetry`, `withTimeout`, `decorate`.

### When Does the Callback Actually Run?

With `Stream`, building the pipeline does not necessarily invoke the callback right away:

~~~java
import java.util.List;
import java.util.stream.Stream;

int offset = 10;

Stream<Integer> pipeline = List.of(1, 2, 3)
        .stream()
        .map(n -> n + offset);

// The map callback is invoked when the terminal operation consumes the pipeline:
List<Integer> result = pipeline.toList();

System.out.println(result); // [11, 12, 13]
~~~

The lambda was created and captured `offset` before the pipeline was traversed. **Closure creation time** and **closure execution time** are two different concepts. With asynchronous sources or commands, that gap can span seconds or hours.

If a callback holds a reference to a mutable collection, the collection's state may have changed before the callback is invoked. To require results consistent with configuration time, capture a **data snapshot** rather than a mutable reference.

## 16. Closures in Loops and Mutable Indices

In Java, a `for`-loop control variable is typically reassigned and therefore **cannot be captured directly** inside a lambda:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<IntSupplier> callbacks = new ArrayList<>();

// Does not compile because i is not effectively final:
//
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
~~~

The valid approach is to create a new local variable **for each iteration**:

~~~java
for (int i = 0; i < 3; i++) {
    int capturedIndex = i;
    callbacks.add(() -> capturedIndex);
}

for (IntSupplier callback : callbacks) {
    System.out.println(callback.getAsInt());
}
// 0
// 1
// 2
~~~

Each iteration creates a separate `capturedIndex` binding, and each lambda holds its corresponding value.

**Do not work around effectively final using a single mutable array**:

~~~java
int[] sharedIndex = {0};

for (int i = 0; i < 3; i++) {
    sharedIndex[0] = i;
    callbacks.add(() -> sharedIndex[0]);
}
~~~

When invoked after the loop, the newly added callbacks all see the same `sharedIndex[0]` value of 2; they **do not retain each iteration's value**.

### Quick JavaScript Comparison: `var` vs. `let`

In JavaScript, closures also follow lexical scope, but loop binding rules differ from Java:

~~~javascript
const shared = [];

for (var i = 0; i < 3; i++) {
  shared.push(() => i);
}

console.log(shared.map(fn => fn()));
// [3, 3, 3]
~~~

`var` uses a single shared binding for the loop; after the loop finishes, its value is 3.

~~~javascript
const separate = [];

for (let i = 0; i < 3; i++) {
  separate.push(() => i);
}

console.log(separate.map(fn => fn()));
// [0, 1, 2]
~~~

`let` in a `for` loop creates a separate binding per iteration according to JavaScript semantics. This is a **difference in language rules**, not evidence that Java closures and JavaScript closures store variables in the exact same way.

## 17. Closures Retaining Large Objects and Extending Lifetimes

Suppose a method creates a callback that only needs a display name, yet writes a lambda referencing `this` on a very large object:

~~~java
import java.util.function.Supplier;

final class ReportContext {
    private final byte[] hugeBuffer;
    private final String reportName;

    ReportContext(int size, String reportName) {
        this.hugeBuffer = new byte[size];
        this.reportName = reportName;
    }

    Supplier<String> nameSupplierCapturingThis() {
        return () -> this.reportName;
    }

    Supplier<String> nameSupplierCapturingValue() {
        String name = this.reportName;
        return () -> name;
    }
}
~~~

In the first version, the closure **can keep the receiver alive** through the reference to `this`. The receiver holds `hugeBuffer`, so the buffer may also be retained until the receiver is no longer reachable. The second version only needs to retain `String name` and does not semantically need to keep the receiver.

~~~text
Registry holds callback long-term
          |
          v
 callback ---> ReportContext ---> hugeBuffer (potentially very large)

Replace with:
 callback ---> String reportName
~~~

The JVM may perform internal optimizations; what matters is the **semantic reference path capable of keeping objects alive**, not a guarantee that a specific number of bytes will always be retained or that the JVM always allocates a closure object.

### Retained Memory Is Not Necessarily a Memory Leak in the Absolute Sense

If a registry or scheduler intentionally holds a closure for reuse, retaining data is a consequence of the **lifetime contract**. It becomes a problem when large data is no longer needed yet the callback remains referenced longer than intended. Places to audit:

- Listeners registered without ever being unregistered.
- Static collections storing per-request callbacks.
- Unbounded caches.
- Scheduled tasks storing long-lived closures.
- Uncompleted `CompletableFuture` instances holding callback chains.
- Lambdas capturing a large service when only a small field is needed.

Shrinking captures with small snapshots and managing registration lifetimes is usually more effective than micro-optimizing a few operations inside the callback.

## 18. Capturing Closeable Resources: Closures Do Not Manage Lifecycles for You

A lambda may hold a reference to an `InputStream`, `Reader`, database connection, or an `AutoCloseable` object. That **does not** guarantee the resource will still be valid when the callback runs:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

// Do not create a deferred callback and immediately close the reader:
//
// Supplier<String> lazyRead;
// try (BufferedReader reader = Files.newBufferedReader(path)) {
//     lazyRead = () -> reader.readLine(); // Checked IOException,
//                                       // Supplier does not allow throwing it.
// }
// // reader is already closed by the time lazyRead has a chance to run.
~~~

The snippet above is a **sketch of a design flaw**, not a compilable standalone program since `IOException` would still need handling. The core bug is that the reader's lifecycle does not match the callback's lifecycle.

Two usually more correct approaches:

1. **Read data and close the resource at the boundary**, then pass an immutable snapshot to the closure.
2. **Pass a function that executes within the resource-owning scope** (e.g., the callback is invoked immediately inside `try-with-resources`), ensuring the callback using the resource is not retained outside.

If you need a callback that performs I/O multiple times, you must build an API that manages opening/closing the resource on **each invocation** or uses a contracted resource pool—do not treat it as a pure closure.

Closure holds a **reference**; it does not automatically create transactions, extend the validity of file descriptors, or guarantee that `close()` is called when the callback is garbage collected.

## 19. Callbacks Holding Mutable State and Concurrency Safety

Consider a closure using an `ArrayList` as an accumulator:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

static Consumer<String> makeCollector() {
    List<String> collected = new ArrayList<>();
    return collected::add;
}
~~~

This works if the caller understands it is a side-effecting callback and controls ownership, but:

- It is not a pure function.
- The result depends on call order.
- `ArrayList` is unsafe if modified concurrently by multiple threads.
- The callback only provides `accept` and does not directly return state to be observed as a value.
- Each callback creation makes a separate list, yet **if one callback instance is shared**, its state is shared along with it.

A dangerous case:

~~~java
List<Integer> output = new ArrayList<>();

// Do not use as a safe collector for parallel streams:
// List.of(1, 2, 3, 4).parallelStream()
//       .forEach(output::add);
~~~

Multiple threads concurrently calling `output.add` without synchronization can cause races or corrupted results. Parallel `forEach` also does not guarantee the order in which the callback is observed.

A purer API usage:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();
~~~

Here `map` is a transformation that does not mutate external state. `toList()` lets the Stream manage collecting results according to its contract. Do not assume that an `AtomicInteger` or `Collections.synchronizedList` automatically solves every ordering, deadlock, or semantic purity issue.

## 20. Atomicity Does Not Mean a Pure Closure

If a closure captures an `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger count = new AtomicInteger();

IntSupplier nextId = count::incrementAndGet;
~~~

The increment operation is atomic, yet the first call returns `1` and the next returns `2`. The closure has **hidden state**, and `nextId.getAsInt()` cannot be replaced with a single constant.

When multiple threads call `nextId` concurrently, the value each call receives depends on execution scheduling, even though the integers are issued atomically.

If you require a stable result for the same input:

- Pass `state` explicitly and return `(result,nextState)`.
- Or take an immutable snapshot before creating the closure.
- If real ID generation is needed, delegate that work to the orchestration/transaction layer; do not call ID generation a pure computation.

**Capturing an atomic value does not turn a side-effecting computation into a pure function.**

## 21. Safe Publication of Closures Across Threads

Do not assume that "a lambda captures an effectively final variable" is sufficient protection for **all state it might read when running on another thread**.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class SharedPolicy {
    int threshold = 10; // Mutable, unsynchronized.
}

SharedPolicy policy = new SharedPolicy();
java.util.function.IntPredicate accepted =
        x -> x >= policy.threshold;
~~~

If thread A updates `policy.threshold` while thread B calls `accepted.test(...)` without a proper *happens-before* relationship, the program has a **data race**. Capturing an effectively final reference does not automatically synchronize reads of mutable fields.

Better patterns:

- **Immutable snapshot:** `int threshold = policy.threshold` read at a properly synchronized point, then capture that value.
- **Explicit state:** if the rule must change live, use `volatile`, atomic references, or locks according to consistency requirements.
- **Bounded lifetime:** each request receives a closure tied to a safely published policy snapshot.
- **Transactional update path:** swap versioned snapshots to ensure a single decision uses a single consistent configuration.

Submitting a task via `ExecutorService` has its own state/memory handoff rules per the executor contract, but **that does not automatically synchronize subsequent mutable updates**. Capture semantics and the Java Memory Model are related yet distinct concerns.

## 22. Identity, Equality, and Serialization of Closures

In Java, a lambda is a function value used through a functional interface. Do not expect lambda objects to support `equals` in the **mathematical sense of function equality**.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator one = x -> x + 1;
IntUnaryOperator two = x -> x + 1;

// Do not build business logic on:
// one.equals(two) == true
~~~

Two textually identical lambda expressions do not imply two objects with value equality. The JVM may also optimize identity/caching of non-capturing lambdas; do not assume "evaluating a lambda always allocates a new object."

If you need to compare configurations:

~~~java
record AddRule(int increment) {
    int apply(int x) {
        return Math.addExact(x, increment);
    }
}
~~~

Two `AddRule` instances can be compared using the record's `equals` because both carry explicit configuration data. The function created from the rule is an execution handle, not the unique identifier of the rule.

**Serialization:** do not assume lambdas can be serialized safely or durably across code versions. If you need to persist tasks or transmit rules over the network, serialize **data describing the rule with a schema/version**, then reconstruct the closure at runtime. Serializing lambdas or anonymous classes depends on interfaces, implementations, and code versions; it should not be used as a long-term storage contract.

## 23. Complete Java 17 Example: Configurable Filter and Pricer

Problem: a system processes invoices according to a **policy snapshot**: minimum total threshold, set of accepted currencies, and service fee. We build two higher-order functions returning closures:

- `eligible(policy) -> Predicate<Purchase>`: checks eligibility.
- `priceWithFee(policy) -> Function<Purchase,Long>`: computes total with fee.

The policy must be immutable so callbacks are unaffected when the caller modifies the source or another request uses a new policy.

Place the following program in **`ClosureWorkshopDemo.java`** and run with JDK 17:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.IntSupplier;
import java.util.function.Predicate;

public final class ClosureWorkshopDemo {
    private ClosureWorkshopDemo() {}

    record Purchase(
            String id,
            String currency,
            long totalCents
    ) {
        Purchase {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(currency, "currency");
            if (id.isBlank() || currency.isBlank()
                    || totalCents < 0) {
                throw new IllegalArgumentException(
                        "Purchase out of domain");
            }
        }
    }

    record Policy(
            long minimumCents,
            Set<String> acceptedCurrencies,
            long serviceFeeCents
    ) {
        Policy {
            Objects.requireNonNull(
                    acceptedCurrencies, "acceptedCurrencies");
            if (minimumCents < 0 || serviceFeeCents < 0) {
                throw new IllegalArgumentException(
                        "Amounts must not be negative");
            }
            acceptedCurrencies =
                    Set.copyOf(acceptedCurrencies);
            if (acceptedCurrencies.isEmpty()) {
                throw new IllegalArgumentException(
                        "No accepted currencies");
            }
        }
    }

    static Predicate<Purchase> eligible(Policy policy) {
        Objects.requireNonNull(policy);
        return purchase ->
                purchase.totalCents() >= policy.minimumCents()
                && policy.acceptedCurrencies()
                        .contains(purchase.currency());
    }

    static Function<Purchase, Long> priceWithFee(
            Policy policy
    ) {
        Objects.requireNonNull(policy);
        return purchase -> Math.addExact(
                purchase.totalCents(),
                policy.serviceFeeCents()
        );
    }

    static List<Long> approvedAmounts(
            List<Purchase> purchases,
            Policy policy
    ) {
        Predicate<Purchase> selected = eligible(policy);
        Function<Purchase, Long> pricing =
                priceWithFee(policy);

        return purchases.stream()
                .filter(selected)
                .map(pricing)
                .toList();
    }

    static IntSupplier counter() {
        AtomicInteger state = new AtomicInteger(0);
        return state::incrementAndGet;
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Set<String> mutableCurrencies =
                new HashSet<>(Set.of("VND"));

        Policy snapshot = new Policy(
                5_000L, mutableCurrencies, 1_000L
        );

        Predicate<Purchase> accepted =
                eligible(snapshot);
        Function<Purchase, Long> pricing =
                priceWithFee(snapshot);

        // Mutate the source after creating Policy.
        mutableCurrencies.add("USD");

        Purchase vnd = new Purchase(
                "P1", "VND", 8_000L);
        Purchase usd = new Purchase(
                "P2", "USD", 8_000L);

        check(accepted.test(vnd), "VND is accepted");
        check(!accepted.test(usd), "USD is not in snapshot");
        check(pricing.apply(vnd) == 9_000L, "Fee calculation");
        check(pricing.apply(vnd).equals(pricing.apply(vnd)),
                "Same input produces same output");

        List<Purchase> purchases = List.of(
                new Purchase("A", "VND", 2_000L),
                new Purchase("B", "VND", 5_000L),
                new Purchase("C", "USD", 7_000L),
                new Purchase("D", "VND", 9_000L)
        );

        List<Long> amounts =
                approvedAmounts(purchases, snapshot);

        check(amounts.equals(List.of(6_000L, 10_000L)),
                "Pipeline has right values and order");

        Policy nextPolicy = new Policy(
                5_000L,
                Set.of("VND", "USD"),
                2_000L
        );

        Predicate<Purchase> nextAccepted =
                eligible(nextPolicy);

        check(!accepted.test(usd),
                "Old closure uses old snapshot");
        check(nextAccepted.test(usd),
                "New closure uses new snapshot");

        IntSupplier first = counter();
        IntSupplier second = counter();

        check(first.getAsInt() == 1, "first call 1");
        check(first.getAsInt() == 2, "first call 2");
        check(second.getAsInt() == 1,
                "Each counter has its own state");

        System.out.println(
                "PASS: pure closures and stateful closure"
        );
        System.out.println(amounts); // [6000, 10000]
    }
}
~~~

**Code analysis:**

| Component | Captured environment | Nature |
| --- | --- | --- |
| `eligible(snapshot)` | Immutable `Policy` | Pure predicate for valid inputs |
| `priceWithFee(snapshot)` | Immutable `Policy` | Pure function within non-overflow domain |
| `approvedAmounts` | Uses two existing callbacks | Deterministic transformation if list is stable |
| `counter()` | Separate mutable `AtomicInteger` per creation | Stateful closure, impure |
| `mutableCurrencies.add("USD")` | Mutates copied source Set | Does not change snapshotted Policy environment |

The `Policy` constructor uses `Set.copyOf` to decouple the Set structure from the caller. `String` elements are immutable, so no path remains to mutate the snapshot. If a policy holds a `List<MutableRule>`, domain-level deep copying is required. `Math.addExact` throws an exception on `long` overflow; the valid range or error model must be specified in a real system.

The example does not compare two lambdas with `equals` to judge whether they share the same meaning. It compares **results** under defined inputs and environments.

**Why are closures useful here?** `Stream.filter` expects `Predicate<Purchase>`, not directly a two-argument function `eligible(purchase,policy)`. A closure "packages" the policy to produce a single-argument function that plugs straight into the API.

## 24. Testing Captured Values and Captured Mutable References

### A. Two Closures with Different Environments

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addThree = addBy(3);
IntUnaryOperator addFive = addBy(5);

if (addThree.applyAsInt(10) != 13
        || addFive.applyAsInt(10) != 15) {
    throw new AssertionError("Captured wrong environment");
}
~~~

`addBy` is defined in Section 1. If the code is placed in another class, call the class containing the helper. Tests should verify **behavior**, not require different lambda object identities.

### B. Closure Holding a Reference to a Mutable Source

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<String> source = new ArrayList<>(List.of("A"));
IntSupplier liveSize = source::size;

source.add("B");

if (liveSize.getAsInt() != 2) {
    throw new AssertionError("Live closure read wrong state");
}
~~~

This is behavior with a **hidden input—the state of the List**, not a pure function.

### C. Closure Holding a Snapshot

~~~java
List<String> source =
        new ArrayList<>(List.of("A"));

List<String> copied = List.copyOf(source);
IntSupplier fixedSize = copied::size;

source.add("B");

if (fixedSize.getAsInt() != 1) {
    throw new AssertionError(
            "Snapshot not independent of source");
}
~~~

Because `String` is immutable and `List.copyOf` detaches the structure, the value stays stable.

### D. Stateful Closures with Isolated State

~~~java
IntSupplier left = ClosureWorkshopDemo.counter();
IntSupplier right = ClosureWorkshopDemo.counter();

if (left.getAsInt() != 1
        || left.getAsInt() != 2
        || right.getAsInt() != 1) {
    throw new AssertionError(
            "Two closures do not have separate state");
}
~~~

This test is about **state ownership**; it does not prove the callback is pure.

## 25. Closures Created Early and Run Late: Defining Data Versions

Scheduler example:

~~~text
t=0: create callback when Policy revision=7
t=1: repository updates Policy revision=8
t=2: scheduler invokes callback
~~~

There are two different contracts:

| Business requirement | Closure environment design |
| --- | --- |
| "Use policy at job creation time" | Capture immutable snapshot of revision 7 |
| "Use latest policy when job runs" | Capture gateway, read current at execution time |
| "Use date/time of when job runs" | Clock in shell, pass `Instant` into core |
| "Keep request access permissions" | Small valid context and re-verify permissions when needed |
| "Read temporary file/transaction" | Callback executed within resource lifetime |

Both snapshot and live reads can be valid depending on the contract. **Do not silently change the semantics of when data is fetched** just because the callback runs asynchronously.

If fields belong together in one policy revision, capture **a single consistently fetched snapshot object**. Calling `repository.getThreshold()` and then `repository.getDiscount()` while data can reload risks mixing values from two different revisions.

### Rules on Retries

If a job is retried, a closure capturing a snapshot and a closure reading "latest" may yield different decisions on retry. For business flows requiring determinism/idempotency, specify which inputs/versions are pinned across retries and which conditions must be rechecked at commit time.

## 26. Choosing a Closure vs. an Explicit Class

Short callback:

~~~java
static java.util.function.IntPredicate atLeast(int limit) {
    return score -> score >= limit;
}
~~~

But when multiple rules, validation, and value equality are needed, a domain record can be clearer:

~~~java
import java.util.function.Predicate;

record ScorePolicy(int minimum, int maximum)
        implements Predicate<Integer> {

    ScorePolicy {
        if (minimum > maximum) {
            throw new IllegalArgumentException(
                    "minimum > maximum");
        }
    }

    @Override
    public boolean test(Integer score) {
        return score != null
                && score >= minimum
                && score <= maximum;
    }
}
~~~

| Criterion | Small closure | Domain record/class |
| --- | --- | --- |
| Few configuration parameters | Concise | Extra declaration |
| Multiple rules needing validation | Configuration can be hard to see | Clear field names and invariants |
| Need equality comparison of rules | Lambdas lack general value equality | Records support value-based comparison |
| Need to serialize configuration | Should not serialize lambdas | Can serialize schema-backed data |
| Need lifecycle/listener cancellation | Must have external contract | Class/interface can express it more clearly |

Closures are not a replacement for **every object**. They fit best when an API needs a small behavior with clear captured context.

## 27. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A closure is an anonymous function." | A closure is a function bundled with its lexical environment; it does not have to be anonymous. |
| "Every lambda captures." | Non-capturing lambdas use only parameters and constants. |
| "When local scope ends, the callback loses its values." | Needed values/bindings remain retained after the creating function returns. |
| "A caller with a same-named variable overrides the capture." | Lexical scope applies, not the caller's call stack. |
| "Effectively final makes the entire object immutable." | It only forbids reassigning the local variable; the referenced object can be mutable. |
| "Java deep-copies the object graph on capture." | No; the lambda may retain the same reference. |
| "Capturing `this` copies the fields." | The lambda may retain the receiver and read fields when invoked. |
| "`AtomicInteger` makes a callback pure." | Atomicity does not eliminate side effects or mutable state. |
| "A function returning a function is always currying." | Factories, partial application, and currying are distinct. |
| "Logging in a lambda does not affect purity." | Logging is an observable side effect. |
| "`Stream.map` runs when the pipeline is constructed." | Usually lazy; runs when the terminal operation consumes it. |
| "A shared mutable array captures each iteration's value." | Callbacks may read the same latest element of the array. |
| "Closures automatically open/close resources." | Holding a reference does not manage resource lifetimes. |
| "Two lambdas with the same body have `equals` true." | Lambdas lack general value equality in the functional sense. |
| "Every lambda evaluation always allocates a new object." | The JVM can optimize; do not rely on identity. |
| "Capturing effectively final means thread-safe." | Captured mutable state still requires the Java Memory Model and synchronization. |
| "Holding a large object in a callback is always a bug." | It is only an issue when lifetime/retention exceeds actual need. |
| "A closure is automatically a pure function." | It can read the clock, random generator, services, or mutate state. |

## 28. Closure Design and Review Checklist

1. **What outer variables does the closure read beyond its body?** List locals, fields, `this`, services.
2. **Are captured variables immutable values or mutable references?** Is a snapshot needed?
3. **Does the callback run immediately, lazily, or asynchronously?** Creation and invocation may be far apart.
4. **Does the same input produce the same output?** Is there hidden state or I/O?
5. **Are there side effects?** Logging, mutating collections, network calls, etc.
6. **Do multiple threads share the callback?** Data races, ordering, and contention?
7. **Are there closeable resources?** Can the callback outlive the resource's lifecycle?
8. **Does it capture all of `this` when only a small field is needed?** Reduce memory retention.
9. **Should different environments be tested?** Two factory calls with different configurations.
10. **Should mutating the source after capture be tested?** Live vs. snapshot.
11. **Are policy versioning and retry semantics needed?** Pin the same snapshot when required.
12. **Are equality, serialization, or configuration auditing needed?** Consider a value record.
13. **Does the closure make the code easier to read?** If not, choose an ordinary function.
14. **Is sensitive data kept alive long-term in the callback?** Minimize captures and manage lifetimes.
15. **Have core purity and shell effects been separated?** Injecting a gateway does not automatically make a callback pure.

## 29. Debugging Workflow When a Closure Yields Unexpected Results

When a callback returns a surprising result, investigate **two points in time**: when the closure was created and when it was called.

~~~text
Closure creation
  -> which locals were captured?
  -> does it retain `this` or mutable objects?
  -> snapshot or live reference?
  -> where is the callback stored?
        |
        v
Subsequent invocation
  -> immediate, lazy, or async?
  -> which thread does it run on?
  -> did state/policy change?
  -> what are the return value and side effects?
~~~

An inspection workflow:

1. Locate the **method/lambda factory** where the callback was created.
2. List free variables and reference paths to `this`, List/Map, services, or state.
3. Classify **immutable primitives/values** vs. **mutable references**.
4. Find where the callback is stored—Stream, listener, scheduler, cache, or `CompletableFuture`.
5. Determine invocation timing, ordering, and execution thread.
6. Identify which objects could be modified between the two points in time.
7. Try replacing a mutable reference with a snapshot of the same data for comparison.
8. Check lifecycle and reference paths if the callback retains memory or resources long-term.
9. Write a test reflecting the intended live-read or fixed-snapshot contract.
10. If the callback both computes and performs I/O, separate pure decision logic into core from shell.

### Example Distinguishing Live vs. Fixed

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

AtomicInteger liveThreshold = new AtomicInteger(10);

IntPredicate live = x -> x >= liveThreshold.get();

int thresholdSnapshot = liveThreshold.get();
IntPredicate fixed = x -> x >= thresholdSnapshot;

liveThreshold.set(20);

System.out.println(live.test(15));  // false
System.out.println(fixed.test(15)); // true
~~~

Both callbacks were created when the threshold was 10, yet `live` captured a **reference to a mutable source**, whereas `fixed` captured the **`int` value 10**. They produce different results without either being inherently wrong: their contracts differ.

## 30. Testing Closure Properties

For a pure closure created by `withFee(fee)`, we can verify:

\[
\forall a, f:\quad
\operatorname{withFee}(f)(a)=\operatorname{addFee}(a,f),
\]

for values within the non-overflowing `long` range.

~~~java
import java.util.function.LongUnaryOperator;

static long addFee(long amount, long fee) {
    return Math.addExact(amount, fee);
}

static LongUnaryOperator withFee(long fee) {
    return amount -> addFee(amount, fee);
}

static void verifyLaw() {
    for (long fee = 0; fee < 10; fee++) {
        LongUnaryOperator callback = withFee(fee);

        for (long amount = 0; amount < 100; amount++) {
            long expected = addFee(amount, fee);
            long actual = callback.applyAsLong(amount);

            if (actual != expected) {
                throw new AssertionError(
                        "amount=" + amount + ", fee=" + fee);
            }
        }
    }
}
~~~

The snippet consists of static methods placed inside a test class; `verifyLaw()` checks a fixed set of combinations, not a formal proof over all long integers.

For stateful closures, properties must match the **state contract**:

- A fresh counter returns 1 on the first call.
- In a sequential run, the `n`-th call returns `n` before overflow.
- Two independently created counters do not share state.
- When multiple threads share an atomic counter, each increment is atomic, yet **there is no guarantee which request receives which number**.
- Calling the callback does not mutate objects outside granted ownership.

Do not apply the rule **"calling twice with the same input must match"** to a counter designed to be stateful and conclude the implementation is buggy. Conversely, for a closure advertised as pure, repeated tests with the same input/environment must return equal values per contract.

### Testing Lifecycles

An integration test for a listener/scheduler should check:

1. Callbacks can be registered and unregistered.
2. Once the owning object is closed, the callback does not continue using closed resources.
3. After unregistration, the registry does not retain unnecessary references to requests or large contexts.
4. Callbacks run on the executor matching context and synchronization requirements.
5. Callback errors are propagated/logged at a responsible boundary, not swallowed.

Use a memory profiler or heap inspection tool for real retention issues; a sequential test verifying only return values does not prove objects are actually reclaimed by GC.

## 31. Practice Exercises

**Exercise 1 — Definition.** Explain a closure as a function paired with its lexical environment. Why is "anonymous function" insufficient as a definition?

**Exercise 2 — Free variables.** In `x -> x * multiplier + offset`, which variables are free with respect to the lambda expression?

**Exercise 3 — Lexical scope.** A callback from `makeGreeting("Xin")` is invoked where a local variable `prefix="Tạm biệt"` exists. Which prefix does the callback use and why?

**Exercise 4 — Lifetime.** The function `suffix(".csv")` returns `Function<String,String>`. Why can the callback still use `tail` after `suffix` has returned?

**Exercise 5 — Effectively final.** Why does `int k=2; f=x->x+k; k=3;` fail to compile in Java? Write a way to create a closure retaining the value 2.

**Exercise 6 — Reference capture.** A `Supplier<Integer>` holds an `ArrayList` and returns `size()`. The caller adds an item after creating the callback. Can the result change?

**Exercise 7 — Defensive snapshot.** Write a `Supplier<List<String>>` that returns an unmodifiable List captured at closure creation time. If elements are mutable objects, what else is required?

**Exercise 8 — Capturing `this`.** A lambda reads `this.bonus`. When the field changes after lambda creation, what happens to the result? Turn the field into a local snapshot.

**Exercise 9 — Pure or stateful?** Compare `addFixed(4)` with `makeCounter()` using `AtomicInteger` across two criteria: same-input/same-output and side effects.

**Exercise 10 — Partial application.** From `addFee(amount, fee)`, write `withFee(fee)` and create two functions for fees 2000 and 15000.

**Exercise 11 — Currying.** Write `Function<Integer,Function<Integer,Integer>>` for addition, then create the closure `addFive`.

**Exercise 12 — Composition.** Create `prefix("pre-")`, `suffix(".txt")`, and compose them. How does `andThen` differ from `compose`?

**Exercise 13 — Java loop.** Why can't an incrementing `i` inside a `for` loop be captured directly? Create a list of callbacks returning 0, 1, 2 after the loop.

**Exercise 14 — JavaScript loop.** Explain why `var` and `let` can yield two different sequences when callbacks are called after the loop.

**Exercise 15 — Lazy evaluation.** A `Stream.map` contains a closure, but no terminal operation has been called yet. When is the callback executed?

**Exercise 16 — Memory retention.** A callback only needs `reportName` yet captures all of `this` holding a 100 MB buffer. Propose how to reduce retained data.

**Exercise 17 — Resources.** Why can't a callback holding a `BufferedReader` closed by `try-with-resources` continue reading validly outside?

**Exercise 18 — Concurrency.** Does capturing a mutable `SharedPolicy` and passing the callback to an executor guarantee thread safety? Choose an appropriate mechanism.

**Exercise 19 — Equality.** Are two lambdas with the same body `x -> x + 1` automatically equal in the mathematical sense? Propose a data type to compare rules.

**Exercise 20 — Synthesis.** Create an immutable `Policy`, build `Predicate<Purchase>` and `Function<Purchase,Long>`; try mutating the source Set and updating to a new policy. Explain why the old and new closures yield different results while both remain correct.

### Reference Solutions

1. A closure consists of behavior plus its captured environment; it does not have to be anonymous.
2. `multiplier` and `offset`; `x` is a parameter.
3. It uses the prefix from `makeGreeting` because lexical scope does not depend on the caller.
4. The needed environment stays alive with the closure without keeping the entire stack frame.
5. The local is reassigned, so it is not effectively final; capture a new variable that is not reassigned.
6. Yes, it can change because it holds the same reference to a mutable `ArrayList`.
7. Capture `List.copyOf(source)`; with mutable items, immutable item snapshots are needed.
8. The lambda reads the field at call time; capture `int snapshot=this.bonus` if it needs to be fixed.
9. `addFixed` is pure within its domain; counter reads/writes state according to call history.
10. `amount -> Math.addExact(amount, fee)` captures `fee`.
11. `a -> b -> a+b`; the closure from `apply(5)` captures `a=5`.
12. `andThen` executes the current function first; `compose` executes in the reverse order.
13. `i` is incremented and thus not effectively final; use `int captured=i` inside each iteration.
14. `var` shares one binding, whereas `let` creates a separate binding per iteration.
15. Typically when a terminal operation consumes the Stream, not when building the pipeline.
16. Capture the name `String` instead of the large receiver; manage registration lifetime.
17. Still holding a reference does not reopen the resource; run the callback inside the resource scope or use a snapshot.
18. No; captured mutable state needs synchronization, an immutable snapshot, or a suitable atomic protocol.
19. There is no general value equality; represent it as `record AddRule(int amount)`.
20. Copy the Set into `Policy`; each callback holds the immutable version from its creation time.

## 32. Summary: A Closure Is a Function with Its Captured Environment

~~~text
          HIGHER-ORDER FUNCTION
       creates / takes / returns fn
                 |
                 v
               CLOSURE
        +------------------+
        | behavior / code  |
        | lexical context  |
        +------------------+
                 |
       +---------+---------+
       |                   |
 immutable values    mutable references
       |                   |
       v                   v
 easy to reason       must consider timing,
 as pure              state, concurrency,
                      ownership, lifetime
~~~

Closures are the foundation for building **preconfigured functions, partial application, currying, composition, callbacks, and function-accepting APIs**. In Java, captured local variables must be `final` or `effectively final`, yet that **does not automatically make the referenced object immutable**. Closures follow lexical scope; whether they retain objects, invoke I/O, mutate state, or outlive a request must each be examined separately.

**Remember:** Whenever you see a lambda or method reference, ask **"what does it capture, can that data change, when does it run, and who owns its lifetime?"**. When you need a pure function, pass an immutable snapshot into the closure or pass data explicitly; keep I/O at effectful boundaries. When you need a stateful closure, document and test its state, prevent data races, and do not call it pure merely because it uses a functional interface. Use closures when they make composition clearer and more flexible; use domain value records/classes when configuration, identity, or lifecycle requires a more explicit contract.
