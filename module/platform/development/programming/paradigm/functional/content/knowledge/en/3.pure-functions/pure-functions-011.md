# Identifying side effects hidden in getters, callbacks, and pipelines

In Java, a seemingly harmless call such as `user.getName()`, `products.stream().map(Product::getPrice)`, or `optional.map(this::normalize)` can hide extensive work beyond computation: reading a database, accessing a cache, writing logs, mutating a counter, opening connections, emitting events, or altering a shared object. If we judge purity solely by names like `get`, `map`, `filter`, or the lambda arrow `->`, we invite hard-to-reproduce bugs—especially when deferring evaluation, adding caching, or switching a pipeline to parallel execution.

**Purity** requires two conditions under an observation contract: (1) for identical valid input values, the result does not depend on hidden external state; (2) the call produces no observable side effects. Thus a method that **writes nothing** can still be impure if it reads time or mutable state; a function that **always returns the same number** can still be impure if it sends emails or updates metrics.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. Using the functional programming lens—immutable values, pure functions, higher-order functions, composition, lazy evaluation, and effect separation—we learn to spot the three places in Java code where side effects hide most easily: **getters, callbacks, and pipelines**. `map`/`flatMap` concepts from Functor/Monad are referenced as composition tools, not proof that every callback passed to them is pure.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why method names, getters, lambdas, and Streams do not determine purity.
2. Identify **state-dependent reads**, **state writes**, **I/O**, **hidden control flow**, and **mutable reference leaks**.
3. Trace call graphs to uncover side effects inside nested getters, mapping functions, comparators, predicates, and collectors.
4. Distinguish getters reading immutable values from getters reading caches, ORM lazy-loading, clocks, networks, or mutable state.
5. Distinguish **effects occurring when creating a callback**, **when invoking a callback**, and **when a terminal operation triggers a pipeline**.
6. Explain the pitfalls of lazy evaluation, short-circuiting, `count`, `peek`, `findFirst`, and stateful Stream operations.
7. Avoid mutating captured variables, shared lists, and counters in parallel pipelines.
8. Use `map`, `filter`, `reduce`, and `collect` in their proper roles, especially when operations have side effects.
9. Separate **effectful boundaries** from pure logic using snapshots, value objects, ports/adapters, or immutable commands.
10. Build tests verifying both results and **observable effects**, rather than checking outputs alone.
11. Recognize practical trade-offs: internal caching, performance, audit/logging, transactions, thread safety, and resource lifecycles.
12. Practice refactoring a pipeline with impure getters and callbacks into steps with clear responsibilities.

## 2. Map of hidden side effects

An expression that looks like a data transformation can pass through multiple layers:

```mermaid
flowchart LR
  A["List / Stream"] --> B["map(Product::getPrice)"]
  B --> C["Product.getPrice()"]
  C --> D{"Inside the getter?"}
  D --> E["Read immutable value"]
  D --> F["Read cache/DB/clock"]
  D --> G["Refresh cache, write log"]
  D --> H["Return mutable reference"]
```

Looking only at the signature `getPrice()`, you cannot tell which branch the getter takes. A mapper `product -> product.getPrice() * 2` is not guaranteed pure either if `getPrice()` depends on the environment.

Practical taxonomy:

| Kind | Example | Impact |
| --- | --- | --- |
| Hidden state read | `config.currentRate()` | Same args can yield different outputs |
| Hidden state write | `counter.incrementAndGet()` | Alters external state |
| I/O | `repository.findById(...)`, logs, HTTP | Depends on / alters environment |
| Mutable reference leak | `getItems()` returns raw list | Caller can mutate external data |
| Control effect | Throwing exceptions, blocking, cancellation | Alters execution flow, timing |
| Lifecycle-bound resource | `Files.lines(path)`, cursor | Requires closing resource and error handling |
| Encapsulated local mutation | Internal `ArrayList` returning snapshot | Not necessarily a value-level side effect |
| Local object allocation | `new Point(...)` | Not a domain side effect by itself; identity can be observed |

Do not equate **every internal operation** with a domain-contract side effect. Nor ignore **external state reads** merely because there are no setters.

## 3. Two questions you must always ask

To evaluate a call `f(x)`, ask two independent questions:

**Question A — Does output depend solely on input?** If `f(x)` runs again when the environment changes, is the result still value-equivalent?

**Question B — Are there observable side effects?** Is any external state, log, network, database, listener, call count, thread-local, or resource modified?

```java
static int square(int x) {
    return x * x;
}

static int squareAndLog(int x) {
    System.out.println("Computing " + x);
    return x * x;
}

static long currentTime() {
    return System.currentTimeMillis();
}
```

- `square` computes solely from input with no external effects: pure under Java arithmetic contract.
- `squareAndLog` returns the same value yet prints to the console: **impure**.
- `currentTime` writes no state yet its output depends on the clock: **impure**.

Never answer "pure because there is no assignment" or "pure because it is a lambda"—both lack justification.

## 4. Pure getters: reading only stable data

A simple getter on an immutable value object can be treated as pure under value semantics:

```java
record Money(long cents, String currency) {
    Money {
        if (cents < 0 || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid money");
        }
    }
}

Money amount = new Money(1500L, "VND");

System.out.println(amount.cents());    // 1500
System.out.println(amount.currency()); // VND
```

Here both components are immutable `long` and `String`. No hidden callbacks, I/O, or mutable objects are returned.

A regular Java class can also have pure getters:

```java
final class PersonValue {
    private final String name;

    PersonValue(String name) {
        this.name = java.util.Objects.requireNonNull(name);
    }

    String getName() {
        return name;
    }
}
```

What matters **is not the `get` prefix or `record` keyword**, but:

- Is the returned data stable?
- Are the receiver and entire reachable reference graph free of mutable state?
- Does the method invoke any effectful code?
- Is there any observable behavior beyond the return value?

## 5. Getters reading mutable state: no longer a fixed mapping

```java
final class Product {
    private long priceCents;

    Product(long priceCents) {
        this.priceCents = priceCents;
    }

    long getPriceCents() {
        return priceCents;
    }

    void setPriceCents(long value) {
        priceCents = value;
    }
}
```

`getPriceCents` itself writes nothing, yet for **the same `Product` reference**, the price can change:

```java
Product product = new Product(1000L);

System.out.println(product.getPriceCents()); // 1000
product.setPriceCents(900L);
System.out.println(product.getPriceCents()); // 900
```

This is not strictly "a getter causing a side effect"; more precisely, the getter **reads mutable data** and any computation using it **depends on state not represented as an immutable value**.

If the object is passed to a function:

```java
static long discounted(Product product) {
    return product.getPriceCents() * 9 / 10;
}
```

then the output depends on the current state of `product`. In domain logic, it is usually better to convert to a snapshot:

```java
record ProductSnapshot(long priceCents) {}

static long discounted(ProductSnapshot product) {
    return product.priceCents() * 9 / 10;
}
```

Building snapshots from beans should happen at **data-ownership boundaries**, with a consistent reading policy if concurrency is involved. Reading a bean to build a snapshot **is not itself a pure function**; subsequent computations on the captured values can be pure.

## 6. Getters can hide ORM lazy loading

In an ORM-managed entity, a getter looks like field access yet can trigger queries when a relationship is *lazy-loaded*.

```java
// Pseudocode illustrating an ORM entity; not Java SE.
@Entity
class OrderEntity {
    @OneToMany(fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines;

    List<OrderLineEntity> getLines() {
        return lines;
    }
}
```

`getLines()` can cause:

- Database queries when the collection is iterated.
- Dependence on an open persistence context or transaction.
- Exceptions if the session disallows lazy loading.
- N+1 query costs when invoked across many entities.
- Updates to ORM caches or internal state.

One should not conclude **every JPA getter issues a query**: that depends on mappings, proxies, load state, and framework behavior. Yet never assume a getter on an ORM entity is a pure read merely because its name starts with `get`.

### Stream consequences

```java
// orders are managed ORM entities.
long total = orders.stream()
    .flatMap(order -> order.getLines().stream())
    .mapToLong(line -> line.getPriceCents())
    .sum();
```

The pipeline may fire multiple queries when terminal `sum` executes. Reading the outer code gives no hint of the database round-trips hidden behind `getLines()`.

**Proper solution:** let the repository/adapter load an explicit projection or snapshot within the right transaction and fetch strategy, then pass immutable values to domain calculations. This also makes query counts easier to measure and test.

## 7. Computed getters with internal caching

A getter sometimes computes a value on first call and caches it:

```java
final class Report {
    private final String rawText;
    private Integer cachedLength;

    Report(String rawText) {
        this.rawText = rawText;
    }

    int getLength() {
        if (cachedLength == null) {
            cachedLength = rawText.length(); // Hidden mutation.
        }
        return cachedLength;
    }
}
```

`getLength` returns the same number for the same `rawText`, yet mutates `cachedLength` the first time. That is **internal mutation**, which does not necessarily alter observable domain values if the cache is completely encapsulated and race-free.

Separate two evaluation levels:

- **Pure in the strong whole-state sense:** the getter modified internal state, so it is not completely mutation-free.
- **Pure-looking interface under value observation:** if the cache never leaks, causes no external effects, introduces no contract-relevant errors/timing shifts, and is thread-safe for its usage, callers can treat the value as stably value-based.

Do not use the "pure" label to **skip thread-safety checks**. Two threads setting `cachedLength` without synchronization can race; in a trivial example writing the same value may rarely corrupt the number, yet complex caches can corrupt structures, recompute, or publish broken data.

### Design choice

If computation is cheap, drop the cache:

```java
int getLength() {
    return rawText.length();
}
```

If expensive and worth caching, keep the implementation in a class with a **clear ownership, synchronization, and invalidation contract**. Not every lazy cache is an architectural flaw, yet it must be recognized as stateful behavior.

## 8. Getters can contain logging, metrics, and auditing

```java
final class Profile {
    private final String name;
    private final java.util.concurrent.atomic.AtomicLong reads =
        new java.util.concurrent.atomic.AtomicLong();

    Profile(String name) {
        this.name = name;
    }

    String getName() {
        reads.incrementAndGet(); // Observable effect.
        return name;
    }

    long getReadCount() {
        return reads.get();
    }
}
```

Two calls to `getName()` both return `name`, yet `reads` changes. If a pipeline is refactored and the JVM invokes the getter fewer times, read metrics change.

**Design issue:** a neutrally named getter doubles as instrumentation. Readers must know this before placing the getter inside a lazy or parallel pipeline.

There is no rule banning logging/metrics APIs. Just never hide a mandatory once-per-item operation inside a transformation that Stream is allowed to optimize away.

### Getters can block

```java
// SDK illustration style:
String getStatus() {
    return remoteClient.fetchStatus();
}
```

A getter can make a network call and block the thread. The name `getStatus` hides latency, failure modes, and timeouts. A more expressive API name is `fetchStatus()` or `loadStatus()` with explicit failure and cancellation contracts.

## 9. Getters returning mutable references: delegating side effects to callers

Not every getter mutates immediately on invocation. Some getters **hand over write access to internal objects**:

```java
import java.util.ArrayList;
import java.util.List;

final class Team {
    private final List<String> names =
        new ArrayList<>(List.of("An"));

    List<String> getNames() {
        return names; // Exposes mutable alias.
    }
}

Team team = new Team();
team.getNames().add("Bình");
```

The side effect in `team.getNames().add(...)` happens through the returned reference. If a pipeline reads `getNames()` first while another callback mutates the List mid-way, results can change or iteration can fail.

A defensive approach:

```java
List<String> getNames() {
    return List.copyOf(names);
}
```

Yet `List.copyOf` copies only the **structure**, not deep-copying mutable element objects. If elements are beans with setters, convert them to value objects or enforce another ownership contract.

### Getters returning `Date` have the same problem

```java
java.util.Date getUpdatedAt() {
    return updatedAt; // Mutable Date can be altered via alias.
}
```

Use immutable `Instant` in domain models, or defensive copy `new Date(updatedAt.getTime())` when an API forces `Date`. Never equate "getter without setter" with "caller receives an unmodifiable object".

## 10. Do not overlook helper methods hidden behind a getter

A getter can call mappers, formatters, validators, or other helpers:

```java
final class Customer {
    private final String name;
    private final CustomerService service;

    Customer(String name, CustomerService service) {
        this.name = name;
        this.service = service;
    }

    String getDisplayName() {
        return service.normalize(name);
    }
}
```

This is an **illustrative signature**; `CustomerService` is not a Java SE class. Whether `getDisplayName()` is pure depends on `normalize`'s implementation:

- If `normalize` only trims and formats an immutable `String`, it can be pure.
- If `normalize` reads a database, mutable default `Locale`, logs, or updates a shared cache, it carries hidden effects/inputs.

**Audit rule:** do not stop at the first method body; follow the **call graph** down to state or I/O, especially through method references and callbacks.

## 11. Callbacks are passed behaviors, not purity certificates

A lambda is merely a way to supply an implementation for a functional interface. It can be pure:

```java
import java.util.function.Function;

Function<Integer, Integer> square = n -> n * n;
```

Or it can have side effects:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> counted = n -> {
    calls.incrementAndGet();
    return n * n;
};
```

`Function<T,R>` specifies only the **input/output types of the functional method**, not that the implementation reads no external state, throws no exceptions, or does no I/O.

### Callbacks can be method references

```java
import java.util.function.Function;

Function<Customer, String> view = Customer::getDisplayName;
```

A method reference does not make `getDisplayName` pure. It is just shorthand for calling the method, still executing all dependencies and side effects of the getter.

**Good habit:** whenever you see `map(this::foo)`, `filter(obj::accept)`, or `sorted(service::compare)`, **read the callback's implementation** rather than trusting the outer API name.

## 12. Capturing lambdas can read or mutate shared state

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

List<Integer> accepted = new ArrayList<>();

Predicate<Integer> predicate = n -> {
    if (n > 0) {
        accepted.add(n); // External mutation.
        return true;
    }
    return false;
};
```

When creating the predicate, `accepted` is never reassigned so it satisfies Java's **effectively final** rule. Yet the `ArrayList` contents are mutable; the lambda captured a **reference to a mutable object**.

Distinguish:

- **Effectively final variable:** the captured local variable is not reassigned.
- **Immutable object:** the object's internal state cannot change.
- **Pure callback:** output depends solely on inputs and the callback causes no external side effects.

These three concepts are **not equivalent**.

### Converting the callback to a pure predicate

```java
Predicate<Integer> isPositive = n -> n > 0;
```

If a list of accepted numbers is needed, use the pipeline's result instead of mutating an external list:

```java
List<Integer> positive = List.of(-2, 1, 3).stream()
    .filter(isPositive)
    .toList(); // Java 16+.
```

Now `filter` solely decides **keep or drop each element**, while the terminal operation builds the result.

## 13. Callbacks with read effects are also impure

```java
java.util.function.Predicate<Order> canShip =
    order -> inventoryRepository.hasStock(order.sku());
```

`Order` and `inventoryRepository` are illustrative components. This predicate looks like it merely returns a boolean, yet can query a DB or dynamic inventory store.

**For the exact same `order` value**, `test` can return different results as inventory changes. It is not pure in `order`. In parallel runs or repeated calls, it can also trigger many queries.

Instead of hiding I/O predicates inside Streams:

1. The boundary layer loads an inventory snapshot within an appropriate consistency scope.
2. Convert it into immutable data holding quantities or status.
3. The pure predicate takes both `order` and `inventorySnapshot`.
4. When persisting the shipment command, infrastructure re-checks versions/conditions atomically.

### Explicit input example

```java
record StockSnapshot(String sku, int available) {}

static boolean canShip(int requested, StockSnapshot stock) {
    return requested > 0 && stock.available() >= requested;
}
```

This function accesses no repository. Yet because inventory changes continuously, deciding shipment eligibility **does not replace** consistent inventory checks and writes at execution time.

## 14. Hidden callbacks do not live only in `map`

Many APIs execute application-provided behaviors:

| API / location | Callback | Easily hidden side effect |
| --- | --- | --- |
| `Stream.map` | Mapper | Mutating fields, logging, network |
| `Stream.filter` | Predicate | Querying DB per element |
| `Stream.sorted` | Comparator | Updating counters, calling services |
| `Stream.peek` | Consumer | Audit/logging assumed to run for all items |
| `Stream.flatMap` | Stream-returning mapper | Opening new files or cursors |
| `Stream.reduce` | Accumulator/combiner | Mutating shared state |
| `Collectors.toMap` | Key/value/merge functions | Logging, depending on state |
| `Optional.map` | Mapper | Performing I/O when Optional is present |
| `Optional.orElseGet` | Supplier | Network call when Optional is empty |
| `Map.computeIfAbsent` | Mapping function | DB load or cache write |
| `List.sort` | Comparator | Reading external state |
| `CompletableFuture.thenApply` | Function | Side effects on another thread |
| `Iterable.forEach` | Consumer | Mutating the collection being iterated |

The presence of a **functional interface** does not guarantee purity. Purity is a property of the **implemented behavior** and data-ownership conditions, not the type name.

### Impure comparators cause baffling bugs

```java
// Risky if priorityService reads volatile values:
// products.sort((a, b) ->
//     Integer.compare(
//         priorityService.currentPriority(a),
//         priorityService.currentPriority(b)
//     )
// );
```

Comparators must compare **consistently** for the same values throughout sorting. If priorities change mid-sort, it can violate comparator contracts, producing unstable orderings or exceptions depending on the sort algorithm.

A clearer approach is capturing a snapshot of priorities upfront and comparing fixed numbers.

## 15. When does a callback actually run?

Distinguish **three moments**:

1. **Creating the callback**: evaluating the lambda/method-reference expression, possibly capturing receivers or objects.
2. **Registering the callback**: passing it to a Stream, listener, Future, or other API.
3. **Executing the callback**: the API decides when, on which thread, and how many times to invoke it.

```java
import java.util.function.Supplier;

Supplier<String> supplier = () -> {
    System.out.println("Running lambda body");
    return "done";
};

// No log from lambda body yet.
String value = supplier.get(); // Logs only now.
```

With a Stream pipeline:

```java
import java.util.stream.IntStream;

var pipeline = IntStream.range(0, 10)
    .map(n -> {
        System.out.println("map " + n);
        return n * 2;
    });

// Registering map does not traverse elements yet.
int first = pipeline.findFirst().orElse(-1);
```

In a sequential Stream with `findFirst`, the pipeline can short-circuit right after the first element. Never assume the callback definitely runs 10 times.

### Optional has different timing

```java
String name = java.util.Optional.of("An")
    .map(s -> {
        System.out.println("normalize");
        return s.toUpperCase();
    })
    .orElse("NONE");
```

`Optional.map` invokes the mapper immediately at the `map` call when `Optional` is present. Merely sharing the name `map` **does not mean** both APIs share the same lazy semantics.

## 16. Streams are lazy: side effects in intermediate operations are unreliable for orchestration

A Stream typically only describes a pipeline during intermediate steps:

```java
import java.util.stream.IntStream;

IntStream stream = IntStream.range(0, 100)
    .filter(n -> n % 2 == 0)
    .map(n -> n * n);

// Until a terminal operation runs, callbacks do not execute.
long count = stream.count();
```

Moreover, even when a terminal operation runs, **one cannot conclude every intermediate callback runs exactly once for every element**. Stream implementations can elide steps when the answer is known, and operations like `findFirst`, `limit`, and `anyMatch` short-circuit.

Thus mandatory effects such as "audit every element", "emit an event per record", or "increment a counter per map" **must not be hidden in intermediate operations**.

### Streams are single-use objects

```java
java.util.stream.Stream<String> words =
    java.util.stream.Stream.of("a", "b");

// Consumed by terminal operation:
long n = words.count();

// Cannot reuse stream for another terminal operation:
// words.findFirst();
```

To compare two pipelines, create **two fresh Streams from a re-traversable source** or use a Stream-building supplier.

## 17. The `count()` trap: `map` callbacks may never run

Consider a Stream from a collection of known size:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

long count = List.of(1, 2, 3, 4).stream()
    .map(n -> {
        calls.incrementAndGet(); // Hidden side effect.
        return n * 10;
    })
    .count();

System.out.println(count);       // 4
System.out.println(calls.get()); // Do not rely on this equaling 4.
```

`map` preserves element count. When the source reports its size and the pipeline allows it, an implementation can compute `count` **without running the mapper on every element**. Hence `calls` can differ from an expectation of "counted once per element".

**Key point:** `count` promises only the element count per Stream semantics, not executing side effects unrepresented in the result data.

Never use `map` or `peek` as a **mandatory processing counter**. If every record must emit an event, design an explicit effect phase with defined error, restart, and retry handling.

## 18. `peek` is not a reliable auditing tool

`Stream.peek` is commonly used to inspect values while debugging:

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

List<Integer> doubled = values.stream()
    .peek(n -> System.out.println("Before: " + n))
    .map(n -> n * 2)
    .toList();
```

Because `toList` must materialize results, many JVMs invoke `peek` along that traversal. Yet **`peek`'s contract is not "run once per element for auditing"**.

Cases to watch out for:

- `limit`, `findFirst`, and `anyMatch` can stop early.
- Certain terminal operations can optimize away executing intermediate steps.
- Parallel pipelines can invoke callbacks on multiple threads in different observable orders.
- On exceptions or cancellation, unexecuted callbacks cannot be assumed to have run.
- `peek` execution is not atomic with database writes or message sends.

### Replacing audit-in-peek with a contracted operation

If every processed command needs an audit record, **never hide it inside a transformation**. The application service layer should define explicitly:

```text
1. Read and validate inputs
2. Compute pure decisions
3. Persist transaction
4. Emit/write audit under a consistent contract
5. Handle retries, idempotency, and failures
```

If auditing must be atomic with the transaction, consider saving the audit in the same transaction or using the outbox pattern depending on infrastructure. A `peek` callback cannot provide that atomicity guarantee.

## 19. Short-circuiting changes callback invocation counts

Terminal operations such as `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` can **stop early** once enough information is seen.

```java
import java.util.List;

boolean exists = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(n -> n > 2);

System.out.println(exists); // true
```

With a sequential Stream and a pure predicate, stopping at the first match **never alters the boolean result**. Yet if the predicate has side effects:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> visited = new ArrayList<>();

boolean found = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(n -> {
        visited.add(n);
        return n > 2;
    });
```

`visited` is not a list of "all inputs processed in a business sense". It merely records whichever callback invocations happened to run during evaluation.

### `findAny` and `findFirst` are not identical

`findFirst` respects encounter order when the Stream is ordered; `findAny` may return any matching element, useful in some parallel runs. Using side-effecting callbacks and inferring order from `findAny` is especially hazardous.

### `limit` does not cap upstream callbacks in every case

`limit(n)` caps output elements from a stage; combined with filters, unordered sources, or parallel execution, upstream checks can exceed `n`. Never rely on `limit(10)` to ensure an upstream callback runs at most 10 times.

## 20. `flatMap` can hide resource acquisition and closing effects

`flatMap` expands one element into multiple elements. Yet the mapper can create a resource-backed Stream:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static long countLines(List<Path> paths) throws IOException {
    long total = 0;

    // I/O at the boundary, closing each file resource explicitly.
    for (Path path : paths) {
        try (var lines = Files.lines(path)) {
            total += lines.count();
        }
    }

    return total;
}
```

`countLines` above remains **impure** because it reads files. Yet closing `Stream` resources and `IOException` handling sit at an explicit boundary.

### Risks when using Streams returned from `Files.lines`

`Files.lines` returns a Stream backed by an I/O resource that must be closed. If pure business logic receives such a Stream and traverses it silently, the core owns side effects and resource lifecycles.

Choose based on requirements:

- For small files: the boundary reads and converts to an immutable `List<String>` before calling the core.
- For large files: the boundary iterates in chunks, calling pure functions per value while managing resources in `try-with-resources`.
- If a mapper uses `flatMap` to open nested streams, understand Stream API auto-closing rules for mapped substreams and ensure the **outer stream** is closed if resource-backed; never assume lifecycles disappear automatically.

### Do not mix data loading into an allegedly pure mapper

```java
// Design with hidden effects:
// paths.stream().flatMap(this::openFileStream).map(...).toList();
```

This cannot be treated as pure composition over values. `openFileStream` can throw, block, hold file handles, and depend on file contents when the terminal operation runs.

## 21. Parallel Streams amplify risks from side-effecting callbacks

A sequential pipeline sometimes "appears to work" even with a callback mutating a shared list:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

// Unsafe when parallel() is added:
// List<Integer> result = List.of(1, 2, 3, 4).parallelStream()
//     .map(n -> {
//         shared.add(n);
//         return n * 2;
//     })
//     .toList();
```

`ArrayList` does not support unsynchronized concurrent `add` calls. Under parallel execution, elements can be lost, corrupted, throw errors, or behave irreproducibly.

### `AtomicInteger` does not solve the whole problem

Replacing the list with `AtomicInteger` makes counter increments thread-safe, yet the callback **still has a side effect**, and invocation counts remain sensitive to optimizations, short-circuiting, and execution conditions.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger calls = new AtomicInteger();

long count = IntStream.range(0, 1_000_000)
    .parallel()
    .map(n -> {
        calls.incrementAndGet();
        return n * 2;
    })
    .count();

// count has a clear contract; calls is not a guaranteed effect count.
```

Do not confuse **thread-safe mutation** with **purity** or **once-per-element guarantees**.

### Better approach

```java
int[] doubled = java.util.stream.IntStream.range(0, 1000)
    .parallel()
    .map(n -> n * 2)
    .toArray();
```

Let the Stream and terminal operation organize results instead of maintaining a shared `ArrayList` manually.

**Note:** parallel execution is not automatically faster. Splitting, combining, ordering, CPU caches, and resource limits can slow pipelines down. With `reduce`, associativity and proper identities are also required, not just pure callbacks.

## 22. `forEach` does not unconditionally replace ordered loops

`Stream.forEach` is a terminal operation **effectful by design**, invoking a `Consumer` on elements. It can be the right choice when interacting with a sink is the goal.

```java
List.of("A", "B", "C")
    .stream()
    .forEach(System.out::println);
```

In an ordered sequential Stream, items usually print in encounter order; yet switching to `parallelStream().forEach` leaves **execution order unguaranteed**.

```java
List.of("A", "B", "C")
    .parallelStream()
    .forEach(System.out::println);
// Output order may differ from A, B, C.
```

When encounter order must be preserved, the API provides `forEachOrdered`:

```java
List.of("A", "B", "C")
    .parallelStream()
    .forEachOrdered(System.out::println);
```

Yet `forEachOrdered` does not make the callback pure, nor provide transactions or exactly-once guarantees for external systems.

### When is `forEach` appropriate?

- At an application boundary **permitted to perform effects**.
- When failure modes, ordering, retries, and concurrency are defined.
- When callbacks do not rely on uncontrolled shared mutation.
- When business-critical effects are not placed where code might easily be refactored into `map`/`peek`.

A **pure core** should return data/commands; an **imperative shell** can use a loop or `forEach` to execute those commands under explicit contracts.

## 23. `reduce`: callbacks must not mutate shared state

`reduce` combines values. To reason accurately, the operator must satisfy associativity, a proper identity, and zero external state interference altering results.

```java
import java.util.List;

int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
```

Avoid:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger seen = new AtomicInteger();

int result = List.of(1, 2, 3, 4).stream()
    .reduce(0, (acc, n) -> {
        seen.incrementAndGet(); // Hidden side effect in combiner.
        return acc + n;
    });
```

If `reduce` is parallelized or restructured, callback counts can differ. `seen` is not part of `sum`'s meaning and carries no invocation-count contract.

### Do not use a mutable identity in `reduce`

```java
// Problematic design with parallel reduce:
//
// stream.parallel().reduce(
//     new StringBuilder(),
//     (builder, element) -> builder.append(element),
//     (left, right) -> left.append(right)
// );
```

`StringBuilder` is mutable and can be wrongly shared via the identity in `reduce`. Identity, associativity, and statelessness constraints are violated; results become unreliable.

If **local mutable accumulation** is needed, choose `collect` with a supplier creating independent accumulators.

## 24. `collect` uses internal mutation while preserving a valid contract

Collectors typically use mutation **scoped to an accumulation container**, not side effects on external collections:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> even = List.of(1, 2, 3, 4).stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());
```

A collector can allocate a fresh `List` and add elements to it. That implements **result construction**, not a domain callback mutating a caller-owned `List`.

### Custom collectors require care

```java
import java.util.stream.Collector;

record Summary(long count, long sum) {}

final class MutableSummary {
    long count;
    long sum;

    void accept(int n) {
        count++;
        sum += n;
    }

    MutableSummary merge(MutableSummary other) {
        count += other.count;
        sum += other.sum;
        return this;
    }

    Summary finish() {
        return new Summary(count, sum);
    }
}

Collector<Integer, MutableSummary, Summary> collector =
    Collector.of(
        MutableSummary::new,
        MutableSummary::accept,
        MutableSummary::merge,
        MutableSummary::finish
    );
```

`MutableSummary` is owned by the collector under its accumulation contract. The final output is an immutable `Summary` record. This is **controlled local mutation**, not a license to put mutations in mappers or share accumulators across threads.

In applications needing exact arithmetic, `count++` and `sum += n` can still overflow `long`; choose an appropriate arithmetic policy. Furthermore, collectors enforce compatibility rules across accumulator/combiner/finisher, not just "no global writes".

## 25. `Optional` also has callbacks that can hide effects

`Optional.map` and `Optional.flatMap` often clarify handling absent values:

```java
import java.util.Optional;

Optional<String> email = Optional.of("  AN@EXAMPLE.COM  ");

Optional<String> normalized = email
    .map(String::trim)
    .map(String::toLowerCase);
```

Yet a mapper can also call an external API:

```java
// Impure if client performs I/O:
Optional<Customer> customer = maybeId
    .map(id -> customerClient.load(id));
```

`Customer`, `maybeId`, and `customerClient` are illustrative here. When `Optional` holds an ID, the mapper runs immediately and can block on I/O.

### `orElse` and `orElseGet` have different evaluation timing

```java
import java.util.Optional;

static String expensiveFallback() {
    System.out.println("Building fallback");
    return "DEFAULT";
}

Optional<String> present = Optional.of("OK");

String a = present.orElse(expensiveFallback());
String b = present.orElseGet(() -> expensiveFallback());
```

- `orElse(expensiveFallback())` evaluates the fallback expression before calling `orElse`, even when `Optional` already holds a value.
- `orElseGet(supplier)` calls the supplier only when `Optional` is empty.

If the fallback performs I/O, this affects **side-effect count and timing**, not merely performance.

### Do not use `orElseGet` to hide transactions

Writing `optional.orElseGet(() -> repository.save(...))` still performs a side effect on the empty branch. It only defers execution conditionally; it does not make transactions or retries safe.

## 26. `Map.computeIfAbsent` and caches: mapping functions can cause effects

A cache mapping function can look like pure calculation:

```java
import java.util.Map;
import java.util.HashMap;

Map<String, Integer> cache = new HashMap<>();

int length = cache.computeIfAbsent(
    "hello",
    String::length
);
```

Here `String::length` is pure. Yet if replaced with a network-reading function:

```java
// Illustrative signature only:
// cache.computeIfAbsent(id, key -> externalService.fetchPrice(key));
```

then the mapping function performs I/O, and calling `computeIfAbsent` has the side effect of updating the cache.

Keep in mind:

- The callback generally runs only when the key lacks a mapping per the Map/implementation contract.
- After a failed mapping or eviction, subsequent calls invoke it again.
- Concurrent `Map` implementations carry specific rules on invocation, locking, and updates.
- Never treat "called once" as an exactly-once I/O guarantee on external systems.
- If the callback recursively updates the same `Map`, behavior may be unsupported or throw per implementation.

**Caching is a performance/consistency decision**, not a way to turn network calls into pure functions. For pure logic, let the core receive cached data captured as explicit inputs.

## 27. Asynchronous callbacks also involve timing and thread concerns

`CompletableFuture` lets you register a transformation after a task completes:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> original =
    CompletableFuture.completedFuture(5);

CompletableFuture<Integer> doubled =
    original.thenApply(n -> n * 2);

System.out.println(doubled.join()); // 10
```

This callback is pure. Yet one could write:

```java
// Side effect inside callback:
CompletableFuture<Integer> result = original.thenApply(n -> {
    auditService.recordRead(n);
    return n * 2;
});
```

`auditService` is an external API example. This code raises questions that need answers:

1. **When** does the callback run?
2. **On which thread** does it run? `thenApply` without `Async` has different execution rules than `thenApplyAsync`.
3. If `recordRead` throws an exception, what happens to the resulting future?
4. If the caller never calls `join`, is the callback guaranteed to finish before process shutdown?
5. If the pipeline retries, is the audit written twice?
6. Is there a transaction or idempotency mechanism when recording audits?

An async pipeline does not make callbacks pure or timing-safe. Separate **pure decisions** from calling effectful sinks, and orchestrate results and failures explicitly.

## 28. Hidden effects in `equals`, `hashCode`, `toString`, and comparators

Getters are not the only place hiding surprises. "Utility-looking" Java methods can still perform I/O or mutate state if poorly implemented.

```java
// Illustrative anti-pattern:
@Override
public int hashCode() {
    metrics.incrementHashCalls();
    return id.hashCode();
}
```

A `HashMap.get` call invokes `hashCode`; if `hashCode` has an effect, map lookups silently mutate metrics or other state. If `hashCode` depends on mutable fields, objects can even become unfindable after insertion into a `Map`.

Similarly:

- `toString()` can invoke ORM getters and trigger lazy loading.
- `equals()` can read mutable fields, making equality unstable.
- `Comparator.compare` reading external data can break consistency during sorting.
- `Iterator.hasNext()`/`next()` can read I/O sources or advance cursors.
- Constructors or factories can register listeners or populate caches.
- `Supplier.get` can call an effectful method even though the interface says nothing about it.

**Never judge by syntactic position alone.** A mathematically pure operator or API can run application-supplied callbacks; each callback must be inspected separately.

## 29. Hidden effects in exceptions, timing, and resource state

A method may write to no database yet still carry crucial behavioral effects:

```java
static String validate(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is null");
    }
    return text.trim();
}
```

Exceptions are observable control-flow outcomes. A function can be viewed as a pure transformation **over its valid input domain**, yet must publish its domain and error policy; do not call it a total function from all `String` references to `String`.

When a callback throws mid-pipeline:

- Downstream callbacks may not have executed.
- External state already mutated prior to the error persists.
- Retrying the pipeline may repeat already-occurred side effects.
- Resources may need closing in `finally`/`try-with-resources`.
- Under concurrency, in-flight tasks may finish or cancel per contract.

### Blocking is also behavior that must be disclosed

A getter acquiring a lock, a callback calling a slow service, or a Stream reading files can all affect latency, timeouts, and deadlocks. Although blocking differs from mutation, it is a **major operational dependency** of the contract. Never let names like `normalize` or `get` conceal a multi-second network call.

## 30. Integration problem: converting mutable data to snapshots before a pipeline

Consider an SDK returning objects whose getter increments a counter. We want a list of in-stock products with discounted prices.

### Error-prone approach

```java
// products contains SDK objects; getPriceCents has a side effect:
// List<Offer> offers = products.stream()
//     .filter(p -> p.getStock() > 0)
//     .map(p -> new Offer(
//         p.getSku(),
//         p.getPriceCents() - 10
//     ))
//     .toList();
```

This pipeline mixes SDK reads with business decisions. If getters call the network or refresh caches, call counts, execution timing, and error policies stay hidden behind `map`.

### Recommended boundary

```mermaid
flowchart TD
  A["Mutable SDK / DB"] --> B["Adapter: read and validate"]
  B --> C["Immutable List<ItemSnapshot>"]
  C --> D["Pure filter/map/sort"]
  D --> E["Immutable List<Offer>"]
  E --> F["Application shell: persist, emit events"]
```

`B` itself remains effectful if it calls mutable getters or I/O. The key is that after `C`, domain code no longer depends on live SDK objects.

## 31. Complete Java program: exposing effects and isolating them

The **Java 17+** example below simulates an SDK with a counter-incrementing getter. The adapter calls the getter only during snapshotting; afterward, the domain function transforms immutable data. Place this in `HiddenEffectsDemo.java`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class HiddenEffectsDemo {

    // Simulates a mutable SDK bean.
    static final class LegacyProduct {
        String sku;
        long priceCents;
        int stock;
        int priceReads;

        LegacyProduct(String sku, long priceCents, int stock) {
            this.sku = sku;
            this.priceCents = priceCents;
            this.stock = stock;
        }

        String getSku() {
            return sku;
        }

        long getPriceCents() {
            priceReads++; // Hidden side effect in getter.
            return priceCents;
        }

        int getStock() {
            return stock;
        }
    }

    // Immutable domain value.
    record ItemSnapshot(String sku, long priceCents, int stock) {
        ItemSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || priceCents < 0 || stock < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }
    }

    record Offer(String sku, long salePriceCents) {}

    // Adapter: still impure because it reads mutable SDK state.
    static List<ItemSnapshot> capture(List<LegacyProduct> source) {
        ArrayList<ItemSnapshot> values = new ArrayList<>();

        for (LegacyProduct legacy : source) {
            values.add(new ItemSnapshot(
                legacy.getSku(),
                legacy.getPriceCents(),
                legacy.getStock()
            ));
        }

        return List.copyOf(values);
    }

    // Pure core: receives a List with stable values.
    static List<Offer> calculateOffers(
            List<ItemSnapshot> items,
            long discountCents) {
        if (discountCents < 0) {
            throw new IllegalArgumentException("Negative discount");
        }

        return items.stream()
            .filter(item -> item.stock() > 0)
            .filter(item -> item.priceCents() >= discountCents)
            .map(item -> new Offer(
                item.sku(),
                Math.subtractExact(
                    item.priceCents(),
                    discountCents
                )
            ))
            .toList();
    }

    public static void main(String[] args) {
        LegacyProduct a = new LegacyProduct("A", 1000L, 2);
        LegacyProduct b = new LegacyProduct("B", 800L, 0);

        List<LegacyProduct> source = List.of(a, b);

        // Getter effects are concentrated in the read step.
        List<ItemSnapshot> snapshot = capture(source);
        System.out.println(a.priceReads); // 1
        System.out.println(b.priceReads); // 1

        // SDK continues mutating data.
        a.priceCents = 5000L;
        b.stock = 9;

        List<Offer> first = calculateOffers(snapshot, 100L);
        List<Offer> again = calculateOffers(snapshot, 100L);

        System.out.println(first.equals(again)); // true
        System.out.println(first); // [Offer[sku=A, salePriceCents=900]]
        System.out.println(a.priceReads); // Still 1.
        System.out.println(b.priceReads); // Still 1.
    }
}
```

### Lessons from the program

- `getPriceCents` was designed with a side effect. Placing it inside a pure pipeline hides the pipeline's true meaning from its signature.
- `capture` is the **effectful boundary**: reads each bean, builds `ItemSnapshot`, and returns an unmodifiable list.
- `calculateOffers` takes only `ItemSnapshot` and the discount amount, without reading the SDK or logging.
- SDK mutations **after** snapshot creation do not alter core results.
- The list returned by `Stream.toList()` forbids structural edits; `Offer` elements are records immutable in their primitive/String fields.
- There is no **atomic** snapshot guarantee if another thread modifies beans while `capture` is reading. Locking/transactions/ownership are needed when concurrency exists.

**Demo limitations:** A getter incrementing a counter is easy to observe; real SDKs may use networking, ORM lazy loading, or caches. This code runs sequentially without transactions, version conflicts, cancellation, or infrastructure error handling. Those belong to adapter/shell design, not the pure core.

## 32. Testing both results and side effects

A test comparing outputs alone cannot prove a function avoids logging or repository calls. Separate two test layers:

**Core tests:** deterministic output values, no input mutation, no external state dependence.

**Adapter tests:** calling the right external APIs, expected access counts per contract, error handling, transactions, and ownership.

### JUnit 5 for the example above

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class HiddenEffectsDemoTest {

    @Test
    void pureCoreDoesNotNeedLegacyGetter() {
        List<HiddenEffectsDemo.ItemSnapshot> input = List.of(
            new HiddenEffectsDemo.ItemSnapshot("A", 1000L, 2),
            new HiddenEffectsDemo.ItemSnapshot("B", 900L, 0)
        );

        List<HiddenEffectsDemo.Offer> expected =
            List.of(new HiddenEffectsDemo.Offer("A", 900L));

        assertEquals(
            expected,
            HiddenEffectsDemo.calculateOffers(input, 100L)
        );
        assertEquals(
            expected,
            HiddenEffectsDemo.calculateOffers(input, 100L)
        );
        assertEquals(2, input.size());
    }

    @Test
    void adapterCallsGetterAtExplicitBoundary() {
        var legacy = new HiddenEffectsDemo.LegacyProduct(
            "A", 1000L, 1
        );

        var snapshot = HiddenEffectsDemo.capture(
            List.of(legacy)
        );

        assertEquals(1, legacy.priceReads);
        assertEquals(1000L, snapshot.get(0).priceCents());

        legacy.priceCents = 9999L;
        assertEquals(1000L, snapshot.get(0).priceCents());
    }

    @Test
    void pureCoreRejectsInvalidDiscount() {
        var input = List.of(
            new HiddenEffectsDemo.ItemSnapshot("A", 100L, 1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> HiddenEffectsDemo.calculateOffers(input, -1L)
        );
    }
}
```

JUnit 5 is a testing library external to Java SE. The example assumes the test file sits in the same package as `HiddenEffectsDemo` to access package-private nested types/methods.

### When testing effectful callbacks

A fake port or spy can record call counts on `repository.load`, `audit.record`, or `clock.now` to verify effects stay within expected boundaries. Yet never treat callback invocation counts inside `map`/`peek` as a contract if the Stream API does not guarantee them.

For transactional or asynchronous side effects, add integration tests verifying system state and failure/retry behavior, not just value unit tests.

## 33. Process for auditing call graphs to uncover hidden side effects

When encountering a seemingly pure pipeline, follow this workflow:

1. **Scope expressions**: what appears inside `map`, `filter`, `flatMap`, `peek`, `sorted`, `reduce`, or other API callbacks?
2. **Identify receivers**: does `this` have mutable state? Is the getter on an ORM entity, SDK bean, or value object?
3. **Open callback implementations**: which method does a method reference target, and which helpers does it call?
4. **Look for environment reads**: DB, files, network, clocks, randomness, env, sessions, thread-locals, mutable caches.
5. **Look for external writes**: setters, captured collections, static fields, logs, metrics, audits, event emissions.
6. **Look for mutable aliases**: getters returning lists, arrays, `Date`, beans, buffers, or proxies still mutable elsewhere.
7. **Check execution timing**: does the callback run at registration or terminal consumption, with short-circuiting or cancellation?
8. **Check concurrency**: are there `parallel`, async, listeners, or schedulers? Is the callback thread-safe?
9. **Check exceptions/resources**: can the mapper throw, block, open streams, or require closing?
10. **Separate boundaries**: turn external data into snapshots; make decisions pure; run I/O in the shell.
11. **Test contracts**: compare values, observe fakes/spies for effects, and test required transactions.
12. **Assess cost**: are snapshotting/copying costs acceptable, or do they trigger N+1 queries or excessive memory retention?

### A rule to remember

> **"Functional-style API" does not mean "pure-function callback behavior".** Inspect through every hidden call, then determine who owns each effect and when it executes.

## 34. Distinguishing signals, conclusions, and risk levels

| Code signal | Conclusion to draw | What to inspect further |
| --- | --- | --- |
| `getId()` returns `final String` | Can be value-pure | Is the receiver immutable? |
| `getLines()` on ORM entity | Possible lazy I/O | Fetch strategy, transaction, proxy |
| Getter increments counter | Has mutation effect | Observed externally? Concurrency? |
| Getter returns internal `ArrayList` | Leaks mutable alias | Can caller mutate it? |
| Lambda captures `List` | Potential effect | Does it call `add/remove` or read changing state? |
| `AtomicInteger.incrementAndGet` | Thread-safe counter side effect | Actually needed? How many times can callback run? |
| `peek(System.out::println)` | Logging unreliable as audit | Terminal/short-circuit/parallel behavior |
| `map(client::fetch)` | Possible I/O/error/blocking | SDK contract, retries, volume |
| `count` after `map` | Mapper may be skipped | Are side effects being relied upon? |
| `flatMap(Files::lines)` | Resources and I/O involved | Checked exceptions, closing, lifecycle |
| `reduce` with mutable `StringBuilder` | Risk of violating laws | Replace with proper `collect`? |
| `Optional.orElse(expensive())` | Fallback evaluated eagerly | Causing unnecessary I/O? |
| `CompletableFuture.thenApply` | Execution depends on completion/thread | Exceptions, callback effects, timing |
| `sorted(comparator)` | Comparator must stay consistent | Does it read external state? |
| `List.copyOf(beans)` | Structural list unmodifiable | Are beans themselves still mutable? |

Not every row above requires immediate refactoring. What matters is **making decisions based on semantics and contracts**, not on API names or syntax.

## 35. Performance trade-offs: snapshots and local mutation

To avoid hidden effects, a common approach converts external data into immutable values. Yet that carries costs:

- Allocating new records/DTOs.
- Copying lists or nested data.
- Potentially losing some lazy-processing opportunities if the whole source is materialized.
- When mapping from ORM entities, risking extra queries or over-fetching.
- When mutable sources are huge, copying everything can strain memory.

A pragmatic design does not copy blindly:

1. Extract only **the business fields actually needed**.
2. Use projections at the repository layer to avoid N+1 queries.
3. For large data, process in chunks at the effectful boundary.
4. Keep mutation **local with clear ownership** when it reduces allocations.
5. Return outputs as value objects stable enough for callers.
6. Measure actual allocation/GC, throughput, and latency before optimizing.

**Never trade correctness for speculative performance.** A pipeline free of hidden side effects yet consuming unreasonable memory still needs design work; conversely, a local accumulator inside a collector does not violate functional principles.

## 36. Common mistakes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Assuming getters are plain field reads | May trigger lazy DB/cache/logging | Inspect implementation and contract |
| Assuming `map` makes callbacks pure | Lambdas can call I/O | Audit callbacks and method references |
| Checking only for setters in a function | Misses clock, random, DB reads | Check all output dependencies |
| Putting `repository.find` inside `filter` | N+1 queries, hidden I/O errors | Preload snapshots |
| Recording audits with `peek` | May not execute for every element | Audit explicitly in shell/transaction |
| Counting runs via `map` then `count` | `map` can be optimized away | Measure/count in APIs with proper contracts |
| Using `limit(10)` to cap prior callbacks | Filters/parallelism may inspect more | Understand pipeline ordering |
| Using `findAny` and assuming order | No guarantee of returning first element | Use `findFirst` when encounter order matters |
| Mutating external `ArrayList` in parallel | Data races, lost items | Use collectors or thread-local data |
| Using `AtomicInteger` and calling it pure | Mutation is still mutation | Separate metrics/effects |
| Using mutable identity in `reduce` | Breaks combination laws | Use an appropriate collector |
| Failing to close resource-backed Streams | Leaks file handles/connections | `try-with-resources` |
| Treating `Optional.map` as lazy like Stream | Callback runs eagerly when present | Distinguish execution timing |
| Using `orElse` with I/O fallback | Fallback always evaluated | `orElseGet` when laziness needed, still effectful |
| Unsynchronized getter caches | Races or corrupted cache | Ownership/sync or drop cache |
| Getters returning raw `Date`/Lists | Callers mutate state indirectly | Defensive copies / value models |
| Treating immutable snapshots as latest | Data can become stale | Check versions at write time |
| Assuming two identical test outputs suffice | Side effects can happen despite equal outputs | Test effects with fakes/spies |
| Splitting every function into pointless layers | Maintenance overhead grows | Introduce boundaries only where genuinely needed |
| Ignoring exceptions inside callbacks | Partial effects and duplicate retries | Error/transaction/idempotency contracts |

## 37. Practice exercises

### Exercise 1 — Getter with side effects?

```java
class User {
    String name;
    int reads;

    String getName() {
        reads++;
        return name;
    }
}
```

Does `getName` always return the same `name` when `name` is unchanged? Is it pure?

**Answer:** It can always return the same String, yet also increments `reads`, creating observable mutation. If `reads` is accessible, the getter is impure.

### Exercise 2 — Reading a mutable field

`Product.getPrice()` simply returns a field modifiable by a setter. Does the getter write state? Is a pipeline using the getter always pure?

**Answer:** The getter does not write directly, yet reads a price that can change in external state on the same reference. Pipelines over mutable beans are not stable value computations unless governed by snapshots or ownership contracts.

### Exercise 3 — ORM lazy loading

Why can `orders.stream().map(OrderEntity::getCustomer)` trigger database queries?

**Answer:** `getCustomer` can access a lazy relation/proxy. Depends on mapping, load state, and persistence context; use appropriate queries/projections at the repository boundary.

### Exercise 4 — Getter returning a List

```java
List<String> getTags() {
    return tags;
}
```

Why can this getter cause indirect side effects?

**Answer:** It exposes an alias to a mutable list; callers can run `getTags().add(...)`, altering internal object state. Use defensive copies/snapshots or clear ownership.

### Exercise 5 — Effectively final lambda

```java
List<Integer> accepted = new ArrayList<>();

Predicate<Integer> p = n -> {
    accepted.add(n);
    return n > 0;
};
```

Why does Java allow capturing `accepted` while the callback remains impure?

**Answer:** The local variable is never reassigned, yet the list object is mutated via `add`. Effectively final differs from object immutability and purity.

### Exercise 6 — `map` and `count`

```java
long n = List.of(1, 2, 3).stream()
    .map(x -> {
        log.info("Visited {}", x);
        return x * 2;
    })
    .count();
```

Is it guaranteed to write 3 log entries?

**Answer:** No. With a known-size source, `count` can elide running the mapper. If logging is a business requirement, use an explicit effectful phase.

### Exercise 7 — `peek`

Is `peek(audit::record)` suitable for mandatory transaction auditing?

**Answer:** No. Streams can short-circuit/optimize, and callbacks are not transactionally bound to data writes. Place audits in shell/transactions or an outbox per contract.

### Exercise 8 — Short-circuiting

Must `anyMatch(p)` invoke `p` on every element?

**Answer:** No. It can stop early once a match is found. Do not attach mandatory effects to predicates.

### Exercise 9 — `findFirst` and `findAny`

For a Stream with encounter order, which method should be used when business logic requires the first matching element in that order?

**Answer:** `findFirst`. `findAny` may return any match, especially in parallel. Neither guarantees intermediate callbacks run across the whole source.

### Exercise 10 — Parallel and AtomicInteger

Does replacing a shared `ArrayList` with `AtomicInteger` make the callback pure?

**Answer:** No. `AtomicInteger` makes counter operations thread-safe per its API, yet it remains a side effect; callback counts can also vary by pipeline.

### Exercise 11 — `reduce`

A reducer both sums numbers and updates a global `lastSeen` variable. Why is the reduction dangerous in parallel?

**Answer:** The reducer is no longer stateless; grouping and scheduling affect side effects and cause races. Use proper associative value combiners and move effects out of `reduce`.

### Exercise 12 — Optional eager fallback

Does `optional.orElse(fetchFromDatabase())` run `fetchFromDatabase` when `Optional` already holds a value?

**Answer:** Yes; argument expressions evaluate before the call. `orElseGet(() -> fetchFromDatabase())` calls the supplier only when empty, yet still does not make I/O pure.

### Exercise 13 — Future callbacks

Is `thenApply(n -> audit(n))` guaranteed to execute on the caller's thread?

**Answer:** No such assumption can be made. Completion contracts and thread selection depend on the API and completion path; `thenApplyAsync` also involves executors. Handle callback effects and errors explicitly.

### Exercise 14 — Comparators

A comparator reads `marketPriceNow` on every `compare` call. Why can `sorted` produce unstable results?

**Answer:** Prices changing between comparisons can make the comparator inconsistent. Capture prices once within an appropriate scope, then sort using the snapshot.

### Exercise 15 — Snapshots and concurrency

After mapping mutable beans into immutable records, can the records change if the SDK later mutates the beans?

**Answer:** If all mutable components were copied into immutable values, subsequent SDK mutations do not alter the records. Yet if the SDK mutates beans **while the mapper is reading**, snapshots can become inconsistent without locks/transactions.

### Exercise 16 — I/O from Streams

Is `Files.lines(path)` a pure source simply because it returns a `Stream`?

**Answer:** No. It reads environment-dependent files and holds resources needing closing. Manage lifecycles at boundaries using `try-with-resources` and handle `IOException` properly.

### Exercise 17 — Caching in getters

A getter computes on first call and stores an internal cache, returning identical values afterward. Can race conditions be ignored solely because outputs match?

**Answer:** No. Inspect ownership, synchronization, and publication mechanisms; internal mutation can affect concurrency and other state even when domain values stay constant.

### Exercise 18 — Splitting a pipeline

Refactor the workflow "load products from SDK, check stock, apply discount, write audit" into two regions.

**Answer:** Adapter/shell loads and validates beans, converting them to immutable snapshots; pure core filters/computes discounts from snapshots and returns `Offer` or commands; shell persists audits/transactions under clear contracts instead of hiding audits in `peek`.

## 38. Summary

**Getters, callbacks, and pipelines do not guarantee purity on their own.** Getters can read mutable state, trigger ORM lazy loading, update caches, record metrics, or return references allowing callers to mutate internal data. Lambdas, method references, and functional interfaces merely package **behavior**; they do not prohibit I/O, mutating lists, or throwing exceptions. Streams feature lazy evaluation, short-circuiting, optimizations, and parallel execution, so side effects inside `map`/`filter`/`peek` cannot be relied upon as guaranteed once-per-element work.

To identify them accurately, **trace the call graph**, inspect getter and callback implementations, check receivers/captured state, execution timing, exceptions, resource lifecycles, and concurrency. Separate the two conditions of purity: **input-only results** and **no observable side effects**. A getter that writes nothing can still be impure via DB dependence; a callback returning deterministic values can still be impure via audit writes.

Pragmatic design places an **effectful boundary** around SDKs/ORMs/I/O, converts data into immutable snapshots/value objects, runs pure transformations in the core, and lets the shell coordinate logging, transactions, idempotency, and errors. Local mutation inside collectors can be appropriate when state never leaks; safety comes not from forbidding every mutation, but from **clear ownership and explicit behavioral contracts**.

**Final rule:** Never ask "does this API have a functional-sounding name?"; ask **"what does it read, what does it change, whom does it call, when does it run, and who owns those effects?"**
