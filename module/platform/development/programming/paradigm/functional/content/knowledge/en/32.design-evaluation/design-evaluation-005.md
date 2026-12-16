# Detecting Side-Effecting Lambdas, Fake `map` Chains, and `Optional` Misuse

A Java snippet packed with `lambda`, `map`, `flatMap`, or `Optional` may look “functional”, yet **functional syntax does not guarantee purity, readability, or correctness**. If callbacks mutate shared variables, `map` acts merely as a logging pass-through, or every failure gets forced into `Optional.empty()`, the design becomes harder to test and loses vital business information.

This lesson belongs to the **Design Evaluation** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We apply thinking around pure functions, immutable data, higher-order functions, composition, and effect management to **read, critique, and improve Java 17 code**. The goal is not banning lambdas, banning `Optional`, or forcing every program into loops. The goal is **picking the right tool for the right contract**, spotting effect boundaries, and protecting behavior during refactors.

Three categories of warning signs to analyze:

1. **Side-effecting lambdas:** callbacks touching external state or I/O where readers expect pure value transformations.
2. **Fake `map` chains:** multiple `map` steps that do not actually transform data, or misuse `map` for orchestration/state mutation.
3. **`Optional` misuse:** using `Optional` to hide errors, mask unclear states, create pointless nesting, or replace a multi-state domain model.

We will distinguish **design smells** from **semantic bugs**. A `map(x -> x)` may merely be redundant, whereas `map(x -> { mutable.add(x); return x; })` inside a parallel stream can cause concurrency bugs. An `Optional.empty()` can be completely right when “not found” is a valid state, yet severely wrong if used to mask a database timeout.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify **observable side effects** in lambdas: logging, mutating shared state, updating external collections, calling network/database, and accessing clock/randomness.
- Distinguish **pure mappers**, **pure predicates**, **deliberate effectful consumers**, and callbacks with hidden behavior.
- Explain why `Stream` intermediate operations are lazy, and why side effects in `map`/`peek` **lack reliable execution counts or ordering** for business rules.
- Spot identity `map` chains, log/write `map` steps, nested `Optional`s, and meaningless pass-through wrappers.
- Use `map`, `flatMap`, `filter`, `ifPresent`, `orElse`, `orElseGet`, and `orElseThrow` in line with **contracts and types**.
- Distinguish **normal absence**, **invalid data**, **business errors**, **infrastructure failures**, and **deferred results**.
- Refactor pure cores and effectful shells while preserving error semantics, ordering, and fallback policies.
- Build an evaluation checklist, write JUnit 5 tests, and refactor smelly code systematically.

## 2. Code Reading Method: Behavior First, Syntax Second

When reading a pipeline:

```java
result = source.stream()
        .map(this::a)
        .map(this::b)
        .filter(this::c)
        .map(this::d)
        .toList();
```

do not conclude “very functional” before answering:

- Do `a`, `b`, `c`, `d` depend **solely on their input values**?
- Do they mutate external variables or call I/O adapters?
- Does each `map` genuinely convert `T` to `U`, or just pass the same object through?
- Are errors swallowed or elements dropped unintentionally?
- Does the source have encounter order and a stable snapshot?
- Is the result actually used, or does code rely on side effects inside the pipeline?
- How many extra files must you open to understand one business rule?

An initial diagnostic table:

| Symptom | Concern level | What to inspect |
| --- | --- | --- |
| `map(x -> x)` | Possibly redundant | Is there a generic contract or type conversion to preserve? |
| `map(x -> { log(x); return x; })` | Hidden effect | Must logging really bind to each element traversal? |
| `parallelStream().map(x -> { list.add(x); return x; })` | Race risk | Is the collection shared; is the callback stateful? |
| `filter(x -> { count++; return ...; })` | Order-dependency risk | Is the predicate still pure? |
| `Optional.ofNullable(x)` | Normal depending on context | What does `null` represent? |
| `Optional<Optional<T>>` | Hard to read | Do the two levels of absence carry independent meaning? |
| `exceptionally(e -> Optional.empty())` | Likely hides errors | Are infrastructure errors disguised as “not found”? |
| `ifPresent(consumer)` | Can fit at the shell | Are the effect intentional, ownership clear, and error path explicit? |

**A warning sign is not a verdict.** Ask “which contract is broken?” or “what cost is incurred?” before demanding a refactor.

## 3. Lambdas Do Not Mean Pure Functions

A lambda is merely syntax for passing behavior as a value. It **can** be pure or side-effecting.

Pure lambda:

```java
java.util.function.Function<Integer, Integer> doubleValue =
        value -> value * 2;
```

Side-effecting lambda:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.Function<Integer, Integer> countAndDouble =
        value -> {
            counter.incrementAndGet();
            return value * 2;
        };
```

Both have type `Function<Integer, Integer>`. Java types do not reveal whether a callback logs, mutates state, or calls the network. Reviewers must **inspect implementations and dependencies**.

### 3.1. Typical Side Effects

```java
// Side effect: mutates caller's list.
item -> {
    externalResults.add(item);
    return item;
}

// Side effect: I/O.
item -> {
    repository.save(item);
    return item;
}

// Hidden dependency: clock.
item -> item.isDueBefore(java.time.Instant.now())

// Hidden dependency and advancing state: random.
item -> random.nextBoolean() ? item : fallback

// Side effect: writes metric.
item -> {
    metrics.increment("processed");
    return normalize(item);
}
```

These are sketches assuming `item`, `externalResults`, `repository`, `random`, `metrics`, and `fallback` are defined by the application. They underscore that **callback types cannot prove purity**.

Applications still need I/O, metrics, and logs. Represent them as **explicit effect steps** rather than smuggling them into reusable data transformations.

### 3.2. Is Local Mutation Always Wrong?

No. Example:

```java
static long sumAmounts(List<Long> amounts) {
    long total = 0L;

    for (Long amount : amounts) {
        total = Math.addExact(total, amount);
    }

    return total;
}
```

`total` is a local variable that never escapes. Over a stable data source with non-null elements, this is a value computation that mutates no external data. **Never equate every assignment with an impurity-causing side effect.**

Conversely, a lambda updating a shared `AtomicInteger` is **thread-safe on the increment**, yet still has side effects. Thread safety is not purity.

## 4. Side Effects in `Stream.map` Are Especially Misleading

`Stream.map` is designed to **transform elements** from `T` to `R`:

```java
List<String> source = List.of(" a ", " b ");

List<String> cleaned = source.stream()
        .map(String::strip)
        .toList();

// ["a", "b"]
```

An anti-pattern:

```java
List<String> output = source.stream()
        .map(value -> {
            auditLog.add(value);
            return value.strip();
        })
        .toList();
```

`auditLog` is an external collection being mutated. `map` is doing two unrelated things: transforming strings into new values **and** appending items to a log.

Consequences:

- Mapper call order/count must not become a business contract.
- Switching to `parallel()` can race when updating a shared `ArrayList`.
- Short-circuiting or runtime optimizations that deduce terminal results without full traversal may skip callbacks.
- Unit tests checking only `output` can pass even when auditing is broken.

### 4.1. Separate Data Transformation from Effects

Keep the mapper pure:

```java
List<String> cleaned = source.stream()
        .map(String::strip)
        .toList();
```

If auditing must happen **once per determined value**, call the consumer at the shell:

```java
for (String value : cleaned) {
    audit(value);
}
```

`audit` is an effect function supplied by the application shell. With two explicit phases, readers see **data computed first**, **I/O executed second**, and have a clear place for error/transaction policies.

However, **this refactor can change effect ordering** relative to the old code if the old code intentionally logged each value during transformation. Before separating, confirm the contract: if a later element throws, should audits for earlier elements remain recorded? Are atomicity or outboxes required?

Never turn a “make it pure” refactor into a silent business behavior change.

## 5. Lazy Evaluation: Callbacks May Not Run When You Expect

`Stream` intermediate operations like `map`, `filter`, and `peek` are typically **lazy**: they construct a pipeline without immediately traversing elements.

```java
List<Integer> input = List.of(1, 2, 3);

java.util.stream.Stream<Integer> pending =
        input.stream().map(n -> {
            System.out.println("mapping " + n);
            return n * 2;
        });

// At this point, no terminal operation yet.
// Do not expect logs to have appeared.

List<Integer> doubled = pending.toList();
```

`toList()` consumes the pipeline once. A consumed `Stream` **cannot be reused** for another terminal operation.

### 5.1. `count()` Can Skip Mappers

```java
List<String> names = List.of("A", "B", "C");

long count = names.stream()
        .map(value -> {
            System.out.println("AUDIT " + value);
            return value;
        })
        .count();

System.out.println(count); // 3
```

When the source has a known size and the pipeline does not change element count, implementations are permitted to compute `count` **without executing every mapper** if doing so preserves the terminal result. Hence `AUDIT` lines may never print.

**This is a serious design bug if `map` writes critical data.** Log output counts are not guaranteed execution proofs across all pipelines.

### 5.2. `peek` Is Not a Business Execution Mechanism

```java
long count = names.stream()
        .peek(this::sendNotification)
        .count();
```

This sketch assumes `sendNotification` is supplied by the application. `peek` is primarily intended for inspecting traversal; callbacks may be elided under pipeline optimizations and are not guaranteed as notification delivery steps.

If sending a notification per item is mandatory, place it **at a deliberate terminal-effect boundary**, managing errors and order, or emit commands/outbox entries for workers to process.

### 5.3. Short-Circuiting Changes How Many Elements Are Visited

```java
Optional<Integer> first = List.of(1, 2, 3, 4).stream()
        .map(n -> {
            System.out.println("visited " + n);
            return n;
        })
        .filter(n -> n % 2 == 0)
        .findFirst();
```

`findFirst()` stops visiting elements once a match is found. If `map` performs critical side effects, later elements will not be visited. A valid **value** calculation does not establish a “callback runs once per element” contract.

## 6. Parallel Streams Expose Smells as Bugs

`Stream.parallel()` can run callbacks across multiple workers, with **actual execution order differing from encounter order**.

Anti-pattern:

```java
List<Integer> shared = new ArrayList<>();

List<Integer> values = List.of(1, 2, 3, 4, 5);

values.parallelStream()
        .map(n -> n * 2)
        .forEach(shared::add);
```

`ArrayList` is unsafe under concurrent updates like this. Results can lose elements, corrupt data, or fail from races. Moreover, `forEach` on a parallel stream does not guarantee encounter order for actions.

Appropriate approach when only the result data is needed:

```java
List<Integer> doubled = values.parallelStream()
        .map(n -> n * 2)
        .toList();
```

With an ordered `List` source, `Stream.toList()` preserves the stream's encounter order, even while mappers run on different threads.

### 6.1. What Does `forEachOrdered` Solve?

`forEachOrdered` enforces **terminal action order** matching encounter order on an ordered stream.

```java
values.parallelStream()
        .map(n -> n * 2)
        .forEachOrdered(System.out::println);
```

This does not mean intermediate callbacks execute in that order, nor does it guarantee async tasks launched inside the consumer **complete** in order.

For reliable I/O, it is better to **define explicit contracts for order, retries, idempotency, and failures** at adapters rather than relying on `forEachOrdered` as a blanket guarantee.

### 6.2. `AtomicInteger` Does Not Make a Lambda Pure

```java
AtomicInteger seen = new AtomicInteger();

List<Integer> output = values.parallelStream()
        .map(value -> {
            seen.incrementAndGet();
            return value * 2;
        })
        .toList();
```

`seen.incrementAndGet()` is thread-safe, yet the callback still has side effects. Consider:

```java
List<Integer> output = values.parallelStream()
        .map(value -> value * 2)
        .toList();

int processed = output.size();
```

If “items visited” is an operational metric distinct from “result values produced”, define that distinction and record metrics at an appropriate boundary rather than assuming fixed mapper call counts in every Stream.

## 7. Fake `map` Chains: Concise Yet Transforming No Values

A pipeline might look like this:

```java
return source.stream()
        .map(x -> x)
        .map(x -> {
            logger.info("x={}", x);
            return x;
        })
        .map(x -> {
            repository.save(x);
            return x;
        })
        .map(this::normalize)
        .toList();
```

This sketch assumes application-supplied dependencies. Only `normalize` genuinely transforms values among the shown steps; the earlier steps are **identity pass-throughs or side effects**.

Review questions:

1. Does `map(x -> x)` express an identity law in a generic framework, or is it just dead weight?
2. Is logging a mandatory requirement for considering the result successful?
3. Which transaction covers `repository.save`, and if the third record fails, what state are the first two left in?
4. If the terminal `toList()` is dropped or replaced with `count()`, will saving still run as expected?
5. If switched to a parallel stream, are both effects concurrency-safe?
6. When an error occurs, can normalization errors be distinguished from database errors?

### 7.1. Refactor by Responsibility, Not Syntax Preference

A clearer separation:

```java
List<Item> normalized = source.stream()
        .map(this::normalize)
        .toList();

for (Item item : normalized) {
    repository.save(item);
    logger.info("saved={}", item.id());
}
```

This is also a sketch. If business rules require normalizing **all** items before persisting any, this is clearer. If memory limits require streaming item-by-item, a read/transform/save loop in the shell may fit better.

**Do not change behavior unconsciously.** Splitting phases shifts when effects happen; check against transaction and error-handling contracts before applying.

### 7.2. Valid `map` Steps Do Not Have to Change Types

A `map` from `String` to `String` can still be a genuine transformation:

```java
.map(String::strip)
.map(value -> value.toUpperCase(Locale.ROOT))
```

Even though the type stays `String`, **the value is normalized**. Never label every `map<T,T>` fake. Look at whether **the step meaningfully transforms data or serves a clearly named semantic purpose**.

### 7.3. Identity Can Be Used Deliberately

`Function.identity()` or `map(x -> x)` is valid when demonstrating Functor laws, configuring collectors, or providing a composition placeholder. In standard business pipelines, remove redundant layers that add no meaning.

## 8. `Optional<T>` Solves Exactly One Problem

`Optional<T>` represents **the presence or absence of a single value**:

```java
Optional<String> findDisplayName(String customerId);
```

If “this customer may not have set a display name” is normal, `Optional` makes absence explicit in the API.

It **does not** by itself distinguish:

- Customer does not exist.
- Malformed data.
- Expired login session.
- Database timeout.
- Insufficient permissions.
- System unable to compute result.

All of those can be forced into `Optional.empty()`, stripping away causes and leading callers to wrong decisions.

### 8.1. Absence Differs from Errors

Example price-lookup port:

```java
OptionalLong findUnitPriceVnd(String sku);
```

The contract might specify:

- `OptionalLong.of(price)`: SKU exists and has a price.
- `OptionalLong.empty()`: SKU does not exist.
- Exception / other error result type: catalog unavailable, access denied.

Never catch `IOException` and return empty as though the SKU did not exist. A valid cart could be undercharged or falsely reported as “out of stock”.

### 8.2. When Multiple States Matter, Use a Domain Type

```java
sealed interface CustomerLookup
        permits CustomerFound, CustomerMissing, LookupFailed {}

record CustomerFound(Customer value)
        implements CustomerLookup {}

record CustomerMissing(String requestedId)
        implements CustomerLookup {}

record LookupFailed(String code)
        implements CustomerLookup {}
```

This assumes `Customer` is defined by the application. These records clearly separate **found**, **missing**, and **failed**. Not every use case needs a sealed hierarchy; use one when those states are genuinely part of the contract.

`Optional` is not bad, **just do not turn it into a dumping ground for distinct error states**.

## 9. Error-Prone Ways to Use `Optional`

### 9.1. `isPresent()` Followed by `get()` Everywhere

```java
Optional<String> possible = findName(id);

if (possible.isPresent()) {
    return possible.get();
} else {
    return "UNKNOWN";
}
```

This is fine when explicit branching is needed. If a use case only needs a pure default value, you can write:

```java
return findName(id).orElse("UNKNOWN");
```

**Do not force every `isPresent/get` into a fluent chain.** With complex conditions or distinct effects, explicit branching can be more readable.

The real hazard is:

```java
return findName(id).get();
```

without guaranteeing presence. When empty, `get()` throws `NoSuchElementException`, rarely conveying the true business cause. If a value is required, prefer `orElseThrow` with a named exception matching the contract:

```java
return findName(id).orElseThrow(
        () -> new CustomerNotFoundException(id)
);
```

`CustomerNotFoundException` is an application-defined type.

### 9.2. `orElse` Evaluates Its Default Argument Eagerly

```java
String name = optionalName.orElse(expensiveFallback());
```

In Java, method arguments are evaluated before calling `orElse`. Thus `expensiveFallback()` **runs even when the `Optional` holds a value**.

If the fallback is expensive or has side effects that should run only when empty:

```java
String name = optionalName.orElseGet(
        () -> expensiveFallback()
);
```

`orElseGet` invokes the supplier only when empty. This **controls execution timing**, though an I/O-performing supplier remains an effect; it does not make the whole expression pure.

| Usage | When `Optional` is present | When `Optional` is empty |
| --- | --- | --- |
| `orElse(value)` | `value` was already evaluated; returns present value | Returns `value` |
| `orElseGet(supplier)` | Does not call supplier | Calls supplier for fallback |
| `orElseThrow(supplier)` | Returns value | Calls supplier to create and throw exception |
| `ifPresent(consumer)` | Calls consumer; returns `void` | Does not call consumer |

**Caution:** When the fallback is a cheap constant, `orElse("UNKNOWN")` is usually clearer. Do not wrap constants in suppliers just to look more “functional”.

### 9.3. Using `Optional` for a List That Always Exists

```java
Optional<List<Order>> loadOrders();
```

This creates two states:

- `Optional.empty()`: no list result at all.
- `Optional.of(List.of())`: list result exists, but empty.

If the domain **does not distinguish those two states**, returning an empty `List<Order>` is simpler. If “not yet loaded” differs from “loaded and empty”, use a clearly named state type or documented `Optional`.

There is no universal rule “never put a collection inside `Optional`”; judge by domain distinctions.

### 9.4. Putting `Optional` on Every Field and Parameter

A record:

```java
record CustomerCommand(
        Optional<String> name,
        Optional<String> email,
        Optional<String> phone
) {}
```

can make builders, JSON serialization, JPA mapping, and validation awkward unless the codebase establishes conventions for `Optional` at those boundaries. `Optional` works best for **potentially absent return results**; for fields and parameters, ask:

- Are there truly three states: **omitted / explicit null / value provided**?
- Are we modeling partial updates like HTTP PATCH?
- How do serialization adapters support `Optional`?
- Do fields share invariants that belong in a named domain type?

Not every `Optional` field is wrong. The mistake is **letting `Optional` replace thinking about input contracts and presence semantics**.

### 9.5. Nested `Optional`s

```java
Optional<String> id = Optional.of("C1");

Optional<Optional<String>> nested =
        id.map(this::findName);

Optional<String> flat =
        id.flatMap(this::findName);
```

When `findName` returns `Optional<String>`, `map` introduces two layers, while `flatMap` keeps a single present/absent layer.

| Operation | Callback type | Result type |
| --- | --- | --- |
| `optional.map(f)` | `T → U` | `Optional<U>` |
| `optional.flatMap(f)` | `T → Optional<U>` | `Optional<U>` |

**Keep two layers only when they genuinely represent two independent absences**, and consider a named domain type so readers do not have to remember how “outer empty” differs from “inner empty”.

### 9.6. `Optional.map` Receiving `null`

`Optional.map` converts a `null` mapper result into `Optional.empty()`:

```java
Optional<String> value = Optional.of("A");

Optional<String> missing = value.map(v -> null);

System.out.println(missing); // Optional.empty
```

This helps interoperating with legacy nullable APIs, yet if the mapper **must never return null**, this behavior silently hides bugs. Never use `map` to treat unexpected nulls as “not found” when the contract forbids them.

`Optional.flatMap` requires the mapper to return **a non-null `Optional`**; returning `null` throws `NullPointerException` rather than producing `Optional.empty()`.

## 10. `Optional.map` and `Stream.map` Differ in Execution Timing

This is a common refactoring pitfall:

**`Optional.map` runs eagerly** when present, whereas intermediate `Stream.map` is typically **lazy**.

```java
AtomicInteger calls = new AtomicInteger();

Optional<String> one = Optional.of("A")
        .map(value -> {
            calls.incrementAndGet();
            return value + "!";
        });

System.out.println(calls.get()); // 1
```

Whereas:

```java
AtomicInteger calls = new AtomicInteger();

Stream<String> pending = Stream.of("A")
        .map(value -> {
            calls.incrementAndGet();
            return value + "!";
        });

System.out.println(calls.get()); // 0

List<String> ready = pending.toList();
System.out.println(calls.get()); // 1
```

Both snippets assume standard imports for `AtomicInteger`, `Optional`, `Stream`, and `List`.

Never generalize “all `map`s are lazy”. Always check **the semantics of the enclosing context type**.

### 10.1. `map` Does Not Mean “Do Something”

- Contextual `map` means **transform the value inside the context**.
- `Stream.map` transforms each element when consumed.
- `Optional.map` transforms a present value and preserves empty.
- `CompletableFuture.thenApply` transforms the result upon future completion.
- `forEach`/`ifPresent` take consumers to run intentional actions, typically at boundaries.

If a step sends an email and returns the same object unchanged, `map` is the wrong name and abstraction for what that step does.

## 11. When Are `ifPresent` or `forEach` Appropriate?

This lesson does **not** claim every side-effecting consumer is wrong. Real applications must send notifications, write files, or persist records.

If an `Optional<Quote>` sits in the **application shell**, printing it when present is completely reasonable:

```java
Optional<Quote> possible = lookupQuote(requestId);

possible.ifPresent(quote -> {
    System.out.println("Quote total=" + quote.totalVnd());
});
```

This sketch assumes `lookupQuote`, `requestId`, and `Quote` are defined by the application. `ifPresent` returns `void`, signaling **an intentional action** rather than a value transformation.

For a list:

```java
List<NotificationCommand> commands =
        prepareNotifications(validatedOrders); // pure core

for (NotificationCommand command : commands) {
    notificationGateway.send(command); // imperative shell
}
```

This is also a sketch. An explicit loop lets you state policies:

- Send sequentially or concurrently?
- Are retries allowed?
- If the third send fails, how are the first two handled?
- Is there an idempotency key or outbox?
- Must sends wait until the transaction commits?

**Placing side effects at the boundary does not eliminate error and transaction design; it gives those requirements an explicit home.**

## 12. An Error-Prone Scenario: Quoting by SKU

Suppose a service receives an order of SKUs and quantities, looks up unit prices from a catalog, and computes a quote.

Requirements:

- Each line has non-blank `sku` and `quantity > 0`.
- The catalog may return **SKU not found**, distinct from **infrastructure error**.
- Line total = `unitPriceVnd × quantity`.
- Free shipping if subtotal reaches a threshold.
- Detect `long` overflow.
- Never silently skip SKUs with missing prices.
- Price calculation must not log, call the catalog, or mutate the caller's list.

### 12.1. A Smelly Design

```java
// Sketch: flawed design, NOT production code.
Optional<Long> maybeTotal = requestLines.stream()
        .map(line -> catalog.findPrice(line.sku())
                .stream()
                .mapToObj(price -> price * line.quantity())
                .findFirst())
        .flatMap(Optional::stream)
        .map(amount -> {
            auditCounter.incrementAndGet();
            return amount;
        })
        .reduce(Long::sum);
```

Multiple defects coexist:

1. `findPrice` is not a pure transformation if the catalog queries external state.
2. `Optional.empty()` from the catalog is **dropped from the pipeline**, silently skipping missing SKUs.
3. `price * quantity` can silently overflow `long`.
4. `auditCounter` mutates external state inside `map`.
5. `reduce(Long::sum)` without an identity returns `Optional<Long>`; `empty` could mean **an empty order**, failing to report a missing line.
6. The result looks like a valid total even when **data was silently lost**.

`flatMap(Optional::stream)` is not inherently bad. When the business genuinely wants **every found value while dropping missing ones**, it is the exact right operation. For **order pricing**, dropping missing SKUs breaks the contract.

## 13. Refactoring Along Three Responsibilities

One design direction:

```mermaid
flowchart TD
    A["Immutable OrderRequest"] --> B["Shell: look up prices via CatalogPort"]
    B --> C{"SKU exists?"}
    C -->|No| D["Rejected: UNKNOWN_SKU"]
    C -->|Yes| E["List<PricedLine>"]
    E --> F["Pure core: calculateQuote"]
    F --> G{"Overflow?"}
    G -->|Yes| H["Rejected: AMOUNT_OVERFLOW"]
    G -->|No| I["Accepted: immutable Quote"]
    I --> J["Shell: log/audit/persist per policy"]
    B -. "Connection error" .-> K["Infrastructure failure must not masquerade as missing"]
```

Division of work:

| Component | Responsibility | Purity |
| --- | --- | --- |
| `OrderRequest`, `PricedLine`, `ShippingPolicy` | Protect domain data | Immutable values |
| `CatalogPort.findPrice` | Read external prices | **Not pure by default** |
| `resolveAndQuote` | Coordinate lookups and classify errors | I/O-dependent use case |
| `calculateQuote` | Compute subtotal, fee, total | **Pure over stable values** |
| `main` / adapters | Print logs, persist, respond | **Deliberate side effects** |

Key evaluation insight: **you do not need to force everything into `Stream.map` or invent a `Result/Monad` framework** to achieve sound functional design. A loop in the shell can surface failure causes more clearly than a long generic chain.

## 14. Standalone Java 17 Program: Post-Evaluation Design

Save the entire example below as `DesignEvaluationDemo.java`. It is self-contained, requiring no Spring, database, or external libraries.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;

public final class DesignEvaluationDemo {

    private DesignEvaluationDemo() {}

    // ========================================================
    // 1. Domain values: immutable and validated.
    // ========================================================

    public record OrderLine(String sku, int quantity) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid order line"
                );
            }
        }
    }

    public record OrderRequest(List<OrderLine> lines) {
        public OrderRequest {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    public record PricedLine(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record ShippingPolicy(
            long freeFromVnd,
            long standardFeeVnd
    ) {
        public ShippingPolicy {
            if (freeFromVnd < 0L || standardFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid policy"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    public enum RejectionCode {
        EMPTY_ORDER,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    // ========================================================
    // 2. Domain outcomes: named success and rejection branches.
    // ========================================================

    public sealed interface QuoteDecision
            permits Accepted, Rejected {}

    public record Accepted(Quote quote)
            implements QuoteDecision {
        public Accepted {
            Objects.requireNonNull(quote, "quote");
        }
    }

    public record Rejected(
            RejectionCode code,
            String detail
    ) implements QuoteDecision {
        public Rejected {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(detail, "detail");
        }
    }

    // ========================================================
    // 3. Catalog port: missing SKU DIFFERS from adapter error.
    // ========================================================

    @FunctionalInterface
    public interface CatalogPort {
        OptionalLong findPrice(String sku);
    }

    // ========================================================
    // 4. Pure core: calculation does not read Catalog.
    // ========================================================

    public static Quote calculateQuote(
            List<PricedLine> source,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<PricedLine> lines = List.copyOf(source);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Priced lines must not be empty"
            );
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long fee = subtotal >= policy.freeFromVnd()
                ? 0L
                : policy.standardFeeVnd();

        long total = Math.addExact(subtotal, fee);
        return new Quote(subtotal, fee, total);
    }

    // ========================================================
    // 5. Application shell: lookup and error classification.
    // ========================================================

    public static QuoteDecision resolveAndQuote(
            OrderRequest request,
            CatalogPort catalog,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        if (request.lines().isEmpty()) {
            return new Rejected(
                    RejectionCode.EMPTY_ORDER,
                    "Order contains no lines"
            );
        }

        List<PricedLine> priced = new ArrayList<>();

        // Loop used deliberately:
        // - preserves the offending SKU
        // - does not silently skip Optional.empty()
        // - keeps I/O in the shell instead of inside Stream.map
        for (OrderLine line : request.lines()) {
            OptionalLong possible =
                    catalog.findPrice(line.sku());

            if (possible.isEmpty()) {
                return new Rejected(
                        RejectionCode.UNKNOWN_SKU,
                        line.sku()
                );
            }

            priced.add(new PricedLine(
                    line.sku(),
                    line.quantity(),
                    possible.getAsLong()
            ));
        }

        // Classify only arithmetic overflow from the pure core.
        // Do not catch arbitrary catalog errors as UNKNOWN_SKU.
        try {
            return new Accepted(
                    calculateQuote(priced, policy)
            );
        } catch (ArithmeticException overflow) {
            return new Rejected(
                    RejectionCode.AMOUNT_OVERFLOW,
                    "Total cannot fit in long"
            );
        }
    }

    // ========================================================
    // 6. Boundary executing deliberate effects.
    // ========================================================

    public static void main(String[] args) {
        CatalogPort catalog = sku -> switch (sku) {
            case "BOOK" -> OptionalLong.of(100_000L);
            case "PEN" -> OptionalLong.of(40_000L);
            default -> OptionalLong.empty();
        };

        OrderRequest request = new OrderRequest(List.of(
                new OrderLine("BOOK", 2),
                new OrderLine("PEN", 1)
        ));

        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        QuoteDecision decision =
                resolveAndQuote(request, catalog, policy);

        if (decision instanceof Accepted accepted) {
            // Audit/notification/HTTP response belong in shell.
            System.out.println(
                    "QUOTE totalVnd=" +
                    accepted.quote().totalVnd()
            );
            // QUOTE totalVnd=260000
        } else if (decision instanceof Rejected rejected) {
            System.err.println(
                    "REJECTED " + rejected.code() +
                    ": " + rejected.detail()
            );
        }
    }
}
```

### 14.1. Why Does This Code Have Fewer “Fake Functions”?

In `calculateQuote`, `mapToLong` genuinely transforms `PricedLine` into line amounts. `reduce` genuinely sums those amounts.

In `resolveAndQuote`, the loop expresses clear domain intent: **look up each SKU and stop with a named error when a price is missing**. It does not use `map` to hide I/O and does not use `flatMap(OptionalLong::stream)` to silently discard order lines.

In `main`, `System.out.println` is an **output effect** at the boundary. Kept out of pure calculations, it can be replaced with HTTP/audit adapters without touching `calculateQuote`.

### 14.2. Why Still Use `OptionalLong`?

`OptionalLong` in `CatalogPort` has one clear meaning: **whether the SKU has a price or not**. It avoids boxing `Long` and cannot return `null` as a price.

If the catalog loses connectivity, a real implementation must report a **source failure** distinct from missing SKU. In the demo, `resolveAndQuote` intentionally does not catch broad `RuntimeException`s around lookups. A production system might return a named `Result/LookupFailure`, though you should not complicate a small example just to prove every API needs wrappers.

### 14.3. Limits That Must Be Documented

- `CatalogPort` does not guarantee all SKU prices come from a single consistent snapshot or transaction; real apps need a price-locking policy.
- The demo omits taxes, discounts, multi-currency handling, and rounding.
- `OrderRequest` copies the list; `OrderLine` holds only `String` and primitives so elements are stable values. If elements held mutable lists/arrays, deeper defensive copying would be needed.
- `Math.multiplyExact` and `Math.addExact` handle only **integer overflow**, not business validation contracts.
- If auditing must be transactional, use a DB transaction/outbox at the shell rather than treating stdout printing as durable persistence.
- A catalog implementation could still perform side effects despite returning `OptionalLong`; we do not claim `resolveAndQuote` is pure.

## 15. JUnit 5: Testing What Must Be Protected During Refactoring

When moving from multi-`map` pipelines to a core/shell split, the top priority is **never dropping errors or altering values**.

Assuming `DesignEvaluationDemo.java` is in the same package as the test file:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class DesignEvaluationDemoTest {

    private static final DesignEvaluationDemo.ShippingPolicy POLICY =
            new DesignEvaluationDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @Test
    void quoteHasExpectedAmount() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 2
                        ),
                        new DesignEvaluationDemo.OrderLine(
                                "PEN", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> switch (sku) {
                    case "BOOK" -> OptionalLong.of(100_000L);
                    case "PEN" -> OptionalLong.of(40_000L);
                    default -> OptionalLong.empty();
                };

        assertEquals(
                new DesignEvaluationDemo.Accepted(
                        new DesignEvaluationDemo.Quote(
                                240_000L,
                                20_000L,
                                260_000L
                        )
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void unknownSkuIsNotSilentlyDropped() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "MISSING", 1
                        ),
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> OptionalLong.empty();

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.UNKNOWN_SKU,
                        "MISSING"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void emptyOrderHasDistinctOutcome() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of()
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> OptionalLong.of(100L);

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.EMPTY_ORDER,
                        "Order contains no lines"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void arithmeticOverflowIsNotWrapped() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BIG", 2
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort expensive =
                sku -> OptionalLong.of(Long.MAX_VALUE);

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.AMOUNT_OVERFLOW,
                        "Total cannot fit in long"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, expensive, POLICY
                )
        );
    }

    @Test
    void infrastructureFailureIsNotUnknownSku() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort failing =
                sku -> {
                    throw new IllegalStateException(
                            "Catalog unavailable"
                    );
                };

        assertThrows(
                IllegalStateException.class,
                () -> DesignEvaluationDemo.resolveAndQuote(
                        request, failing, POLICY
                )
        );
    }

    @Test
    void pureCoreCannotMutateTheCallerList() {
        var source = new java.util.ArrayList<>(
                List.of(
                        new DesignEvaluationDemo.PricedLine(
                                "BOOK", 2, 100_000L
                        )
                )
        );

        var before = List.copyOf(source);

        var first = DesignEvaluationDemo.calculateQuote(
                source, POLICY
        );

        var second = DesignEvaluationDemo.calculateQuote(
                source, POLICY
        );

        assertEquals(before, source);
        assertEquals(first, second);
        assertEquals(220_000L, first.totalVnd());
    }

    @Test
    void exactShippingThresholdIsIncluded() {
        var lines = List.of(
                new DesignEvaluationDemo.PricedLine(
                        "BOOK", 3, 100_000L
                )
        );

        assertEquals(
                0L,
                DesignEvaluationDemo.calculateQuote(
                        lines, POLICY
                ).shippingFeeVnd()
        );
    }
}
```

### 15.1. What These Tests Prove and What They Do Not

**Verified:**

- Quote totals for known inputs.
- Missing SKUs are not dropped by `flatMap`.
- Empty cart yields a distinct outcome from missing SKU.
- Overflow is classified rather than returning wrapped numbers.
- Catalog failures are not disguised as “not found”.
- Calculation can be repeated on identical data.
- Free-shipping boundary uses `>=`.

**Not fully proven:**

- Real catalog timeouts, retries, or transactions.
- Durable production logging or exit codes in `main`.
- That side effects will not be added in future edits.
- Thread-safe orchestration across concurrent requests in every environment.

Hence code reviews for dependencies, adapter integration tests, and operational checks remain necessary.

## 16. Testing Eager vs. Lazy Fallback Evaluation in `Optional`

A unit test clearly exposes the difference between `orElse` and `orElseGet`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class OptionalFallbackTest {

    @Test
    void orElseEvaluatesFallbackEvenWhenPresent() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("KNOWN").orElse(
                expensiveFallback(calls)
        );

        assertEquals("KNOWN", value);
        assertEquals(1, calls.get());
    }

    @Test
    void orElseGetDoesNotInvokeSupplierWhenPresent() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("KNOWN").orElseGet(
                () -> expensiveFallback(calls)
        );

        assertEquals("KNOWN", value);
        assertEquals(0, calls.get());
    }

    @Test
    void orElseGetInvokesSupplierForEmpty() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.<String>empty().orElseGet(
                () -> expensiveFallback(calls)
        );

        assertEquals("FALLBACK", value);
        assertEquals(1, calls.get());
    }

    private static String expensiveFallback(
            AtomicInteger calls
    ) {
        calls.incrementAndGet();
        return "FALLBACK";
    }
}
```

This tests **API semantics**, not a recommendation to put side effects into every supplier. The goal is knowing **when** a fallback executes, especially when it is expensive or performs I/O.

## 17. Evaluating Across Four Axes Instead of Counting Lambdas

A code review can use four axes:

| Axis | Question | Positive sign |
| --- | --- | --- |
| **Value semantics** | Do mappers actually transform inputs to outputs? | Named transformations, clear types and invariants |
| **Effects and ownership** | Where do I/O, mutation, and logging happen? | Effects sit at boundaries with explicit error/order rules |
| **Error fidelity** | Are missing, invalid, and failure states merged? | Required error branches remain distinct |
| **Traceability** | Can outcomes be explained and debugged easily? | Named domain steps, not vague wrapper chains |

Do not turn this table into “fewer lambdas earns more points”. A pure data-processing stream with several `map` calls can be excellent. A long loop mixing network calls, mutation, and arithmetic can also be hard to follow.

### 17.1. Useful Questions for Pull Requests

- Which steps in the pipeline are **pure transformations**?
- Do any callbacks mutate shared state?
- If the terminal changes from `toList` to `count`, would the app lose an essential effect?
- If the source runs in parallel, do output values remain valid?
- What does `Optional` empty represent here?
- Are any errors coerced into empty or defaults without reason?
- What value or contract does each `map` step add?
- If refactored with `flatMap`, are positions, groupings, or reasons lost?
- Do method names communicate **potential absence**, **errors**, and **execution timing**?
- Do edge cases and infrastructure failures have regression tests?

## 18. Side Example: Stateful Filter Producing Wrong Results

A predicate counting seen elements:

```java
AtomicInteger position = new AtomicInteger();

List<Integer> selected = values.parallelStream()
        .filter(value -> position.incrementAndGet() <= 3)
        .toList();
```

The result **does not reliably represent “the first three elements of the source”**: callback order in a parallel stream differs from encounter order, so the counter tracks arbitrary execution order.

When the requirement is **the first three elements in encounter order**:

```java
List<Integer> selected = values.stream()
        .limit(3)
        .toList();
```

On ordered sources, `limit(3)` expresses the required semantics directly. On parallel ordered streams, `limit` still must honor encounter order, which can cost more; measure if performance matters.

If the requirement were “pick three random elements”, that is a different problem with explicit random/seed policies — never simulated via a counter inside a parallel predicate.

## 19. Side Example: Identity Mappers and Null Sources

Suppose:

```java
List<String> output = input.stream()
        .map(java.util.function.Function.identity())
        .toList();
```

If you only want an unmodifiable list from the source, `List.copyOf(input)` is more direct, yet watch **null differences**:

- `Stream.toList()` can produce an unmodifiable list containing `null` if the stream yields nulls.
- `List.copyOf(input)` **forbids null elements** and throws `NullPointerException` if any exist.

Therefore, **never swap two expressions merely because they look similar**. Every refactor must preserve data domains and null policies.

When inputs are guaranteed non-null with appropriate ownership, `List.copyOf` is a clean snapshot choice. If `null` has domain meaning, model it explicitly rather than letting nulls slip through pipelines.

### 19.1. Identity Mappers Do Not Deep-Copy Elements

`toList()` and `List.copyOf` operate only at the container level; if elements are mutable objects, external code can still mutate element contents through aliases. **An unmodifiable list does not make mutable elements immutable.**

## 20. When `Optional` Should Not Be Replaced by Exceptions

In some APIs, “not found” is a normal result:

```java
Optional<UserPreference> findPreference(
        String userId
);
```

If the user has not configured preferences yet, returning empty is clear and idiomatic. Do not blindly change it to `orElseThrow` and force every caller to catch exceptions.

Conversely:

```java
UserPreference requirePreference(
        String userId
);
```

expresses “must exist” and may throw a named exception or return a typed error result. That distinction belongs in **the method's contract**, not syntactic taste.

### 20.1. When Does `Optional<List<T>>` Have Value?

Suppose a response has three states:

1. Report not yet loaded.
2. Loaded with zero rows.
3. Loaded with rows.

`Optional<List<T>>` can distinguish **no response yet** from **empty response**. Yet if the app also distinguishes **loading**, **failed**, and **no data**, a named domain state type (`Loading`, `Failed`, `Ready`) is usually easier to read.

Whether `Optional` fits depends on **how many states truly need distinguishing**, not how short the type signature looks.

## 21. Workflow for Refactoring Smelly Designs

A practical workflow:

### Step 1 — Record the Current Contract

Build a case table:

| Input / state | Required behavior to preserve |
| --- | --- |
| All SKUs present, valid prices | Correct quote |
| Missing SKU | Reject naming the missing SKU |
| Catalog error | Report infrastructure failure, never fake empty |
| Amount overflow | Report arithmetic error |
| Empty order | Report distinct state |
| Auditing | Record only per documented policy |
| Ordering required | Preserve encounter order or business order |
| Mutable input | Capture snapshot at boundary |

Without this table, a new `flatMap` or loop can change behavior unnoticed by basic tests.

### Step 2 — Flag Effectful Callbacks

Search for:

```text
logger / System.out
repository.save / HTTP
Clock.now / Math.random
AtomicInteger / shared mutable list
mutable cache state
Files / JDBC / transactions
```

Not every API must be removed. Simply locate **where effects live**, who owns them, and whether ordering/error rules apply.

### Step 3 — Separate Real Mappers from Fake Mappers

Tag each step:

```text
map(String::strip)                 → data transformation
map(x -> x)                        → identity/pass-through
map(x -> { audit(x); return x; })  → side effect disguised as map
flatMap(Optional::stream)          → drops missing positions
map(x -> Optional.of(x))           → adds Optional layer
```

Then ask whether each operation preserves or alters data **per contract**.

### Step 4 — Choose Result Types That Preserve Enough Information

- `Optional<T>` when only presence/absence matters.
- Empty `List<T>` when “zero items” is a normal outcome.
- Sealed result or well-defined `Result<T,E>` when multiple error branches exist.
- `CompletableFuture<T>` when results are genuinely asynchronous with clear ownership.
- Named domain types when nested layers make states hard to distinguish.

**Never** coerce every failure to empty or null just to shorten signatures.

### Step 5 — Separate the Functional Core from the Imperative Shell

- Adapters read data, query catalogs, log, and manage resources.
- Pure core receives immutable values and returns value outcomes.
- Use cases wire steps, classify errors, and control when effects occur.

### Step 6 — Refactor Incrementally Under Guarding Tests

Write tests for success, missing items, infrastructure failures, overflow, empty orders, and boundaries. If moving from sequential to parallel Streams, check ordering and non-interference. When shifting audit timing, add corresponding transaction/outbox tests.

### Step 7 — Evaluate After Refactoring

The question is not “how many lines did we delete?” but:

- Can readers pinpoint where data is transformed?
- Can they pinpoint where I/O happens?
- Which error comes from which source?
- Can regression tests be built from values alone?
- Must readers jump through meaningless lambdas/wrappers just to understand one price calculation?

If these answers improve while behavior stays intact, the refactor succeeded.

## 22. When Should Abstractions Be Kept?

There is no rule “ban all wrappers”.

### 22.1. `Optional` with a Clear Contract

`Optional<Customer>` is sensible when a customer may not exist and no distinct error cause needs reporting.

### 22.2. Sealed Results with Multiple Business Branches

A `QuoteDecision` distinguishing `Accepted` and `Rejected(UNKNOWN_SKU)` is longer than `Optional<Quote>`, yet preserves information users and operations need.

### 22.3. Higher-Order Functions Reusing Real Rules

Passing `Predicate<Order>` into a shared filter is helpful when policies vary by context, provided predicates stay stateless when pipelines require stateless/parallel safety.

### 22.4. Clearly Named Effectful Methods

`NotificationGateway.send` in the shell is completely appropriate. The problem was only using `map` to disguise that sending could fail or be skipped.

### 22.5. Generic `Result` Can Pay Off

In codebases with many workflows sharing `Success/Error` patterns, `Result<T,E>` reduces duplication. Since **JDK 17 lacks a standard generic `Result`**, define it cleanly or use a library with explicit error semantics.

### 22.6. Immutable Domain Types Are Not Unnecessary Wrappers

`NonBlankSku`, `MoneyVnd`, or `ValidatedOrder` enforce invariants and prevent swapping parameters; they are often worth more than bare `String` or `long` in rule-rich domains.

## 23. Final Review Checklist

- [ ] Every lambda in the pipeline has a **clear role**: transform, filter, reduce, or effect.
- [ ] No I/O, database writes, or shared state updates are hidden inside `map`/`peek` out of convenience.
- [ ] Code never relies on invocation counts or execution order of intermediate Stream callbacks.
- [ ] `parallelStream` is never paired with external mutation or counter-dependent predicates.
- [ ] Identity or pass-through `map` steps exist for a real reason, not merely to stretch pipelines.
- [ ] `Optional.empty()` represents **defined absence only**, not arbitrary errors.
- [ ] `orElse` vs. `orElseGet` matches fallback cost and execution timing.
- [ ] `isPresent/get` does not leave empty cases unhandled; uses clear branching or `orElseThrow` per contract.
- [ ] Nested `Optional`, `List/Optional`, and `Future` are kept or flattened consciously based on **information loss**.
- [ ] Never swap `map` for `flatMap` just to reduce parentheses.
- [ ] Error results carry actionable names/codes/branches.
- [ ] Adapters and pure core have clear boundaries with stable input/output values.
- [ ] `Record`/`List`/`Map` do not leak mutable aliases that alter outcomes.
- [ ] Tests cover success, missing, invalid, infrastructure failure, overflow, and boundaries.
- [ ] Refactoring does not drop mandatory effects or silently alter transaction/ordering guarantees.
- [ ] Method names clearly state whether they compute values or execute effects.
- [ ] Newcomers can locate error sources without tracing through meaningless wrappers.

A checklist is a **review prompt**, not a punitive scorecard. Good designs can use plenty of lambdas or `Optional`s; what matters is **clear contracts, local reasoning, and accurate effect handling**.

## 24. Common Misconceptions

**“Writing a lambda makes it automatically pure.”** No. Lambdas can perform I/O, mutate state, or read the clock.

**“All `map` calls run immediately.”** No. `Optional.map` runs eagerly when present, whereas intermediate `Stream.map` is lazy.

**“Having a terminal operation guarantees every mapper runs once.”** No. Short-circuiting and optimizations like `count()` can skip callbacks.

**“`peek` is a proper place to send emails.”** No. It provides no guarantee that mandatory business side effects execute completely.

**“`AtomicInteger` makes a mapper pure.”** No. It only makes increments atomic; side effects remain.

**“`parallelStream` preserves action order in `forEach`.”** No. `forEachOrdered` applies to terminal action order, not intermediate callback order or async completion order.

**“`map<T,T>` is fake because the type didn't change.”** False. Normalizing data within the same type can be a vital transformation.

**“`map(x -> x)` is always wrong.”** No. Useful in identity law tests or generic composition, though usually redundant in business pipelines.

**“`flatMap(Optional::stream)` always cleans up data.”** No. It discards absent positions; in quoting, that can drop SKUs.

**“`Optional.empty()` always means the query succeeded with no rows.”** Only if defined by contract. Never use it to hide infrastructure errors.

**“Using `Optional` for every field is the best way to avoid null.”** No. Consider patch semantics, serialization, invariants, and domain states.

**“`orElse` evaluates the default only when empty.”** No. Arguments evaluate eagerly before the call; `orElseGet` defers via a supplier.

**“`isPresent/get` is always an anti-pattern.”** Not strictly. Explicit branches can be clear, though unchecked `get()` risks vague exceptions.

**“Optional can never wrap a collection.”** Not banned; ask whether absent list vs. empty list must be distinguished.

**“Nested `Optional` should always be flattened.”** Not when two independent absences exist, though named domain types may read better.

**“Replacing every `Stream` with a loop is more functional.”** No. Choose whichever representation preserves contracts most clearly.

**“A pure core makes all I/O errors disappear.”** No. I/O still lives in the shell/adapters and needs dedicated tests.

**“Refactoring to fewer lines means success.”** Not if it alters error semantics, drops SKUs, or omits required effects.

## 25. Practice Exercises

### Exercise 1 — Spot Side Effects in Lambdas

Given:

```java
AtomicInteger count = new AtomicInteger();

List<Integer> output = values.stream()
        .map(value -> {
            count.incrementAndGet();
            return value * 2;
        })
        .toList();
```

Identify what is the value transformation and what is the effect. Rewrite so the mapper is pure and result count is derived from `output`. When is output count **not** equal to the number of executed callbacks?

### Exercise 2 — `count` and Skipped Callbacks

Explain why:

```java
List.of("A", "B", "C").stream()
        .peek(System.out::println)
        .count();
```

can return `3` without printing anything. Propose where auditing belongs when business rules require recording all three items.

### Exercise 3 — Race Condition with `ArrayList`

A parallel stream calls `sharedList.add` inside `forEach`. Identify two risks: lost/corrupted data and nondeterministic order. Rewrite using `map(...).toList()` to produce an unmodifiable encounter-ordered result when the source is a `List`.

### Exercise 4 — Stateful Predicate

A predicate selects “the first three elements” via `AtomicInteger.incrementAndGet() <= 3`. Why does it fail in parallel? Rewrite using `limit(3)` on an ordered source and state the prerequisites.

### Exercise 5 — Fake `map` Chain

Given:

```java
items.stream()
        .map(x -> x)
        .map(x -> { logger.info("{}", x); return x; })
        .map(x -> { repository.save(x); return x; })
        .toList();
```

Classify each `map`, state the risk if the terminal changes to `count()`, and propose a core/shell design with explicit transactions or error handling.

### Exercise 6 — `Optional` and Multiple Failure Types

A `lookupProduct` function returns empty for nonexistent SKUs, timeouts, and permission errors. Design a new result type distinguishing all three. Explain what goes wrong if pricing silently skips empty SKUs.

### Exercise 7 — `orElse` vs. `orElseGet`

Given:

```java
String name = Optional.of("KNOWN")
        .orElse(expensiveFallback());
```

When is `expensiveFallback` called? Switch to `orElseGet` and write a test using `AtomicInteger` to observe the difference. Why does that change not make an I/O-performing fallback pure?

### Exercise 8 — `map` or `flatMap`?

`findName(String id)` returns `Optional<String>`. Given `Optional<String> id`, determine the types of:

```java
id.map(this::findName)
id.flatMap(this::findName)
```

Give one scenario genuinely needing all three states of a nested `Optional`, then propose a sealed interface naming each state.

### Exercise 9 — `List/Optional` and Lost Positions

A batch lookup for three IDs must return results aligned to all three positions. If `List<Optional<Customer>>` is flattened into `List<Customer>`, what data is lost? Propose `LookupItem(requestedId, Optional<Customer>)` or another named domain type.

### Exercise 10 — Testing Missing vs. Failure

Write tests for `DesignEvaluationDemo.resolveAndQuote` covering:

- All SKUs present.
- Missing SKU.
- Catalog throwing `IllegalStateException`.
- Empty order.
- Overflow multiplying price and quantity.

Explain why a test checking only total amounts fails to catch a “drop missing SKU” bug.

### Exercise 11 — Shipping Threshold Boundary

With `ShippingPolicy(300_000, 20_000)`, test subtotals `299_999`, `300_000`, and `300_001`. If code uses `>` instead of `>=`, which case catches the bug? Why can a pure function still be wrong per business rules?

### Exercise 12 — Choosing `Optional` vs. `List`

A report API has states “not yet run”, “ran with zero transactions”, and “ran with transactions”. Compare `Optional<List<Transaction>>` with a three-branch sealed type. If a failed state is added, how should the model evolve?

### Exercise 13 — Reviewing a Higher-Order Helper

A helper accepts `Function<T,T>`, invokes the callback, and returns the original value unchanged, used in one place solely to log. Does it actually reduce duplication? Rename/restructure the API to make the effect explicit without building an unneeded generic framework.

### Exercise 14 — Arithmetic vs. Error Contracts

A pipeline computes `price * quantity` in `long`, then returns `Optional.empty()` on exception. Why is masking overflow as “no price” wrong? Propose an explicit error path such as `AMOUNT_OVERFLOW` and where to catch the exception.

### Exercise 15 — Refactoring Without Altering Effect Order

A system currently persists each order immediately after quoting it. A refactor builds `List<Quote>` first and persists afterward. If quoting the third order fails, how might external state differ between the two designs? What transaction/outbox policies are needed before calling the refactor equivalent?

### Exercise 16 — Comparing Two `map`s with Different Timing

Write tests for `Optional.of(1).map(...)` and `Stream.of(1).map(...)` using an `AtomicInteger` counter. Verify when callbacks run. Explain why observing one terminal operation cannot prove a Stream callback **always** runs completely.

### Exercise 17 — Justifying Keeping a Wrapper

Pick one of `Optional<Quote>`, `Result<Quote,QuoteError>`, or `CompletableFuture<Quote>`. Write three sentences explaining **what information** the wrapper carries and what would be lost if removed. Do not assume `Result` exists in the JDK.

### Exercise 18 — Mini Code Review

A teammate proposes:

```java
return source.parallelStream()
        .map(this::lookupPrice)
        .map(this::logPrice)
        .flatMap(Optional::stream)
        .reduce(0L, Long::sum);
```

Draft a short review covering:

1. **Unverified assumptions** about `lookupPrice` and `logPrice`.
2. Risk of losing SKUs during flattening.
3. Preconditions for valid parallel reduction.
4. How to place lookup errors, pricing, and logging at proper boundaries.
5. Regression tests needed before refactoring.

### Self-Check Question

**Does a pipeline using `map`, `flatMap`, and `Optional` with zero loops automatically follow good functional programming?**

**No.** Syntax only shows how APIs are called. Good design requires callbacks with clear contracts, side-effect-free value transformations, proper handling of absence, no masked errors, and preserved information across composition. A shell loop paired with a named pure core function is often easier to evaluate than a `map` chain hiding side effects.

## 26. Summary

When evaluating functional-style designs, **do not award points for having more lambdas or fewer loops**. Inspect substance:

1. **Are lambdas transforming data or hiding I/O and mutation?** `map` and `filter` require non-interfering callbacks; business effects need explicit boundaries.
2. **Do `map` chains add real value or drag readers through identity and logging noise?** Keep meaningful transformations, drop redundant layers, and preserve transaction semantics when separating effects.
3. **Does `Optional` express legitimate absence or swallow errors?** Use `map`/`flatMap` properly, understand `orElse` vs. `orElseGet`, and name domain states whenever `empty` cannot carry enough information.

A refactor adds value when **results are more accurate or easier to prove**, **error causes stay intact**, **side effects live where they belong**, and **tests guard behavior before and after**. The goal of functional programming in Java is not avoiding every imperative API, but **clarifying value flows, data contracts, and effect boundaries so software becomes easier to understand, reuse, and trust**.
