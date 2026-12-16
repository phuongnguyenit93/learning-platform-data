# Choosing Total Immutability vs. Encapsulated Local Mutation

In functional programming, **immutable data** makes reasoning easier: a value will not change unexpectedly between two reads, a pure function cannot silently alter caller data, and refactoring computations rarely introduces aliasing bugs. Yet that does not imply **every temporary variable, buffer, or object in an entire system must be forbidden from mutating**.

Suppose we want to sum the total value of an order. Both implementations below represent the exact same transformation:

~~~java
long totalCents = lines.stream()
    .mapToLong(line -> Math.multiplyExact(
        line.unitPriceCents(), line.quantity()
    ))
    .reduce(0L, Math::addExact);
~~~

~~~java
long totalCents = 0L;
for (OrderLine line : lines) {
    long lineTotal = Math.multiplyExact(
        line.unitPriceCents(), line.quantity()
    );
    totalCents = Math.addExact(totalCents, lineTotal);
}
~~~

Here `OrderLine` is an immutable domain record with accessors `unitPriceCents()` and `quantity()`. The variable `totalCents` in the second loop **is reassigned**, yet if it remains confined to the method, never leaks outward, and the output depends strictly on the input, **the enclosing function remains pure from the caller's perspective**. Conversely, a `stream.map(...)` pipeline that looks "functional" yet calls `repository.save(...)` or mutates a shared list inside its callback still produces side effects.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module, where we study functional thinking at the language-model level: pure functions, immutability, higher-order functions, composition, lazy evaluation, and effect boundaries. The focus here is **choosing the right immutability boundary**: when you need a fully immutable, shareable model, when encapsulated local mutation is the right choice, and how to prove observable data stays safe.

Main examples use **Java 17** with `record`, `List.copyOf`, `Math.*Exact`, `Stream`, and `AtomicReference`. Inline snippets are contextual illustrations; a complete runnable standalone program appears in the practice section.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **value immutability**, **non-reassignable references**, **shallow immutability**, **deep immutability**, and **read-only through a specific API**.
- Explain why `final`, `record`, and `Collections.unmodifiableList` do not guarantee immutability of all nested data.
- Identify **aliasing**, **ownership**, and conditions causing local mutation to leak through inputs, outputs, callbacks, or async tasks.
- Design domain types with invariant-checking constructors and proper **defensive copying** at boundaries.
- Use local mutable variables, builders, and accumulators for computation **without letting mutable state escape**.
- Write two implementations—step-by-step immutable and locally mutable—sharing **the exact same observable contract**.
- Distinguish **structural sharing / persistent collections** from full collection copying or wrapping in unmodifiable views.
- Understand differences among **immutable snapshots**, **synchronized mutable state**, **atomic references**, and transactions.
- Evaluate trade-offs across allocations, memory footprint, GC, copying costs, concurrency, and testability.
- Make design decisions grounded in **data lifetime, sharing scope, consistency requirements, and actual load**, rather than the slogan "mutation is always bad".

**Target outcome:** design an immutable `Cart`, updates that return new snapshots, and a builder using local mutation that emits only safe data—while explaining why sharing a mutable list breaks that guarantee.

## 2. Definitions: What Do We Mean by "Immutable"?

At least four levels are routinely conflated:

| Term | Question to Answer | Example |
| --- | --- | --- |
| **Non-reassignable variable** | Can the variable/reference be pointed at another object? | `final List<String> names` |
| **Immutable object** | Does the object's observable state ever change after creation? | `String` |
| **Shallow immutability** | Are direct fields/references kept unchanged? | A record holding field `List<MutableItem>` |
| **Deep immutability over owned graph** | Is there any path to mutate observable state inside the structure? | A record containing only immutable value objects and collection snapshots |

In the FP model, what we usually want is a **logical value** that can be reused, shared, or compared without unexpected changes. That depends on both **internal data** and **external access paths**, not just keywords.

### A Practical Observation Criterion

Suppose we have a function:

\[
f: Input\rightarrow Output
\]

If another caller can change `Input`'s contents while `f` executes, or mutate `Output` after `f` returns, we must ask whether the function operates on **stable values** or a **shared stateful object**.

Not every mutable object is wrong: a `StringBuilder` allocated and used exclusively inside one call is completely different from an `ArrayList` returned to callers and later mutated elsewhere.

## 3. `final` Fixes the Reference, Not the Object

~~~java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();

names.add("An");
names.add("Binh");

// names = new ArrayList<>(); // Compile error: cannot reassign names.
System.out.println(names); // [An, Binh]
~~~

`final` forbids reassigning `names`, **not calling mutating methods on the object** it references. Distinguish:

- **Binding/variable immutability:** the variable name cannot be bound to a new reference.
- **Object/value immutability:** the object's contents cannot be changed through any permitted alias.

If a method accepts `final List<String> input`, the caller can still mutate that list while the function runs. `final` on a parameter does not grant the function data ownership.

### Do Not Equate Purity with Using `final`

~~~java
static long sum(List<Long> values) {
    long total = 0L;
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
~~~

`total` changes repeatedly yet lives strictly on the call's stack. For stable inputs, with no leaked mutations and no external reads, the function is **referentially transparent** in its result: a call can be replaced by its value under the conditions defined by the contract.

## 4. `record` Models Values, Yet Is Shallowly Immutable by Default

~~~java
import java.util.List;

record Team(String name, List<String> members) {}
~~~

`Team` has no setters for `name` or `members`, yet component `members` holds only a **reference**. Constructing the record from a mutable `ArrayList` still allows the caller to alter list contents:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(
    List.of("An", "Binh")
);

Team team = new Team("Support", input);
input.add("Chi");

System.out.println(team.members().size()); // 3
~~~

This is **aliasing**: two access paths pointing to **the same object**.

~~~text
input ─────────┐
               ▼
         mutable ArrayList
               ▲
team.members ──┘
~~~

Without touching `team`, state observed through `team.members()` changed. Hence not every `record` can automatically be called **deeply immutable**.

### Immutability Does Not Mean "Allocate a New Object on Every Access"

An immutable value object can be shared safely by reference. You only need to **cut off unintended mutation paths**, rather than re-copying all data on every read when values are already truly immutable.

## 5. Defensive Copying at Input

We can fix `Team`:

~~~java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(members);
    }
}
~~~

Then:

~~~java
List<String> source = new java.util.ArrayList<>();
source.add("An");

Team team = new Team("Support", source);
source.add("Binh");

System.out.println(team.members()); // [An]
~~~

`List.copyOf` produces an **unmodifiable snapshot through the `List` API**. It may **reuse the input object** when the collection is already a suitable unmodifiable type; therefore never assume it always allocates a new array. What matters is the **snapshot contract**, not returned collection identity.

### Null Inputs and Null Elements

`List.copyOf(null)` throws `NullPointerException`. `List.copyOf` also rejects `null` elements. If your domain allows nulls, choose a **different data type** or an explicit conversion policy; do not call `copyOf` hoping null becomes valid.

### Copying in the Constructor Does Not Automatically Make Elements Immutable

A `List<String>` is safe here because `String` is immutable. If elements contain mutable state, `List.copyOf` only copies the outer collection structure; the **deep immutability** concern remains.

## 6. Unmodifiable View vs. Immutable Snapshot

This is a classic Java trap:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
List<String> view = Collections.unmodifiableList(source);

source.add("Binh");
System.out.println(view); // [An, Binh]

// view.add("Chi"); // UnsupportedOperationException
~~~

`Collections.unmodifiableList(source)` returns a **view blocking mutation through itself**, while still observing mutations performed via the `source` alias.

Contrast with:

~~~java
List<String> source = new ArrayList<>(List.of("An"));
List<String> snapshot = List.copyOf(source);

source.add("Binh");
System.out.println(snapshot); // [An]
~~~

| Property | `unmodifiableList(source)` | `List.copyOf(source)` |
| --- | --- | --- |
| Calling `add` on the result | Rejected | Rejected |
| Sees later edits to `source` | **Yes**, it is a view | **No**, snapshot |
| Permits `null` elements in `source` | Possibly | No |
| Copies contents when called | Not required; usually a wrapper view | Snapshot per contract |
| Guarantees inner elements immutable | No | No |

**"Cannot call setters externally" differs from "value cannot change through another alias".** When exposing data to untrusted code, inspect both directions.

## 7. Deep Immutability: Mutable Elements Can Still Break the Contract

~~~java
import java.util.ArrayList;
import java.util.List;

final class MutableItem {
    private int quantity;

    MutableItem(int quantity) {
        this.quantity = quantity;
    }

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}

List<MutableItem> source =
    new ArrayList<>(List.of(new MutableItem(2)));

List<MutableItem> snapshot = List.copyOf(source);
source.get(0).setQuantity(99);

System.out.println(snapshot.get(0).quantity()); // 99
~~~

`List.copyOf` **does not clone individual elements**. If an element exposes mutating methods, the snapshot still holds a reference to that mutable element.

### Three Remedies

1. **Use immutable element types:** `record OrderLine(...)` with non-mutable components.
2. **Copy each element per domain contract:** convert `MutableItem` into `ImmutableItem`.
3. **Keep mutable elements behind an encapsulated boundary:** never return references or pass callbacks allowing callers to mutate elements.

Example:

~~~java
record ImmutableItem(int quantity) {
    ImmutableItem {
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
    }
}

List<ImmutableItem> frozen = source.stream()
    .map(item -> new ImmutableItem(item.quantity()))
    .toList();
~~~

`Stream.toList()` (Java 16+) yields an API-unmodifiable list; here elements are records holding only `int`, so no internal mutable state exists. If other code still retains `source`, mutating it **never** changes the `ImmutableItem`s in the result.

## 8. Arrays and Common Mutable Types

A record like:

~~~java
record Payload(byte[] bytes) {}
~~~

is **not deeply immutable**, even though the record field is `final`. Arrays are mutable, and the `bytes()` accessor returns a reference to the same array.

To return a snapshot:

~~~java
import java.util.Arrays;
import java.util.Objects;

record Payload(byte[] bytes) {
    public Payload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

~~~java
byte[] source = {1, 2, 3};
Payload payload = new Payload(source);
source[0] = 9;
byte[] extracted = payload.bytes();
extracted[1] = 9;

System.out.println(Arrays.toString(payload.bytes()));
// [1, 2, 3]
~~~

**Copy both on entry and on exit.** Cloning only in the constructor while returning the internal array via the accessor still leaks mutability.

### Types Worth Checking Carefully

| Type | Immutable in Practice? | Caveat |
| --- | --- | --- |
| `String` | Yes | Safe to share |
| `BigDecimal` | Yes | Watch scale/rounding, not mutable state |
| `LocalDate` / `Instant` | Yes | `java.time` APIs are generally immutable |
| `java.util.Date` | No | Copy or convert to `Instant` |
| `byte[]`, `int[]` | No | Clone/copy across boundaries |
| `StringBuilder` | No | Good as a local buffer |
| `ArrayList<T>` | No | Aliased, easily mutated |
| `List.copyOf(...)` | Collection snapshot | Does not deep-copy elements |
| `AtomicInteger` | Mutable state | Atomic operations do not make it a value object |

**Evaluate immutability across the data graph and observable API**, not merely by class names.

## 9. When Should You Choose Total Immutability?

A **fully immutable value model** pays off especially when:

- Objects represent **facts at a point in time**: quotes, issued invoices, validated command states.
- Multiple functions/callbacks must read one value without coordinating write locks.
- You need **version history, undo/redo, audits, or old/new diffs**.
- Multiple threads read concurrently without risking mid-flight edits.
- Value-based memoization or caching keys require **stable values**.
- You want to detect changes by comparing two snapshots.
- You want to reason about pure pipelines and refactor by functional laws.

For instance, `InvoiceSnapshot` should hold immutable data so downstream steps cannot alter prices after issuing an invoice:

~~~java
record InvoiceLine(
    String sku,
    long quantity,
    long unitPriceCents
) {}

record InvoiceSnapshot(
    String invoiceId,
    List<InvoiceLine> lines,
    long totalCents
) {
    public InvoiceSnapshot {
        lines = List.copyOf(lines);
    }
}
~~~

This snippet illustrates **shape** only, not yet checking that `totalCents` reconciles with lines or that quantities/prices are non-negative. A sound domain value object needs constructors/factories **enforcing domain invariants**; structural immutability alone does not make data valid.

## 10. Why "Copy at Every Step" Is Not Always Optimal

One extreme way to maintain immutability is allocating a new collection at **every tiny step**:

~~~java
List<String> current = List.of();

for (String name : sourceNames) {
    List<String> next = new ArrayList<>(current);
    next.add(name);
    current = List.copyOf(next);
}
~~~

For `n` elements, iteration `k` copies roughly `k` elements. Total copied references follow an arithmetic progression:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=O(n^2).
\]

This is the **cost of full-copy-per-append**, not a proof that all immutable structures have quadratic cost. Persistent data structures can use structural sharing to avoid full copies.

### Local Mutation Avoids Repeated Copying

~~~java
List<String> working = new ArrayList<>();

for (String name : sourceNames) {
    working.add(name);
}

List<String> result = List.copyOf(working);
~~~

Mutation happens **inside a collection private to the call**; only one snapshot is taken at completion. With stable inputs and elements, this is usually both readable and efficient.

**Boundary immutability does not force banning mutation inside the implementation.**

## 11. Shifting Perspective: Immutability of Values, Not of Every CPU Step

Distinguish two statements:

**Statement A — Logical state never changes through aliases:** a `Cart`, once created, keeps the exact same contents regardless of what other code runs. Every update returns a new `Cart`.

**Statement B — Zero reassignments occur in the implementation:** not even loop totals, indices, or local builders may be updated.

Most design benefits of FP come from **A** paired with a clear effect boundary, without strictly demanding **B**. Some algorithms use loops and local accumulators where callers can observe zero mutation; in input/output terms they match a purely recursive version or pure `fold`.

### Observing Across the Boundary

~~~text
Caller passes immutable value Input
               │
               ▼
         pure-looking API
          ┌───────────┐
          │ local var │ ← may mutate locally
          │ builder   │ ← may update temporarily
          │accumulator│
          └───────────┘
               │ snapshot / freeze
               ▼
Caller receives immutable value Output
~~~

If nothing reads global mutable state, performs I/O, or lets mutable references escape, users can reason by:

\[
f(x) = y
\]

on every call with valid inputs. **That is why "encapsulated local mutation" coexists cleanly with a pure computational core.**

## 12. Running Example: An Immutable `Cart` Model

A shopping cart holds line items and a `revision` number. Each line has an SKU, positive quantity, and non-negative unit price in cents.

~~~java
import java.util.List;
import java.util.Objects;

record CartLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0 ||
            unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "invalid cart line"
            );
        }
    }
}

record Cart(List<CartLine> lines, long revision) {
    Cart {
        lines = List.copyOf(lines);
        if (revision < 0L) {
            throw new IllegalArgumentException(
                "negative revision"
            );
        }
    }
}
~~~

With this model:

- `CartLine` holds only `String` and primitives, containing no internal mutable objects.
- `Cart` snapshots the list at construction; external code cannot mutate stored lines via source aliases.
- `revision` distinguishes sequential snapshots along a stream of changes.
- An empty list is valid: `new Cart(List.of(),0L)`.

**No database side effects exist yet.** `revision` is only a logical value; it does not automatically supply uniqueness, transaction isolation, or protection against lost updates across requests.

## 13. Immutable Updates via Copy-on-Write

Adding a line to the cart:

~~~java
import java.util.ArrayList;
import java.util.Objects;

static Cart addLine(Cart current, CartLine added) {
    Objects.requireNonNull(current, "current");
    Objects.requireNonNull(added, "added");

    List<CartLine> next = new ArrayList<>(current.lines());
    next.add(added);

    long nextRevision = Math.addExact(
        current.revision(), 1L
    );
    return new Cart(next, nextRevision);
}
~~~

Observe:

~~~java
Cart before = new Cart(List.of(), 0L);

Cart after = addLine(
    before,
    new CartLine("SKU-A", 2, 1_000L)
);

System.out.println(before.lines().size()); // 0
System.out.println(after.lines().size());  // 1
System.out.println(after.revision());      // 1
~~~

Inside the implementation, `ArrayList next` **is mutated**. Yet `before` stays intact, `next` is never returned directly, and `Cart`'s constructor creates a snapshot. Callers observe only **a new `Cart` value**.

### Trade-Offs to Note

`new ArrayList<>(current.lines())` copies roughly `n` references when the cart has `n` lines; `List.copyOf(next)` also carries collection-snapshot cost. For carts with dozens of lines, this is simple and acceptable. For continuous updates on huge collections, evaluate **persistent structures, batching, or state stores**.

### No "Mutate the Old `Cart`" Operation

The `addLine` signature is:

\[
addLine: Cart\times CartLine\rightarrow Cart
\]

It never executes `current.lines().add(...)`. If callers retain `before` for audits, undo, or comparison, its data remains stable.

## 14. Local Mutation for Bulk Construction

Suppose we import 1,000 lines from a file. Creating a snapshot after **every** line triggers heavy copying:

~~~java
Cart cart = new Cart(List.of(), 0L);
for (CartLine line : importedLines) {
    cart = addLine(cart, line);
}
~~~

If each `addLine` copies all existing lines, cumulative copy cost scales quadratically with input size.

When this represents **a single cart-creation action**, a local builder is cleaner:

~~~java
static Cart importCart(
    List<CartLine> importedLines,
    long startingRevision
) {
    Objects.requireNonNull(importedLines, "importedLines");

    List<CartLine> working = new ArrayList<>(
        importedLines.size()
    );

    for (CartLine line : importedLines) {
        working.add(Objects.requireNonNull(line, "line"));
    }

    return new Cart(
        working,
        Math.addExact(startingRevision, 1L)
    );
}
~~~

Here revision increments **once for one import event**, rather than once per line. That reflects this example's policy: if business rules treat every line as a distinct event, folding them into one operation **changes semantics** even if faster.

**Never optimize by coalescing steps when the contract requires recording per-step history.**

## 15. Stateful Builders: Permitting Mutation While Controlling Lifetime

A builder gathers elements and then emits an immutable snapshot:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class CartBuilder {
    private final List<CartLine> working = new ArrayList<>();
    private boolean built;

    public CartBuilder add(CartLine line) {
        ensureOpen();
        working.add(Objects.requireNonNull(line, "line"));
        return this;
    }

    public Cart build(long revision) {
        ensureOpen();
        Cart cart = new Cart(working, revision);
        built = true;
        return cart;
    }

    private void ensureOpen() {
        if (built) {
            throw new IllegalStateException(
                "builder has already been used"
            );
        }
    }
}
~~~

Usage:

~~~java
Cart result = new CartBuilder()
    .add(new CartLine("A", 2, 1_000L))
    .add(new CartLine("B", 3, 500L))
    .build(1L);
~~~

**The builder is not immutable.** It mutates `working`. However, `Cart` takes a snapshot on `build`, and no accessor leaks `working`. In this builder style, a successful `build` marks the builder closed against reuse.

### Conditions for Safe Usage

- Each builder has **one clear owner**, ideally confined to a single request/call.
- Never share builders across threads without explicit synchronization.
- Never pass the builder to async callbacks that keep mutating after `build`.
- Never return `working` or mutable elements to external code.
- The output value object's constructor still validates and copies inputs.
- Define behavior when validation or `build` fails.

Returning `CartBuilder` from `add` does not break locality as long as the builder remains within a controlled scope. Exposing a builder as part of a **long-lived public immutable API** is a different contract and must be documented.

## 16. What Does "Never Escaping" Mean in Practice?

A mutable object **escapes** when any reference to it can be accessed outside the scope you control. Frequently overlooked escape paths:

| Escape Path | Example | Consequence |
| --- | --- | --- |
| **Return** | `return working;` | Callers mutate the returned result |
| **Field** | `this.lastAccumulator = working;` | State persists across multiple calls |
| **Callback** | `listener.accept(working);` | Listeners retain or mutate the reference |
| **Future/task** | `executor.submit(() -> working.add(x));` | Lifetime outlives the originating call |
| **Global cache** | `cache.put(id,working);` | Multiple requests share the mutable object |
| **Container** | `return List.of(working);` | Mutable state escapes wrapped inside a list |
| **Mutable child** | `return List.copyOf(mutableItems);` | List is snapshotted, yet elements stay mutable |

### Counterexample: Wrapping a List Is Not Enough

~~~java
static List<List<String>> wrongResult() {
    List<String> internal = new ArrayList<>();
    internal.add("A");

    return List.of(internal);
}
~~~

`List.of(internal)` forbids adding/removing on **the outer list**, yet callers can still mutate `internal`:

~~~java
List<List<String>> output = wrongResult();
output.get(0).add("B"); // Allowed: inner list is mutable.
~~~

If returning a single list of names, return `List.copyOf(internal)` directly. For nested structures, snapshot at **every mutable layer involved**, or use immutable element types.

## 17. Ownership: A More Practical Rule Than "Ban All Mutation"

**Ownership** asks: "who is permitted to modify this object, for how long, and who knows about it?"

Three common ownership models:

1. **Exclusively owned data:** a function creates an accumulator and holds the sole reference. Local mutation stays easy to control.
2. **Transferred ownership:** after handing data to a new owner, the previous owner must stop mutating (requires explicit contracts or language support).
3. **Shared data:** multiple components hold references; mutation requires synchronization and consistency contracts.

Java lacks compile-time ownership/borrow checking like some languages. We must enforce contracts using **encapsulation, defensive copying, API discipline, and tests**.

### Ownership Transfer That the Compiler Cannot Enforce

~~~java
List<String> mutable = new ArrayList<>();
mutable.add("A");

SomeService service = new SomeService(mutable);

mutable.add("B"); // Java allows this while mutable stays in scope.
~~~

`SomeService` is an illustrative type. If its constructor assumes "ownership was transferred" without copying or strict rules, callers can break that assumption. In public Java APIs, **defensive copying is far more reliable than comments asking callers not to mutate**.

## 18. API Immutability and Algorithmic Mutation Are Two Separate Layers

Summing in two ways:

~~~java
static long sumPureStyle(List<CartLine> lines) {
    return lines.stream()
        .mapToLong(line -> Math.multiplyExact(
            line.unitPriceCents(), line.quantity()
        ))
        .reduce(0L, Math::addExact);
}
~~~

~~~java
static long sumWithLocalMutation(List<CartLine> lines) {
    long total = 0L;

    for (CartLine line : lines) {
        long amount = Math.multiplyExact(
            line.unitPriceCents(), line.quantity()
        );
        total = Math.addExact(total, amount);
    }

    return total;
}
~~~

Both methods:

- Leave `lines` and every `CartLine` untouched.
- Neither read nor write global state.
- Follow the exact same formula and overflow policy.
- Return identical outputs or throw `ArithmeticException` on stable inputs (watch ordering if inputs trigger multiple distinct errors).

A **shared contract test suite** can verify both. When optimization matters, JMH answers how `Stream` differs from loops on the chosen workload.

**Having `var`, `for`, or local assignments does not by itself determine whether a function is pure at its boundary.**

## 19. Local Mutation Inside Folds or Collectors

Java `Stream` can use a **mutable accumulator** internally to construct collections:

~~~java
List<String> skus = lines.stream()
    .map(CartLine::sku)
    .toList();
~~~

`Stream.toList()` returns an API-unmodifiable list (Java 17). Under the hood, the implementation may use mutable buffers during collection. That **does not contradict the immutable-output contract**.

A collector can also accumulate in a local mutable container:

~~~java
List<String> skus = lines.stream()
    .map(CartLine::sku)
    .collect(java.util.stream.Collectors.toCollection(
        ArrayList::new
    ));
~~~

The result of `toCollection(ArrayList::new)` **is mutable**. To publish a snapshot:

~~~java
List<String> safeSkus = List.copyOf(skus);
~~~

### Important Rule for Parallel Streams

A `Collector` defines `supplier`/`accumulator`/`combiner`/`finisher`. Using mutable containers **is not inherently wrong**, provided it honors the `Collector` contract: each accumulating container is managed according to stream mechanics, the combiner merges cleanly, and no single unsynchronized `ArrayList` is shared across workers.

Counterexample:

~~~java
List<String> shared = new ArrayList<>();

lines.parallelStream().forEach(
    line -> shared.add(line.sku())
);
~~~

`ArrayList` is not thread-safe; concurrent callbacks introduce data races and corrupted outputs. Even `synchronizedList` or `ConcurrentLinkedQueue` does not preserve **encounter order** automatically, and shared mutation degrades throughput.

To collect safely, use a proper collector or let `Stream` handle collection:

~~~java
List<String> safe = lines.parallelStream()
    .map(CartLine::sku)
    .toList();
~~~

Adding `parallel()` does not automatically improve speed. Small datasets and split/merge overhead can make it slower even when correct.

## 20. Side Effects Inside `map` Are Not Encapsulated Mutation

A lambda that looks pure while sneaking in input mutation:

~~~java
List<MutableItem> items = getMutableItems();

List<Integer> quantities = items.stream()
    .map(item -> {
        item.setQuantity(item.quantity() + 1);
        return item.quantity();
    })
    .toList();
~~~

`getMutableItems` is illustrative. The callback mutates **objects shared via input**; callers holding `items` observe altered state. Re-running or parallelizing the pipeline changes behavior.

Contrast with:

~~~java
record ItemSnapshot(String id, int quantity) {}

List<ItemSnapshot> updated = oldItems.stream()
    .map(item -> new ItemSnapshot(
        item.id(),
        Math.addExact(item.quantity(), 1)
    ))
    .toList();
~~~

`oldItems` holds immutable `ItemSnapshot`s. Each output element is a fresh value; inputs and list stay intact. Whether allocations increase or drop compared to another approach is a **performance question**, not an excuse to discard data contracts.

### `peek` Is Not a Side-Effect Control Mechanism

Streams may evaluate lazily and skip elements; terminal short-circuiting might never invoke all callbacks. Never rely on `peek(auditService::record)` as **proof that auditing occurred**. Separate pure decisions from writes in the imperative shell with explicit retry/transaction contracts.

## 21. Value Equality and Risks of Using Mutable Objects as Map Keys

When treating objects as values, comparing by **stable content** is essential. Records generate `equals`/`hashCode` from components:

~~~java
record ProductKey(String sku, String warehouseId) {}

ProductKey a = new ProductKey("SKU-1", "WH-01");
ProductKey b = new ProductKey("SKU-1", "WH-01");

System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

If a mutable object serves as a `HashMap` key and a `hashCode`-contributing field mutates after insertion, normal lookups can fail to locate it:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(code, that.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

MutableKey key = new MutableKey("A");
Map<MutableKey, Integer> counts = new HashMap<>();
counts.put(key, 10);

key.code = "B"; // Breaks stable-key invariant while in the map.
~~~

Exact symptoms depend on map implementation and state; **you do not need a lucky failure output** to know this design is broken. `Map`/hashing contracts assume stable key equality and hashes throughout storage.

### Records Can Also Hold Mutable References

~~~java
record ArrayKey(int[] values) {}
~~~

Arrays use identity-based `equals` unless deep content equality is written explicitly. Records do not turn arrays into element-wise value keys. For array-backed values, wrap with **two-way copying plus content-based `equals`/`hashCode`**, or switch to suitable immutable value types.

**Using `record` alone does not guarantee sound value semantics for every component.**

## 22. Immutable Snapshots Support Shared Reads, Not All Concurrent Operations

Once a `Cart` is fully constructed with immutable components, multiple threads can **read the same snapshot without locks guarding against data mutation**.

Still, distinguish:

- **Snapshot data never mutates:** concurrent reads of the object are safe regarding internal state.
- **Publication/visibility:** other threads must acquire the reference through a mechanism providing proper memory visibility.
- **Updating a shared reference variable:** multiple writers still need coordination to avoid lost updates.
- **Business atomicity:** multi-resource coordination or complex transactions may still be required.

### Do Not Store Shared References Carelessly

~~~java
final class UnsafeCartHolder {
    private Cart current = new Cart(List.of(), 0L);

    Cart snapshot() {
        return current;
    }

    void replace(Cart replacement) {
        current = replacement;
    }
}
~~~

If multiple threads call `snapshot`/`replace` without proper synchronization, a **data race** on `current` prevents reliable update visibility. Having an immutable `Cart` does not make **swapping references** thread-safe on its own.

### Publication and Mutation Are Separate Questions

`final` fields and immutable record constructors help construct consistent objects, yet storing references in **shared mutable fields** still requires deliberate publication/update design (`volatile`, `synchronized`, `AtomicReference`, or an actor/mailbox, depending on access patterns).

## 23. `AtomicReference`: Swapping Immutable Snapshots Across Threads

For an in-memory aggregate, one option is swapping **the whole snapshot** atomically via a reference:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class CartStore {
    private final AtomicReference<Cart> state =
        new AtomicReference<>(new Cart(List.of(), 0L));

    public Cart snapshot() {
        return state.get();
    }

    public Cart add(CartLine line) {
        Objects.requireNonNull(line, "line");

        return state.updateAndGet(
            current -> addLine(current, line)
        );
    }
}
~~~

`addLine` comes from section 13. `AtomicReference.updateAndGet` can re-invoke the update function on CAS (*compare-and-set*) contention, so the lambda must **never carry non-repeatable side effects**.

### What Is Guaranteed?

- Each successful update switches the reference to **one complete `Cart` snapshot**.
- `get` reads a reference published with proper atomic/volatile visibility.
- Two threads adding lines do not blindly overwrite each other via unsynchronized `get→set`; CAS retries compute on the latest snapshot.
- Callers retaining an earlier snapshot keep reading it untouched by newer versions.

### What Is Not Guaranteed?

- No distributed transaction across databases, Kafka, or payment gateways.
- No guarantee that the update lambda executes **strictly once**.
- No guarantee that unrelated actions happen atomically with the `Cart` update.
- No persistence/recovery across restarts.
- No automatic race prevention on **other objects** outside `state`.

### Counterexample: Side Effects Inside the Update Function

~~~java
// Do not do this:
state.updateAndGet(current -> {
    paymentClient.charge(card, amountCents);
    return addLine(current, line);
});
~~~

`paymentClient`, `card`, and `amountCents` are illustrative dependencies/data. When CAS fails, the updater can run again and **charge twice**. Keep the updater a pure state transition; orchestrate payments in a separate workflow with idempotency keys and durable state.

## 24. Lost Updates and Versions: Two Stale Snapshots Do Not Auto-Merge

Suppose two requests read the same cart:

~~~text
T0: current = Cart(revision=4, lines=[A])

Request 1 reads revision 4 ──► wants to add B
Request 2 reads revision 4 ──► wants to add C

Request 1 builds Cart(revision=5, lines=[A,B])
Request 2 builds Cart(revision=5, lines=[A,C])
~~~

If both use plain `set` on a shared reference or a DB `UPDATE` without checking revision, the later request **overwrites** the earlier one. Snapshot immutability does not prevent lost updates.

### Conditional Compare-and-Set

~~~java
static boolean tryReplaceCart(
    java.util.concurrent.atomic.AtomicReference<Cart> state,
    Cart expected,
    Cart replacement
) {
    return state.compareAndSet(
        expected,
        replacement
    );
}
~~~

Callers must decide to retry, merge, or reject when CAS fails. `compareAndSet` compares **expected reference identity**, not `Cart.equals`; this suits many in-memory snapshot stores, yet should be stated explicitly.

In a database, optimistic locking uses a conditional update like:

~~~sql
UPDATE carts
SET payload = ?, revision = revision + 1
WHERE cart_id = ? AND revision = ?
~~~

Then check updated row count to detect conflicts. This is a **contract illustration in SQL**, not copy-paste syntax for every database/schema. Incrementing `revision` and updating `payload` must execute inside an appropriate transaction.

**Immutable state transitions ≠ multi-writer synchronization.** They are two complementary design layers.

## 25. Encapsulated Mutation in a Synchronized Service

Not every service needs `AtomicReference<Cart>`. Sometimes a stateful component guards internal changes with locks:

~~~java
final class CartSession {
    private Cart current = new Cart(List.of(), 0L);

    public synchronized Cart snapshot() {
        return current;
    }

    public synchronized Cart add(CartLine line) {
        current = addLine(current, line);
        return current;
    }
}
~~~

Callers receive only immutable `Cart`s; the mutable component owns the private `current` field, with all accesses synchronized in this example.

Comparison:

| Implementation | Fits Well When | Watch Out For |
| --- | --- | --- |
| `AtomicReference.updateAndGet` | Transitions can safely retry; want CAS | Updaters must stay pure/idempotent under retries |
| `synchronized` + field | Short critical sections; clear lock scope | Never hold locks across slow I/O or untrusted callbacks |
| Actor / single owner | One thread/actor owns state via serialized messages | Queues, ordering, failure/restart policies |
| Database transactions | Multiple workers/processes; durable state | Isolation, conflicts, retries, and schemas |

**Encapsulating mutation** means callers cannot freely mutate internal objects and all state changes flow through a controlled API. It does not mean the component is a pure function or free of concurrency issues.

## 26. Caches: Internal Mutation Can Still Pair with Immutable APIs

A cache is intentionally mutable state. Example:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class ProductCatalogCache {
    private final Map<String, ProductView> cache =
        new ConcurrentHashMap<>();

    ProductView get(String sku) {
        return cache.get(sku);
    }

    void put(ProductView value) {
        cache.put(value.sku(), value);
    }
}
~~~

Here `ProductView` **must be a truly immutable value object** (such as a record with immutable fields). If `ProductView` holds `List<MutablePrice>`, `ConcurrentHashMap` protects only the map structure, not the immutability of cached values.

### Cache Mutation Is Not Necessarily a Domain Violation

A domain lookup may consult a cache for performance. Yet if results depend directly on mutable/evictable cache state without a consistency guarantee, avoid labeling the entire lookup a **pure function** in the strict sense.

Separate layers:

~~~text
loadPriceFromRepository (I/O, cache)
             │
             ▼
        PriceSnapshot
             │
             ▼
calculateDiscount (pure)
             │
             ▼
       DiscountedPrice
~~~

Keep caching in the **imperative shell**, and pass immutable snapshots into the **functional core**. That preserves both caching speed and pure testability.

## 27. Local Mutation with Async Tasks: State Lifetime Can Extend

A list/array created inside a method looks local, yet if captured by an asynchronous lambda, it **escapes the call's temporal scope**:

~~~java
static java.util.concurrent.CompletableFuture<Integer> badAsync() {
    List<Integer> working = new ArrayList<>();

    var future = java.util.concurrent.CompletableFuture
        .supplyAsync(() -> working.size());

    working.add(10);
    return future;
}
~~~

This introduces a **data race** on `ArrayList`: the async task may read before or after `add` without synchronization. A `working` variable declared locally in source code does not mean its referenced object **is accessed by only one thread**.

### Snapshot Before Dispatching

~~~java
static java.util.concurrent.CompletableFuture<Integer> goodAsync() {
    List<Integer> working = new ArrayList<>();
    working.add(10);

    List<Integer> snapshot = List.copyOf(working);
    return java.util.concurrent.CompletableFuture
        .supplyAsync(snapshot::size);
}
~~~

The async task reads only a finalized snapshot and never mutates it. If elements inside are mutable, deeper protection is still needed.

### Async Does Not Imply Thread Safety

`CompletableFuture` coordinates task completion without turning captured objects immutable. Always design:

- **When** data is snapshotted.
- Who owns state after submission.
- Whether any callback mutates shared objects.
- Whether tasks can retry or cancel.
- Who closes resources and when.

Reason by **reference lifetime and concurrency boundaries**, not merely variable declaration scope.

## 28. Exceptions and Partial Mutation: Safe Boundaries on Failure

If an operation mutates a shared aggregate step by step:

~~~java
void wrongBatchUpdate(List<CartLine> shared, List<CartLine> incoming) {
    for (CartLine line : incoming) {
        shared.add(line);
        validateSomethingThatCanThrow(line);
    }
}
~~~

`validateSomethingThatCanThrow` is illustrative; if line 3 throws, `shared` already contains two newly added lines. Callers observe a **half-updated state** even when the requirement is "all-or-nothing import".

A locally staged approach:

~~~java
static Cart validateThenImport(
    Cart before,
    List<CartLine> incoming
) {
    Objects.requireNonNull(before, "before");
    Objects.requireNonNull(incoming, "incoming");

    List<CartLine> candidate = new ArrayList<>(before.lines());
    for (CartLine line : incoming) {
        validateLine(line);
        candidate.add(line);
    }

    long revision = Math.addExact(
        before.revision(), 1L
    );
    return new Cart(candidate, revision);
}
~~~

Here `validateLine` represents application-defined validation; the snippet illustrates **staging structure**. If validation throws, `candidate` is discarded and `before` stays untouched.

### Relationship to Transactions

Local staging yields **atomicity of the returned value**: callers receive either a complete snapshot or an error with no new output. It **does not roll back** external I/O already executed before failure (DB writes, emails, payments).

If database operations are involved, apply transactions, outbox patterns, or idempotency as required. Returning an immutable `Cart` never makes external resources atomic by itself.

## 29. Persistent Data Structures and Structural Sharing

Updating an immutable value need not clone the entire object graph. A **persistent data structure** retaining old versions uses **structural sharing**: new versions reuse unchanged branches.

Example of updating one leaf node in a tree:

~~~text
Before:                     After:
          Root                      Root'
         /    \                    /     \
       A       B                 A       B'
      / \     / \               / \     / \
     C   D   E   F             C   D   E   F'

A, C, D, and E can be shared nodes.
Only root and nodes along the path to F' must change.
~~~

With balanced trees, updating a branch allocates nodes proportional to height instead of copying everything. Persistent vectors and maps apply similar ideas, each with **specific layouts, costs, and guarantees**; never assume every operation is automatically `O(log n)`.

### Structural Sharing Is Safe Only When Shared Parts Are Immutable

If two snapshots share a mutable node, mutating that node alters **both versions**. Persistent structures must keep reused subparts immutable or unmodifiable once published.

### Pragmatic Selection

- **Small lists, rare updates:** `List.copyOf` or record copying usually suffices.
- **Batch building a value:** local mutable builder followed by freeze.
- **Many versions of large collections:** evaluate persistent vectors/maps/trees.
- **Single owner mutating frequently:** an encapsulated mutable representation can fit better if observable contracts remain clear.

Do not pull a persistent-collections library into a codebase just because a 10-element `ArrayList` needs one element appended.

## 30. Performance: Copies, Allocations, and Lifetimes

Comparing strategies on the same workload:

| Strategy | Typical Costs to Watch | Benefits |
| --- | --- | --- |
| Full copy on every update | O(n) in size, repeated copying | Easy to reason about, independent snapshots |
| Local mutable builder + single freeze | O(n) buffer, single final copy/freeze | Great for batches, avoids intermediate snapshots |
| Persistent collection | New path nodes, pointer indirection | Many versions, structural sharing |
| Mutable aggregate + lock/actor | Minimal copying, lock/ownership overhead | Frequent edits, one clear owner |
| Atomic immutable snapshot | Copy/transition + CAS retry contention | Stable reader snapshots, atomic single-ref swap |

Do not treat this table as a universal speed ranking. Outcomes depend on:

- Data size and shape.
- Read/write ratio and thread contention.
- How often old snapshots stay retained.
- HotSpot JIT, escape analysis, GC, and cache locality.
- Validation or domain computation costs per update.
- Whether elements are primitives, wrappers, or heavy objects.

### Allocation Rate vs. Retained Memory

One algorithm allocates many short-lived objects collected cheaply; another allocates fewer objects yet pins them indefinitely in caches. **B/op**, GC activity, and heap footprint measure distinct aspects.

When performance matters, benchmark pure steps with **JMH** on representative workloads and **load-test** concurrent services. Implement both variants with **identical semantics and inputs** before measuring—never guess solely from seeing `new` or `Stream` in source code.

## 31. Designing APIs to Show Which Operations Create New Values

A clear API tells users whether a method:

- **Returns a snapshot**: `cart.snapshot()`, `currentCart()`, `readState()`.
- **Creates a new value**: `cart.withLineAdded(line)`, `calculateTotals(cart)`.
- **Mutates owned state**: `store.add(line)`, `repository.save(cart)`.
- **Performs side effects**: `publishOrderCreated(event)`, `chargePayment(request)`.

For example:

~~~java
Cart updated = addLine(existing, line);
~~~

signals that input and output are distinct values, whereas:

~~~java
cartStore.add(line);
~~~

signals mutating internal store state. Naming alone does not prove contracts, yet cuts the risk of **callers mistaking a state-mutating command for a pure query**.

### Avoid Names That Blur Ownership

| Ambiguous Name | Reasoning Error | Clearer Name / Contract |
| --- | --- | --- |
| `getItems()` returning internal mutable list | Callers mutate aggregate state | `itemsSnapshot()` or immutable return type |
| `updateCart(cart,line)` | Unclear if mutates `cart` or returns new `Cart` | `withLineAdded`, or `cartStore.addLine` |
| `calculateTotal` mutating shared `cachedTotal` | Query hides a side effect | Separate pure calculation and owned caching |
| `merge` mutating an input | Callers cannot tell which copy changed | `mergeToNewValue` or explicit command |
| `createImmutableView` wrapping mutable source | "Immutable" mistaken for snapshot | `unmodifiableViewOf` when returning a view |

Avoid mechanically slapping `Immutable` onto every class name. If an object has mutable fields protected only by hiding references, document **encapsulation/ownership** instead of claiming the whole graph is deeply immutable.

## 32. Functional Core / Imperative Shell: Two Coordinating Layers

Every real system **must perform state changes**: accepting requests, writing databases, emitting events, updating metrics. FP does not aim to erase real-world changes, but to **separate pure calculation from effect orchestration**.

~~~text
HTTP request / message
         │
         ▼
      Imperative shell
   ├── read dependencies and Clock
   ├── fetch snapshot from repository
   │
   ▼
      Functional core
   ├── validate input
   ├── calculate totals
   ├── derive next Cart snapshot
   └── construct command/event values
         │
         ▼
      Imperative shell
   ├── optimistic lock / transaction
   ├── save state / outbox
   └── send response
~~~

Inside the **functional core**, a helper may use a local mutable accumulator **without leaking mutation**. Inside the **imperative shell**, components such as repositories, caches, and connection pools stay intentionally mutable under clear consistency and ownership contracts.

### Do Not Treat the Shell as Mere `println` Calls

The imperative shell handles real operational concerns:

- Bounded, conditional retries.
- Deadlines/timeouts and cancellation.
- Transaction boundaries and infrastructure errors.
- Idempotency when operations can repeat.
- Resource acquisition–use–release.
- Metrics, tracing, and data redaction.

None of these problems are **solved automatically** by immutable value updates. You need both clean value modeling and sound effect orchestration.

## 33. Complete Java 17 Program: Snapshots + Local Builder + State Store

Here is a **self-contained** version saveable as `ImmutableChoiceLab.java`. It demonstrates four layers of responsibility:

1. `Line`, `Cart`, and `Totals` are **immutable values**.
2. `addLine` is a **pure state transition** returning a new `Cart`.
3. `CartBuilder` uses **local mutation** and emits only a snapshot.
4. `CartStore` maintains a **CAS-synchronized mutable reference** to immutable state.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class ImmutableChoiceLab {
    private ImmutableChoiceLab() {}

    record Line(String sku, int quantity, long unitPriceCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0 ||
                unitPriceCents < 0L) {
                throw new IllegalArgumentException("invalid line");
            }
        }
    }

    record Cart(List<Line> lines, long revision) {
        Cart {
            lines = List.copyOf(lines);
            if (revision < 0L) {
                throw new IllegalArgumentException(
                    "negative revision"
                );
            }
        }
    }

    record Totals(long payableCents, long totalQuantity) {}

    static Cart addLine(Cart before, Line line) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(line, "line");

        List<Line> next = new ArrayList<>(before.lines());
        next.add(line);
        return new Cart(
            next,
            Math.addExact(before.revision(), 1L)
        );
    }

    static Totals summarizeWithLocalMutation(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long payableCents = 0L;
        long quantity = 0L;

        for (Line line : cart.lines()) {
            payableCents = Math.addExact(
                payableCents,
                Math.multiplyExact(
                    line.unitPriceCents(),
                    line.quantity()
                )
            );
            quantity = Math.addExact(
                quantity,
                (long) line.quantity()
            );
        }

        return new Totals(payableCents, quantity);
    }

    static Totals summarizeWithStreams(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long amount = cart.lines().stream()
            .mapToLong(line -> Math.multiplyExact(
                line.unitPriceCents(),
                line.quantity()
            ))
            .reduce(0L, Math::addExact);

        long quantity = cart.lines().stream()
            .mapToLong(Line::quantity)
            .reduce(0L, Math::addExact);

        return new Totals(amount, quantity);
    }

    static final class CartBuilder {
        private final List<Line> working = new ArrayList<>();
        private boolean built;

        CartBuilder add(Line line) {
            ensureOpen();
            working.add(Objects.requireNonNull(line, "line"));
            return this;
        }

        Cart build(long revision) {
            ensureOpen();
            Cart result = new Cart(working, revision);
            built = true;
            return result;
        }

        private void ensureOpen() {
            if (built) {
                throw new IllegalStateException(
                    "builder already finalized"
                );
            }
        }
    }

    static final class CartStore {
        private final AtomicReference<Cart> current =
            new AtomicReference<>(
                new Cart(List.of(), 0L)
            );

        Cart snapshot() {
            return current.get();
        }

        Cart add(Line line) {
            Objects.requireNonNull(line, "line");
            return current.updateAndGet(
                before -> addLine(before, line)
            );
        }
    }

    private static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Line a = new Line("A", 2, 1_000L);
        Line b = new Line("B", 3, 500L);

        List<Line> input = new ArrayList<>();
        input.add(a);

        Cart before = new Cart(input, 0L);
        input.add(b); // Cannot mutate before.
        check(before.lines().size() == 1, "copy on input");

        Cart after = addLine(before, b);
        check(before.lines().size() == 1, "old snapshot");
        check(after.lines().size() == 2, "new snapshot");
        check(after.revision() == 1L, "revision");

        Totals expected = new Totals(3_500L, 5L);
        check(
            summarizeWithLocalMutation(after).equals(expected),
            "local mutation summary"
        );
        check(
            summarizeWithStreams(after).equals(expected),
            "stream summary"
        );

        boolean outputIsUnmodifiable = false;
        try {
            after.lines().add(a);
        } catch (UnsupportedOperationException ex) {
            outputIsUnmodifiable = true;
        }
        check(outputIsUnmodifiable, "immutable output list");

        CartBuilder builder = new CartBuilder();
        Cart built = builder.add(a).add(b).build(1L);
        check(built.equals(after), "builder snapshot");

        boolean builderIsClosed = false;
        try {
            builder.add(a);
        } catch (IllegalStateException ex) {
            builderIsClosed = true;
        }
        check(builderIsClosed, "builder ownership");

        CartStore store = new CartStore();
        Cart oldStoreSnapshot = store.snapshot();
        Cart newStoreSnapshot = store.add(a);
        check(oldStoreSnapshot.lines().isEmpty(), "store old");
        check(newStoreSnapshot.lines().size() == 1, "store new");

        System.out.println("payableCents = " +
            expected.payableCents());
        System.out.println("totalQuantity = " +
            expected.totalQuantity());
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run with **JDK 17**:

~~~bash
javac --release 17 ImmutableChoiceLab.java
java ImmutableChoiceLab
~~~

Expected output:

~~~text
payableCents = 3500
totalQuantity = 5
ALL CHECKS PASSED
~~~

**No external dependencies or preview features needed.** This example illustrates the mechanism, not a production library addressing persistence, transactions, or full concurrency edge cases.

### Why Do Both Summary Functions Implement the Same Business Logic?

`summarizeWithLocalMutation` and `summarizeWithStreams` share the same unit prices, quantities, and overflow checks. The difference is **implementation**, not domain formula. Benchmarking to optimize speed is justified only after proving **identical outputs and identical failure modes across valid and boundary inputs**.

### Why Does the Demo Include a Mutable `CartStore`?

A system has to store **the current cart** somewhere. Keeping the mutable reference in a dedicated store component while making `Cart` immutable separates **"what is the value?"** from **"who decides when to publish the next version?"**.

## 34. How to Test Immutability and Ownership Contracts

Some design flaws slip past merely asserting a total of 3500. You must test **who still holds write capability** and whether snapshots stay stable.

### Group A — Input Cannot Alter the Snapshot

~~~java
List<Line> source = new ArrayList<>();
source.add(new Line("A", 1, 100L));

Cart cart = new Cart(source, 0L);
source.add(new Line("B", 1, 200L));

if (cart.lines().size() != 1) {
    throw new AssertionError("input alias leaked");
}
~~~

### Group B — Cannot Mutate Through Returned Results

~~~java
try {
    cart.lines().clear();
    throw new AssertionError("list should be unmodifiable");
} catch (UnsupportedOperationException expected) {
    // Matches List snapshot contract.
}
~~~

### Group C — Updates Leave Old Values Untouched

~~~java
Cart newer = addLine(
    cart,
    new Line("C", 1, 300L)
);

if (cart.lines().size() != 1 ||
    newer.lines().size() != 2) {
    throw new AssertionError("snapshots are not independent");
}
~~~

### Group D — Pure Calculations Do Not Mutate Input

~~~java
Cart savedBefore = cart;
Totals first = summarizeWithLocalMutation(cart);
Totals second = summarizeWithLocalMutation(cart);

if (!first.equals(second) ||
    !cart.equals(savedBefore)) {
    throw new AssertionError("unexpected change");
}
~~~

Checking `cart.equals(savedBefore)` alone is weak because both refer to **the exact same object**. Better proof comes from defining `Cart` as an immutable value object, verifying known field values, and confirming **no mutation paths exist** on the component. When testing a mutable class, take an **independent deep snapshot** of state before calling.

### Group E — Errors Leave No Half-Baked State

Construct a three-line batch where the last line violates policy. Call `validateThenImport` and verify:

- The method throws or returns an error per contract.
- `before` retains its original value.
- No new snapshot is published.
- If I/O occurred before failure, write separate transaction/compensation tests; never assume local staging rolls back I/O.

### Group F — Concurrency Converges on the Right Final Result

For `CartStore`, launch two threads adding two distinct lines using a `CountDownLatch` starting gate, wait for completion, and assert that the final snapshot contains **both lines**. That proves stronger properties than counting callbacks, as it checks **final state**. Still, passing one concurrency test is not formal proof over all schedules; the CAS design and pure updater contract remain the primary foundation.

## 35. API Contracts and Property Tests Across Both Strategies

When comparing **total immutability** and **encapsulated local mutation**, state properties independent of implementation.

### Law 1 — Inputs Stay Unchanged

\[
before = snapshot,\quad after = addLine(before,line)
\]

implies:

\[
before.lines = snapshot.lines
\]

by value after a successful call.

### Law 2 — Adds Exactly One Line

Given `n` lines before adding, `after` holds `n+1` lines with the new line appended at the end (under the demo's contract).

### Law 3 — Total Equals the Sum of All Lines

\[
payableCents(cart) =
\sum_{line\in cart.lines}
line.quantity \times line.unitPriceCents
\]

within non-overflowing arithmetic range; on overflow, fail explicitly instead of wrapping silently.

### Law 4 — Two Implementations Compute the Same Operation

\[
summarizeWithLocalMutation(cart)=
summarizeWithStreams(cart)
\]

for every valid `Cart` where computation succeeds; overflow cases must also match in **error type**.

### Law 5 — Builders and Copy-on-Write Agree

If a builder appends `a, b, c` and builds with a valid revision, the result equals constructing a new `Cart` from `List.of(a, b, c)` with the same revision.

**Property-based testing** can generate varied quantities, prices, and list sizes, provided generators exclude or explicitly cover overflows, nulls, and invalid SKUs. A property with sloppy preconditions will report false failures.

## 36. Decision Matrix: Total Immutability vs. Local Mutation?

Ask questions in order from **semantics** down to **optimization**:

| Question | Signals Favoring Immutability | Signals Favoring Encapsulated Local Mutation |
| --- | --- | --- |
| Is data a public value snapshot? | Many readers, history, value-keyed caches | Builder exists only prior to publication |
| Do outsiders hold aliases? | Yes, writers hard to constrain | No; single owner is unambiguous |
| Must old versions remain usable? | Undo / audit / optimistic updates | Only final batch output is needed |
| Is there concurrency? | Heavy shared reads, safe snapshots | Mutation isolated to one actor, lock, or thread |
| Is the collection large? | Persistent structures help when retaining many versions | One-shot builder beats copying every step |
| Are updates frequent sequentially? | Event-driven copy-on-write if every event matters | Batch when contract requires one commit |
| What if exceptions happen mid-way? | Old snapshots stay automatically intact | Stage locally and commit once |
| Is there I/O or transactions? | Decision values can stay immutable | Mutable stores/commands require transactions |
| Are there mutable child objects? | Need deep freeze or immutable elements | Keep private and never leak references |
| Need CPU/GC tuning? | Benchmark immutable structures on real load | Benchmark local-mutation alternatives too; never guess |

### Concise Selection Rule

**Default to immutability for values crossing boundaries or shared across consumers.** Permit **mutation inside short-lived, unobservable, single-owner scopes**, especially for constructing or aggregating data. When an object **genuinely must maintain long-lived mutable state**, encapsulate it behind a synchronized service, actor, or store and publish safe snapshots where fitting.

None of this forces creating an `ImmutableCartBuilderFactoryStrategy` class or pulling in a heavy FP library. Pick the **smallest abstraction that faithfully expresses the contract**.

## 37. Common Misconceptions and Pitfalls

| Claim / Mistake | Why Is It Wrong? | Remedy |
| --- | --- | --- |
| "`final` makes an object immutable." | `final` only blocks reference reassignment | Inspect mutating APIs and aliases |
| "Records are deeply immutable by default." | Components can hold mutable arrays/lists/objects | Defensive copy and immutable elements |
| "`unmodifiableList` is a snapshot." | Views reflect later mutations to backing lists | Use `List.copyOf` when a snapshot is needed |
| "`List.copyOf` always deep-copies." | Only snapshots outer collection structure | Freeze/copy mutable elements individually |
| "`List.copyOf` always allocates a new object." | May reuse an existing unmodifiable collection | Rely on contract, never identity |
| "No mutations through accessor means immutable." | Callers holding source aliases can still mutate | Copy on input and output as needed |
| "Arrays inside records are safe." | Arrays are mutable and accessors expose references | Clone in both directions |
| "No setters means immutable." | Mutable children, callbacks, or native resources may exist | Inspect the entire state graph |
| "Record `equals` compares arrays by content." | Array components use reference equality unless overridden | Wrap in value types or write custom equality |
| "Every assignment destroys purity." | Local mutable accumulators can be externally unobservable | Separate implementation from boundaries |
| "Using `Stream` guarantees purity." | Callbacks can mutate shared state or run I/O | Separate functional core from effects |
| "Every step must copy the list." | Incurs O(n²) cost on batch assembly | Local builder + single freeze |
| "Local mutation is always safe." | References can escape via callbacks/futures/fields | Audit ownership and lifetime |
| "Local variables cannot have data races." | Local objects can be captured by concurrent tasks | Snapshot first or synchronize |
| "Immutable snapshots remove all sync needs." | Shared references still need safe publication/swaps | `volatile`/`AtomicReference`/lock/actor |
| "`AtomicReference` makes everything atomic." | Only coordinates a single reference per contract | Transactions across multiple resources |
| "`updateAndGet` runs the lambda once." | CAS retries can invoke it repeatedly | Pure updater, no payment/log effects |
| "CAS retries automatically retry HTTP cleanly." | Gives no idempotency/retry semantics for external I/O | Separate orchestration with idempotency |
| "Incrementing revision prevents lost updates." | Concurrent requests can mint identical revisions from old state | Conditional update / version check |
| "`ConcurrentHashMap` makes all values thread-safe." | Mutable values inside can still race | Store immutable values/snapshots |
| "Immutability eliminates all bugs." | Overflows, invalid data, stale caches remain | Error contracts and tests |
| "Local staging rolls back the DB." | Only discards unpublished in-memory changes | Transactions / compensation / outbox |
| "Swapping a store snapshot = exactly once." | Network retries/timeouts can redeliver commands | Idempotency and state checks |
| "Persistent structures copy everything every time." | Structural sharing reuses unchanged branches | Evaluate actual implementation |
| "Structural sharing works with mutable nodes." | Mutating a shared node corrupts both snapshots | Share only immutable parts |
| "Fewer objects always mean faster code." | CPU, cache, GC, and lifetimes interact | Benchmark on realistic workloads |
| "JMH proves end-to-end API latency wins." | Microbenchmarks exclude I/O, queues, and network | Load-test end to end when needed |
| "`Collections.unmodifiableList` accepts null cleanly." | Fails on null source; views carry specific contracts | Define null policies explicitly |
| "If nothing keeps old state, immutability is pointless." | Callbacks/monitoring/audits might retain it | Map out lifecycles and consumers |
| "Any mutation anywhere means FP failed." | Real systems must emit effects | Design clean boundaries and ownership |

**Class names, keywords, and syntax never magically create immutability.** Correctness comes from **blocking, isolating, or coordinating every mutation path under an explicit contract**.

## 38. Practice Exercises

All exercises use **Java 17**. For each, state **input/output types, data ownership, failure behavior, and test evidence**. Keep semantics fixed before benchmarking optimizations.

### Exercise 1 — `final` and Mutable Objects

Create `final List<String> names = new ArrayList<>()`. Add two items, then attempt reassigning a new reference. Explain why `names.add(...)` compiles while reassigning `names` fails, and why "final variable" must not be confused with "immutable object".

### Exercise 2 — Record Holding a `List`

Write `record Team(String name,List<String> members)` without defensive copying. Construct a `Team` from an `ArrayList`, mutate the source list, and observe the record. Then add a compact constructor `members = List.copyOf(members)` and write a test proving the snapshot stays unchanged.

### Exercise 3 — Unmodifiable View vs. Copy

Starting from an `ArrayList<Integer>`, build:

~~~java
List<Integer> view =
    java.util.Collections.unmodifiableList(source);
List<Integer> snapshot = List.copyOf(source);
~~~

Modify `source`, then write assertions on both variables. Why do both reject `add`, yet only one provides snapshot semantics?

### Exercise 4 — Mutable Elements Inside a Snapshot

Create `List<MutableItem>`, call `List.copyOf`, and mutate an element's `quantity` via the original reference. Design `ImmutableItem` so the snapshot preserves values; write a test confirming quantities stay unchanged after source mutation.

### Exercise 5 — Arrays in Records

Write `record Payload(byte[] bytes)` and test mutating the array before and after construction. Update the record to clone in both constructor and accessor. Test aliasing in both directions. If byte arrays reach hundreds of MB, discuss copy costs and confining ownership to a bounded component.

### Exercise 6 — Immutable Values with Domain Invariants

Write `CartLine(String sku,int quantity,long unitPriceCents)`. Reject blank SKUs, non-positive quantities, and negative unit prices. Explain why writing a `record` alone does not enforce these rules.

### Exercise 7 — Copy-on-Write and History

Write `Cart addLine(Cart before,CartLine line)`. Starting from a one-line `before`, call it twice to derive two distinct versions. Verify old snapshots stay untouched, revisions increment properly, and line ordering holds. Never call `before.lines().add(...)`.

### Exercise 8 — The O(n²) Copying Problem

Build `n` product names two ways:

1. On every step, copy the entire list and append one name.
2. Use a local `ArrayList` and call `List.copyOf` once.

Count reference copies as a function of `n`; derive the sum formula from section 10. No benchmark is needed to see the algorithmic complexity bound.

### Exercise 9 — Single-Use Builder

Implement `CartBuilder` from section 15. Try calling `add` after `build` and verify rejection. Add a failing-build test and specify whether the builder remains open or closed after an error under your policy. Why should `Cart`'s constructor still defensively copy even with a single-use builder?

### Exercise 10 — Mutable Local Accumulator

Implement two cart summation methods:

~~~java
Totals summarizeWithStreams(Cart cart);
Totals summarizeWithLocalMutation(Cart cart);
~~~

Check identical results across empty carts, single lines, multi-line carts, and overflow cases. Why does mutating `total` inside the second method **not** mean `Cart` is mutated?

### Exercise 11 — Impure Stream Callbacks

Given `List<MutableItem>`, write a `map` pipeline adding to quantities via `setQuantity`. Identify the observable side effect. Rewrite using immutable `ItemSnapshot`; compare outputs and note cases where allocating many new snapshots can increase memory usage.

### Exercise 12 — Mutable Collector in Parallel Streams

Explain why:

~~~java
List<String> shared = new ArrayList<>();
items.parallelStream().forEach(
    item -> shared.add(item.id())
);
~~~

has a data race. Rewrite using `map(...).toList()` or an appropriate collector. If output must preserve original encounter order, what property of the source stream must hold?

### Exercise 13 — Escaping via Callback

A helper builds an `ArrayList` and passes it to `Consumer<List<String>> callback` before freezing. If the callback retains the reference and mutates it later, which invariant breaks? Fix the API so callbacks receive a snapshot or immutable type.

### Exercise 14 — Escaping via `CompletableFuture`

Write a `supplyAsync` task reading a list that the caller continues mutating after submission. Explain why a local variable does not prevent a data race. Snapshot before submission and state remaining risks when elements inside are still mutable.

### Exercise 15 — `AtomicReference` and Pure Updaters

Build `CartStore` using `AtomicReference<Cart>`. Have two threads concurrently call `addLine` with different SKUs. Verify the final snapshot contains both lines and revision incremented twice. Explain why `paymentClient.charge(...)` must not sit inside the updater.

### Exercise 16 — Lost Updates with Revisions

Two requests read revision 5 and create two revision-6 snapshots. Describe the risk of running a DB `UPDATE` without checking revision. Design an optimistic-locking condition and conflict response.

### Exercise 17 — Caches Holding Immutable Values

Create a `ConcurrentHashMap<String,ProductView>` where `ProductView` has `List<String> tags`. Pass a mutable list into an uncopied record, then mutate the source. Redesign `ProductView` so the cache serves stable snapshots.

### Exercise 18 — Exceptions and Local Atomicity

Given three imported lines where the last fails validation, compare:

1. Adding each line to a shared list prior to validation.
2. Validating into a local staging list before creating `Cart`.

Inspect state after failure. Why does staging not automatically roll back SQL writes or already-sent emails?

### Exercise 19 — Persistent Trees and Structural Sharing

Draw a seven-node immutable tree. Update one leaf by recreating only nodes along the root-to-leaf path. Highlight which nodes are shared between old and new versions. Explain why making a shared node mutable breaks both snapshots.

### Exercise 20 — Equality of Records Holding Arrays

Compare two `record ArrayKey(int[] values)` instances holding distinct array objects with identical contents. Why does default `equals` not compare array contents deeply? Propose a replacement value type and test equality and stable hashing in a `HashMap`.

### Exercise 21 — Choosing an Update Strategy by Read/Write Ratio

A system handles 10,000 reads/sec, 2 catalog updates/sec, and must keep 20 prior versions. Pick between full copying, persistent data structures, protected mutable stores, and atomic snapshots; weigh memory and publication trade-offs. Avoid declaring a guaranteed winner without knowing data size and shape.

### Exercise 22 — Single Owner, Multiple Threads

An actor owns a mutable map, processes messages, and returns `List.copyOf` snapshots to callers. Identify required conditions for snapshot safety: serialized mailbox, no leaked mutable children, complete snapshot construction, and no out-of-turn state-mutating callbacks. Compare with `synchronized` and CAS.

### Exercise 23 — From Pure Core to Database Transactions

A service receives a cart update command and must persist both the updated `Cart` and an outbox event. Design:

- Pure function `calculateNextCart(before,command)`.
- Orchestrating service loading current state.
- Transaction saving `Cart` + outbox.
- Retry on optimistic conflict.

Explain why pure transitions and immutable snapshots **do not automatically** guarantee exactly-once event publishing.

### Exercise 24 — Design Decision Report

Choose one scenario from your project: batch import, UI state, cache, shopping cart, or counter. Write a brief proposal answering:

1. Which data must be immutable and why?
2. Which mutations are allowed inside which local scope/owner?
3. Which references might escape via APIs or async tasks?
4. Do you need synchronization/transactions or just snapshots?
5. Which copy/GC costs deserve measuring?
6. Which tests prove old/new snapshots and failure behavior?

Never choose an approach simply because it uses more `map` calls or fewer assignment statements.

## 39. Pre-Release Checklist for Stateful APIs

1. **Which values must stay stable?** Snapshots, events, views, cache keys, or just temporary variables?
2. **Is `final` being mistaken for immutable?** Does the object have mutating methods?
3. **Do records contain mutable components?** Lists, maps, arrays, buffers, or objects with setters?
4. **Do constructors defensively copy where needed?** Never trust callers not to mutate sources.
5. **Do accessors return mutable references?** Watch arrays and nested collections especially.
6. **Is an `unmodifiable view` mistakenly called a snapshot?**
7. **Do `List.copyOf`/`Map.copyOf` match the null policy?**
8. **Are nested elements truly immutable?** Outer copying alone can be insufficient.
9. **Are domain invariants enforced?** Prices, quantities, SKUs, revisions, timezones, currencies?
10. **Who owns mutable state?** A call, builder, actor, service, or whole process?
11. **Can mutations escape?** Returns, fields, callbacks, caches, futures, nested objects?
12. **Can a builder be used after finalization?** Are lifecycle rules explicit?
13. **Are inputs stable while read?** Could concurrent writers interfere unexpectedly?
14. **On exceptions, can half-built state leak?** Use local staging or transactions properly.
15. **Can old and new values safely coexist?** Are any shared subtrees mutable?
16. **Are references published across threads?** Which visibility/safe-publication mechanism is used?
17. **Do multi-writer updates avoid lost updates?** Locks, CAS, actors, optimistic transactions?
18. **Are CAS updaters pure and retry-safe?** Zero payments/I/O/logging inside.
19. **Do mutable caches hold stable value objects?** `ConcurrentHashMap` does not deep-freeze values.
20. **Do async lambdas capture mutable objects?** When is the snapshot taken?
21. **Is a shared mutable collector used in a parallel stream?** If yes, fix it.
22. **Do operations require ordering or per-step commits?** Does batching alter semantics?
23. **Are persistent data structures used only when warranted?** Have size and version rates been measured?
24. **Are large objects needlessly copied repeatedly?** Consider builders/freezing or sharing.
25. **Are allocations distinguished from retained memory?** Never judge strictly by counting `new`.
26. **Have equality and `hashCode` been verified for keys?** Never use mutable keys loosely.
27. **Do tests use an independent oracle?** Avoid checking two buggy implementations against each other.
28. **Are source aliases, output mutation, failures, overflows, and concurrency tested?**
29. **Do events/I/O require transactions or idempotency?** Immutable values are no substitute.
30. **Does the chosen design make reasoning easier for maintainers?** Can ownership be explained in a few sentences?

## 40. Takeaways

**Total immutability and encapsulated local mutation are not mutually exclusive extremes.** Immutability matters most where **data becomes an observed, shared value, a stored snapshot, or part of a reasoning contract**. A mutable sum variable, buffer, or builder living strictly inside a single call remains an internal detail of a pure function if it never affects external state or leaks mutable aliases.

**Java 17 does not deeply freeze data via `final` or `record` alone.** You must account for aliasing, defensive copying, the gap between unmodifiable views and immutable snapshots, and nested element mutability. Immutable data lets multiple readers share safely, yet **updating references and system state** still requires publication, CAS, locks, actors, or transactions per scope.

**Performance trade-offs depend on the workload.** Simple copy-on-write suits small data; local builders followed by freezing suit batches; persistent data structures trim copying when keeping many large versions; and cleanly owned mutable stores fit high-churn state. No strategy wins universally without knowing sizes, rates, lifetimes, memory budgets, and concurrency.

In **FUNCTIONAL_PROGRAMMING**, the goal is not counting the fewest assignment statements, but **keeping data and side effects inside boundaries that can be understood, tested, and substituted safely**. When immutability boundaries are drawn thoughtfully, you gain both **the reasoning clarity of pure functions** and **the efficiency of local mutation**, without sacrificing correctness or maintainability.
