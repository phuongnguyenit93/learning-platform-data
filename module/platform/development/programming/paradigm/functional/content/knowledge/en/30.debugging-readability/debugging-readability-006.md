# Identifying Over-Abstraction, Nested Wrappers, and Vague Naming

Functional programming encourages **small functions**, **composition**, **context-bearing data types**, and **higher-order functions**. These are valuable tools for keeping logic easy to reason about. Applied mechanically, however, they can produce a codebase where readers must jump across dozens of functions, unwrap layers of `Optional`/`Result`/`Future`, and guess the meaning of names like `process`, `handle`, `apply`, or `data` just to understand a simple rule.

**Over-abstraction** does not mean “having many layers is automatically wrong”. The problem arises when **the cost of understanding, debugging, and changing code exceeds the value the abstraction provides**. One wrapper can be vital if it distinguishes failure from absence; another wrapper merely forwards a call without adding its own contract. A short function name can be clear inside a mathematical expression, yet ambiguous across multiple business layers.

This lesson belongs to the **Debugging and Readability** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We continue applying **pure functions**, **immutable data**, **function composition**, **lazy evaluation**, and Functor/Monad-style contexts, evaluating them from the perspective of **someone who has to read stack traces, change business policies, and track down a real bug**.

Examples use **Java 17** and standard JDK APIs. Some snippets are sketches for design discussion; examples labeled “standalone runnable” include all required types.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize **abstractions that add no value**: pure forwarding layers, premature generalization, pipelines requiring excessive method hopping, and callbacks that obscure behavior.
- Distinguish **meaningful wrappers** from **redundant wrappers**; specifically understand `Optional<Optional<T>>`, `Stream<Stream<T>>`, and `CompletableFuture<CompletableFuture<T>>`.
- Explain why `CompletableFuture<Result<Optional<T>>>` can be a **valid model**, rather than automatically a bad design smell.
- Choose `map` vs. `flatMap`/`thenCompose` based on **the mapper's return type**, not on “functional” intuition.
- Name functions, variables, and types to express **inputs, outputs, absence reasons, and effects**.
- Separate **pure logic** from **I/O orchestration**, reducing breakpoint locations and guessed contexts.
- Refactor an unreadable pipeline into named business-domain steps while preserving error distinctions, ordering, timeouts, and side effects.
- Build tests protecting semantics before removing abstractions; evaluate whether a refactor genuinely improved readability.

## 2. Core Principle: Every Abstraction Must Answer a Question

A good abstraction usually helps answer at least one concrete question:

- **Which business concept is represented?** E.g., `ValidatedOrder`, `ShippingPolicy`.
- **Which variation is hidden?** E.g., `PriceCatalog` might use a JDBC or REST adapter.
- **Which invariant is protected?** E.g., a `record` enforcing positive quantity.
- **Which effect or context is made explicit?** E.g., `Optional<T>` for possible absence, `CompletableFuture<T>` for asynchronous completion.
- **Which real duplication is eliminated?** E.g., a shared tax calculation function with clear rules.

If a layer merely converts `A` to `B` and `B` immediately back to `A`, hides no variation, enforces no invariant, and names no new meaning, it is likely **adding distance between the reader and actual behavior**.

### 2.1. Example of an intermediate layer adding no meaning

```java
interface Calculator {
    long calculate(long value);
}

final class CalculatorWrapper {
    private final Calculator calculator;

    CalculatorWrapper(Calculator calculator) {
        this.calculator = calculator;
    }

    long process(long input) {
        return calculator.calculate(input);
    }
}
```

This is not inherently wrong: `CalculatorWrapper` could become an adapter for timing, access checks, or error handling at a valid boundary. Yet **in its current form**, `process` only forwards the call, the name states no new rule, and it forces readers to open an extra class to see what happens.

If there is only one implementation and one use case, calling a meaningful domain function directly can work:

```java
static long discountedAmount(long amountVnd, int percent) {
    // Specific rules are defined in the domain.
    return Math.subtractExact(
            amountVnd,
            Math.multiplyExact(amountVnd, percent) / 100L
    );
}
```

That function still needs `amountVnd >= 0` and `0 <= percent <= 100` contracts at the boundary; the point is illustrating **direct meaningful names and calculations**, not proposing replacing every architecture with static methods.

## 3. Three Warning-Sign Categories

| Warning category | Common symptoms | Diagnostic question |
| --- | --- | --- |
| **Over-abstraction** | Forwarding `Handler`/`Processor`/`Executor` layers, generics for one case | Would removing a layer lose any real contract? |
| **Nested wrappers** | Hard-to-read `Optional<Optional<T>>`, `Future<Future<T>>`, `List<Optional<T>>` | What does each wrapper represent? Are two distinct meanings carried? |
| **Vague naming** | `f`, `data`, `ctx`, `process`, `transform`, `result2` | Can a newcomer guess the work and errors from the signature? |

Do not use class count or `<...>` nesting depth as an **absolute metric**. An integration workflow may need three separate context layers because there are **three independent possibilities**: asynchrony, business failure, and not found. What matters is whether they are **explained and handled in the right places**.

A quick litmus test:

> If we remove this abstraction, do we lose information, invariants, real substitutability, or effect ownership?

If **no**, that layer is a candidate for simplification. If **yes**, improve naming or presentation instead of deleting blindly.

## 4. Unreadability Is a Real Cost

Look at the same rule in two forms:

```java
// Sketch using application-defined types.
return payload.stream()
        .map(this::f)
        .flatMap(this::g)
        .filter(this::p)
        .map(this::h)
        .findFirst()
        .map(this::j)
        .orElse(defaultValue());
```

For someone unfamiliar with those private methods, explaining one failure requires reading at least six places. `f`, `g`, `p`, and `h` fail to tell:

- Which step **filters** data by business rule?
- Which step can produce **multiple elements**?
- Which step **can fail**?
- Which step performs **I/O**?
- Why take only **the first element**?
- Is `defaultValue()` expensive or side-effecting?

A pipeline can be short in line count yet **long in reading journey**. Fewer lines do not automatically equal high readability.

A clearer version can use intermediate variables:

```java
// Sketch with application-defined domain types.
List<Line> validLines = rejectInvalidLines(payload);
List<PricedLine> pricedLines = priceLines(validLines, catalog);
Optional<PricedLine> highestPriority =
        firstEligibleLine(pricedLines, eligibilityPolicy);
```

This snippet is not standalone runnable; its value is showing **task-oriented naming** instead of forcing readers to infer meaning from `map` and `flatMap` operators.

Still, balance is required: if `rejectInvalidLines` **silently drops** invalid rows instead of reporting errors, the name becomes misleading. Names must match the **actual contract**, not just sound nice.

## 5. What Are Wrappers and What Does Each Layer Mean?

In Java, several types represent context around data:

| Type | Primary meaning | Question to ask when seeing it |
| --- | --- | --- |
| `Optional<T>` | Presence or absence of a single `T` | Why could the data be absent? |
| `List<T>` | Finite ordered collection of elements | Do ordering and duplicates matter? |
| `Stream<T>` | Element traversal pipeline, potentially lazy and single-use | When is data consumed and when are resources closed? |
| `CompletableFuture<T>` | Value completing later, succeeding or failing | Who owns task, timeout, cancel, and executor? |
| `Supplier<T>` | Computation providing `T` when invoked | Does it recompute, read state, or have side effects? |
| `Result<T,E>` / `Either<E,T>` | Value or failure modeled as data | Which failures are expected, and where are errors mapped? |
| `Map<K,V>` | Key–value mapping | What do duplicate keys, nulls, or ordering mean? |

`Result`/`Either` **are not standard built-in generic types in JDK 17**; when using them, obtain them from a library or define your own. Never write examples pretending `java.util.Result` exists.

Each wrapper is only useful if readers know its **semantics**. Reading a signature like:

```java
CompletableFuture<Optional<Customer>>
```

translates to: “an asynchronous lookup returning a customer; on normal completion the customer may be absent, whereas abnormal failures travel via exceptional completion”.

That is a valid model. Never strip `Optional` just to shorten the type if the business must distinguish **not found** from **query failure**.

## 6. `Optional<Optional<T>>`: Redundant or Meaningful?

Suppose:

```java
Optional<String> source = Optional.of(" C01 ");

Optional<Optional<String>> nested =
        source.map(code -> lookupCustomerName(code.strip()));
```

This sketch assumes `lookupCustomerName(String)` returns `Optional<String>`. Because `map` wraps the **mapper's result** in an Optional, we get `Optional<Optional<String>>`.

If you genuinely want **only one level of presence/absence**, use `flatMap`:

```java
Optional<String> name = source.flatMap(
        code -> lookupCustomerName(code.strip())
);
```

### 6.1. Choose `map` or `flatMap` by function type

```text
map:     (T → U)             + Optional<T> → Optional<U>

flatMap: (T → Optional<U>)   + Optional<T> → Optional<U>
```

When the lambda returns `Optional<U>`, `map` adds a second layer; `flatMap` collapses one layer per the **type's contract**.

Do not turn this into “every `Optional<Optional<T>>` must be deleted”. Sometimes three distinct states exist:

```text
Optional.empty()
    → no configuration record exists

Optional.of(Optional.empty())
    → record exists, yet no value is configured

Optional.of(Optional.of("vi"))
    → record exists with language "vi"
```

While two Optionals can represent three states, this is **usually a sign to define a clearer named domain type**, such as:

```java
sealed interface LanguageSetting
        permits NotConfigured, ConfiguredEmpty, ConfiguredValue {}

record NotConfigured() implements LanguageSetting {}

record ConfiguredEmpty() implements LanguageSetting {}

record ConfiguredValue(String language) implements LanguageSetting {
    ConfiguredValue {
        java.util.Objects.requireNonNull(language);
    }
}
```

Readers no longer have to remember “what does outer Optional empty mean vs. inner Optional empty”. The domain type names state directly.

### 6.2. Do not erase valuable distinctions

A pipeline may rely on:

```text
not configured ≠ configured but blank
```

Collapsing everything into one `Optional<String>` **loses information**. Before flattening, verify what must be preserved.

The right review question is not “why are there two Optionals?” but:

> Do the two layers of absence represent two distinct business causes? If yes, which data type expresses those causes most clearly?

## 7. `List<Optional<T>>` and `Optional<List<T>>` Are Different

These two types are **not equivalent**:

```java
List<Optional<Customer>>
Optional<List<Customer>>
```

With `List<Optional<Customer>>`, each position holds an individual lookup result. This matters when the system needs to preserve **positional alignment with original requests**:

```text
Input IDs:          [C1, C2, C3]
Results by ID:      [Some(A), None, Some(B)]
```

If you write:

```java
List<Customer> found = results.stream()
        .flatMap(Optional::stream)
        .toList();
```

you **discard the missing positions**. Whether that is acceptable depends on the business. If callers need to know **C2 was missing**, flattening here breaks positional mapping.

Conversely, `Optional<List<Customer>>` distinguishes:

- **No list was provided**.
- **A list exists, and it is empty**.
- **A list exists containing customers**.

If data always has a list and there is no separate meaning for “no list”, an empty `List<Customer>` usually suffices. But if “not yet loaded” differs from “loaded and empty”, an explicit domain state may be needed.

### 7.1. Preserve correlation instead of bare values

When a batch lookup must account for every ID, the following type is easier to debug than a positional list of Optionals:

```java
record LookupItem(
        String requestedId,
        Optional<String> customerName
) {}
```

If multiple error causes such as access denied or query failure must also be separated, choose a richer domain outcome type than Optional.

Carrying `requestedId` preserves provenance inside the data itself, avoiding fragile positional coupling between two separate lists.

## 8. `Stream<Stream<T>>` and the Risk of Tangled Pipelines

With grouped data:

```java
List<List<Integer>> groups = List.of(
        List.of(1, 2),
        List.of(3, 4)
);
```

Using `map`:

```java
Stream<Stream<Integer>> nested =
        groups.stream().map(List::stream);
```

When the goal is merging all elements into one pipeline, `flatMap` fits:

```java
List<Integer> all = groups.stream()
        .flatMap(List::stream)
        .toList();

System.out.println(all); // [1, 2, 3, 4]
```

Yet you may **need to preserve group boundaries** when each group represents an order, a page, or a business unit. Flattening erases boundaries between groups.

### 8.1. Streams also carry execution-timing semantics

In ordinary Java, a `Stream`:

- Has lazy intermediate operations like `map`/`filter`.
- Can be consumed only once by a terminal operation.
- Does not auto-close resource-backed sources after `toList()`.
- May optimize pipelines by skipping callbacks when the contracted result does not require them.

Thus a method named `loadAndTransform` that actually **returns a `Stream`** can mislead readers: it has not necessarily “loaded” anything when the method returns.

Example:

```java
Stream<String> normalized = values.stream()
        .map(String::strip);

// No terminal operation yet; map has not necessarily executed.
List<String> materialized = normalized.toList();
```

If the source is `Files.lines(path)`, the creator must manage resource closing, e.g., via `try-with-resources`. Never wrap a Stream across multiple layers until nobody knows **who owns closing it**.

### 8.2. Avoid using `peek` as a guaranteed debugging patch

`peek` helps observe some pipelines during development, yet never rely on `peek` callbacks for business logic or to guarantee every element was logged:

```java
long count = List.of("A", "B", "C").stream()
        .peek(System.out::println)
        .count();
```

For a sized source, `count()` can compute the answer without traversing elements; **`peek` is not guaranteed to run** in every case. Consequently, intermediate variables, unit tests on mapper functions, or instrumentation at terminal boundaries are often more reliable for tracing logic.

## 9. `CompletableFuture<CompletableFuture<T>>` and `thenCompose`

With an operation returning a future:

```java
CompletableFuture<String> id =
        CompletableFuture.completedFuture("C1");

CompletableFuture<CompletableFuture<String>> nested =
        id.thenApply(customerId -> fetchNameAsync(customerId));
```

`fetchNameAsync` is a hypothetical API returning `CompletableFuture<String>`. `thenApply` wraps the mapper's return type, producing a nested future.

When you want a single future completing with the name:

```java
CompletableFuture<String> name =
        id.thenCompose(customerId -> fetchNameAsync(customerId));
```

`thenCompose` expresses sequential composition of two dependent async steps, analogous to `flatMap`'s flattening role.

**Yet type flattening does not solve lifecycle management.** Still clarify:

- Did the future complete normally or exceptionally?
- Are there per-step timeouts or an overall deadline?
- Does canceling the outer future actually cancel the underlying HTTP request or background task?
- Is there a shared executor or resource needing explicit ownership?

Java's `CompletableFuture.cancel(true)` **does not guarantee interrupting a running supplier**; the `mayInterruptIfRunning` parameter does not control execution in this implementation. A refactor altering future structure must preserve error, timeout, and cancellation contracts—not merely shorten the signature.

### 9.1. Do not disguise errors as absence

A convenient yet lossy pattern:

```java
CompletableFuture<Optional<Customer>> result =
        fetchCustomerAsync(id)
                .thenApply(Optional::ofNullable)
                .exceptionally(error -> Optional.empty());
```

This sketch uses application-defined `fetchCustomerAsync`, `id`, and `Customer`. Turning every error (timeout, network failure, parse error, bug) into `Optional.empty()` prevents callers from distinguishing **not found** from **broken system**.

This substitution is valid only if **the business contract explicitly states every such failure means absence**—rare for critical data. Normally, unexpected failures continue propagating while not-found outcomes are modeled separately.

## 10. Multiple Context Layers Are Sometimes Completely Reasonable

Consider a hypothetical type:

```java
CompletableFuture<Result<Optional<Customer>, LookupFailure>>
```

It can represent three independent dimensions:

1. **CompletableFuture:** When is the outcome ready?
2. **Result:** Did the lookup succeed business-wise or fail with an expected error?
3. **Optional:** If lookup succeeded, does a customer exist or not?

```text
Async completion
    └── Business result
          ├── Failure(error)
          └── Success(value)
                ├── None
                └── Some(customer)
```

When all three states are genuinely necessary, dropping a layer either mixes errors into “not found” or makes the API artificially synchronous.

Yet complex types can signal a need for **a named domain outcome type**:

```java
sealed interface CustomerLookup
        permits CustomerFound, CustomerMissing, LookupRejected {}

record CustomerFound(Customer value) implements CustomerLookup {}

record CustomerMissing(String id) implements CustomerLookup {}

record LookupRejected(String reason) implements CustomerLookup {}
```

This illustration uses an application-defined `Customer` type. The API can then return:

```java
CompletableFuture<CustomerLookup>
```

Both representations express the same set of states, yet **a domain type gives each branch a readable name** if teams consistently handle all three states together.

### 10.1. Trade-offs of domain types

Advantages:

- Names `CustomerMissing` and `LookupRejected` are self-explanatory.
- Tests assert named states instead of unwrapping multiple layers.
- Diagnostic metadata like requested ID, error codes, or safe details can be attached directly.

Trade-offs:

- Increases the number of types to define and maintain.
- If a use case has only one call site and existing generic wrappers are already clear, an extra sealed hierarchy may not pay off.
- Never store a `Throwable` containing sensitive info in user-facing DTOs.

**Principle:** Use generic types when the **context is truly generic**; use domain types when **states carry specific business meanings and names**.

## 11. “Stacking Wrappers” Differs from “Stacking Responsibilities”

Two methods can both return `Optional<T>` yet hold clean, distinct responsibilities:

```java
Optional<Customer> findById(String id);   // lookup adapter
Optional<String> displayName(Customer c); // display-name rule
```

Composing with `flatMap` is clear:

```java
Optional<String> display = findById(id)
        .flatMap(this::displayName);
```

Nothing is excessive when each method has its own contract. Conversely, a single `transformResult` method that queries a database, picks fallbacks, writes logs, sends email, and formats JSON has **multiple responsibilities** even if it returns a plain `String`.

Therefore, do not merely count wrappers; ask:

- Is this **one data transformation** or **a chain of effects**?
- Does the method have one cohesive reason to change?
- Can readers tell the meaning from its name and signature?
- Does effect order matter, and is it hidden inside callbacks?

## 12. Recognizing Vague Names

Short names work well in tiny scopes:

```java
numbers.stream().map(x -> x * 2)
```

Here `x` lives only inside a one-line lambda with an obvious value domain.

Yet the following names create friction in multi-layer use cases:

```java
Result process(Context ctx, Object data);
List<Object> transform(List<Object> items);
void handle(Event event);
boolean check(Order order);
```

Readers have to ask:

- What does “process” do—validate, charge, save, or send?
- Does “handle” trigger side effects?
- By which rule does “check” return true or false?
- Which units and invariants does “data” carry?
- Does “result” represent success, failure, or fallback?

### 12.1. Names reflecting action and outcome

| Vague name | Clearer name matching actual behavior |
| --- | --- |
| `process(order)` | `calculateQuote(order)`, `submitOrder(order)`, or `persistOrder(order)` |
| `handle(error)` | `classifyLookupFailure(error)` |
| `getCustomer(id)` | `findCustomerById(id)` or `requireCustomerById(id)` |
| `check(order)` | `isEligibleForFreeShipping(order)` |
| `run(data)` | `normalizeSkuCodes(data)` |
| `doAsync(request)` | `fetchCustomerAsync(request)` |
| `mapValue(value)` | `toPricedLine(value)` |
| `convert(input)` | `parseCurrencyAmount(input)` |
| `data` | `requestedLines`, `pricedLines`, `shippingPolicy` |
| `result` | `quote`, `lookupOutcome`, `validationErrors` |
| `fallback` | `cachedPrice`, `defaultCurrency`, `unavailableResponse` |

A name is only accurate if **the method actually fulfills what it promises**. For example, `requireCustomerById` generally implies a missing customer causes an intentional error, while `findCustomerById` expresses possible absence.

### 12.2. Naming by failure semantics

```java
Optional<Customer> findCustomerById(String id);
Customer requireCustomerById(String id);
CompletableFuture<Customer> fetchCustomerAsync(String id);
```

Three signatures send distinct signals:

- `find`: absence can be normal.
- `require`: value is mandatory; missing cases must be modeled via exception or error return contract.
- `fetchAsync`: result arrives asynchronously; watch out for exceptional completion.

Not every project needs identical naming conventions; what matters is **consistency across the codebase** and never using one name for conflicting contracts.

## 13. Names of Pure Functions Must Be Distinguished from Effects

Two methods:

```java
Quote calculateQuote(ValidatedBasket basket);
SavedOrder createOrder(ValidatedBasket basket);
```

should normally be understood differently:

- `calculateQuote`: computes values from data, ideally without persisting state.
- `createOrder`: may create and save an order, assign an ID, or talk to a database; requires clear contract documentation.

If `calculateQuote` quietly sends emails, the name is seriously misleading. If `createOrder` only builds an in-memory record, the name could work, yet consider `newOrder`/`toOrderDraft` to show nothing was persisted yet.

**Method names never replace side-effect verification.** Still, good names cut down false assumptions during refactoring or debugging.

### 13.1. Boolean names and double negatives

Avoid:

```java
if (!notInvalid(order)) {
    // ...
}
```

More readable:

```java
if (isValidOrder(order)) {
    // ...
}
```

Or if multiple failures are possible, a boolean `isValid` may be too weak; use `validateOrder` returning an error list or structured outcome type.

The goal is **clear branch semantics right at the call site**, not forcing every validation into a boolean.

## 14. Higher-Order Functions: Reducing Duplication or Adding Indirection?

Higher-order functions take or return other functions. In functional programming, they pay off when a **processing pattern genuinely repeats**.

Example:

```java
static <T> List<T> select(
        List<T> values,
        java.util.function.Predicate<? super T> predicate
) {
    return values.stream().filter(predicate).toList();
}
```

When the codebase already has `Stream.filter`, a pass-through `select` helper adds little value—unless it enforces a shared invariant, policy, or structure.

A more meaningful abstraction:

```java
static List<Order> eligibleOrders(
        List<Order> orders,
        EligibilityPolicy policy
) {
    return orders.stream()
            .filter(policy::accepts)
            .toList();
}
```

`Order` and `EligibilityPolicy` are application-defined domain types. The name `eligibleOrders` foregrounds the business concept, while `policy` expresses the pluggable strategy.

### 14.1. Premature generalization

Symptom:

```java
interface Operation<A, B, C, D> {
    D execute(A input, B context, C configuration);
}
```

When there is only one use case with one fixed set of types and no real variation, readers must decode unnecessary generics.

A simpler solution can be:

```java
Quote calculateQuote(
        ValidatedBasket basket,
        ShippingPolicy policy
);
```

Generics belong where **structures are genuinely type-independent** and bring real reuse. Never use generics just to make an abstraction look more “advanced”.

### 14.2. Currying and composition are not ends in themselves

```java
Function<ShippingPolicy, Function<Basket, Quote>> build =
        policy -> basket -> calculateQuote(basket, policy);
```

If you need to pre-configure a policy and apply it across many baskets, currying can help. For a single call, the direct signature:

```java
Quote quote = calculateQuote(basket, policy);
```

is usually clearer.

When nested lambdas pile up, ask: **Does returning a function capture reusable behavior, or did it just turn two parameters into two pairs of parentheses?**

## 15. A Special Warning Sign: Abstractions That Hide Debugging Context

Consider a pipeline:

```java
Optional<String> label = findOrder(id)
        .map(this::extractCustomerId)
        .flatMap(this::findCustomer)
        .map(this::displayName);
```

When it returns `Optional.empty()`, an investigator cannot tell:

- Was the order missing?
- Did the order lack a customer ID?
- Was the customer missing?
- Did the customer lack a display name?

If the UI merely displays a name when present, collapsing to empty may be acceptable. If users or ops need an explanation, **a single `Optional` erased the cause**.

Pick one of these approaches:

1. Keep `Optional` if absence is treated as a single uniform outcome needing no distinction.
2. Use a domain outcome type with concrete error/status branches.
3. Separate steps and emit diagnostics **at boundaries** under a safe policy, without hiding loggers inside pure functions.

### 15.1. Intermediate names create clear breakpoint sites

Instead of one long expression:

```java
return fetch(input)
        .thenCompose(this::validateAsync)
        .thenApply(this::normalize)
        .thenCompose(this::persistAsync)
        .exceptionally(this::fallback);
```

consider:

```java
CompletableFuture<RawOrder> fetched = fetch(input);

CompletableFuture<ValidatedOrder> validated =
        fetched.thenCompose(this::validateAsync);

CompletableFuture<NormalizedOrder> normalized =
        validated.thenApply(this::normalize);

CompletableFuture<SavedOrder> saved =
        normalized.thenCompose(this::persistAsync);

return saved.exceptionally(this::recoverKnownFailure);
```

This sketch uses application-defined types/methods. It is longer, yet provides **named observation points** where breakpoints or contextual diagnostics attach cleanly at key boundaries.

Danger still remains if `recoverKnownFailure` **swallows all errors**; splitting lines does not automatically make error policies right. Names make intent easier to audit, while code review must still verify behavior.

## 16. Before Refactoring Example: Right Operators, Obscure Contract

Suppose we need to quote a shopping basket. Possible cases:

- Multiple requested lines: `sku`, `quantity`.
- Each SKU's price is looked up in a catalog.
- Unknown SKU is a business error that must identify which SKU failed.
- Monetary overflow is a calculation error that must be distinguished.
- The catalog may suffer I/O failures; never turn infrastructure failures into “unknown SKU”.

An over-pipelined design might look like:

```java
// Sketch illustrating a design smell: not a standalone program.
Optional<Long> total = requestedLines.stream()
        .map(line -> catalog.findUnitPriceVnd(line.sku())
                .stream()
                .mapToObj(price -> price * line.quantity())
                .findFirst())
        .flatMap(Optional::stream)
        .reduce(Long::sum);
```

Notable flaws:

1. `map` builds intermediate Optionals, and `flatMap(Optional::stream)` drops SKUs lacking prices—**turning missing data into silent omission**.
2. `price * quantity` can **silently overflow `long`**.
3. `reduce(Long::sum)` returns `Optional<Long>` even when the business needs to distinguish an **empty basket** from a total of `0`.
4. After flattening, we no longer know which SKU was missing.
5. Where infrastructure errors are handled is unclear.
6. The pipeline looks short yet makes explaining wrong totals difficult.

Here **the Stream API is not broken**. The problem is using operators like `flatMap` to **discard failure states the contract required keeping**.

A more readable design will:

- Validate inputs in value types.
- Fetch prices via an adapter and **stop with a named error state** if an SKU is missing.
- Convert valid lines into immutable `PricedLine` values.
- Call a pure function for totals using overflow-checked arithmetic.
- Return a domain result type for business outcomes while letting unexpected I/O errors propagate to the proper boundary.

## 17. Standalone Java 17 Example: Refactored by Business Semantics

Save as `ReadableQuotePipelineDemo.java` and run with Java 17. It uses **fewer wrappers on the main flow**, while preserving distinctions among **valid basket**, **unknown SKU**, **arithmetic overflow**, and **unexpected catalog failure**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

public final class ReadableQuotePipelineDemo {

    private ReadableQuotePipelineDemo() {}

    // Domain DTO: a valid requested item line.
    public record RequestedLine(String sku, int quantity) {
        public RequestedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    // Price looked up from an authoritative source.
    public record PricedLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record ShippingPolicy(
            long freeShippingFromVnd,
            long standardFeeVnd
    ) {
        public ShippingPolicy {
            if (freeShippingFromVnd < 0L ||
                    standardFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid shipping policy"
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
        EMPTY_BASKET,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    // Models only expected business outcomes.
    public sealed interface QuoteOutcome
            permits QuoteReady, QuoteRejected {}

    public record QuoteReady(Quote quote)
            implements QuoteOutcome {
        public QuoteReady {
            Objects.requireNonNull(quote, "quote");
        }
    }

    public record QuoteRejected(
            RejectionCode code,
            String detail
    ) implements QuoteOutcome {
        public QuoteRejected {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(detail, "detail");
        }
    }

    // Port: avoids coupling domain to database/HTTP.
    public interface PriceCatalog {
        OptionalLong findUnitPriceVnd(String sku);
    }

    public static final class FixedPriceCatalog
            implements PriceCatalog {

        private final Map<String, Long> prices = Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L
        );

        @Override
        public OptionalLong findUnitPriceVnd(String sku) {
            Long price = prices.get(sku);

            return price == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(price);
        }
    }

    // Pure core: calculates only over already-priced lines.
    public static Quote calculateQuote(
            List<PricedLine> input,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(policy, "policy");

        List<PricedLine> lines = List.copyOf(input);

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

        long fee = subtotal >= policy.freeShippingFromVnd()
                ? 0L
                : policy.standardFeeVnd();

        return new Quote(
                subtotal,
                fee,
                Math.addExact(subtotal, fee)
        );
    }

    // Application shell: orchestrates I/O and classifies errors.
    public static QuoteOutcome quoteRequestedBasket(
            List<RequestedLine> requested,
            PriceCatalog catalog,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(requested, "requested");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        List<RequestedLine> lines = List.copyOf(requested);

        if (lines.isEmpty()) {
            return new QuoteRejected(
                    RejectionCode.EMPTY_BASKET,
                    "Basket contains no lines"
            );
        }

        List<PricedLine> priced = new ArrayList<>();

        for (RequestedLine line : lines) {
            OptionalLong unitPrice =
                    catalog.findUnitPriceVnd(line.sku());

            if (unitPrice.isEmpty()) {
                return new QuoteRejected(
                        RejectionCode.UNKNOWN_SKU,
                        line.sku()
                );
            }

            priced.add(new PricedLine(
                    line.sku(),
                    unitPrice.getAsLong(),
                    line.quantity()
            ));
        }

        try {
            return new QuoteReady(
                    calculateQuote(List.copyOf(priced), policy)
            );
        } catch (ArithmeticException overflow) {
            return new QuoteRejected(
                    RejectionCode.AMOUNT_OVERFLOW,
                    "Total exceeds long range"
            );
        }
    }

    public static void main(String[] args) {
        PriceCatalog catalog = new FixedPriceCatalog();

        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        QuoteOutcome success = quoteRequestedBasket(
                List.of(
                        new RequestedLine("BOOK", 2),
                        new RequestedLine("PEN", 1)
                ),
                catalog,
                policy
        );

        System.out.println(success);
        // QuoteReady[quote=Quote[subtotalVnd=240000,
        // shippingFeeVnd=20000, totalVnd=260000]]

        QuoteOutcome missing = quoteRequestedBasket(
                List.of(new RequestedLine("UNKNOWN", 1)),
                catalog,
                policy
        );

        System.out.println(missing);
        // QuoteRejected[code=UNKNOWN_SKU, detail=UNKNOWN]

        QuoteOutcome empty = quoteRequestedBasket(
                List.of(), catalog, policy
        );

        System.out.println(empty);
        // QuoteRejected[code=EMPTY_BASKET,
        // detail=Basket contains no lines]
    }
}
```

### 17.1. Why is this version more readable?

| Before | After |
| --- | --- |
| Missing SKU lost after `flatMap(Optional::stream)` | `QuoteRejected(UNKNOWN_SKU, sku)` retains cause |
| `Optional<Long>` overloaded for “empty basket” and “total” | `QuoteOutcome` names every business state |
| Multiplication/addition could silently overflow | `Math.multiplyExact`/`Math.addExact` and `AMOUNT_OVERFLOW` |
| Pipeline crammed I/O into mapper | Shell loop highlights catalog lookup points |
| Generic names `process`/`result` | `quoteRequestedBasket` and `calculateQuote` |
| Logic coupled to catalog | Pure core receives only `PricedLine` and `ShippingPolicy` |

**A loop does not make a program less “functional”.** It lives in the shell performing I/O and collecting data, while core math still uses immutable inputs/outputs and tests like a pure function. The purpose of functional style is **controlling effects and simplifying reasoning**, not banning `for`.

### 17.2. Distinguishing business errors from infrastructure failures

`PriceCatalog` in this example uses `OptionalLong.empty()` for **non-existent SKUs**. If a real implementation throws an exception on DB connection loss, `quoteRequestedBasket` **does not catch all exceptions and turn them into `UNKNOWN_SKU`**.

That is intentional:

- `UNKNOWN_SKU` is an expected business outcome.
- `AMOUNT_OVERFLOW` is an unrepresentable calculation under the current `long` contract.
- Connection, auth, or transaction failures must never be disguised as “SKU does not exist”.

Real applications can wrap infrastructure failures into a `Result` or dedicated operational status. HTTP/UI boundaries must classify further without returning raw internal error details to users.

### 17.3. Remaining trade-offs

The example does not address prices changing mid-lookup, price locking, taxes, discounts, or multiple currencies. It assumes prices come from an authoritative source and shipping policy is fixed before calculation.

For very large line counts, check whether `List.copyOf` and allocating a `PricedLine` list fit memory budgets. **Readability** does not automatically mean **peak performance**; the goal is clarifying where to measure and where to evolve algorithms.

## 18. When to Keep Streams vs. When to Use Loops?

| Situation | Usually clearest form |
| --- | --- |
| Independent filtering/mapping, pure functions, errors not central | Short Stream pipeline |
| Returning specific error on first invalid item | Loop or collector/Result with explicit contract |
| Computing multiple aggregations over the same data | Snapshot plus multiple passes or suitable collector |
| Steps with I/O, retries, timeouts, transactions | Named application service/adapter with clear ownership |
| Early termination for business reasons | Loop or short-circuiting API expressing the reason |
| 6–8 step pipeline hard to observe | Split into named domain steps, without forcing a method per `map` |
| `Stream<Stream<T>>` from a Stream-returning mapper | Consider `flatMap` if group boundaries are unneeded |
| Very large data or resource-backed sources | Evaluate lifecycle, laziness, memory, and ordering first |

These are **heuristics**, not rigid rules. An error-accumulating collector can beat a loop when your project library provides a standardized `Validation` type. Conversely, a long loop mixing business rules with I/O also needs decomposition.

## 19. Debugging by Data Flow and Effect Flow

A debuggable workflow should let you trace two separate paths:

1. **Data flow:** Where did values originate and how were they transformed?
2. **Effect flow:** When do queries, writes, logs, retries, timeouts, or events happen?

```mermaid
flowchart TD
    A["Request lines"] --> B["Catalog lookup (I/O)"]
    B --> C{"SKU has price?"}
    C -->|No| D["QuoteRejected: UNKNOWN_SKU"]
    C -->|Yes| E["Immutable PricedLine"]
    E --> F["calculateQuote: pure core"]
    F --> G{"Arithmetic valid?"}
    G -->|No| H["QuoteRejected: AMOUNT_OVERFLOW"]
    G -->|Yes| I["QuoteReady"]
    B -. "Infrastructure failure" .-> J["System error boundary"]
```

This diagram has more nodes than a one-line pipeline, yet each node expresses a **decision or boundary you can explain**.

### 19.1. Setting breakpoints by responsibility

In the quoting example:

- **`quoteRequestedBasket`**: inspect SKU lookups and rejection branches.
- **`calculateQuote`**: inspect pricing math.
- **Controller/adapter** in a real app: inspect JSON mapping and responses.
- **Concrete `PriceCatalog`**: inspect queries, timeouts, and caches.

When all responsibilities sit inside one giant lambda, breakpoints become confusing because calls are deferred or run on other threads.

### 19.2. Log at boundaries; do not turn the core into side effects

Keep:

```java
Quote quote = calculateQuote(pricedLines, policy);
```

and log from the shell when needed:

```java
logger.info("Quote computed for request {}", requestId);
```

This structured example uses application-defined `logger` and `requestId`. Never inject `logger` into `calculateQuote` just to debug, as that makes unit tests and batch runs emit side effects.

When logging real failures:

- Prefer **error codes, correlation IDs, step names, and anonymized details**.
- Avoid logging sensitive data, tokens, emails, or unnecessary full payloads.
- Do not rely solely on log order from parallel Streams or async callbacks.
- Never treat logging as transaction or retry management.

## 20. Tests Protecting Semantics Before Refactoring

Before deleting wrappers or swapping `map` for `flatMap`, pin down **what must remain unchanged**.

For quoting, minimal cases include:

| Case | Expected outcome | Reason |
| --- | --- | --- |
| Two valid lines, subtotal 240,000 | `QuoteReady(total=260,000)` | 20,000 fee below threshold |
| Subtotal exactly 300,000 | Fee 0 | Tests `>=` vs `>` |
| Empty basket | `EMPTY_BASKET` | Must not become total 0 |
| Unknown SKU | `UNKNOWN_SKU` with SKU code | Must not drop silently |
| Huge price overflowing multiplication | `AMOUNT_OVERFLOW` | Must not wrap silently |
| Catalog throws I/O error | Infrastructure error propagates/maps at boundary | Must not mask as UNKNOWN_SKU |
| Reordering valid lines | Total unchanged | Pure subtotal is order-independent |
| Caller mutates source after snapshot | Locked quote unchanged | Verifies data ownership |

A “cleaner” refactor that loses `UNKNOWN_SKU` is a **regression**, even if the code shrinks significantly.

### 20.1. JUnit 5 tests for the readable version

Assuming `ReadableQuotePipelineDemo` is in the same test package:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class ReadableQuotePipelineDemoTest {

    private static final ReadableQuotePipelineDemo.ShippingPolicy POLICY =
            new ReadableQuotePipelineDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @Test
    void returnsQuoteForKnownProducts() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "BOOK", 2
                        ),
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "PEN", 1
                        )
                ),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                new ReadableQuotePipelineDemo.QuoteReady(
                        new ReadableQuotePipelineDemo.Quote(
                                240_000L, 20_000L, 260_000L
                        )
                ),
                outcome
        );
    }

    @Test
    void preservesUnknownSkuReason() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "MISSING", 1
                        )
                ),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                new ReadableQuotePipelineDemo.QuoteRejected(
                        ReadableQuotePipelineDemo.RejectionCode.UNKNOWN_SKU,
                        "MISSING"
                ),
                outcome
        );
    }

    @Test
    void rejectsEmptyBasket() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                ReadableQuotePipelineDemo.RejectionCode.EMPTY_BASKET,
                ((ReadableQuotePipelineDemo.QuoteRejected) outcome)
                        .code()
        );
    }

    @Test
    void detectsLongOverflow() {
        ReadableQuotePipelineDemo.PriceCatalog expensive =
                sku -> OptionalLong.of(Long.MAX_VALUE);

        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "BIG", 2
                        )
                ),
                expensive,
                POLICY
        );

        assertEquals(
                ReadableQuotePipelineDemo.RejectionCode.AMOUNT_OVERFLOW,
                ((ReadableQuotePipelineDemo.QuoteRejected) outcome)
                        .code()
        );
    }

    @Test
    void doesNotConflateInfrastructureFailureWithUnknownSku() {
        ReadableQuotePipelineDemo.PriceCatalog unavailable =
                sku -> {
                    throw new IllegalStateException(
                            "Catalog connection unavailable"
                    );
                };

        assertThrows(
                IllegalStateException.class,
                () -> ReadableQuotePipelineDemo.quoteRequestedBasket(
                        List.of(
                                new ReadableQuotePipelineDemo.RequestedLine(
                                        "BOOK", 1
                                )
                        ),
                        unavailable,
                        POLICY
                )
        );
    }
}
```

### 20.2. What is verified?

- **Success values** stay unchanged.
- **Rejection reasons** remain intact, never flattened away accidentally.
- **Overflow** never silently produces corrupted numbers.
- **System failures** are never disguised as business errors.

These checks matter far more than “reducing wrapper layers from 3 to 1”.

### 20.3. Tests do not replace abstraction review

A test suite can pass even when names stay vague or layers remain deeply nested. Evaluating readability also requires:

- Tracing a use case from entry point to output.
- Counting method hops needed to understand a single rule.
- Asking someone who did not write the code to explain each layer's role.
- Verifying each wrapper has a consistent name and contract.
- Checking where errors, nulls, timeouts, and ownership are handled.
- Spotting transformations that might discard information.

This evaluates **engineering rationale and maintenance cost**, not mere file length.

## 21. Step-by-Step Refactoring Workflow

### Step 1 — Write down input, output, and error contracts

Before changing syntax, answer:

- What constitutes valid input?
- How does not-found differ from failure?
- Does element order matter?
- Is the work lazy/async or resource-owning?
- Who owns data sources, executors, and connections?
- Which side effects must remain intact?

Without a contract, flattening wrappers easily breaks semantics silently without compiler errors.

### Step 2 — Draw data flow and boundaries

```text
Raw input
  └─ validate → ValidatedInput
      └─ lookup (I/O) → EnrichedInput / LookupFailure
          └─ calculate (pure) → Value
              └─ persist/return (I/O)
```

Sketch it on paper or in the PR description. Even a small diagram exposes intermediate layers doing nothing.

### Step 3 — Record each layer's “reason to exist”

Review table:

| Abstraction | What does it protect? | Decision |
| --- | --- | --- |
| `ValidatedInput` | Prevents invalid data entering domain | Keep |
| `PriceCatalog` | Hides price source implementation | Keep if adapter/I/O exists |
| `PipelineExecutor<T>` | Merely calls another method, no policy | Consider removing |
| `Optional<Optional<T>>` | No two independent absence meanings | `flatMap` or domain type |
| `Result<Optional<T>,E>` | Error differs from not found | Keep, or move to named domain type |
| `Function<Object,Object>` | Erases types and business meaning | Replace with specific signatures |

Do not “refactor by trend”; record reasons to keep or remove so reviewers can challenge them.

### Step 4 — Name by semantics before altering algorithms

Often simply renaming `process` to `priceRequestedLines` and `normalize` to `normalizeSkuCode` dramatically boosts readability without touching execution mechanics.

### Step 5 — Reduce nesting with restraint

- `Optional<Optional<T>>` from an Optional-returning mapper: consider `flatMap`.
- `Stream<Stream<T>>` from a Stream-returning mapper: consider `flatMap` **if** group boundaries are unneeded.
- `CompletableFuture<CompletableFuture<T>>`: use `thenCompose` when a single output future is desired.
- Multiple semantically distinct states: consider a domain-named sealed hierarchy.

### Step 6 — Separate pure computation from orchestration

Move pricing and business-state logic into functions accepting immutable data; leave queries, retries, logging, and transactions in the shell/adapter.

Never turn a `CompletableFuture`-returning method into one calling `join()` just to **make the signature look simpler**: that turns async execution into blocking and risks bottlenecks.

### Step 7 — Compare behavior, not line counts

Test success, missing, failure, overflow, and ordering cases. With async/I/O, check timeouts, cancellation, and cleanup per contract.

Success means **readers explain the data and error paths faster** with behavior still intact—not that the PR deleted the most lines.

## 22. When NOT to Simplify Further?

There are cases where keeping an abstraction is the right call.

### 22.1. A wrapper protecting a real invariant

```java
record NonBlankSku(String value) {
    NonBlankSku {
        java.util.Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
    }
}
```

Even as a record wrapping a single `String`, it **names and enforces an invariant**. Deleting it to pass bare `String` everywhere invites bugs back in.

### 22.2. A port representing a genuine variation boundary

```java
interface PriceCatalog {
    OptionalLong findUnitPriceVnd(String sku);
}
```

A port lets you swap price sources, test with fakes, and keep I/O out of the pure core. Do not delete it just because only one adapter exists right now when dependency decoupling is deliberate.

### 22.3. Multiple context layers holding distinct kinds of information

`CompletableFuture<Optional<Customer>>` is not redundant when both asynchrony and absence matter.

`Result<Optional<Customer>,LookupFailure>` is not redundant when “not found” differs from “rejected”. Still, **document the error branches** or introduce a named domain type if the generic nesting harms readability.

### 22.4. An adapter translating semantics between systems

An adapter can translate a legacy API's `null` into `Optional.empty()` and map exceptions per policy. It creates a **safety boundary**, not a pointless wrapper.

### 22.5. Higher-order functions expressing a recurring policy

If many use cases share retry logic, validation accumulation, or associative reductions, a dedicated abstraction avoids duplicating **contracts**. Separate pure math from effects and handle failures/cancellations properly; never let an `execute` name swallow all semantics.

## 23. Readability and Debugging Review Checklist

Before approving a multi-layered pipeline, check:

- [ ] Readers know the **main data types** at every step.
- [ ] Every method/abstraction has an **explainable reason to exist**.
- [ ] Method names clearly state **actions, absence paths, and possible effects**.
- [ ] `map`, `flatMap`, and `thenCompose` match mapper return types.
- [ ] Flattening `Optional`/`Result` does not erase a business cause that must be kept.
- [ ] Infrastructure failures are not masked as `Optional.empty()` or “success”.
- [ ] Side effects live at boundaries; the pure core never silently performs I/O.
- [ ] Streams have clear terminals, encounter order, and resource ownership.
- [ ] Async workflows have clear ownership of timeouts, cancellation, and executors.
- [ ] Immutable types do not retain dangerous mutable aliases.
- [ ] Success, absence, failure, boundary, and overflow tests exist.
- [ ] Refactoring did not change observable behavior merely to cut line counts.
- [ ] Breakpoints can be set at named steps with clear visibility into inspected data.
- [ ] You do not have to open five classes just to locate a simple addition or comparison.

This checklist is a review aid, **not a point-scoring rule**. A project with strong reasons for multiple layers remains maintainable when every layer has clear meaning.

## 24. Common Misconceptions

**“More abstractions prove better architecture.”** False. Good abstractions reduce complexity at a boundary rather than just scattering it across files.

**“Fewer lines of code mean easier reading.”** Not necessarily. A one-line pipeline can conceal callbacks, side effects, and error branches.

**“Nested Optionals are always wrong.”** False. Distinguishing multiple states may be required; the question is whether a named domain type beats two layers of Optional.

**“You can replace `List<Optional<T>>` with `List<T>` harmlessly.”** Only when dropping missing positions is permitted by business rules.

**“`Optional<List<T>>` and `List<Optional<T>>` are the same.”** False. One models presence of the entire list; the other models presence of each element.

**“Replacing `map` with `flatMap` always improves code.”** False. Base the choice on the function's type and whether flattening loses group/state boundaries.

**“`thenCompose` automatically cancels upstream tasks.”** False. Composing futures does not solve resource cleanup or cancellation.

**“Catching all exceptions and returning empty keeps pipelines clean.”** False. It can erase vital distinctions between not found and system failure.

**“A sealed interface is always prettier than nested generics.”** False. It adds type-definition overhead; only worth it when states need domain names.

**“Loops shouldn't be used in an FP project.”** False. Shell loops or local mutation can be clearer while keeping business cores pure.

**“Logging inside `map` guarantees seeing every element.”** False. Streams are lazy and optimized; understand terminal operations.

**“Naming a method `process` is fine if the class is `Processor`.”** False. In real use cases, readers still need to know **what** is processed and what effects occur.

**“Longest possible names are best.”** False. Names should be specific enough within scope without repeating types/classes unnecessarily.

**“Splitting every line into a method boosts reuse.”** False. Methods lacking distinct concepts only cause file-hopping.

**“Writing generic code gives automatic reuse.”** False. Overly generic abstractions erase units, error types, and domain invariants.

**“Passing tests prove an abstraction is maintainable.”** False. Tests verify tested contracts; readability still requires human evaluation and trace inspection.

**“Good refactoring means deleting as many layers as possible.”** False. More accurately, it means **preserving meaningful distinctions while removing purposeless layers**.

## 25. Applied Exercises

### Exercise 1 — Distinguishing meaningful from redundant wrappers

Given three signatures:

```java
Optional<Optional<String>> a(String id);
Optional<List<String>> b(String id);
List<Optional<String>> c(List<String> ids);
```

Propose at least one valid contract for each signature. For `a`, when should it change to `flatMap`, and when should a sealed interface model three states?

### Exercise 2 — Predicting types after `map`/`flatMap`

```java
Optional<String> id = Optional.of("C1");

Optional<Optional<Integer>> nested =
        id.map(code -> Optional.of(code.length()));

Optional<Integer> flat =
        id.flatMap(code -> Optional.of(code.length()));
```

Explain why `nested` has two layers while `flat` has one. How do `map` and `flatMap` differ if the mapper returns `null` instead of `Optional.empty()`?

### Exercise 3 — Data lost by flattening

A batch lookup for three IDs returns three `Optional<Customer>` items in matching order. Calling `flatMap(Optional::stream)` into `List<Customer>` loses which information? Design `LookupItem(requestedId, outcome)` to preserve correlation.

### Exercise 4 — `Stream<Stream<T>>`

Given a `List<List<Integer>>` with three groups, write:

1. A pipeline returning `Stream<Stream<Integer>>`.
2. A pipeline returning `List<Integer>` via `flatMap`.
3. A business scenario where **flattening is forbidden** because group membership must be preserved.

### Exercise 5 — Nested futures and errors

`loadProfileAsync` returns `CompletableFuture<Profile>`. Why does `future.thenApply(this::loadProfileAsync)` create a nested future? Rewrite it with `thenCompose`. State at least two things you **must not** infer about timeouts/cancellation just because the signature got cleaner.

### Exercise 6 — Naming instead of `process`

Given:

```java
Object process(Object data);
void handle(Object event);
boolean check(Order order);
```

Rename and re-type them for three concrete domains: calculating a quote, writing an audit event, and checking free-shipping eligibility. Explain why good naming is impossible before knowing **actual contracts and effects**.

### Exercise 7 — Collapsed failure causes

A pipeline `findOrder(id).flatMap(this::findCustomer).map(this::displayName)` returns `Optional.empty()`. List three possible causes. Propose a domain result type if the UI must show distinct messages for each cause.

### Exercise 8 — Refactoring quote code

Based on `ReadableQuotePipelineDemo`, rewrite a version using `Stream` **without dropping missing SKUs**. If choosing `Result` to accumulate errors, define your custom `Result` type or specify a library explicitly; do not assume the JDK has a generic `Result`.

### Exercise 9 — Tests guarding against information loss

Write JUnit 5 tests checking:

- Empty basket returns `EMPTY_BASKET`.
- Unknown SKU returns `UNKNOWN_SKU` with the exact SKU.
- Overflow returns `AMOUNT_OVERFLOW`.
- Catalog failures do not become `UNKNOWN_SKU`.

Explain why these tests matter when refactoring a flattening pipeline.

### Exercise 10 — Modeling three states

A user setting has three cases: not created, created yet explicitly cleared, and created with a value. Compare:

```java
Optional<Optional<String>>
```

against a `sealed interface` with three records. Which is easier to read across many call sites? Which defines fewer types? State selection criteria.

### Exercise 11 — Avoiding premature generalization

A project has a single shipping fee function, yet a developer creates `Pipeline<A,B,C,D>` with four type parameters and three pass-through adapters. Propose a direct domain signature; state what real condition would justify keeping a generic abstraction.

### Exercise 12 — Debugging lazy Streams

A pipeline has `peek(System.out::println).count()`. Why can you not conclude “no logs means no elements”? Propose a reliable way to check element counts and place diagnostics without relying on `peek` for business side effects.

### Exercise 13 — Where does currying pay off?

Compare:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

and:

```java
Function<Basket, Quote> withPolicy(ShippingPolicy policy);
```

When does configuring a policy once and applying it to hundreds of baskets make `withPolicy` worthwhile? When is the two-parameter form easier to read?

### Exercise 14 — Preserving effects while refactoring

A service sends emails after calculating quotes. A refactor moves email sending into `Stream.map` and swaps terminal `toList` for `count`. Analyze why emails may change or disappear, and propose a **pure core + shell** design with deliberate notification dispatch.

### Exercise 15 — Evaluating changes by reader experience

Pick a long method in a project (no need to modify a real repo in this exercise). Write a “before” and “after” summary covering:

1. Method name and input/output types.
2. Abstractions traversed.
3. Error/missing-data branches.
4. Effects and resources.
5. Steps needed to trace “why did this result appear?”.
6. Protective tests written before refactoring.

Do not merely count lines. Explain **what maintainers understand faster** after the change.

### Self-Check Question

**When seeing `CompletableFuture<Result<Optional<T>, E>>`, should you always strip wrappers to make the code shorter?**

**No.** Each layer can represent an independent dimension: delayed completion, modeled failures, and potentially absent data. Analyze the contract first. If multiple branches have distinct domain meanings, a named outcome type may read better; only flatten layers when they are truly redundant, using the right operator. **Simplification is only good when it does not erase information or hide important effects.**

## 26. Summary

**Good abstraction reduces how much you must hold in your head; over-abstraction does the opposite.** In functional programming, `map`, `flatMap`, `thenCompose`, higher-order functions, and types like `Optional`/`Stream`/`CompletableFuture` are valuable tools. They only become hard to maintain when stacked without defining **what each layer means, which errors are preserved, which data is dropped, and where effects execute**.

When code gets hard to debug, start with three questions:

1. **What does this abstraction layer protect?** If it protects no variation, invariant, responsibility, or contract, consider removing it.
2. **What information does this wrapper carry?** Do not flatten if it separates critical business states; name the states if generic nesting grows unreadable.
3. **Do names help trace data flow and effect flow?** Replace `process`/`handle` with domain-grounded names, split pipelines into meaningful steps, and keep pure computation in the core.

The goal is neither the shortest code nor the most abstractions. The goal is **a design where newcomers can trace outcomes, explain failure causes, adjust a rule, and verify changes with tests without guessing the meaning of excessive wrappers and vague names**.
