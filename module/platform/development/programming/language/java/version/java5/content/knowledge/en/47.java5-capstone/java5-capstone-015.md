# Summary Criteria for Applying Java 5 Features in Modern Java

## 1. Objectives of This Summary

Java 5 introduced many foundations still seen in Java code today: generics, enums, annotations, enhanced for, autoboxing, varargs, static imports, covariant return types, and concurrency utilities. These features have become normal parts of the language and standard library.

The goal of this capstone is providing selection criteria for applying them in modern applications. An older feature remains useful when it solves the right problem, has clear semantics, fits the target runtime, and introduces no security, performance, or operational hazards.

Never pick an API merely because it has existed since Java 5. Start from requirements, check API lifecycle, compare against newer Java capabilities, and decide based on practical trade-offs.

## 2. What Does "Still Applicable" Mean?

A feature is considered still applicable when it satisfies these criteria:

- Still belongs to the language or Java SE APIs supported on modern runtimes.
- Has stable semantics and official documentation.
- Solves an actual problem the application has.
- Can be implemented, tested, and operated safely.
- Does not rely on internal implementations or uncontrolled providers.
- Has clear compatibility with the minimum JDK supported by the product.

Distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| Existing feature | Present in the language/API and still supported by the runtime |
| Appropriate feature | A good fit for the application's specific problem |
| Sufficient for target runtime | Available in the minimum JDK or supplied via managed dependencies |

An API still existing does not make it the best option in every case. For example, Future remains useful for a standalone background task; when coordinating multiple asynchronous steps, CompletableFuture can express the flow more clearly.

## 3. Decision Framework Before Choosing an API

For each feature, answer six questions:

1. **Problem:** Do we need type modeling, synchronization, validation, observability, or system integration?
2. **Semantics:** What does the feature guarantee, and what does it not guarantee?
3. **Version:** Is the API in the minimum JDK? Are there differences between Java 5 and modern runtimes?
4. **Alternatives:** Is there a newer API that fits better?
5. **Risks:** Could it cause race conditions, data leaks, resource exhaustion, or compatibility issues?
6. **Operations:** Are metrics, logs, timeouts, resource limits, and rollback paths available?

Document decisions for broad-impact components such as concurrency models, XML parsers, TLS providers, Java agents, and management endpoints. For simple language syntax, code reviews and coding conventions are usually sufficient.

## 4. Map of Still-Useful Java 5 Foundations

| Foundation | Use When | What to Control |
|---|---|---|
| Generics | Need type-safe APIs and collections | Type erasure, wildcards, raw types |
| Enum | Finite value sets with names and behavior | Do not use enums as mutable data stores |
| Annotation | Need metadata for compilers, frameworks, or tooling | Retention, target, reflection cost |
| Enhanced for | Iterating arrays or Iterables | Never mutate collections in ways that invalidate iterators |
| Autoboxing | Convenient conversion between primitives and wrappers | Null unboxing, identity, allocation |
| Varargs | APIs taking flexible argument counts | Allocated arrays, overload ambiguity, heap pollution |
| Static import | Frequently used constants or static methods | Avoid obscuring symbol provenance |
| Covariant return | Overriding method returns a narrower subtype | Preserve contract and substitutability |
| Concurrency utilities | Executors, Futures, Locks, Atomics, and concurrent collections | Lifecycle, cancellation, visibility, backpressure |

These foundations do not require keeping code in Java 5 style. You can use newer syntax from the target runtime, provided semantics and compatibility are well understood.

## 5. Choosing Generics for APIs and Collections

Generics let the compiler verify type relationships before runtime. For collections, declare the expected element type instead of using raw types:

```java
List<Order> orders = new ArrayList<Order>();

orders.add(new Order("ORD-1001"));

Order first = orders.get(0);
```

The code expresses the element type on both insertion and retrieval. On Java 7+, the diamond operator can shorten the right-hand side; diamond syntax is not part of the Java 5 baseline.

Use generic types for repositories, services, and converters to express contracts:

```java
interface Repository<T, ID> {
    T findById(ID id);
    void save(T entity);
}

final class OrderRepository
        implements Repository<Order, String> {

    public Order findById(String id) {
        // Đọc order từ persistence layer.
        return null;
    }

    public void save(Order entity) {
        // Lưu order.
    }
}
```

The example omits persistence details to focus on the type contract. Real applications must define not-found behavior, I/O errors, and transaction boundaries.

## 6. Wildcards and the Producer/Consumer Principle

Use wildcards when a method only needs to read or write in one direction:

```java
static <T> void copy(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

`extends` suits value producers; `super` suits value consumers. This lets methods work with subtypes without casting.

Do not put wildcards everywhere. If an API needs to read and write the exact same type, a concrete type parameter is usually clearer. Prefer signatures that express the method's read/write rights accurately.

## 7. Understanding Type Erasure and Generic Limitations

Java generics are implemented via type erasure: most type-parameter information is erased from bytecode, accompanied by compiler-generated bridge methods or casts where needed.

Practical consequences:

- Cannot use `new T()` or `new T[]` directly.
- Cannot check `value instanceof List<String>` because type arguments are not preserved that way at runtime.
- Cannot overload two methods differing only by erased generic type arguments.
- Never use raw types in new APIs.
- Never assume runtime can distinguish all parameterized types.

If a runtime type token is needed, pass a Class object or design an explicit type descriptor. For nested generic types, a simple `Class<T>` may not suffice; use a framework's metadata abstraction if truly needed.

## 8. Choosing Enums for Finite Value Domains

Enums fit value sets defined in source code that evolve in a controlled way, such as order states:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED
}
```

Enums can hold fields, constructors, and methods; enum constructors cannot be called directly by applications. Using enums instead of arbitrary strings lets the compiler catch invalid values and supports clean switch statements.

Never use ordinal as a stable storage or protocol code. Enum ordering can shift when constants are added or reordered. If external codes are needed, declare an explicit code field and write a parser handling unknown values.

## 9. EnumSet and EnumMap

When keys or elements are enums, `EnumSet` and `EnumMap` are usually efficient and expressive choices:

```java
EnumSet<OrderStatus> terminalStates =
        EnumSet.of(
                OrderStatus.FULFILLED,
                OrderStatus.CANCELLED);

EnumMap<OrderStatus, String> descriptions =
        new EnumMap<OrderStatus, String>(OrderStatus.class);

descriptions.put(OrderStatus.CREATED, "Đã tạo");
descriptions.put(OrderStatus.PAID, "Đã thanh toán");
```

EnumSet fits subsets of an enum; EnumMap fits maps keyed by an enum. They leverage the finite value domain instead of needing a general HashSet/HashMap.

If values arrive from external systems and can evolve in the future, never assume every string maps to an enum. Handle unknown values under a compatibility policy.

## 10. Annotations: Metadata with Explicit Contracts

Annotations fit when compilers, frameworks, or tools need metadata attached to classes, methods, fields, parameters, or other declarations.

Example custom annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Audited {
    String value();
}
```

`RUNTIME` allows reflection to read the annotation at runtime; `TYPE` restricts placement to type declarations. If only the compiler needs metadata, another retention policy may fit better.

Annotations do not perform validation, security checks, or dependency injection on their own. There must be a processor, framework, or code reading the annotation and enforcing that contract.

## 11. Selecting Retention and Target by Need

| Retention | Where Data Exists | Use When |
|---|---|---|
| SOURCE | Only during source compilation | Source checkers or code generation |
| CLASS | In class files, not required for runtime reflection | Bytecode tooling |
| RUNTIME | Readable via reflection | Frameworks/runtime needing metadata |

Choose the lowest retention that satisfies requirements. RUNTIME annotations retain metadata at runtime and frameworks may have to scan/read many classes; do not enable RUNTIME out of mere convenience.

Target should restrict to permitted declarations. Public annotations are part of the API; changing targets, retention, or attributes can break consumers.

## 12. Enhanced For for Iterating Data

Enhanced for suits arrays and Iterable objects:

```java
for (Order order : orders) {
    process(order);
}

for (int value : values) {
    total += value;
}
```

The syntax clarifies intent to visit every element. When you need indices, iterator removal, or positional updates, use a loop appropriate for that operation.

Never mutate a collection structurally inside enhanced for in ways that cause the iterator to detect concurrent modification. To remove elements, use Iterator.remove when supported or build a new result collection.

## 13. Autoboxing: Convenient Yet Watch the Cost

Autoboxing/unboxing automatically converts between primitives and wrappers:

```java
Integer boxed = 42;  // Boxing
int value = boxed;   // Unboxing

List<Integer> values = new ArrayList<Integer>();
values.add(10);
int first = values.get(0);
```

Generic collections cannot store primitives directly, so wrappers are required for List<Integer>. However, inside large loops, boxing/unboxing can add CPU and allocation costs.

When handling large numeric data or hot paths, consider primitive arrays, primitive-oriented collections, or designs minimizing conversions. Profile before optimizing.

## 14. Avoiding Null Unboxing and Comparing Wrappers by Value

Unboxing a null wrapper throws NullPointerException:

```java
Integer optionalCount = null;

// Ném NullPointerException khi unbox.
int count = optionalCount;
```

Check null before unboxing or represent absence with a proper abstraction. On Java 8+, Optional can be useful at certain API return boundaries; no need to turn every field into an Optional.

Never compare two numeric wrappers with == to test value equality. == tests object identity; use equals or convert to primitives after handling null.

Never rely on wrapper caching to reason about identity. Caching is a bounded implementation/contract detail, not a way to compare values.

## 15. Varargs for APIs with Flexible Argument Counts

Varargs allow a method to accept zero or more arguments of the same type:

```java
static int sum(int... values) {
    int total = 0;

    for (int value : values) {
        total += value;
    }

    return total;
}

int a = sum();
int b = sum(2, 3, 5);
int c = sum(new int[] { 1, 2, 3 });
```

Inside the method, a varargs parameter is handled as an array. This is convenient for APIs like logging, formatting, or helpers with small argument counts.

Avoid varargs when data is already a collection or stream, or when argument counts have clear structural bounds. Overloading between varargs and other signatures can introduce ambiguity; test calls with null and arrays.

## 16. Generic Varargs and Heap Pollution

Generic varargs can cause heap pollution because runtime arrays do not preserve full generic type information. For safe methods, `@SafeVarargs` can express the promise to the compiler; this annotation was added in Java 7.

Never attach @SafeVarargs just to silence warnings. The method must never write wrong-typed elements into the varargs array, expose an unsafe array, or create aliases that could be mutated in violation of type safety.

In modern Java, which methods permit @SafeVarargs depends on language version; check compiler target and target JDK. For new APIs, consider List<T> when a generic container is needed instead of a varargs array.

## 17. Static Import and Covariant Returns

Static imports are helpful when a group of constants or static methods is used frequently and provenance remains obvious. Never wildcard-import generic names like MAX_VALUE or valueOf from multiple classes, which obscures readability.

Covariant return allows an overriding method to return a subtype of the parent method's return type:

```java
class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
```

Callers of DogFactory receive Dog without casting. Use when the subtype genuinely fulfills the parent contract; never narrow behavior in ways that break substitutability.

## 18. Collections Framework: Choosing Structures by Operations

No single collection is optimal for every workload:

| Structure | Use When | Considerations |
|---|---|---|
| ArrayList | Indexed access, sequential scan, frequent append | Mid-list insert/delete can be costly |
| HashMap | Key lookup without iteration order needs | hashCode/equals must be correct |
| LinkedHashMap | Insertion/access order required by contract | Extra metadata overhead |
| TreeMap | Comparator/natural ordering needed | Operations typically O(log n) |
| EnumMap | Keys are enums | Enum domain only |
| EnumSet | Subsets of enums | Enum elements only |
| ArrayDeque | In-memory queue/deque | Not a concurrent collection |
| ConcurrentHashMap | Concurrent map access | Atomic per operation; multiple steps do not form transactions |
| BlockingQueue | Producer-consumer with backpressure/blocking | Choose capacity and shutdown policy |

Choose by access pattern, size, concurrency, ordering, and memory footprint. Never switch collections based purely on Big-O; benchmark with representative data and workloads.

## 19. Immutability and Unmodifiable Collections

Collections that disallow mutation reduce risks when sharing data. On modern JDKs, factories like `List.of`, `Set.of`, and `Map.of` were added in Java 9; `copyOf` came in Java 10.

Distinguish:

- An unmodifiable view can reflect changes to the backing collection.
- An immutable collection forbids structural modification through the provided reference.
- Deep immutability also depends on whether contained elements are mutable.

Never call a collection immutable merely because its reference is declared final. Final prevents reassigning the reference, not mutating the object graph.

## 20. ExecutorService and Callable/Future Remain Foundational

Java 5 introduced concurrency utilities including `ExecutorService`, `Callable`, and `Future`. They remain suitable for background tasks, capping worker counts, lifecycle management, and retrieving results.

Example submitting a task returning a result:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

Callable<OrderResult> task = new Callable<OrderResult>() {
    public OrderResult call() throws Exception {
        return processOrder(order);
    }
};

Future<OrderResult> future = executor.submit(task);
```

`Future.get()` waits for results; timed overloads exist. Future also supports cancellation and status checks. Never call get immediately after submit on the same thread if asynchronous execution is the goal, as the caller immediately blocks.

## 21. Managing Executors and Backpressure

Executors must have a clear lifecycle:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

The snippet requires importing java.util.concurrent.* and must run in the component owning the executor. Never let every request create a new thread pool.

`Executors.newFixedThreadPool` uses an unbounded queue. For loaded services, consider ThreadPoolExecutor with a bounded queue, rejection policy, timeouts, and clear metrics. Backpressure must be a design choice, not a hope that queues never fill.

## 22. Future, CompletableFuture, and Virtual Threads

Future remains suitable when submitting a single task to retrieve its result or cancel it. On Java 8+, CompletableFuture fits composition, chaining, and combining multiple async results better.

Virtual threads were standardized in Java 21. For I/O-blocking workloads, thread-per-task with virtual threads can simplify code without huge platform thread pools. For CPU-bound work, concurrency must still be bounded by CPU count and system capacity.

Never treat virtual threads as a reason to abandon ExecutorService. ExecutorService remains the task-management abstraction; choosing the executor and thread factory depends on workload and minimum JDK. Do not pool virtual threads like traditional platform thread pools; bound resources at semaphores, connection pools, or service quotas instead.

## 23. synchronized, Lock, and Condition

`synchronized` is the simple choice for monitor-bound critical sections. `Lock` helps when tryLock, timed locks, interruptible acquisition, or multiple conditions are needed.

Example using ReentrantLock:

```java
private final Lock lock = new ReentrantLock();
private int balance;

public void deposit(int amount) {
    lock.lock();
    try {
        balance += amount;
    } finally {
        lock.unlock();
    }
}
```

Always unlock in finally. Without special requirements, synchronized is often easier to read and less error-prone. Never use Lock merely because it has more methods.

## 24. Choosing tryLock, Timeouts, and Condition

`tryLock` helps when you cannot wait indefinitely or must coordinate multiple locks:

```java
if (lock.tryLock()) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    recordContention();
}
```

Timed tryLock overloads can throw InterruptedException. When handling interruption, never swallow the signal; if the exception cannot be propagated, restore interrupt status per contract.

Condition lets threads wait on a predicate over lock-protected state. Always check the predicate inside a loop because a thread may wake up while the condition is still false.

## 25. Atomic Variables and Compare-and-Set

Atomic classes suit a single state variable needing thread-safe updates without monitors:

```java
AtomicLong processed = new AtomicLong();

long current = processed.incrementAndGet();

boolean changed = processed.compareAndSet(
        expectedValue,
        newValue);
```

CAS updates only if the current value matches the expected value. CAS loops should avoid unbounded retries under high contention and respect memory semantics of atomic operations.

Never use multiple separate atomic fields to guard a multi-variable invariant. When multiple fields must update consistently, use a lock or an immutable state swapped atomically.

## 26. AtomicLong or LongAdder?

`AtomicLong` fits when needing a single value with consistent atomic update and read semantics. `LongAdder`, added in Java 8, suits counters updated frequently across many threads when throughput outweighs reading an exact instantaneous value.

| Need | Choice |
|---|---|
| Sequence numbers or single state transitions | AtomicLong |
| Telemetry counters with many writers | LongAdder |
| Multiple fields changing as one transaction | Lock or immutable aggregate |
| Complex data requiring invariants | Explicit synchronization design |

Never swap AtomicLong for LongAdder if code relies on compareAndSet or unique sequences. LongAdder optimizes contended counters, not general-purpose atomic state.

## 27. Java Memory Model: Visibility and Happens-Before

The Java Memory Model defines ordering relationships across memory operations in threads. The issue is not merely two threads writing one variable; it is also whether readers observe data and operation order properly.

Key happens-before relationships:

- Unlocking a monitor happens-before subsequent locking of the same monitor.
- Writing a volatile happens-before subsequent reads of that volatile.
- Starting a thread happens-before actions within the new thread.
- Completing a task and reading results via Future carry memory consistency effects per the API contract.
- If a constructor completes without letting `this` escape, the JMM provides special initialization safety for final fields; this does not protect mutations occurring after construction.

Never use sleep or yield to establish visibility. They do not replace synchronization.

## 28. volatile Does Not Replace Atomic Compound Operations

Volatile guarantees visibility and ordering under the JMM for volatile reads/writes. It does not make a read-modify-write sequence atomic.

```java
private volatile boolean running = true;

public void stop() {
    running = false;
}

public void runLoop() {
    while (running) {
        doWork();
    }
}
```

The example works because state is a single flag. If multiple threads execute count++ on the same variable, volatile cannot prevent lost updates; use AtomicInteger/AtomicLong or a lock.

When publishing an object through a volatile reference, readers observe the new reference alongside writes preceding the publish per happens-before rules. However, subsequent mutations to the object still require separate synchronization.

## 29. Safe Publication and Immutable State

An object should be fully constructed before sharing with other threads. Common ways include:

- Storing the reference in a volatile field.
- Publishing under synchronized/lock and reading under the same mechanism.
- Passing the object through a concurrent collection or blocking queue with memory consistency guarantees.
- Initializing during static initialization.
- Returning results via Future per contract.

Use final fields for state unchanging after construction. Never let `this` escape a constructor before initialization completes. Final-field semantics do not replace safe publication for references or synchronization for mutable state.

Immutable objects reduce synchronization needs after publication. Yet immutable objects must genuinely avoid exposing internal mutable collections/arrays; defensive-copy at API boundaries when necessary.

## 30. Concurrent Collections and BlockingQueue

ConcurrentHashMap fits maps with concurrent reads/writes. BlockingQueue fits producer-consumer pipelines:

```java
BlockingQueue<Order> queue =
        new ArrayBlockingQueue<Order>(500);

// Producer: chờ khi queue đầy hoặc dùng offer với timeout.
boolean accepted = queue.offer(
        order, 100, TimeUnit.MILLISECONDS);

// Consumer:
Order next = queue.poll(100, TimeUnit.MILLISECONDS);
if (next != null) {
    processOrder(next);
}
```

Bounded queues provide memory caps and backpressure signals. Define behavior when full: block, reject, bounded retry, or return errors to callers.

Never assume a multi-operation sequence on a concurrent collection is atomic. If invariants span multiple keys or collections, design transactions/locks at the business layer.

## 31. Selecting Utility APIs by Context

Several APIs associated with Java 5 still have clear uses:

| API | Use When | Notes |
|---|---|---|
| StringBuilder | Multi-step string building on one thread | Immutable String remains best for result values |
| Formatter/printf | Formatting with controlled locale and format specifiers | Avoid untrusted format strings or wrong conversions |
| Scanner | Parsing tokens/primitives from simple inputs | Tokenization and delimiters can surprise; not default for high-throughput parsing |
| BigDecimal | Money and decimals needing exactness | Use String constructors; define scale/rounding |
| UUID | Distributed identifiers | Pick version/strategy per uniqueness and privacy needs |
| ProcessBuilder | Launching external processes | Pass arguments separately; control executable, output, and timeouts |
| XPath/JAXP | Querying and validating XML | Harden parsers and restrict external resources |
| SSLEngine | TLS over app-managed transport | App coordinates buffers, handshake, and I/O |
| SASL | Protocol authentication via mechanism providers | Mechanism availability and credential policies depend on provider |
| ThreadMXBean | Observing JVM platform threads | Excludes virtual threads |
| Instrumentation/premain | Instrumenting classes from startup | Bytecode transforms require compatibility and overhead checks |

No service needs all of these at once. Pick APIs at real integration points and avoid extra complexity when the JDK or framework already offers an appropriate abstraction.

## 32. XML, Process, and TLS Require Dedicated Policies

Standard APIs do not automatically make an application secure:

- XML parsers/SchemaFactory need secure processing, external DTD/schema restrictions, and allowlist resolvers.
- ProcessBuilder must pass executable and arguments as separate elements; avoid concatenating untrusted input into shell command strings.
- TLS requires truststores, hostname verification, protocol/cipher policies, and close_notify handling.
- SASL requires mechanism allowlists, QOP checks, safe credential callbacks, and separate authorization.
- Java agents require verifying JAR provenance, dependencies, capabilities, and startup-argument permissions.

For these APIs, security review is part of selection criteria. Never check only "does it run"; verify inputs, peer identity, resource limits, and failure behavior.

## 33. Managing Versions and Compatibility

When studying Java 5 foundations while deploying on newer JDKs, distinguish original APIs from later additions:

| Feature | Version Milestone |
|---|---|
| Generics, enum, annotation, enhanced for, boxing, varargs, static import, covariant returns | Java 5 |
| ExecutorService, Callable/Future, Lock, atomic variables, concurrent collections, JMM formalization | Java 5 |
| Retransform classes and monitor/synchronizer details in ThreadMXBean | Java 6 |
| try-with-resources, diamond operator, @SafeVarargs | Java 7 |
| Lambdas, streams, CompletableFuture, java.time, LongAdder | Java 8 |
| Module system, List.of/Set.of/Map.of, ALPN API, NEED_UNWRAP_AGAIN | Java 9 |
| ThreadMXBean dumpAllThreads overload with maxDepth | Java 10 |
| TLS 1.3 in JDK | JDK 11 |
| Virtual threads standardized | Java 21 |

This table only lists milestones relevant to examples in this lesson, not the full history of Java. Check Javadoc for the exact target JDK before using post-Java 5 APIs.

## 34. Capstone Architecture: Asynchronous Order Processing

Suppose a service receives orders, validates data, processes payments, and updates states. A sound design can use:

- Generic repositories to preserve type contracts.
- Enums to represent finite states.
- Annotations for validation/audit metadata consumed by frameworks.
- Appropriate collections storing data by access pattern.
- ExecutorService and Callable/Future to execute independent tasks.
- Atomic counters for simple metrics; locks for multi-field invariants.
- BlockingQueue when a producer-consumer pipeline is needed.
- JMM and safe publication to share results across threads.
- BigDecimal for money; UUID for identifiers if requirements fit.
- TLS and SASL per protocol when protecting connections/authentication.

Each component has a distinct role. Never let annotations decide authorization; never use AtomicLong to protect multiple fields; never treat ThreadMXBean as a queue metric; never substitute TLS for business authorization.

## 35. Typed Data Model

Minimal model example compatible with Java 5 syntax. Place the public enum and class in two separate source files per Java top-level type rules.

```java
// OrderStatus.java
public enum OrderStatus {
    RECEIVED,
    VALIDATED,
    PROCESSING,
    COMPLETED,
    REJECTED
}
```

```java
// Order.java
import java.math.BigDecimal;

public final class Order {
    private final String id;
    private final BigDecimal amount;
    private final OrderStatus status;

    public Order(String id, BigDecimal amount, OrderStatus status) {
        if (id == null || amount == null || status == null) {
            throw new IllegalArgumentException("Required value is missing");
        }

        this.id = id;
        this.amount = amount;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

This is a minimal immutable model. Add amount/scale validation per real domain rules. If status changes during processing, construct a new state object or manage transitions within an appropriately synchronized aggregate/service.

## 36. Generic Repository and Service Contract

A generic repository maintains consistent data contracts:

```java
public interface Repository<T, ID> {
    T findById(ID id);
    void save(T value);
}

public interface OrderProcessor {
    OrderResult process(Order order) throws Exception;
}
```

The contract must define behavior for missing orders, duplicate IDs, persistence errors, and transactions. Generic types do not automatically supply transactions, validation, or authorization.

## 37. Submitting Work to a Bounded Executor

Example using ThreadPoolExecutor with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderSubmissionService {
    private final ThreadPoolExecutor executor =
            new ThreadPoolExecutor(
                    4,
                    8,
                    60,
                    TimeUnit.SECONDS,
                    new ArrayBlockingQueue<Runnable>(200),
                    new ThreadPoolExecutor.CallerRunsPolicy());

    public Future<OrderResult> submit(
            final Order order,
            final OrderProcessor processor) {

        return executor.submit(new Callable<OrderResult>() {
            public OrderResult call() throws Exception {
                return processor.process(order);
            }
        });
    }

    public void shutdown() {
        executor.shutdown();
    }
}
```

The example demonstrates a bounded queue and tasks returning results. In real services, pick rejection policies per SLA; CallerRunsPolicy can provide backpressure yet forces submitting threads to execute tasks, impacting request latency.

Never leave a global executor without a shutdown owner. The component creating the executor must manage shutdown, timeouts, interruption, and metrics.

## 38. Handling Future and Cancellation

Callers can wait for results with timeouts:

```java
try {
    OrderResult result = future.get(2, TimeUnit.SECONDS);
    handleResult(result);
} catch (TimeoutException e) {
    future.cancel(true);
    handleTimeout();
} catch (ExecutionException e) {
    handleFailure(e.getCause());
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
```

Cancelling with true requests interrupting the running task; the task must cooperate with interruption. Not all I/O or libraries stop immediately upon interrupt.

Future timeouts do not automatically cancel downstream resources. Propagate deadlines/cancellations to databases, HTTP clients, or other dependencies when supported.

## 39. Protecting Invariants and Counters

An independent telemetry counter can use AtomicLong:

```java
private final AtomicLong completedCount = new AtomicLong();

public void recordCompleted() {
    completedCount.incrementAndGet();
}
```

If status, amount, timestamp, and audit records must update together as one business unit, use a transaction or an appropriate lock/aggregate. Multiple atomic fields do not form a transaction.

For high-contention counters needing only approximate totals, LongAdder on Java 8+ can improve throughput. The choice depends on read semantics and workload.

## 40. Setting Limits and Observing the System

The capstone must be observable across both business flows and runtime behavior:

- Queue depth, rejected tasks, active workers, and completed tasks.
- Per-step latency and downstream timeouts.
- Validation error counts, payment failures, and retries.
- Thread state/stacks when diagnosing platform threads.
- JFR and jcmd when observing virtual threads on supporting JDKs.
- Negotiated TLS protocol/cipher and SASL mechanism/QOP, without logging credentials.
- Agent instrumentation only when justified and overhead has been measured.

Never collect sensitive data merely because an API permits it. Enforce access controls, retention, sampling, and output caps on diagnostic data.

## 41. Feature Selection and Review Process

A sound decision should be reviewed in sequence:

1. Describe the problem and measurable requirements.
2. Pick the smallest abstraction that suffices.
3. Identify the JDK baseline and API version.
4. State thread safety, lifecycle, and error behavior explicitly.
5. Set timeouts, queue/buffer limits, and backpressure.
6. Verify security and access controls.
7. Write tests for semantics and failure paths.
8. Measure performance on representative workloads.
9. Document trade-offs and conditions for revisiting.

Do not optimize prematurely just because an API looks modern. Nor retain old approaches when they fail concurrency, security, or maintainability needs.

## 42. Decisions to Avoid

| Decision | Problem | Better Choice |
|---|---|---|
| Using raw collections to reduce code | Loses type safety | Declare generic types |
| Using enum ordinal as persistent data | Reordering breaks data | Use explicit codes |
| Using annotations without consumers | Metadata produces no behavior | Define processor/framework consuming annotations |
| Unboxing potentially null wrappers | NullPointerException | Validate null before unboxing |
| Using varargs for large payloads | Array allocation and hard-to-bound API | Collections or streaming APIs |
| Wildcard static imports everywhere | Hard to trace symbol origins | Selective imports |
| Fixed thread pool with unbounded queue for uncontrolled load | Backlog and memory growth | Bounded queue, rejection/backpressure |
| synchronized/Lock without timeouts on deadlock-prone paths | Threads wait indefinitely | Lock ordering, timeouts, cancellation, recovery |
| Using volatile for count++ | Lost updates | Atomics or locks |
| Using multiple atomics for a shared invariant | States can diverge | Locks or immutable aggregates |
| Sharing mutable objects without safe publication | Races and visibility bugs | Happens-before and clear ownership |
| Using ThreadMXBean to count virtual threads | Incomplete numbers | JFR/jcmd and application metrics |
| Letting XML/process/TLS run with defaults unreviewed | External access, command injection, or weak auth | Per-API security policies |
| Enabling agents on all classes without measuring overhead | Higher startup/latency | Filtering, sampling, and benchmarks |

## 43. Capstone Test Suite

Testing should cover both normal behavior and failure paths:

### Types and Models

- Generic repository rejects incompatible types at compile time.
- Enum parser handles unknown values.
- Immutable models never expose mutable state.
- Annotations are read properly per retention/target.

### Concurrency

- Multiple concurrent tasks never violate invariants.
- Full queues trigger rejection/backpressure per policy.
- Future timeouts and cancellations are handled.
- Interrupts are never swallowed.
- Difference in semantics between atomic counters and aggregate state is verified.
- Executor shutdown leaks no resources unexpectedly.

### Security and Operations

- XML external access is restricted.
- ProcessBuilder never concatenates untrusted input into commands.
- TLS verifies trust chains and hostnames.
- SASL permits only policy-approved mechanisms/QOPs.
- Diagnostic endpoints require authorization.
- Agent JARs are verified and rollback-ready.

### Performance

- Measure throughput, p95/p99 latency, allocation, and queue depth.
- Compare concurrency configurations against realistic workloads.
- Measure instrumentation and diagnostic sampling overhead.
- Check memory growth when downstream slows down.

Do not test only the happy path. Failures typically strike when queues fill, downstreams stall, credentials expire, threads are interrupted, or the JVM shuts down.

## 44. Capstone Exercise

**Context:** Build an order-processing service that accepts concurrent requests, authenticates callers, persists state, and emits results.

### Part A — Designing the Type Model

1. Use generics for repository and processor contracts.
2. Use enums for finite-domain states.
3. Use annotations for metadata consumed by frameworks/tooling.
4. Use immutable objects or clear ownership for shared data.
5. Explain why raw types and enum ordinals must be avoided.

### Part B — Choosing Collections

1. Choose a Map for ID lookups.
2. Choose concurrent collections when multiple threads access them.
3. Choose BlockingQueue when decoupling producers and consumers.
4. Set queue capacity and full-queue behavior.
5. Identify which operations require transactions/locks.

### Part C — Building the Concurrency Model

1. Use ExecutorService and Callable/Future for independent tasks.
2. Choose bounded queues and rejection policies.
3. Use Lock/Condition when explicit semantics are needed.
4. Use AtomicLong for independent counters.
5. Prove visibility and safe publication under the JMM.

### Part D — Securing Connections

1. Configure TLS and hostname verification.
2. Select SASL mechanisms suited to the identity provider.
3. Separate authentication from authorization.
4. Set timeouts, retries, and message limits.
5. Never log secrets or tokens.

### Part E — Observability and Operations

1. Collect queue, executor, and business-flow metrics.
2. Use ThreadMXBean to investigate platform threads.
3. Use JFR/jcmd when workloads involve virtual threads.
4. Deploy Java agents only with clear instrumentation goals.
5. Measure overhead, protect diagnostic data, and prepare rollback plans.

**Deliverables:** architecture diagram, API decision matrix, sample model/repository/processor code, concurrency policy, security policy, test plan, and JDK baseline notes.

## 45. Decision Checklist for Code Review

- [ ] The feature solves a specific, documented requirement.
- [ ] The API remains supported and exists in the JDK baseline.
- [ ] Additions introduced after Java 5 are noted clearly.
- [ ] Generics and enums accurately express the domain.
- [ ] Annotations have consumers and appropriate retention/targets.
- [ ] Autoboxing introduces no null hazards or unnecessary overhead.
- [ ] Varargs are bounded and avoid heap pollution.
- [ ] Collections fit access patterns and concurrency needs.
- [ ] Executors have owners, shutdown, queue bounds, and rejection policies.
- [ ] Future cancellation/timeout/interruption are handled.
- [ ] Locks/atomics/JMM properly protect invariants.
- [ ] Data is safely published and immutable where possible.
- [ ] Security policies cover XML, processes, TLS, SASL, and agents if used.
- [ ] Monitoring does not confuse platform and virtual thread scopes.
- [ ] Failure-path tests, performance measurements, and rollback plans exist.

## 46. Key Takeaways

- Java 5 introduced many foundations that remain core to modern Java: generics, enums, annotations, enhanced for, boxing, varargs, and concurrency utilities.
- Choose features based on the problem, semantics, JDK baseline, security, performance, and operations.
- Generics provide type safety; enums model finite domains; annotations only take effect when consumed by compilers/tools/frameworks.
- Autoboxing can introduce null hazards; varargs create arrays and require caution for generic heap pollution.
- Collections must match access patterns, ordering, and concurrency semantics.
- ExecutorService, Callable/Future, Lock, Atomics, and the JMM remain useful; CompletableFuture and virtual threads add newer ways to organize tasks on modern JDKs.
- Volatile provides visibility/ordering, not atomic compound operations.
- Atomic primitives suit independent state; multi-field invariants need locks or well-designed aggregates.
- ThreadMXBean excludes virtual threads; use JFR/jcmd and application-level metrics when needed.
- XML, process, TLS, SASL, and instrumentation APIs remain valuable in the right contexts, yet require explicit security policies and provider/runtime clarity.
- Distinguish Java 5 APIs from additions in Java 6, 7, 8, 9, 10, 11, and 21.
- Every major choice needs failure-path tests, metrics, resource limits, and a rollback path.

### Standard Reference Documentation

- [Java Language Specification — Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/index.html)
- [Java SE API — java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Java SE API — java.util.concurrent.atomic](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
- [Java SE API — java.util.concurrent.locks](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/package-summary.html)
- [Java SE API — Collections Framework](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html)
- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [Java SE API — SASL](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/package-summary.html)
- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
