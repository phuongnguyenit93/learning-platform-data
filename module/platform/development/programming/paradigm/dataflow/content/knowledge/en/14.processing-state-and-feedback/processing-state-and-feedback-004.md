# Single-Assignment Variables and Wait-by-Necessity

## 1. Why does dataflow need variables that wait for values?

In **DATAFLOW_PROGRAMMING**, a task can be created before all of its input data is ready. One branch of the graph may still be computing a value while another branch already needs that value to proceed. If a task reads a variable that has not yet been assigned, it must wait until the value appears.

An important representation for this scenario is a **single-assignment variable**. The variable starts without a value (*unbound*). One process assigns the value exactly once; thereafter, every process reading the variable observes that exact same assigned value. If a process reads the variable while it is still unbound, it waits. This mechanism is commonly called **wait-by-necessity**: only when the value is actually needed does the process have to wait.

Consider an invoice calculation pipeline with two independent branches:

```mermaid
flowchart LR
    I["Order"] --> P["Compute item price"]
    I --> T["Compute tax"]
    P --> V["Variable price\nunbound → bound"]
    T --> X["Variable tax\nunbound → bound"]
    V --> J["Compute total"]
    X --> J
    J --> O["Invoice"]
```

The price and tax branches can execute independently. The total node can only complete once both `price` and `tax` are bound. Both branches need not start simultaneously; dependencies are expressed through shared variables.

This lesson belongs to the **Processing State and Feedback** chapter in the **DATAFLOW_PROGRAMMING** module. After this lesson, you will be able to:

- Describe the unbound and bound states of a single-assignment variable.
- Explain wait-by-necessity and how it synchronizes dataflow processes.
- Distinguish single-assignment variables from mutable variables, `final`, `Future`, and `CompletableFuture`.
- Design single-writer, multiple-reader patterns and handle multiple-assignment conflicts.
- Identify deadlocks when a variable is never bound, producer failures, and timeouts.
- Implement such a variable in Java and compose it in an asynchronous pipeline.

## 2. Two fundamental states: unbound and bound

A single-assignment dataflow variable has a simple logical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Unbound
    Unbound --> Bound: bind(value)
    Unbound --> Failed: fail(error)
    Bound --> [*]
    Failed --> [*]
```

In its basic form, the variable has two value states:

| State | Meaning | Read behavior |
|---|---|---|
| **Unbound** | No value published yet | Reader waits until bound or terminal failure per contract |
| **Bound(value)** | Assigned an immutable value per contract | Reader receives the exact same value immediately |

Some runtimes also represent error termination as a distinct terminal state (`Failed(error)`). This is a practical extension so readers do not wait forever if the value-producing process fails.

### 2.1. Single assignment means immutability of binding

Suppose variable `price` starts unbound. When the producer binds `price = 120`, the variable transitions to `Bound(120)`. From that point on:

- every reader receives `120`;
- the producer cannot change the variable to `130`;
- subsequent readers do not wait;
- the bound value is not altered by reading.

If a process attempts a second assignment, the system must raise an error or apply well-defined semantics. For strict single-assignment variables, even re-binding the same value counts as a second bind and is rejected.

### 2.2. A variable holds one value, not a queue

A single-assignment variable is not a queue. It holds a single result and allows multiple readers to observe that result. Reading does not remove the value from the variable; the second reader still receives the exact same value as the first reader.

| Construct | Write | Read | Multiple readers |
|---|---|---|---|
| Single-assignment variable | One-time bind | Waits if unbound; then reads same value | Observe the same binding |
| FIFO queue | Multiple enqueues | Each dequeue consumes one item | Readers typically split items |
| Mutable variable | Can be reassigned many times | Reads current value | May observe different versions depending on sync |
| Event stream | Emits many events over time | Subscribers receive event sequence | Each subscription tracks its own progress |

If you need to distribute multiple events, use a stream or queue. If you need to publish a single result to multiple dependent branches, a single-assignment variable is an appropriate model.

## 3. Wait-by-necessity: waiting only when the value is needed

Wait-by-necessity is an implicit synchronization mechanism. A process can be scheduled and execute computations that do not require an unbound value. Only when it reaches an operation actually needing that value does it suspend until the producer binds the variable.

Example:

```text
process CalculateInvoice:
    log("start invoice")
    prepareCurrencyRules()

    p = price.read()       // wait if price is still unbound
    t = tax.read()         // wait if tax is still unbound

    total = p + t
    emit(total)
```

`prepareCurrencyRules()` can run before `price` is bound. Upon reaching `price.read()`, if the producer has not yet published the price, the process must wait. Once bound, it proceeds; then it may wait on `tax` if the tax branch has not finished.

The key insight is that **the wait point is tied to data demand**, not process creation time. The scheduler can let the process perform independent work first, then pause at an unready dependency.

### 3.1. Do not poll unbound variables

An inefficient implementation is continuously checking:

```java
while (!ready) {
    // keep polling repeatedly
}
```

This is busy waiting: CPU is wasted even without new data. A proper waiting mechanism should register a continuation, park the process, or block cooperatively so the writer wakes readers upon binding. In dataflow runtimes, the scheduler typically holds the waiting state instead of occupying a worker thread idly.

### 3.2. Waiting does not bind the variable by itself

Wait-by-necessity only synchronizes readers with the writer. It neither creates a value nor solves the case where the producer never runs. If no process is responsible for binding the variable, readers may wait indefinitely. A binding owner and an error/timeout policy are required for producers that fail to complete.

## 4. One writer, multiple readers

A common pattern has one producer producing a value needed by multiple consumers:

```mermaid
flowchart TD
    P["Producer"] --> V["Single-assignment variable"]
    V --> A["Reader A"]
    V --> B["Reader B"]
    V --> C["Reader C"]
```

For example, a producer computes a normalized configuration. Multiple branches use that same configuration to build reports, persist data, and emit events. The producer binds once; each reader independently proceeds once the value is ready.

### 4.1. Readers arriving before vs. after binding

- **Reader arriving before bind:** registered as waiting; once binding completes, the reader is awakened or its continuation is triggered.
- **Reader arriving after bind:** receives the value immediately without waiting on the writer.
- **Multiple waiting readers:** all can resume after the same binding, per scheduler policy.

This makes single-assignment variables useful for fanning out a single result. Still, if callbacks for many readers fire concurrently, the scheduler must bound downstream concurrency and buffers.

### 4.2. Values should be immutable

Binding guarantees only that the reference/value is assigned once; it does not automatically make a mutable object immutable. If a producer binds an `ArrayList` and later mutates the list, readers still see the same object, yet its contents can change. To keep semantics clear, use immutable types, defensive copies, or a convention against mutating after bind.

## 5. Multiple assignments and binding conflicts

A single-assignment variable needs rules when multiple processes try to supply a value.

| Situation | Strict handling |
|---|---|
| First bind while unbound | Transitions to `Bound(value)` |
| Second bind with different value | Reports duplicate binding/conflict error |
| Second bind with same value | Still a second bind; reject if semantics require exactly one writer |
| Two writers bind concurrently | Only one binding succeeds; the other receives a conflict |
| Producer fails before binding | Resolve variable with error or propagate error via control channel |

If two writers race and the runtime merely accepts whichever wins first, results can depend on execution scheduling. That is not deterministic resolution at the business layer. Good design designates **a single binding owner** or applies a deterministic merge before binding.

Some logic/dataflow languages use unification: an unknown variable can be constrained to another structure or variable, and constraints must remain consistent. That is richer semantics than single object assignment. Do not assume every single-assignment API supports unification.

## 6. Distinguishing from `final`, Future, and Promise

These concepts are related but distinct:

| Concept | Description | Waits when value is absent? |
|---|---|---|
| **Single-assignment variable** | Variable starting unbound and bound once | Yes, via wait-by-necessity |
| **Java `final` field/local** | Reference or variable assigned once per language rules | Does not auto-wait; must be initialized before use |
| **Future** | Handle representing a result available in the future | API may block or register continuations |
| **Promise** | Object used by producer to complete a Future | Consumers observe via Future/CompletionStage |
| **CompletableFuture** | Combines Future with completion/continuation chaining | `join/get` blocks; stage callbacks can be non-blocking |
| **Queue** | Buffer holding multiple items added/removed per policy | `take/poll` may block or return immediately |

An incomplete `CompletableFuture<T>` can emulate a result variable completed once. However, Future is an asynchronous result abstraction; it neither enforces a single business-level producer, creates a dataflow process, nor automatically provides a full dataflow language's wait-by-necessity scheduler.

`final` is not equivalent either: a `final` local variable must be assigned before being read in standard Java control flow. It cannot represent an unbound variable that multiple processes wait on for a producer to bind later.

## 7. Unbound variables in a dependency graph

A single-assignment variable can be viewed as a data edge awaiting a value. A node may have multiple input variables; the node only resumes dependent computation once required variables are bound.

```mermaid
flowchart LR
    A["Fetch customer"] --> V1["customer variable"]
    B["Fetch pricing"] --> V2["pricing variable"]
    C["Fetch tax rules"] --> V3["tax variable"]
    V1 --> J["Build invoice"]
    V2 --> J
    V3 --> J
    J --> O["Invoice result"]
```

If `Build invoice` needs all three variables, it can finish only after all three are bound. Nevertheless, tasks independent of any variable can run in parallel.

### 7.1. Dependency readiness

For a node requiring variable set \(V=\{v_1,\ldots,v_n\}\), readiness can be expressed as:

\[
ready(node)\iff\forall v_i\in V:\ resolved(v_i).
\]

Here `resolved` may include `Bound(value)` or terminal failure, depending on how the runtime handles errors. If a node needs only one of multiple sources (e.g., race or first-success), the condition must be defined differently; do not apply the all-inputs rule mechanically.

### 7.2. Not all inputs must be awaited at once

A node can split work into independent parts and data-dependent parts:

```text
prepareTemplate()          // runs immediately
loadCustomer().whenBound() // awaits customer
loadPrice().whenBound()    // awaits price
combine(customer, price)   // runs only when both are ready
```

This lets the runtime use waiting time to execute other work. In Java, continuations like `thenCombine` express dependencies without blocking a thread per variable.

## 8. Deadlocks and variables never bound

A reader waiting on an unbound variable is not necessarily deadlocked; the producer may still be running and bind later. Deadlock occurs when no process remains capable of producing the value awaited by waiting processes.

Example:

```mermaid
flowchart LR
    A["Process A waits for x"] --> X["x: unbound"]
    B["Process B waits for y"] --> Y["y: unbound"]
    X -."only B binds x".-> B
    Y -."only A binds y".-> A
```

A waits for `x`, yet only B can bind `x`. B waits for `y`, yet only A can bind `y`. Neither process can advance to produce the missing value. This is a cyclic wait dependency.

### 8.1. Distinguishing valid waiting from deadlock

| State | Signal | Action |
|---|---|---|
| Producer running | Value-producing task is actively executing | Continue waiting within reasonable deadline |
| Producer queued | Producer is ready but lacks a worker | Check scheduler, queue, and fairness |
| Producer waiting on I/O | Value depends on external service | Use timeouts, bounded retries, and I/O observability |
| No producer | Nobody is responsible for binding | Fix graph or resolve with explicit error |
| Dependency cycle | Processes wait on variables produced by that very group | Break cycle or supply initial values |

A dataflow cycle can still be valid if it contains an initial token/value or an independent source process able to start. Analyze the wait-for graph and binding owners rather than seeing an unbound variable and assuming deadlock.

### 8.2. Timeouts do not bind the variable

If a reader waits 2 seconds and times out, the underlying variable may remain unbound and the producer may still bind it later. One read timeout only ends that reader's wait, unless the contract dictates that timeout resolves the variable to an error.

If all readers give up while the producer is still running, a cancellation policy is needed to avoid wasted computation. If the producer is cancelled, the variable's state must be resolved or errors notified to other readers; otherwise, they may wait indefinitely.

## 9. Errors, cancellation, and absent values

An unbound variable needs a strategy when the producer cannot supply a value. Common options:

- **Bind a valid value:** transition to `Bound(value)`.
- **Bind a result type:** e.g., `Result<Success, Failure>` to represent business success or failure as data.
- **Resolve exceptionally:** variable transitions to terminal failure and readers receive the error.
- **Contractual timeout:** on expiration, resolve with a timeout error or return a timeout to the reader individually.
- **Cancellation:** cancel producer/readers per policy; cancellation is not synonymous with an empty value.

Do not overload `null` to simultaneously represent "unbound", "not found", "producer failed", and "completed". These states are distinct and require explicit types or terminal signals.

If business logic permits an absent result, bind `Optional.empty()`. If a result exists, bind `Optional.of(value)`. The variable is still assigned once; `empty` is a valid value rather than an unbound state.

### 9.1. Do not reset for reuse

A single-assignment variable cannot reset from `Bound(value)` back to `Unbound`. If recomputation is needed for a new version, create a new variable or attach a `generationId`/`requestId` per run. Resetting a variable with active readers leaves readers unaware of which version they observe and breaks single-assignment semantics.

## 10. Implementation in Java 17 and `CompletableFuture`

Java has no built-in `SingleAssignmentVariable` type. We can wrap `CompletableFuture<T>` in a small class to provide one-time bind, synchronous read, or continuation registration APIs.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Function;

public final class SingleAssignmentVariable<T> {
    private final CompletableFuture<T> future = new CompletableFuture<>();

    public void bind(T value) {
        Objects.requireNonNull(value, "value");
        if (!future.complete(value)) {
            throw new IllegalStateException("Variable has already been resolved");
        }
    }

    public void fail(Throwable error) {
        Objects.requireNonNull(error, "error");
        if (!future.completeExceptionally(error)) {
            throw new IllegalStateException("Variable has already been resolved");
        }
    }

    // Synchronous read: caller thread blocks if future is incomplete.
    public T await() {
        return future.join();
    }

    // Asynchronous read: registers continuation without blocking caller.
    public CompletionStage<T> whenBound() {
        return future.thenApply(Function.identity());
    }
}
```

This class uses `CompletableFuture.complete` to ensure only one resolution is accepted. `bind` and `fail` contend for the same terminal state; the first successful completion wins, and subsequent calls throw `IllegalStateException`. If multiple writers bind concurrently, the winner depends on thread scheduling. Therefore, dataflow designs should assign a single binding owner or perform a deterministic merge before calling `bind`.

`await()` uses `join()`, blocking the caller thread until a result is available. If the future completes exceptionally, `join()` throws `CompletionException`. `whenBound()` returns a dependent stage for consumers to register downstream work. Callbacks without the `Async` suffix may execute on the completing thread; if callbacks are heavy, use `thenApplyAsync`/`thenCombineAsync` with a managed executor.

### 10.1. Multiple readers sharing one binding

```java
import java.util.concurrent.CompletionStage;

public class MultipleReadersDemo {
    public static void main(String[] args) {
        SingleAssignmentVariable<String> config =
                new SingleAssignmentVariable<>();

        CompletionStage<String> upper = config.whenBound()
                .thenApply(String::toUpperCase);
        CompletionStage<Integer> length = config.whenBound()
                .thenApply(String::length);

        // Producer publishes value once.
        config.bind("dataflow");

        System.out.println(upper.toCompletableFuture().join()); // DATAFLOW
        System.out.println(length.toCompletableFuture().join()); // 8
    }
}
```

Both readers register before binding. When `config` is bound, both continuations can proceed and read the same value. If a reader registers after `bind`, the stage completes immediately with the existing value.

To compile the example, place `SingleAssignmentVariable` in `SingleAssignmentVariable.java` and the demo class in `MultipleReadersDemo.java`, with matching package or imports, and run with JDK 17. Two listings are separated to clarify API and usage; in real projects, keep each `public` class in a matching file.

## 11. Synchronous waiting or chaining continuations?

There are two common reading approaches:

| Approach | Example | Impact |
|---|---|---|
| **Blocking wait** | `variable.await()` | Current thread halts until result arrives |
| **Continuation** | `variable.whenBound().thenApply(...)` | Registers dependency; caller thread can proceed with other work |

Blocking wait is easy to understand and suits some synchronous apps or dedicated workers. Yet inside a small thread pool, multiple tasks may block waiting for variables while producers need that very pool to execute and bind them. This can cause thread starvation or deadlock.

Continuations are generally better suited for asynchronous pipelines: the runtime dispatches callbacks onto the executor only once values are ready. Even so, continuations still require concurrency, queue, and error limits; creating millions of futures/callbacks can still exhaust memory.

### 11.1. `thenCombine` for multiple variables

When a result requires two variables, stages can be combined instead of calling `await()` sequentially:

```java
SingleAssignmentVariable<Integer> price = new SingleAssignmentVariable<>();
SingleAssignmentVariable<Integer> tax = new SingleAssignmentVariable<>();

CompletionStage<Integer> total = price.whenBound()
        .thenCombine(tax.whenBound(), Integer::sum);

price.bind(120);
tax.bind(12);

System.out.println(total.toCompletableFuture().join()); // 132
```

`thenCombine` invokes the sum function only when both stages complete normally. If either stage completes exceptionally, the combined stage also completes exceptionally and the combiner does not run. This expresses a fan-in dependency cleanly.

## 12. Thread safety and value publication

In multithreaded systems, readers must observe the fully published value produced by the writer. Do not hand-roll a variable with a plain `boolean ready` and `Object value` shared across threads without synchronization:

```java
// Unsafe if shared across threads without synchronization.
Object value;
boolean ready;
```

A thread may fail to observe `ready` updates in time or see an inconsistent state without a *happens-before* relationship. `CompletableFuture` provides internal synchronization for completion and continuation registration; use battle-tested concurrency APIs rather than ad-hoc wait/notify constructs.

### 12.1. Binding mutable objects

Safe publication of a reference does not protect subsequent mutations to the object. If a producer binds an object and continues mutating it, readers may observe unexpected changes. Options include:

- using records/immutable collections;
- creating defensive copies prior to binding;
- transferring object ownership to consumers and never mutating after bind;
- if multiple updates are needed, using a stream or versioned state store rather than a single-assignment variable.

## 13. Performance and operational limits

Single-assignment variables simplify data synchronization, but are not free. Each variable can hold a future, a list of continuations, metadata, and a reference to the result. If many readers await the same variable, binding may trigger a burst of concurrent callbacks.

Things to monitor:

- count of unbound variables;
- age of the oldest unbound variable;
- waiting readers/continuations per variable;
- counts of successful binds, duplicate binds, and error resolutions;
- time from variable creation to bind;
- callbacks triggered by a single bind;
- tasks blocked in `await()`;
- variables with no remaining readers still retained in memory.

If a variable is never bound, it can hold readers, futures, and closures in memory. Timeouts, cancellation, or request-lifecycle cleanup are needed. However, one reader's timeout must not arbitrarily reset the variable or affect other readers unless allowed by the contract.

### 13.1. Avoiding fan-out bursts

A variable with 10,000 readers can wake 10,000 continuations on a single bind. If every callback runs simultaneously, executors and downstream queues may saturate. Bounded executors, callback batching, or tiered fan-out designs can mitigate this. Single-assignment variables solve value sharing; the scheduler must still govern consumer execution.

## 14. Testing single-assignment variables

Important test cases:

1. **Reader before binder:** reader starts waiting, then bind occurs; reader receives the exact value.
2. **Binder before reader:** bind completes before reader registers; reader receives the value immediately.
3. **Multiple readers:** every reader gets the same value and no reader consumes the value from others.
4. **Second bind:** second bind is rejected per contract.
5. **Two concurrent binders:** only one resolution is accepted; conflict is reported to the other writer.
6. **Producer failure:** readers receive terminal error rather than waiting forever.
7. **Reader timeout:** reader expires per policy without inadvertently resetting the original binding.
8. **Cancellation:** waiting tasks are released; producer and other readers follow cancellation policy.
9. **Mutable objects:** verify no out-of-contract mutations occur after binding.
10. **Large fan-out:** callbacks do not exceed concurrency/queue limits.
11. **Dependency cycles:** detect variables with no producer or wait cycles lacking initial values.

Invariants to verify:

\[
successfulBindings(variable)\le1
\]

and for every normally completing reader:

\[
observedValue(reader)=boundValue(variable).
\]

If the variable resolves with an error, no reader may report success with a dummy value. If a single producer is designated, any bind outside that owner must be rejected at the API boundary.

## 15. Self-practice exercises

**Exercise 1 — Variable state.** A variable `customer` starts unbound. Reader A calls `read()` before the producer assigns; then the producer binds `Customer("C-1")`; Reader B calls `read()` afterward. Describe A and B's behavior. Does A's earlier read consume the value for B?

**Exercise 2 — Distinction from queues.** Three consumers need the same normalized configuration. Why is a single-assignment variable more suitable than a single-item queue if all three consumers must read the same value?

**Exercise 3 — Binding conflict.** Two writers attempt to bind `result` with two different values. Why can picking whichever writer finishes first make results scheduler-dependent? Propose a more deterministic design.

**Exercise 4 — Deadlock.** Process A awaits variable `x` produced by B; B awaits variable `y` produced by A. Why can both wait forever? State one way to break the dependency cycle.

**Exercise 5 — Blocking vs. continuations.** A pool has 4 workers. Four tasks all call `await()` on variables whose producers also need workers from that same pool to run and bind them. What can happen? Propose a safer implementation.

**Exercise 6 — Future and `final`.** Why cannot `final int value` in Java replace an unbound dataflow variable that a producer binds after a reader has already registered to wait?

**Exercise 7 — Producer failure.** The producer encounters an error before binding. With only unbound/bound states and no terminal error, what problem can readers encounter? Design the additional state.

### Suggested answers

- **Exercise 1:** A waits until the producer binds; B reads after binding and gets `Customer("C-1")` immediately. A's read does not consume the value; both observe the same binding.
- **Exercise 2:** Dequeuing from a queue typically consumes the item so one consumer takes it and the other two miss it. A single-assignment variable holds one result for multiple readers to read together.
- **Exercise 3:** The race-winning thread can vary with scheduling, making the final value unstable. Designate one writer or merge results deterministically before binding.
- **Exercise 4:** A needs B's value while B cannot progress without `y` from A. Supply an initial value, split dependencies, or move independent computation ahead of waiting.
- **Exercise 5:** All four workers can block, leaving producers with no workers to run and bind variables. Use non-blocking continuations or a separate executor for producers; avoid synchronous waits inside the same bounded pool.
- **Exercise 6:** `final` must be assigned under Java's initialization rules prior to use; it cannot represent an unbound state or wake waiting readers after assignment.
- **Exercise 7:** Readers may wait infinitely. Add a `Failed(error)` state or resolve the future exceptionally so all readers are notified of the failure.

## 16. Summary

A **single-assignment variable** begins unbound and is bound once to a value. Readers arriving prior to binding wait; readers arriving afterward receive the same value immediately. **Wait-by-necessity** synchronizes processes by data demand, expressing dependencies without continuous polling. This variable fits cases where multiple branches need the exact same single result; queues and streams fit multi-element transmission.

In **DATAFLOW_PROGRAMMING**, designate a single binding owner, handle duplicate binds and producer errors, keep published values immutable, and avoid blocking workers in the same pool producers require. `CompletableFuture` can emulate this mechanism, though single completion must be distinguished from full dataflow scheduler semantics. Finally, check wait cycles, timeouts, cancellation, and fan-out so readers never wait forever and the system avoids bursts exceeding processing capacity.