# Limits of Modeling Side Effects with Types in Java

In functional programming, we want to know whether a call **only computes a value** or can also read files, send network requests, mutate shared state, write to a database, or exhibit time-dependent behavior. Many languages have type mechanisms to describe part or all of those effects. In **Java**, we can use `Optional`, custom `Result` types, `Supplier`, `Function`, `CompletableFuture`, and wrappers like `IO<A>` to **represent** many of these cases. However, Java's standard type system **does not prove a function is pure** and **does not track all side effects comprehensively**.

This lesson belongs to the **State and Side Effects** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content connects *pure functions*, immutability, higher-order functions, composition, lazy evaluation, and Functor/Monad ideas to Java practice. The focus is on distinguishing **describing effects in an API**, **executing effects at runtime**, and **the guarantees the compiler actually provides**.

After this lesson, you will be able to recognize the limits of `throws`, `Optional`, `Supplier`, `CompletableFuture`, a library-built `IO` wrapper, and immutable types; design a pure business core with clear I/O boundaries; and avoid claims like "we used a Monad, so uncontrolled side effects are impossible."

> **Core thesis:** An **effect-describing type** helps readers and tools understand API intent, yet is not necessarily an **effect system** guaranteeing all effects of a program. Java offers useful static checks, yet lacks a general built-in language mechanism to distinguish types of all pure functions from all functions performing I/O.

## 1. What Are Side Effects, and Why Are They Hard to Detect via Java Types?

In pure-function reasoning, an ideal function depends solely on its explicit arguments, returns a corresponding result, and changes no observable external state.

Example:

~~~java
static long addCents(long priceCents, long feeCents) {
    return Math.addExact(priceCents, feeCents);
}
~~~

For inputs that do not overflow, the call simply computes and returns a result. `Math.addExact` can throw `ArithmeticException` on overflow; if all failure modes must be modeled as data, that case must be handled. Practical "purity" always requires stating **input domains and how errors factor into observations**.

Compare a function with the exact same type signature:

~~~java
static long addCentsAndAudit(long priceCents, long feeCents) {
    long total = Math.addExact(priceCents, feeCents);
    System.out.println("Total cents: " + total);
    return total;
}
~~~

Both functions share the basic Java signature:

~~~text
(long, long) -> long
~~~

Yet the second writes to standard output. A system can observe this side effect. **A signature returning `long` does not say whether I/O occurs.**

Another example: a function reading a shared variable, accessing the clock, or making an HTTP call can return the same `long` type. Java does not force it to use an `IO<Long>` return type so the compiler can block calling it from a pure function.

### Distinguishing Internal Mutation from Observable Side Effects

~~~java
static long sum(long[] values) {
    long total = 0L;             // Mutated local variable.
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
~~~

This function mutates the local variable `total`, yet does not modify the input array and never exposes that state externally. Over the non-overflowing domain, we can still reason about it as a pure value computation. Thus, **using `var` or loops does not automatically turn a function into a side-effecting function**; what matters is what behavior is visible across the function boundary.

Conversely, a closure can mutate external state via `AtomicInteger`, `AtomicReference`, or a shared array, even when its signature is merely `Function<A,B>`.

## 2. Three Layers to Keep Separate: Data Types, Effect Descriptions, and Static Guarantees

Look at a method signature like:

~~~java
CompletableFuture<Optional<Customer>> findCustomer(String id);
~~~

We can infer: the result will be delivered via `CompletableFuture`, and upon successful completion, a `Customer` may or may not be found. Yet **we cannot infer** that the method does not write logs, mutate a cache, read files, or open multiple connections.

| Layer | Example | What it communicates | What it does not guarantee by itself |
| --- | --- | --- | --- |
| **Result type** | `Optional<Customer>` | Presence or absence of a customer | Why absent; whether I/O occurred |
| **Work-describing type/wrapper** | `Supplier<Customer>`, `IO<Customer>` | Can represent obtaining a result later | Whether work is pure, runs once, or is cancellable |
| **Async type** | `CompletableFuture<Customer>` | Future result or failure completion | Whether work is deferred, side-effect-free, or runs in parallel |
| **Limited static checking** | `throws IOException` | Certain checked exceptions must be declared/handled | All runtime exceptions, mutation, I/O, or execution schedules |
| **Architecture and testing** | Repository, port, adapter boundaries | Separates responsibilities and checks contracts | Absolute proof all future implementations are valid |

An effective approach **combines** layers: types express results clearly, APIs name effects accurately, business cores avoid I/O, and execution/testing handles external concerns.

## 3. Java Has Exception Checking, Not a General Effect System

Java distinguishes **checked exceptions** and **unchecked exceptions**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readConfig(Path path) throws IOException {
    return Files.readString(path);
}
~~~

Because `IOException` is a checked exception, callers generally must **catch or declare** it. That is useful static information about potential failure.

However, the limits are clear:

- `throws IOException` **does not mean** the method only reads files or produces only one kind of effect. It can still update shared state, log, or call other methods.
- Java does not require declaring `RuntimeException` or `Error`. For instance, `NullPointerException`, `IllegalStateException`, or library unchecked exceptions can escape without appearing in `throws`.
- A method declaring `throws IOException` might **never actually throw** on a specific branch. A `throws` clause is a type-permitted possibility, not an execution trace.
- Checked exceptions cannot directly represent all policies for **cancellation, retries, timeouts, event ordering, mutation, or permissions**.

### 3.1. `Function` and `Supplier` Usually Cannot Throw Checked Exceptions Directly

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

// Supplier<String> config = () -> Files.readString(Path.of("a.txt"));
// Does not compile: Supplier.get() does not declare IOException.
~~~

A common workaround converts checked exceptions into unchecked ones:

~~~java
import java.io.UncheckedIOException;

static Supplier<String> configSupplier(Path path) {
    return () -> {
        try {
            return Files.readString(path);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    };
}
~~~

This makes the API compose easily with `Supplier`, yet **does not make reading the file pure**. It only changes **how errors are represented and propagated**. Callers must know `UncheckedIOException` can happen even though `Supplier<String>` carries no trace of it.

Another design defines a custom functional interface with `get() throws E`. That makes one failure mode visible, yet still does not track all side effects.

## 4. `Optional<T>` Models Absence, Not I/O or Errors

`Optional<T>` is useful when a computation may **fail to find** a value. Example:

~~~java
import java.util.List;
import java.util.Optional;

record Customer(String id, String name) {}

static Optional<Customer> findInSnapshot(
        List<Customer> snapshot,
        String id
) {
    return snapshot.stream()
            .filter(customer -> customer.id().equals(id))
            .findFirst();
}
~~~

If `snapshot` is an immutable list, elements are not mutated, and callbacks are pure, looking up in that data can be viewed as value-pure.

Yet the exact same `Optional<Customer>` type can be returned from a database query. In that case, the call still involves I/O, timeouts, permissions, and failures absent from `Optional`. **`Optional.empty()` must not be used to represent a dropped connection** when an application needs to distinguish "query succeeded and found nothing" from "query failed."

In Java, keep `Optional`'s behavior in mind as well: `Optional.of(null)` throws; `Optional.ofNullable(null)` returns empty; and `Optional` is primarily intended as a convenient return type rather than a universal data field or serialization model. Not every API should wrap values in `Optional` merely to avoid `null`.

## 5. Using `Result` to Turn Failures into Data

When distinguishing success from business errors, we can define a *sum type*. On Java 17+, we can use `sealed interface` and `record`:

~~~java
sealed interface Result<T> permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(String code, String message)
        implements Result<T> {}
~~~

A pure computation can return `Result`:

~~~java
record Account(long balanceCents) {}

static Result<Account> debit(Account old, long amountCents) {
    if (amountCents < 0) {
        return new Err<Account>(
                "INVALID_AMOUNT", "Amount must not be negative");
    }

    if (amountCents > old.balanceCents()) {
        return new Err<Account>(
                "INSUFFICIENT_FUNDS", "Insufficient balance");
    }

    return new Ok<Account>(
            new Account(old.balanceCents() - amountCents));
}
~~~

The function does not mutate the old `Account`. Assuming `old.balanceCents() >= 0`, a non-negative debit within balance will not overflow `long` in subtraction. If `Account` can be constructed with negative balances or the domain allows other cases, validate invariants at boundaries or in the constructor.

**`Result` does not mean "guaranteed no runtime errors."** Internal code can still throw unchecked exceptions, hit system errors, or perform I/O. Stronger control comes from intentional contracts: which errors map to `Err`, which are caught at boundaries, and which must be handled higher up.

### When Both Errors and Absence Carry Meaning

A query can have three distinct outcomes:

~~~text
Result<Optional<Customer>>
    Ok(Optional.of(customer))  -> query succeeded, found
    Ok(Optional.empty())       -> query succeeded, not found
    Err("DB_TIMEOUT", "...")   -> query failed
~~~

Do not collapse all three cases into `Optional<Customer>` if doing so causes the system to report "no customer" when the database is actually failing.

## 6. Immutable Types in Java Do Not Guarantee Full Purity

Java provides `final`, `record`, and unmodifiable collections. They express data more clearly, yet carry different scopes of guarantees.

~~~java
import java.util.List;

record OrderLine(String sku, int quantity) {}

record Cart(List<OrderLine> lines) {
    Cart {
        lines = List.copyOf(lines);
    }
}
~~~

Here:

- `record` provides `final` fields at the reference level and value accessors.
- `List.copyOf` creates a list **disallowing structural modification through its interface** and avoids holding a caller-supplied mutable `ArrayList` directly.
- `OrderLine` contains only `String` and `int`, suiting a value-immutable snapshot.

However, a `record` holding `List<MutableItem>` is **not deeply immutable**: `MutableItem` instances inside can still be mutated via other references. `final` also only prevents reassigning the reference, not freezing the pointed-to object.

Pure state-transition example:

~~~java
static Cart append(Cart old, OrderLine line) {
    var next = new java.util.ArrayList<>(old.lines());
    next.add(line);
    return new Cart(next);
}
~~~

`next` can be mutated **locally**, yet the function leaves `old`'s list untouched; `Cart`'s constructor builds an unmodifiable snapshot. This is a useful strategy: narrow-scoped mutation to implement immutable results.

Data immutability makes reasoning about pure functions **easier**; it does not prevent a method taking `Cart` from logging, making network calls, or mutating global variables. Both properties must be evaluated separately.

## 7. `Supplier<T>` Describes Deferred Invocation, Not Purity

A `Supplier<T>` has the form `() -> T`. It can hold a computation executed only **when the caller invokes `get()`**:

~~~java
import java.util.function.Supplier;

Supplier<Long> deferredTotal = () -> 10L + 20L;

// Creating Supplier has not executed the lambda body yet.
long result = deferredTotal.get(); // 30
~~~

Yet `Supplier` can also contain side effects:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();
Supplier<Integer> nextNumber = counter::incrementAndGet;

System.out.println(nextNumber.get()); // 1
System.out.println(nextNumber.get()); // 2
~~~

The same `Supplier<Integer>` returns **two different results** across two calls because it mutates shared state. `Supplier` does not memoize results, enforce "run once," manage cancellation, or bound invocation counts.

What to distinguish:

| Concept | Provided by `Supplier<T>`? |
| --- | --- |
| Describes how to obtain `T` when `get()` is called | Yes |
| Does not evaluate lambda body when merely creating `Supplier` | Yes, per lambda example |
| Guaranteed free of I/O or mutation | No |
| Guaranteed to execute only once | No |
| Guaranteed to cache value after first call | No |
| Automatically closes connections/files on completion | No |
| Automatically manages timeouts/cancellation/retries | No |

Thus, **lazy evaluation differs from purity**. Deferring a side-effecting action does not turn it into a pure action; it merely shifts when the side effect can occur.

## 8. Building Your Own `IO<A>`: Benefits of the Model, Limits of the Compiler

Some functional libraries define wrappers to represent effectful work as values. We can illustrate with `IO<A>` backed by `Supplier<A>`.

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

record IO<A>(Supplier<A> thunk) {

    public A run() {
        return thunk.get();
    }

    public static <A> IO<A> pure(A value) {
        return new IO<>(() -> value);
    }

    public <B> IO<B> map(
            Function<? super A, ? extends B> f
    ) {
        return new IO<>(() -> f.apply(run()));
    }

    public <B> IO<B> flatMap(
            Function<? super A, IO<B>> next
    ) {
        return new IO<>(() -> next.apply(run()).run());
    }
}
~~~

Usage:

~~~java
IO<String> askName = new IO<>(() -> {
    System.out.println("Fetching name...");
    return "Lan";
});

IO<String> greeting = askName.map(name -> "Hello " + name);

// Building greeting has not called println inside askName yet.
String first = greeting.run();  // Logs, then returns "Hello Lan"
String second = greeting.run(); // Logs a second time.
~~~

Architectural benefits:

1. **Deferred execution:** we can build and compose a task description before calling `run()`.
2. **Centralized execution site:** callers can easily spot the boundary where the system actually runs work.
3. **Composition:** `map` transforms results; `flatMap` uses the prior value to choose the next task.
4. **Easy dependency passing:** `IO<A>` can be passed as data into an orchestration layer.

Yet do not overpromise its guarantees:

- **Java does not prevent code outside `IO` from calling `System.out.println` or JDBC.** Declaring `IO` does not turn Java into a language with a compiler-enforced effect system.
- **Anyone holding a reference to `IO` can call `run()` multiple times** in this example. There is no run-once or *exactly-once* mechanism.
- **`flatMap` and `map` do not make callbacks pure.** Callbacks can throw exceptions, mutate state, or perform I/O.
- **`Supplier` does not represent checked exceptions directly**, so this wrapper has no dedicated typed error channel.
- **No resource management, timeouts, cancellation, or stack-overflow protection** exists in this minimal sample. A deep `flatMap` chain can nest calls and overflow the stack during `run()`.
- This kind of `IO` is a **programmer-chosen API model**; do not mistake it for a built-in effect type monitored specially by the Java compiler.

In production libraries, orchestration policies, cancellation, error states, resource handling, and re-run semantics must be designed explicitly. `IO` here only illustrates the boundary between **describing** and **executing** work.

### Do Not Equate an `IO` Type with Full Monad Guarantees

`pure`, `map`, and `flatMap` resemble Monad operators in shape. Yet **function signatures alone do not prove the Monad laws**. Under observable effects, laws must be stated with respect to an appropriate equivalence relation; an implementation causing steps to run extra times or out of order can break those expectations. When callbacks allocate resources or touch shared state, runtime policies matter even more.

## 9. `CompletableFuture` Represents an Async Result, Not Default Laziness

Java offers `CompletableFuture<T>` for asynchronous computations. For work depending on a previous result, `thenCompose` plays a role analogous to `flatMap`:

~~~java
import java.util.concurrent.CompletableFuture;

record RemoteCustomer(String id, String regionCode) {}
record RemoteFee(String regionCode, long amountCents) {}

interface CustomerApi {
    CompletableFuture<RemoteCustomer> findCustomer(String id);
}

interface FeeApi {
    CompletableFuture<RemoteFee> feeFor(String regionCode);
}

static CompletableFuture<RemoteFee> loadFee(
        String id,
        CustomerApi customers,
        FeeApi fees
) {
    return customers.findCustomer(id)
            .thenCompose(customer ->
                    fees.feeFor(customer.regionCode()));
}
~~~

You cannot know which region to pass to `fees.feeFor(...)` until customer lookup completes. `thenCompose` avoids nested `CompletableFuture<CompletableFuture<RemoteFee>>`.

Yet `CompletableFuture` does not guarantee a task stays "unstarted" until `join()` or `get()`. For instance, **`CompletableFuture.supplyAsync(...)` schedules the task when called**:

~~~java
var future = CompletableFuture.supplyAsync(() -> {
    // Work may execute before join() is called.
    return 42;
});

int value = future.join();
~~~

Several limits to recognize:

- `thenApply` may run on the thread completing the previous stage or the thread attaching the callback, depending on state and call timing; **never assume a dedicated executor**.
- `thenApplyAsync` and `thenComposeAsync` add scheduling rules; the default or supplied executor affects performance and behavior.
- When a stage fails, dependent stages typically fail accordingly; **effects already caused by prior stages are not automatically undone**.
- `cancel` is not a promise to abort all underlying I/O; inspect how the underlying API supports interruption/cancellation.
- `CompletableFuture` does not stop callbacks from mutating shared state or racing across threads.

### Combining Independent Tasks

When two requests do not depend on each other's values, both can be initiated and combined:

~~~java
CompletableFuture<String> nameFuture =
        CompletableFuture.completedFuture("Lan");

CompletableFuture<Integer> ageFuture =
        CompletableFuture.completedFuture(27);

CompletableFuture<String> summary = nameFuture.thenCombine(
        ageFuture,
        (name, age) -> name + " (" + age + ")"
);
~~~

`thenCombine` combines two independent results in an Applicative-like pattern. Yet whether independent tasks **actually run concurrently** depends on when they were started and the executor/infrastructure, not merely the `CompletableFuture` type.

## 10. Streams and Lambdas Are Also Not Checked for Purity by Java

Java Streams facilitate describing data transformations via `map`, `filter`, and `reduce`. However, `Function<T,R>` and `Predicate<T>` do not forbid side effects.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

var counter = new AtomicInteger();

var output = List.of(1, 2, 3, 4).stream()
        .map(n -> {
            counter.incrementAndGet(); // Visible mutation.
            return n * 2;
        })
        .toList();
~~~

This compiles even though `map`'s callback mutates external state. That makes reasoning difficult, especially if the pipeline is reorganized or switched to `parallelStream()`.

With Streams, prefer **non-interfering functions with no observable side effects** in intermediate operations; use appropriate *terminal operations* to collect results.

~~~java
record Sale(long cents, boolean paid) {}

long paidTotal = List.of(
        new Sale(100L, true),
        new Sale(200L, false),
        new Sale(50L, true)
).stream()
 .filter(Sale::paid)
 .mapToLong(Sale::cents)
 .sum();

System.out.println(paidTotal); // 150
~~~

`sum()` on `long` can overflow if totals exceed `long` bounds; if business rules require exact totals across larger domains, pick an appropriate type and addition such as `BigInteger` or overflow-checking rules.

### Why Does `parallelStream()` Make Side Effects Even Riskier?

~~~java
// UNSAFE: ArrayList is not synchronized for concurrent updates.
// var results = new ArrayList<Integer>();
// List.of(1, 2, 3).parallelStream()
//        .forEach(results::add);
~~~

Multiple threads calling `add` on a mutable list can cause race conditions. To obtain a result list, use collectors designed for Streams:

~~~java
var results = List.of(1, 2, 3).parallelStream()
        .map(n -> n * 2)
        .toList();
~~~

Note that `forEach` on a parallel stream does not guarantee encounter order; `forEachOrdered` can preserve observed order where appropriate, yet does not make mutating callbacks safe. **The name `map` is not a purity certificate.**

## 11. Atomics and Concurrency: Thread-Safe Types Do Not Mean Side-Effect-Free

`AtomicInteger` and `AtomicReference<T>` provide atomic update operations. They help control data races, yet atomic updates themselves **are still side effects**.

~~~java
import java.util.concurrent.atomic.AtomicReference;

record Counter(int value) {}

AtomicReference<Counter> state =
        new AtomicReference<>(new Counter(0));

state.updateAndGet(old -> new Counter(old.value() + 1));
~~~

In `AtomicReference.updateAndGet`, the updater function can be **invoked multiple times under contention** because the runtime retries compare-and-set. Therefore, the callback must **have no side effects** and be safe to recompute.

This design is unsafe:

~~~java
// Do not send emails or write to a database inside the update function:
// state.updateAndGet(old -> {
//     sendEmail("counter changed"); // Risk of being called multiple times.
//     return new Counter(old.value() + 1);
// });
~~~

If an auxiliary action must occur **exactly once at the business level**, use a transaction, outbox, idempotency key, or orchestration workflow suited to the system. **An `AtomicReference<Counter>` cannot guarantee exactly-once emails or external transactions.**

Likewise, if two requests read the same data version and write back, each state transition function may be pure yet still suffer **lost updates**. Storage-level synchronization (such as atomic version checks) is needed, not pure functions alone.

## 12. Resource Lifecycles Do Not Live Inside `Function<A,B>`

Reading files, JDBC connections, or sockets requires managing resource lifecycles. In Java, an essential tool is **try-with-resources**, used for `AutoCloseable` resources.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        long count = 0L;
        while (reader.readLine() != null) {
            count++;
        }
        return count;
    }
}
~~~

Upon leaving the `try` block, Java calls `close()` on the resource per try-with-resources rules, even when an exception occurs. Still, details matter:

- `close()` itself can fail; Java records *suppressed exceptions* appropriately.
- Not all I/O operations cancel quickly or safely on thread interruption.
- Returning a lazy `Stream` backed by an already-closed source causes downstream failures; **source lifetime must enclose consumer lifetime**.
- Wrapping open/close inside a custom `Supplier` or `IO` does not automatically yield a reliable resource-management protocol. You must design `acquire/use/release` explicitly, including errors and cancellation.

This is why a simple `IO<A>` wrapper cannot replace `try-with-resources` or full resource-management primitives from mature effect libraries.

## 13. Architectural Pattern: Pure Core, Effectful Shell

A practical approach is separating **business rules** from **data-loading/saving operations**.

~~~text
        HTTP / GUI / Scheduler
                |
                v
       Adapter / Application Service
       (I/O, clock, database)
                |
                | Explicit input data
                v
         PURE DOMAIN CORE
     transition(state, action)
        -> Result<newState>
                |
                | Validated result
                v
       Adapter / Repository
     (save state, emit events)
~~~

The core can be `debit(Account,long)` from section 5, returning `Ok<Account>` or `Err<Account>` without mutating the old account. The shell receives requests, loads the account snapshot, calls `debit`, and decides whether to persist the new state.

Boundary sketch:

~~~java
interface AccountRepository {
    Account load(String accountId) throws Exception;
    void save(String accountId, Account next) throws Exception;
}

static Result<Account> handleDebit(
        AccountRepository repo,
        String accountId,
        long amountCents
) throws Exception {
    Account previous = repo.load(accountId);
    Result<Account> outcome = debit(previous, amountCents);

    if (outcome instanceof Ok<?> ok) {
        // Type note: the value here is Account because
        // debit returns Result<Account>.
        Account next = (Account) ok.value();
        repo.save(accountId, next);
    }

    return outcome;
}
~~~

This snippet shows the boundary, **not a complete transaction**. Two concurrent requests can load the same stale record and overwrite each other. Storage must enforce version-conditional writes or proper transactions. The illustrative code also uses `throws Exception` to keep infrastructure code brief; production APIs should define finer error policies and avoid overusing broad `Exception`.

To avoid casting on `Ok<?>`, we can add helper methods on `Result<T>` like `fold` or `map` passing type info through the interface, or use another return structure suited to the Java version in use. The goal here is **making the I/O boundary clear**, not depending on a single destructuring syntax.

### "Functional Core, Imperative Shell" Does Not Forbid All Mutation

Inside adapters, using local variables, JDBC transactions, locks, or API calls is practical and necessary. Functional style encourages pushing **business decisions** into pure functions, while the shell owns **when and how effects execute**. Separating both aids testing and system tracing, even without a built-in purity checker in Java.

## 14. Limits of Common Modeling Mechanisms

| Java mechanism | What it models well | What it does **not** solve on its own |
| --- | --- | --- |
| `final`, `record`, `List.copyOf` | Reference constraints and unmodifiable snapshots | Deep immutability of all objects, I/O, or hidden state |
| `Function<T,R>` | Shape of mapping from `T` to `R` | Callback purity, general effect tracking |
| `Supplier<T>` | Deferring invocation until `get()` | Memoization, absence of I/O, run-once |
| `Optional<T>` | Presence or absence of `T` | Failure reason, execution timing, side effects |
| Custom `Result<T,E>` | Success/failure as data | Preventing unchecked exceptions or hidden I/O |
| `throws E` | Checked exceptions must be declared/handled | All exceptions and all other effect types |
| `CompletableFuture<T>` | Future results, async composition | Laziness, full cancellation, purity |
| `Stream<T>` | Data transformation/consumption pipeline | Mutation-free callbacks, safe shared-state access |
| `AtomicReference<T>` | Certain atomic in-memory updates | Absence of side effects, exactly-once across external services |
| Library-provided `IO<T>` | Composable work model | Java compiler blocking all effects outside `IO` |
| Port/adapter architecture | Separating business core and infrastructure | Automatically preventing races, timeouts, implementation bugs |

From this emerges a principle: **types express intent, while reliability comes from combining types, invariants, code structure, tests, and runtime mechanisms**.

## 15. Boundaries Between Guarantees: Interpreting Signatures Accurately

Consider three methods:

~~~java
long computeTotal(List<Long> values);

Optional<Customer> findCustomer(String id);

CompletableFuture<Result<Account>> updateAccount(
        String id,
        long amountCents
);
~~~

Do not jump to conclusions:

- `computeTotal` is not pure just because it returns `long`. It could mutate the input list, read globals, or print logs.
- `findCustomer` does not only have valid present/absent outcomes. It can still throw unchecked exceptions or perform I/O if permitted.
- `updateAccount` does not "only have errors inside `Result`." The future can still complete exceptionally outside `Result`, and updates may have occurred before the caller observes the result.

Instead, inspect the **behavioral contract**: is data immutable? Where do business errors live? Which exceptions can infrastructure throw? When does the task start? Can it be re-run? How is shared data protected? "Putting everything into a type" does not replace these questions.

### When Are Effect Wrappers Worth Using?

A wrapper like `IO<T>` or `Task<T>` pays off when a project must coordinate many tasks, defer launch, control schedulers, and manage resources under one consistent model. For a small Java routine summing values, building a whole `IO` layer may complicate the API without commensurate value. Sound design means **choosing abstraction proportional to need**, not maximizing functional terminology in code.

## 16. Testing Side Effects at the Right Boundaries

A practical testing strategy has three layers:

1. **Testing the pure core.** Given the same `Account` and amount, `debit` returns the right `Ok` or `Err` without mutating the old object; test `0`, negatives, over-balance, and integer bounds.
2. **Testing effectful adapters.** Use a fake repository to check `load` is called properly, `save` runs only after valid outcomes, and I/O errors follow designed policies.
3. **Integration and concurrency testing.** Test timeouts, retries, transactions, version conflicts, and task replayability; these properties cannot be deduced from `Result`, `IO`, or `CompletableFuture` alone.

Example pure test:

~~~java
Account original = new Account(5_000L);
Result<Account> result = debit(original, 1_500L);

assert original.balanceCents() == 5_000L;

assert result instanceof Ok<?>;
if (result instanceof Ok<?> ok) {
    Account next = (Account) ok.value();
    assert next.balanceCents() == 3_500L;
}
~~~

This is an illustrative snippet; Java `assert` statements only activate with flags such as `-ea`, so real test suites use assertion libraries in a testing framework. A few passing examples do not prove side-effect absence across the entire program: combine code review, static analysis, contract checks, and real testing.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Using `Function` guarantees the callback is a pure function." | `Function` only describes input/output types; callbacks can still log or mutate state. |
| "Having `throws IOException` means Java tracks all effects." | Checked exceptions track only one group of exceptions, not all effects. |
| "`Supplier` is a safe IO Monad." | `Supplier` is just a zero-arg function; it has no built-in effect or cancellation rules. |
| "Wrapping code in `IO` makes the compiler forbid I/O outside the wrapper." | No such general enforcement exists in Java's standard type system. |
| "`CompletableFuture` starts only after calling `join`." | Work may have already started earlier; `join` mainly waits and retrieves the result. |
| "`Optional.empty` represents all failures." | Absence differs from infrastructure failure, data errors, and unloaded state. |
| "`record` guarantees deep immutability." | `record` does not freeze mutable objects it holds. |
| "`parallelStream` makes mutating callbacks safe." | Operations on shared state can race and violate the Stream contract. |
| "Pure state-transition functions eliminate lost updates." | Storage-level synchronization/versioning is still required. |
| "Effects in types mean no resource management is needed." | Open/close, errors, cancellation, and retries still require explicit protocols. |

## 18. Practice Exercises

**Exercise 1 — reading signatures.** Two methods `long f(long x)` and `long g(long x)` share the same type. One returns `x * 2`; the other writes `x` to a file and returns `x * 2`. Why can Java signatures not distinguish them? Propose how to organize code so readers see the I/O boundary.

**Exercise 2 — checked exceptions.** Write a `Supplier<String>` that reads a file. If reading throws `IOException`, does Java allow letting that exception escape directly inside `Supplier.get()`? If wrapped in `UncheckedIOException`, what changed and what has **not** changed?

**Exercise 3 — `Optional` or `Result`?** A service can find a customer, not find a customer, or hit a connection error. Choose a result type expressing all three cases. Why is `Optional<Customer>` insufficient when error monitoring is needed?

**Exercise 4 — immutability.** A `record Container(List<MutableItem> items)` uses `List.copyOf(items)`. If a `MutableItem` inside is mutated via another reference, does the snapshot observably change? Explain how to fix it.

**Exercise 5 — un-memoized `Supplier`.** A `Supplier<Integer>` uses `AtomicInteger.incrementAndGet`. What can calling `get()` three times return? Why does wrapping that supplier in an `IO<Integer>` not make it run only once?

**Exercise 6 — applying `flatMap`.** Given `CustomerApi.findCustomer(id)` returning `CompletableFuture<RemoteCustomer>` and `FeeApi.feeFor(region)` returning `CompletableFuture<RemoteFee>`, write the `thenCompose` chain using the customer's region. Why can `region` not be known before the customer is fetched?

**Exercise 7 — side-effecting callback.** A `parallelStream()` calls `forEach(sharedList::add)`, where `sharedList` is an `ArrayList`. Explain the potential bug, then rewrite using `map(...).toList()` or an appropriate collector.

**Exercise 8 — CAS and retries.** Why should a callback passed to `AtomicReference.updateAndGet` have no side effects? What can happen if the callback sends an email and the runtime retries the callback under update contention?

**Exercise 9 — resources.** A function creates a `Stream<String>` from a file and returns the stream after `BufferedReader` has already closed. Why can consuming the stream later fail? Propose an appropriate resource-management boundary.

**Exercise 10 — boundary testing.** Split a debit workflow into `debit(Account,long) -> Result<Account>` and an orchestration layer using a repository. Which part is tested with pure data, and which must test I/O and version conflicts?

**Answer Hints:** Exercise 1: standard types do not track effects; move I/O into adapters. Exercise 2: `Supplier.get` does not declare checked exceptions, so handle/wrap them; I/O remains I/O. Exercise 3: `Result<Optional<Customer>>` or equivalent sum type. Exercise 4: `List.copyOf` does not deep-copy elements; use immutable element values or defensive copies. Exercise 5: typically `1,2,3` in sequence; the wrapper enforces no memoization policy. Exercise 6: `thenCompose(customer -> feeFor(customer.regionCode()))`. Exercise 7: shared list suffers races; collect without interfering with sources. Exercise 8: callback may re-run, causing duplicate emails. Exercise 9: the resource must stay alive across the entire consumption lifetime, or data must be materialized before closing. Exercise 10: pure core tests invariants; adapter tests I/O and concurrency mechanisms.

---

**Takeaway:** In Java, **`Optional`, `Result`, `Supplier`, `CompletableFuture`, or a custom `IO` class express only part of a contract**, without creating a complete side-effect checking system. `throws` tracks certain checked exceptions, `record` helps organize immutable state, and higher-order functions support composition; yet I/O, shared mutation, cancellation, retries, resource lifecycles, and concurrency still require explicit management. Durable design pairs **a pure business core, return types reflecting valid cases, and transparent effect-execution boundaries**, rather than expecting a type name alone to guarantee every program property.
