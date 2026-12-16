# Refactoring Filter-and-Map Loops into Pure Functions

A loop that iterates over a list, checks conditions, and builds output data is a common task in every application. A `for` loop itself is not wrong, and **using `stream()` does not automatically make a program functional**. The value of the transformation lies in cleanly separating two decisions: **which elements to keep** (*filter*) and **what each element transforms into** (*map*); both can be expressed as **pure functions**, tested independently, and composed without external state.

This hands-on exercise belongs to the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will step-by-step refactor a product list processing snippet into `eligible`, `toCard`, and a `filter → map → collect` pipeline in Java 8. Through this, learners apply **pure functions, immutable data, higher-order functions, and composition**, while distinguishing purity from lambda syntax, iteration style, lazy evaluation, and side effects that may be hidden inside callbacks. Advanced sections extend to `Optional`, error handling, aggregation, and parallelism.

The key requirement of this exercise is **preserving the specified behavior** during refactoring. If a Stream version looks cleaner but accidentally drops a product, changes ordering, mutates input data, or loses an error that should be reported, the transformation has failed.

> **Scope:** The main examples run on **Java 8 or higher** with no external libraries required. A complete program with self-written assertions appears in section 10. Code labeled "anti-pattern" is used to identify bugs, not as production implementation advice.

## Learning Objectives

After this lesson, you will be able to:

1. Read a traditional loop and separate **the data source, the retention condition, the mapping transformation, and how the result is constructed**.
2. Write a **pure predicate** `Product × Policy → boolean` and a **pure mapper** `Product → ProductCard`.
3. Build a `stream().filter(...).map(...).collect(...)` pipeline without mutating the source or writing external state.
4. Explain why **a mutable local variable that does not escape** can be a valid implementation detail of an observably pure function.
5. Use **immutable value objects**, and control `null`, invalid data, and arithmetic overflow before refactoring.
6. Write tests comparing the results of **the original loop**, **the pure functions**, and **the Stream pipeline**.
7. Distinguish `filter → map` from `map → filter`, especially when the mapper is expensive or can throw an exception.
8. Identify and isolate **logging, time, random, database, I/O, and mutable state** from filtering and mapping.
9. Know when to prefer an explicit loop over Stream, and when **parallel** processing requires additional conditions.
10. Independently perform a refactoring exercise with requirements, checkpoints, acceptance criteria, and extension exercises.

## 1. The Hands-On Problem and Output Contract

A store has a list of products to export as display cards on a showcase page. Each **`Product`** contains:

- `sku`: product code, a non-empty string.
- `name`: display name, which may have leading or trailing whitespace.
- `active`: whether the product is currently listed.
- `stock`: inventory count, a non-negative integer.
- `unitPriceCents`: price per unit in **cents**, a non-negative integer.

The selection policy **`SelectionPolicy`** contains:

- `minStock`: minimum stock quantity, a positive integer.
- `minPriceCents`: minimum unit price, non-negative.

**Business requirements:** Keep only products with `active == true`, `stock >= minStock`, and `unitPriceCents >= minPriceCents`. For each retained product, create a **`ProductCard`** containing:

- the original `sku`, without altering the code.
- `title` as `name.trim()`, stripping leading/trailing whitespace according to Java 8 `String.trim` semantics.
- `stockValueCents = stock × unitPriceCents`, computed using `Math.multiplyExact` to fail on `long` overflow.

The card list must **preserve the encounter order of products in the source list**. If two products share the same `sku` in the source, this exercise **does not deduplicate them**; each element is still evaluated independently. An empty source or one with no eligible products yields an **empty list**.

### 1.1. Expected Example

| No. | SKU | Original Name | Active | Stock | Price (cents) | Result |
|---:|---|---|---|---:|---:|---|
| 1 | P-01 | `"  Notebook  "` | true | 4 | 1,200 | Keep: `("P-01","Notebook",4,800)` |
| 2 | P-02 | `"Pencil"` | true | 0 | 200 | Drop: out of stock and below threshold |
| 3 | P-03 | `"Water Bottle"` | false | 8 | 3,500 | Drop: not active |
| 4 | P-04 | `"  Tote Bag"` | true | 3 | 6,500 | Keep: `("P-04","Tote Bag",19,500)` |
| 5 | P-05 | `"Sticker"` | true | 2 | 400 | Drop: below price threshold |

With `minStock = 2` and `minPriceCents = 1_000`, the expected result is **two cards: P-01 then P-04**. Their stock values are **4,800** and **19,500 cents**, respectively.

### 1.2. What Must NOT Change During Refactoring

- Do not mutate `stock`, `active`, `name`, or `unitPriceCents` on the product.
- Do not call a database, API, clock, random generator, or logger inside `eligible`/`toCard`.
- Do not change the filter condition to `>` when the business rule requires `>=`.
- Do not change the relative order of the two remaining cards.
- Do not compute `stock × price` for a dropped row if doing so causes an unnecessary error: **filter first, map second**.
- Do not silently change the overflow policy from **throwing `ArithmeticException`** to **wrapping around `long`**.
- Do not turn invalid data into a default value without an explicit requirement.
- Do not deduplicate SKUs, sort arbitrarily, or uppercase all strings just because it is easy to do in a Stream.

**Checkpoint 1:** Before looking at the code, answer for yourself: if stock equals `minStock` and price equals `minPriceCents`, is the product **kept** or dropped? By contract, it is **kept**.

## 2. Identifying the Components of a Loop

Consider the following code using the `Product`, `SelectionPolicy`, and `ProductCard` types that will be fully defined in section 10:

```java
List<ProductCard> cards = new ArrayList<>();

for (Product product : products) {
    if (!product.isActive()) {
        continue;
    }
    if (product.stock() < policy.minStock()) {
        continue;
    }
    if (product.unitPriceCents() < policy.minPriceCents()) {
        continue;
    }

    String title = product.name().trim();
    long inventoryValue = Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents()
    );

    cards.add(new ProductCard(
            product.sku(), title, inventoryValue
    ));
}
```

This is a **clear and potentially correct** sequential loop. We need to identify its structure:

| Component | Code | Role |
|---|---|---|
| Source | `products` | Sequence of `Product` items |
| Condition | Three `if`/`continue` statements | Selects elements to keep |
| Mapping | Creating `title` and `inventoryValue` | Converts `Product` into `ProductCard` |
| Collector | `cards.add(...)` | Builds the result list |
| Order | `for-each` over `products` | Preserves encounter order |

A sensible transformation is:

```text
Source                 Predicate               Mapper            Result
List<Product> --filter(eligible)--> Product --map(toCard)--> ProductCard
                        |                              |
                 false: skip                     collect into List
```

We still preserve those **four responsibilities** after refactoring; we simply make them **more explicit** in function signatures and the pipeline.

### 2.1. A Loop Does Not Equal a Business Side Effect

`cards.add(...)` mutates a **local** list that is not shared externally while building the result. If the program only returns a new result and does not alter inputs or the environment, using a mutable local variable **does not automatically make the function impure in observable behavior**.

Conversely, Stream code that does:

```java
products.stream()
        .filter(p -> {
            auditLogger.send(p.sku()); // Hidden I/O.
            return p.isActive();
        })
        .collect(java.util.stream.Collectors.toList());
```

is **not pure** merely because it uses `filter`. `auditLogger` is a hypothetical external service; an I/O call belongs at a different boundary.

### 2.2. Two Levels of Evaluating Purity

**Single-element functions:** `eligible(product, policy)` and `toCard(product)` can be pure because they only read **immutable values** passed into them.

**Whole-list function:** `selectCards(products, policy)` can be reasoned about as a pure function provided **the source and its elements are not modified during execution** and it returns a new result without exposing a mutable accumulator. If `products` is an `ArrayList` updated concurrently by another thread, the purity of the two helpers **does not guarantee** that iterating over the source is consistent.

## 3. Step 1 — Extract a Pure Predicate

A predicate returns a truth value:

\[
\operatorname{eligible}:
(\mathrm{Product},\mathrm{SelectionPolicy})
\rightarrow\mathrm{boolean}.
\]

We extract it into its own function:

```java
static boolean eligible(
        Product product, SelectionPolicy policy
) {
    return product.isActive()
            && product.stock() >= policy.minStock()
            && product.unitPriceCents() >= policy.minPriceCents();
}
```

### 3.1. Why Is This Pure in the Chosen Data Domain?

- `Product` and `SelectionPolicy` are **immutable value objects** in this lesson's model.
- The function does not read `static mutable` state, a clock, random values, or I/O.
- The function does not call setters or write external state.
- Given the same two **input values**, the boolean result never changes.
- The three conditions are combined with `&&`, accurately expressing "all must hold."

If a getter such as `product.stock()` instead called a live inventory API on every invocation, that assumption **would no longer hold**. A getter's name does not automatically make data immutable; section 10 uses `final` fields with immutable types to enforce this meaning.

### 3.2. Boundary Semantics Must Be Preserved

```java
// Correct per requirements:
product.stock() >= policy.minStock()

// Changes requirements, not an equivalent refactor:
product.stock() > policy.minStock()
```

A test that only uses stock 5 and threshold 2 will not catch this difference. You must test **exactly at the threshold**.

### 3.3. Use `&&` Instead of `&`

For booleans, `&&` **short-circuits**: if the left condition is false, the right condition does not need to be evaluated. `&` can also compute boolean AND, but **evaluates both sides**.

In a pure predicate over valid data, the logical result may be identical, but the cost and likelihood of throwing an error on the trailing expression can differ. Using `&&` here is both clearer to read and matches "only check further if still potentially eligible."

### 3.4. A Small Test for the Predicate

```java
SelectionPolicy policy = new SelectionPolicy(2, 1_000L);

Product exact = new Product(
        "P-X", "At threshold", true, 2, 1_000L
);

Product inactive = new Product(
        "P-Y", "Discontinued", false, 5, 2_000L
);

if (!eligible(exact, policy)) {
    throw new AssertionError("Boundary values must be eligible");
}
if (eligible(inactive, policy)) {
    throw new AssertionError("Inactive product must be excluded");
}
```

These statements belong inside a Java method or test; section 10 provides a standalone runnable program with similar cases.

**Checkpoint 2:** Should we check `active` via a database call directly inside `eligible`? **No**. If the active status comes from a database, the I/O layer should read it and construct a `Product` snapshot before calling the predicate.

## 4. Step 2 — Extract a Pure Mapper

The mapper transforms a selected `Product` value into a `ProductCard` value:

\[
\operatorname{toCard}:
\mathrm{Product}\rightarrow\mathrm{ProductCard}.
\]

```java
static ProductCard toCard(Product product) {
    String title = product.name().trim();
    long stockValueCents = Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents()
    );
    return new ProductCard(
            product.sku(), title, stockValueCents
    );
}
```

### 4.1. A Mapper Is Not the Place to Filter

Do not use `null` as a signal meaning "this product is not eligible":

```java
// ANTI-PATTERN: blurs the line between filter and map.
static ProductCard unclear(Product product) {
    if (!product.isActive()) {
        return null;
    }
    return new ProductCard(
            product.sku(), product.name().trim(),
            Math.multiplyExact(
                    (long) product.stock(), product.unitPriceCents()
            )
    );
}
```

A `map(unclear)` pipeline can then produce `null` elements; downstream steps have to guess whether null means "skip" or "error." The clean approach is:

```java
source.stream()
        .filter(p -> eligible(p, policy))
        .map(YourClass::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`YourClass` in this short snippet stands for the class containing `toCard`. The full program uses the actual class name `FunctionalFilterMapLab`.

### 4.2. Do Not Mutate Input During Normalization

```java
// ANTI-PATTERN: mutates the source product.
product.setName(product.name().trim());
return new ProductCard(...);
```

With an immutable `Product`, `setName` does not exist. Creating a new `title` via `trim()` is sufficient. A display card can use the normalized name while the input retains the original for auditing or other processing.

### 4.3. Stock Value Calculation Must Check for Overflow

If `stock` is very large and `unitPriceCents` is also large, multiplication can exceed the `long` range. `Math.multiplyExact` throws `ArithmeticException` instead of silently wrapping around.

```java
long amount = Math.multiplyExact(
        (long) product.stock(), product.unitPriceCents()
);
```

**Lesson policy:** an overflow on a **retained** product must be reported. You must not replace it with regular multiplication and claim the two implementations are equivalent.

### 4.4. Why Filter Before Mapping?

Suppose an `inactive` product has `stock` and `unitPriceCents` large enough to overflow when multiplied.

```java
// Correct: inactive rows are dropped before computing inventory value.
source.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard);
```

If you move `map` before filtering on `ProductCard`, you can **perform unnecessary multiplication** and throw an error on an element that should have been excluded. Furthermore, `ProductCard` does not necessarily carry `active`, `stock`, and `unitPriceCents` to re-check the policy.

**Checkpoint 3:** If two selected cards share the same SKU, does `map` automatically drop one of them? **No**. `map` preserves **element count and order** in the sequential model, transforming each value 1-to-1.

## 5. Step 3 — Replace Coordination with a Declarative Pipeline

Once we have the two pure functions:

```java
static boolean eligible(Product product, SelectionPolicy policy);
static ProductCard toCard(Product product);
```

we express the workflow as:

```java
List<ProductCard> cards = products.stream()
        .filter(product -> eligible(product, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`Stream.filter` accepts a `Predicate<Product>`; the lambda:

```java
product -> eligible(product, policy)
```

adapts the two-parameter `eligible` function into a single-parameter predicate by **fixing `policy`**.

`Stream.map` accepts a `Function<Product,ProductCard>`; the method reference:

```java
FunctionalFilterMapLab::toCard
```

has the same meaning as:

```java
product -> toCard(product)
```

in this context.

### 5.1. `filter` and `map` Are Intermediate Operations

`filter` and `map` in Stream are **intermediate operations**. They describe a pipeline without producing a `List` on their own. The terminal operation:

```java
.collect(java.util.stream.Collectors.toList())
```

consumes the Stream to produce the result list. Java Streams can process the pipeline element by element without building an intermediate `List` after `filter` and another intermediate `List` after `map`.

**Do not conclude** that "Stream does zero allocation": the pipeline itself, the collector, and the resulting list still perform allocations.

### 5.2. `Collectors.toList()` Does Not Guarantee an Unmodifiable List

`Collectors.toList()` makes no guarantees on the `List` type, mutability, thread safety, or serializability of the returned list. If this API needs to return a list that **cannot be modified through the returned reference**, protect the result:

```java
List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());

return java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(cards)
);
```

With **immutable** `ProductCard` instances, a structural copy is enough to retain a readable snapshot of the result. If the result elements themselves remain mutable, an unmodifiable container **does not make them deeply immutable**.

### 5.3. Preserving Encounter Order

A `List` source has a defined encounter order. The pipeline above does not use `sorted`, `unordered`, or `distinct`, so when collected into a `List`, the cards retain **the same order as the retained elements in the source**.

Note that **result order** differs from **callback execution order** when using a parallel stream. In this lesson we use a **sequential** Stream to master the semantics first.

### 5.4. If You Only Need a Count, Do Not Map and Build a List

```java
long eligibleCount = products.stream()
        .filter(p -> eligible(p, policy))
        .count();
```

If the goal is solely a count, there is no need to map to `ProductCard` or allocate a list. Choosing the terminal operation must follow the **output contract**.

## 6. Step 4 — Separating Pure Computation from I/O Boundaries

An older version might mix filtering/mapping with sending logs or calling a repository:

```java
// ANTI-PATTERN: example of code mixing two responsibilities.
for (Product product : products) {
    if (product.isActive()) {
        auditGateway.record(product.sku());
        if (product.stock() >= policy.minStock()) {
            cards.add(toCard(product));
        }
    }
}
```

This snippet both diverges from the lesson's filter policy by omitting the price floor and calls an external gateway. You should not "fix" it by moving `auditGateway.record` into `filter` or `peek`:

```java
// ANTI-PATTERN: hidden I/O inside a callback.
products.stream()
        .filter(p -> {
            auditGateway.record(p.sku());
            return eligible(p, policy);
        })
        .map(FunctionalFilterMapLab::toCard);
```

The pipeline might not even execute because **there is no terminal operation**, and Java does not guarantee every intermediate callback runs with a business-appropriate count or order when the pipeline is optimized or short-circuited.

### 6.1. A Simple Boundary

```text
IMPERATIVE SHELL           FUNCTIONAL CORE          IMPERATIVE SHELL
read ProductSnapshot  -->  selectCards(input,policy) --> write/publish cards
read policy snapshot       eligible, toCard             audit, HTTP, DB
```

Written in illustrative code:

```java
List<Product> snapshot = productRepository.loadSnapshot();
SelectionPolicy policy = configReader.snapshotPolicy();

List<ProductCard> cards =
        FunctionalFilterMapLab.selectCards(snapshot, policy);

cardPublisher.publish(cards);
```

`productRepository`, `configReader`, and `cardPublisher` are **hypothetical** I/O ports, not part of the runnable sample program. The purpose is to show that **inputs are read at the boundary**, the core returns values, and output side effects happen **after the decision**.

### 6.2. What Does Snapshot Mean?

If the repository returns a `List<Product>` with immutable `Product` items but **the List is mutated concurrently**, the pipeline can still fail or observe inconsistent data. The I/O layer must provide a **snapshot or appropriate ownership/synchronization protocol**; merely adding the word "snapshot" to a method name does not create consistency.

If the policy changes between two requests, the two results **can differ** even though both calls to the core are pure on that invocation's inputs. Purity does not mean "every request must return the same result forever."

### 6.3. Routine Logging vs. Business Auditing

Observability logging can be designed at the boundary or via dedicated instrumentation, whereas **exactly-once auditing**, emails, payments, or database writes are **business behaviors** that require explicit contracts for retries, errors, and ordering. Do not use `peek` or side effects inside `map` as an exactly-once mechanism.

**Checkpoint 4:** Does a test for `eligible` need a real HTTP server? **No**. A test for the `productRepository.loadSnapshot()` adapter may need its own integration test, but that does not belong to the pure core.

## 7. Step 5 — Keeping Inputs and Outputs Stable

An immutable list at the **container level** can be expressed in Java 8 as:

```java
List<Product> sourceSnapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(products)
        );
```

However, this is a **shallow copy**. For repeatable results, the `Product` elements themselves must also be immutable in the fields read by `eligible` and `toCard`.

### 7.1. Putting `final` on a List Is Not Enough

```java
final List<Product> products =
        new java.util.ArrayList<>();

products.add(product); // Valid; final only locks the reference variable.
```

If another worker mutates `products` while the Stream iterates, mapping/filtering does not automatically guarantee a snapshot. In the sample program, `Product` uses `private final` fields with immutable types and validates them upon construction.

### 7.2. New Results Without Exposing the Accumulator

A pure function can **use local mutation**:

```java
static List<ProductCard> withLoop(
        List<Product> products, SelectionPolicy policy
) {
    List<ProductCard> out = new ArrayList<>();
    for (Product product : products) {
        if (eligible(product, policy)) {
            out.add(toCard(product));
        }
    }
    return java.util.Collections.unmodifiableList(out);
}
```

The `out` variable is freshly allocated per call, never escapes before completion, and is only readable through an unmodifiable result. With immutable/stable input objects, this loop **has the observable behavior of a pure function**.

That explains why **the goal is not to ban `for` or all local mutation**, but to control **external side effects, aliasing, and input data**.

### 7.3. What If the Output Must Be Mutable by Contract?

A function can still construct a **new list** and transfer ownership to the caller. However, once the caller mutates that list, the returned value **is no longer an immutable snapshot** safe to cache or share freely. Explicitly decide whether the return contract is:

- An **unmodifiable snapshot**.
- A **mutable builder owned by the caller**.
- A **single-use Stream**.

Do not claim `Collectors.toList()` returns an immutable list, or that returning a mutable List always violates purity, without analyzing **ownership scope and observable behavior**.

## 8. Step 6 — Build a Test Suite Before Changing the Implementation

Before writing the Stream pipeline, we need an **independent** set of expected results so that both implementations do not share the same bug.

### 8.1. Minimum Test Matrix

| Case | Key Input | Expected |
|---|---|---|
| Empty source | `[]` | `[]` |
| No eligible products | All inactive or stock = 0 | `[]` |
| Exact threshold | Stock = min, price = min | Keep |
| Below threshold | Stock = min − 1 or price = min − 1 | Drop |
| Active = false | Very high stock and price | Drop |
| Name with whitespace | `"  Notebook  "` | `"Notebook"` |
| Two eligible items | P-01 before P-04 | Preserve exact order |
| Duplicate SKU | Two eligible rows with same SKU | Both cards kept |
| Overflow product on selected row | Stock × price exceeds long | Throw `ArithmeticException` |
| Overflow product on dropped row | `active=false`, huge numbers | Mapper skipped, no overflow thrown |
| Repeated same input | Unchanged snapshot data | Value-equal lists |
| Mutate source after processing | Caller calls `clear()` on mutable source | Returned result keeps its cards |

### 8.2. Compare by Value Rather Than Reference

Two calls create **two new Lists** and may create new `ProductCard` instances. Therefore:

```java
List<ProductCard> a = selectCards(products, policy);
List<ProductCard> b = selectCards(products, policy);

// Correct: compare card values and order.
if (!a.equals(b)) {
    throw new AssertionError("Results must match");
}

// Do not require a == b (same object reference).
```

`ProductCard` in the complete example defines `equals` and `hashCode` over its value fields so `List.equals` has the right semantics.

### 8.3. Why Running Parallel/Sequential Once Is Not Enough

If filtering/mapping has a side effect, a single run that happens to succeed does not prove stability. You must verify the **invariants**: exact boundary handling, order preservation, no input mutation, no global writes, no clock dependence, and consistent exception handling.

**Checkpoint 5:** Can you write the expected list by hand without calling `eligible` or `toCard` to compute it? **Yes**, and you should do so for at least one canonical fixture so the test is genuinely independent of the implementation under test.

## 9. Step 7 — Organize Pure Functions with Clear Signatures

A testable design does not require creating an interface for every tiny operation. The signatures below already communicate the data flow:

```java
static boolean eligible(Product product, SelectionPolicy policy);

static ProductCard toCard(Product product);

static List<ProductCard> selectCards(
        List<Product> products,
        SelectionPolicy policy
);
```

### 9.1. Contract of Each Function

| Function | Input | Output | External Side Effects |
|---|---|---|---|
| `eligible` | One immutable product and policy | boolean | None |
| `toCard` | One immutable product | New immutable card | None |
| `selectCards` | Stable source and immutable policy | New card list, unmodifiable via return API | None |
| `readProducts` (shell) | Repository port | Snapshot or I/O error | Reads I/O |
| `publishCards` (shell) | Constructed card list | Write status or error | Writes I/O |

If audit logging or stock updates are needed, that is a **separate action** in the shell. Do not put a setter in `toCard` to "conveniently" decrement stock when creating a card.

### 9.2. Predicates Can Be Passed as Values

`filter` accepts a `Predicate<Product>` — a **higher-order function**:

```java
java.util.function.Predicate<Product> selected =
        product -> eligible(product, policy);

List<ProductCard> cards = products.stream()
        .filter(selected)
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`policy` is captured by the lambda. In Java, captured local variables must be **final or effectively final**. That **does not mean** every captured object is immutable; in this exercise `SelectionPolicy` is an immutable value object, so the predicate never sees configuration change mid-run.

### 9.3. Can We Create `Predicate<Product>` with a Direct Method Reference?

`eligible` takes **two parameters**, while `filter` expects one parameter. You can use:

```java
product -> eligible(product, policy)
```

to bind the policy. This is a practical form of **partial application**: fix one argument and obtain a new function taking the remaining argument. Java 8 has no built-in currying syntax; a lambda suffices.

### 9.4. Small Named Functions Are Easier to Change Than Long Lambdas

Do not collapse the entire business rule into:

```java
// Maintainability anti-pattern: logic becomes hard to read
// when all conditions and mapping are stuffed into one large expression.
products.stream()
        .filter(p -> p.isActive() && p.stock() >= 2
                && p.unitPriceCents() >= 1000)
        .map(p -> new ProductCard(
                p.sku(), p.name().trim(),
                Math.multiplyExact(
                        (long) p.stock(), p.unitPriceCents()
                )));
```

Even if the condensed snippet happens to match one configuration, it **hard-codes thresholds** and lacks a terminal operation. Named `eligible` and `toCard` functions with explicit inputs make testing and changing policies independent.

## 10. Complete Java 8 Program

Create a single file named **`FunctionalFilterMapLab.java`** and place the entire snippet below inside it. The code includes **three result layers**: the original loop extracted into a function, the pure `Stream` pipeline, and the expected list written independently by the test. The program intentionally avoids JUnit so it can run on standard Java 8.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class FunctionalFilterMapLab {
    private FunctionalFilterMapLab() {}

    // Value object: no setters or internal mutable collections.
    static final class Product {
        private final String sku;
        private final String name;
        private final boolean active;
        private final int stock;
        private final long unitPriceCents;

        Product(
                String sku,
                String name,
                boolean active,
                int stock,
                long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.name = Objects.requireNonNull(name, "name");
            if (sku.trim().isEmpty() || name.trim().isEmpty()
                    || stock < 0 || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid product"
                );
            }
            this.active = active;
            this.stock = stock;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        String name() { return name; }
        boolean isActive() { return active; }
        int stock() { return stock; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class SelectionPolicy {
        private final int minStock;
        private final long minPriceCents;

        SelectionPolicy(int minStock, long minPriceCents) {
            if (minStock <= 0 || minPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid policy"
                );
            }
            this.minStock = minStock;
            this.minPriceCents = minPriceCents;
        }

        int minStock() { return minStock; }
        long minPriceCents() { return minPriceCents; }
    }

    static final class ProductCard {
        private final String sku;
        private final String title;
        private final long stockValueCents;

        ProductCard(
                String sku, String title, long stockValueCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.title = Objects.requireNonNull(title, "title");
            if (stockValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative stock value"
                );
            }
            this.stockValueCents = stockValueCents;
        }

        String sku() { return sku; }
        String title() { return title; }
        long stockValueCents() { return stockValueCents; }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof ProductCard)) return false;
            ProductCard other = (ProductCard) obj;
            return sku.equals(other.sku)
                    && title.equals(other.title)
                    && stockValueCents == other.stockValueCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, title, stockValueCents);
        }

        @Override
        public String toString() {
            return "ProductCard(" + sku
                    + ", " + title
                    + ", " + stockValueCents + ")";
        }
    }

    // Pure function: only uses the passed-in Product and Policy.
    static boolean eligible(
            Product product, SelectionPolicy policy
    ) {
        Objects.requireNonNull(product, "product");
        Objects.requireNonNull(policy, "policy");
        return product.isActive()
                && product.stock() >= policy.minStock()
                && product.unitPriceCents() >= policy.minPriceCents();
    }

    // Pure function: maps to a new value object.
    static ProductCard toCard(Product product) {
        Objects.requireNonNull(product, "product");
        String title = product.name().trim();
        long stockValueCents = Math.multiplyExact(
                (long) product.stock(),
                product.unitPriceCents()
        );
        return new ProductCard(
                product.sku(), title, stockValueCents
        );
    }

    // Keeps the loop structure, but separates predicate and mapper.
    static List<ProductCard> selectWithLoop(
            List<Product> products, SelectionPolicy policy
    ) {
        Objects.requireNonNull(products, "products");
        Objects.requireNonNull(policy, "policy");

        List<ProductCard> output = new ArrayList<>();
        for (Product product : products) {
            if (eligible(product, policy)) {
                output.add(toCard(product));
            }
        }
        return Collections.unmodifiableList(output);
    }

    // Pure pipeline at the computation level when inputs are stable.
    static List<ProductCard> selectCards(
            List<Product> products, SelectionPolicy policy
    ) {
        Objects.requireNonNull(products, "products");
        Objects.requireNonNull(policy, "policy");

        List<ProductCard> result = products.stream()
                .filter(product -> eligible(product, policy))
                .map(FunctionalFilterMapLab::toCard)
                .collect(Collectors.toList());

        // Defensive copy, returning a snapshot unmodifiable through this reference.
        return Collections.unmodifiableList(
                new ArrayList<>(result)
        );
    }

    static void assertEquals(
            Object expected, Object actual, String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + " but got " + actual
            );
        }
    }

    static void assertTrue(boolean value, String label) {
        if (!value) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        SelectionPolicy policy = new SelectionPolicy(
                2, 1_000L
        );

        List<Product> products = Arrays.asList(
                new Product(
                        "P-01", "  Notebook  ", true, 4, 1_200L),
                new Product(
                        "P-02", "Pencil", true, 0, 200L),
                new Product(
                        "P-03", "Water Bottle", false, 8, 3_500L),
                new Product(
                        "P-04", "  Tote Bag", true, 3, 6_500L),
                new Product(
                        "P-05", "Sticker", true, 2, 400L)
        );

        // Expected written by hand, not computed from the functions under test.
        List<ProductCard> expected = Arrays.asList(
                new ProductCard("P-01", "Notebook", 4_800L),
                new ProductCard("P-04", "Tote Bag", 19_500L)
        );

        List<ProductCard> byLoop = selectWithLoop(
                products, policy
        );
        List<ProductCard> byStream = selectCards(
                products, policy
        );
        assertEquals(expected, byLoop, "Loop result");
        assertEquals(expected, byStream, "Stream result");
        assertEquals(byLoop, byStream, "Equivalence");

        // Exact threshold values must be retained.
        Product atBoundary = new Product(
                "P-B", " Boundary ", true, 2, 1_000L
        );
        assertTrue(eligible(atBoundary, policy),
                "Boundary must pass");
        assertEquals(
                new ProductCard("P-B", "Boundary", 2_000L),
                toCard(atBoundary),
                "Boundary mapping"
        );

        // Empty source and source where everything is filtered out.
        assertEquals(
                Collections.emptyList(),
                selectCards(Collections.<Product>emptyList(), policy),
                "Empty source"
        );
        assertEquals(
                Collections.emptyList(),
                selectCards(Arrays.asList(
                        new Product(
                                "P-O", "Out of stock", true, 0, 2_000L
                        )
                ), policy),
                "No eligible item"
        );

        // Filtering must happen before multiplication that could overflow.
        Product ineligibleOverflow = new Product(
                "P-S", "Discontinued", false,
                Integer.MAX_VALUE, Long.MAX_VALUE
        );
        assertEquals(
                Collections.emptyList(),
                selectCards(Arrays.asList(
                        ineligibleOverflow
                ), policy),
                "Skip before mapping"
        );

        Product eligibleOverflow = new Product(
                "P-E", "Must report overflow", true,
                2, Long.MAX_VALUE
        );
        boolean overflowThrown = false;
        try {
            selectCards(
                    Arrays.asList(eligibleOverflow), policy
            );
        } catch (ArithmeticException expectedOverflow) {
            overflowThrown = true;
        }
        assertTrue(overflowThrown,
                "Selected overflow must be reported");

        // Duplicate SKUs are not automatically removed.
        Product duplicateSku = new Product(
                "P-01", "Another variant", true, 2, 1_500L
        );
        List<ProductCard> duplicates = selectCards(
                Arrays.asList(products.get(0), duplicateSku),
                policy
        );
        assertTrue(duplicates.size() == 2,
                "Do not deduplicate by SKU");

        // Calling again on the same input values must give the same result.
        assertEquals(
                byStream,
                selectCards(products, policy),
                "Repeatability"
        );

        // Mutating the source structure AFTER computation does not alter previous output.
        List<Product> editableSource = new ArrayList<>(products);
        List<ProductCard> priorResult = selectCards(
                editableSource, policy
        );
        editableSource.clear();
        assertEquals(expected, priorResult, "Result snapshot");

        // Result API does not let callers add cards themselves.
        boolean unmodifiable = false;
        try {
            priorResult.add(
                    new ProductCard("NEW", "New", 0L)
            );
        } catch (UnsupportedOperationException ok) {
            unmodifiable = true;
        }
        assertTrue(unmodifiable, "Result must be unmodifiable");

        System.out.println(
                "PASS: pure filter/map lab; cards=" + byStream
        );
    }
}
```

### 10.1. How to Run

If the Java Development Kit is installed and `javac`/`java` are available:

```bash
javac -encoding UTF-8 FunctionalFilterMapLab.java
java FunctionalFilterMapLab
```

Depending on your command-line platform, successful output looks like:

```text
PASS: pure filter/map lab; cards=[ProductCard(P-01, Notebook, 4800), ProductCard(P-04, Tote Bag, 19500)]
```

The program **requires no database connection, network access, or real-time waiting**. The print statement in `main` is a test-run status message at the **execution boundary**, not inside `eligible`, `toCard`, or `selectCards`.

### 10.2. Why Does the Program Use `private final` Fields?

`Product`, `SelectionPolicy`, and `ProductCard` hold immutable types like `String` alongside primitives, have no setters, and are validated upon construction. Ensuring input values cannot change after creation makes the helpers computations over **value objects**.

If you add a `List<MutableAttribute>` field, `final` only fixes the reference, not the attributes themselves; you would then need to review appropriate defensive copying / deep snapshots.

### 10.3. What Does `ProductCard.equals` Mean?

Two calls to `toCard` create **two distinct objects** with the same `sku/title/stockValueCents`. `equals` compares **values**, whereas `==` compares reference identity. Equivalence testing should care about **values and order** of outputs, not requiring the exact same object instance.

### 10.4. Why Is `selectWithLoop` Also Considered Pure Within This Lesson's Scope?

It only mutates the `output` list created by that specific invocation, does not mutate `products`, and does not expose the list before completion. Given stable inputs, the caller cannot observe intermediate mutation steps. Purity **is not synonymous with banning all mutable local variables**.

### 10.5. Why Is `Collections.unmodifiableList` Not Sufficient for Every Case?

It only prevents modification **through the returned wrapper**. In this program, the underlying list is a fresh copy with no leaked mutable reference, and `ProductCard` is also immutable; thus the result is stable across the fields of interest. Do not generalize that this wrapper always guarantees **deep immutability** for arbitrary element types.

### 10.6. Why Not Use `List.of` or `Stream.toList`?

`List.of` was added in Java 9 and `Stream.toList` appeared in Java 16. This lesson targets Java 8 so learners can run on widely available environments using `Collectors.toList` and `Collections.unmodifiableList`. Newer APIs come with **their own null/mutability contracts** and are not always drop-in replacements without thought.

### 10.7. Compilation Scope Note

The program above is a **single public class** containing all helper types, so no extra Java files are needed. Snippets in other sections reference `products` and `policy` in context; **do not paste them sequentially into a single file outside the complete program** if types or variables are re-illustrated.

## 11. Step 8 — Verifying Behavioral Equivalence

We compare two computation approaches:

```text
Approach A: loop + continue + add
Approach B: stream + filter + map + collect

Shared inputs:
  stable List<Product>
  immutable SelectionPolicy

Results to compare:
  ProductCard list with identical order and values
  source remains unmutated
  identical exclusion, boundary, and overflow rules
```

### 11.1. Mathematical Specification

Given sequence `D=[p_1,\ldots,p_n]`, condition `q(p,policy)`, and mapper `f(p)`:

\[
\operatorname{selectCards}(D,policy)=
\operatorname{map}\bigl(
  f,\operatorname{filter}(p\mapsto q(p,policy),D)
\bigr).
\]

Here `map` and `filter` preserve the **relative order** of retained elements; `filter` may reduce the number of elements, while `map` produces one result for each element passing the condition.

### 11.2. Short Proof by Induction on Lists

Let `L(D)` be the loop output and `F(D)` be the pipeline output.

**Base case:** `D=[]`. Both return `[]`.

**Inductive step:** Assume `L(D)=F(D)`. For the final element `p`:

- If `eligible(p,policy)=false`, both **skip `p`**, leaving the output unchanged.
- If `eligible(p,policy)=true`, both **append `toCard(p)` to the end** of the result for `D`.

Since both branches yield the same output sequence, `L(D++[p])=F(D++[p])`. By induction, the two approaches are equivalent for every finite sequence over the **specified input domain**.

### 11.3. Assumptions of the Proof That Must Be Stated

- The predicate and mapper are **pure functions** on immutable `Product`/`Policy`.
- The source sequence is not mutated during execution.
- No I/O errors or external state alter the computation.
- Arithmetic operations and exceptions follow the **same policy**, and the mapper only runs on retained elements.
- Outputs are compared by **value and order**, not by object identity.

If a mapper logs or calls random, proving equality of **sequence values** is insufficient to claim all external behavior is equivalent.

### 11.4. Sequential Correctness Differs from Parallel Correctness

The proof above assumes **sequential traversal and assembly**. With `parallelStream`, although the API specifies encounter-order contracts for many operations, callback execution timing differs and collection must satisfy collector laws. An aggregation like `reduce` further requires **associativity, identity, and combiner compatibility**.

Therefore, **refactor correctly in sequential form first**, and separately evaluate correctness and performance if parallelism is truly needed.

## 12. Transformations That Look Equivalent but Are Actually Wrong

After becoming familiar with `filter` and `map`, learners often assume steps can be reordered, merged, or removed just to shorten the pipeline. **Not every transformation commutes**, and some steps determine whether the mapper throws an error.

### 12.1. Do Not Arbitrarily Swap `filter` and `map`

Consider a simple sequence of integers:

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> first = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(java.util.stream.Collectors.toList());
// [1, 4]

List<Integer> second = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(java.util.stream.Collectors.toList());
// [3, 1, 4]
```

In the first version, positive numbers are filtered **before** taking absolute values. In the second, negative numbers become positive **before** filtering. The results differ.

In the product problem, `toCard` does not retain `active` or `stock` to check eligibility, so you cannot simply swap the two steps while preserving the contract.

### 12.2. Do Not Merge Filter and Map by Returning `null`

```java
List<ProductCard> wrong = products.stream()
        .map(p -> eligible(p, policy) ? toCard(p) : null)
        .collect(java.util.stream.Collectors.toList());
```

The result can contain **`null`** at positions of ineligible products, whereas the contract requires **omitting** those positions. `Stream.map` does not automatically drop nulls. Adding `filter(Objects::nonNull)` afterward works mechanically, but only muddies the intent and data policy compared to `filter → map`.

### 12.3. Do Not Rely on `peek` to Perform Mapping

```java
// ANTI-PATTERN: mutates source objects inside peek.
products.stream()
        .peek(p -> p.setName(p.name().trim()))
        .filter(p -> eligible(p, policy))
        .collect(java.util.stream.Collectors.toList());
```

`peek` is intended primarily for observing/debugging pipelines; this callback performs **mutation**. In the complete program, `Product` has no setter, so the mistake is exposed immediately at the API level.

When values need to change, use `map` to produce **new objects**. When business side effects are needed, orchestrate them **outside the computational core** and manage errors and delivery counts explicitly.

### 12.4. Do Not Use `forEach` to Sneakily Write to an External List

```java
List<ProductCard> output = new ArrayList<>();

products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .forEach(output::add);
```

This may work on a sequential Stream, but:

- The result sits in a mutable list **mutated by a callback via an external reference**.
- If switched to `parallelStream()`, `ArrayList` is unsafe when multiple workers call `add`.
- `forEach` is not a terminal operation that guarantees **encounter order** in parallel streams.

When the goal is **producing a list**, `collect(Collectors.toList())` states intent far more clearly. If ordered side effects are needed on an ordered stream, `forEachOrdered` has a different contract, yet it still **does not make I/O in a callback pure**.

### 12.5. Do Not Add `distinct` or `sorted` Unasked

```java
// Alters the contract if the business wants to keep duplicate SKUs and source order.
products.stream()
        .distinct()
        .sorted(someComparator);
```

`distinct` also depends on element `equals`/`hashCode`; `sorted` changes ordering and may require buffering. An equivalent refactor **must not add steps that alter cardinality or encounter order** unless requested.

### 12.6. Do Not Arbitrarily Move `limit` Before Filter

```java
products.stream()
        .filter(p -> eligible(p, policy))
        .limit(2)
```

means "take the **first two eligible products**." Meanwhile:

```java
products.stream()
        .limit(2)
        .filter(p -> eligible(p, policy))
```

means "inspect only the **first two source products**, and keep whichever of those are eligible." If the first two rows are ineligible, the outputs differ completely. Optimization must never silently alter positional semantics.

## 13. Missing Data Conditions: Choose a Policy Before Filtering

In real applications, input data is rarely as clean as an example:

- A `Product` might be `null`.
- Name might be empty or whitespace-only.
- `stock` might be negative due to bad input.
- `unitPriceCents` might be missing.
- Filtering rules might vary by tenant or customer tier.

Do not **use a filter to silently discard malformed data** if the contract expects errors to be reported. There are at least three distinct policies:

### 13.1. Policy A — Reject Invalid Data

This is the policy used in `FunctionalFilterMapLab`:

```java
new Product(
        "P-X", "", true, 1, 1_000L
);
// IllegalArgumentException: blank name.
```

The constructor validates data, allowing both `eligible` and `toCard` to handle only **valid `Product` values**. A `null` in the source remains an input error and is not turned into "ineligible" by default.

### 13.2. Policy B — Report Per-Element Errors

For CSV imports or APIs with row-level errors where you still want to process the valid rows, model it as:

```text
RawProduct
   |
   v
validate(raw)
   |
   +--- Valid(Product) -> filter -> map
   |
   +--- Invalid(ErrorDetail) -> separate error list
```

A domain type such as `Result<Product, ValidationError>` fits well here. `Result` **is not a standard Java 8 type**; applications must define it themselves or use a library with an appropriate contract.

The advantage is that callers know **which records were rejected and why**, instead of silently receiving a shorter list than expected.

### 13.3. Policy C — Intentionally Skip Missing Data

If the contract genuinely permits skipping null rows:

```java
List<ProductCard> cards = products.stream()
        .filter(java.util.Objects::nonNull)
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

This **changes the contract** of the complete program (from failing on null to skipping it), so only apply it when the product/specification requires it.

### 13.4. `Optional` and a Potentially Empty Mapping

If each input can produce **0 or 1** card under an explicit rule:

```java
static java.util.Optional<ProductCard> maybeCard(
        Product product, SelectionPolicy policy
) {
    return eligible(product, policy)
            ? java.util.Optional.of(toCard(product))
            : java.util.Optional.empty();
}
```

This is another valid expression: the output has a **"present or absent" context**. However, if you already have an `eligible` predicate and the Stream API, `filter → map` is usually clearer.

In Java 8, converting `Stream<Optional<ProductCard>>` to `Stream<ProductCard>` can be written as:

```java
List<ProductCard> cards = products.stream()
        .map(p -> maybeCard(p, policy))
        .filter(java.util.Optional::isPresent)
        .map(java.util.Optional::get)
        .collect(java.util.stream.Collectors.toList());
```

This snippet is safe because it filters with `isPresent` before `get`; it is **unnecessarily complex** for the current problem. Java 9 added `Optional.stream()`, which is not a Java 8 API.

## 14. Composing Predicates While Preserving Purity

A complex predicate can be broken into simpler functions:

```java
static boolean isActive(Product p) {
    return p.isActive();
}

static boolean hasEnoughStock(
        Product p, SelectionPolicy policy
) {
    return p.stock() >= policy.minStock();
}

static boolean meetsPriceFloor(
        Product p, SelectionPolicy policy
) {
    return p.unitPriceCents() >= policy.minPriceCents();
}
```

Compose them with `Predicate.and`:

```java
java.util.function.Predicate<Product> active =
        FunctionalFilterMapLab::isActive;

java.util.function.Predicate<Product> enoughStock =
        p -> hasEnoughStock(p, policy);

java.util.function.Predicate<Product> expensiveEnough =
        p -> meetsPriceFloor(p, policy);

java.util.function.Predicate<Product> eligiblePredicate =
        active.and(enoughStock).and(expensiveEnough);
```

All three functions can remain pure on immutable inputs. `Predicate.and` uses **short-circuit evaluation**: if one condition evaluates to false, trailing predicates are not invoked for that element.

### 14.1. When Should You Split Like This?

Splitting is appropriate when rules:

- Carry important domain names.
- Are reused across multiple processing flows.
- Need independent testing at boundary points.
- Must be configured explicitly.

If three conditions are used in only one place and each is very short, a single `eligible` method may be **easier to read** than three tiny methods. Do not turn every comparison into an abstraction just to "look like FP."

### 14.2. `or` and `negate` Must Reflect the Business Rule

`Predicate.or` keeps products satisfying **either** condition; `negate` flips the predicate result. If the rule is "active **and** enough stock **and** sufficient price," switching to `or` **changes the logic**.

These combinators support **higher-order functions and composition**, but the author still must understand boolean logic and null/exception checks.

### 14.3. Binding Policy to a Function Is an Explicit Dependency

```java
java.util.function.Predicate<Product> eligibleForPolicy(
        SelectionPolicy policy
) {
    return p -> eligible(p, policy);
}
```

This is an illustrative signature inside a class. The lambda captures a **reference to `policy`**, and because `SelectionPolicy` is immutable, the same product and policy always yield the same result. If the policy were a mutable object updated at runtime, capturing the reference **would not automatically create a snapshot**.

## 15. Map Fusion: Combining Transformations Without Temporary Lists

Sometimes a card also needs a display code, slug, or normalized label:

```java
static String trimTitle(String title) {
    return title.trim();
}

static String upperSku(String sku) {
    return sku.toUpperCase(java.util.Locale.ROOT);
}
```

You can split a mapper into small transformations or keep a single `toCard`. Mathematically, if `f: A → B` and `g: B → C` are pure functions, we have:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

In Java:

```java
java.util.function.Function<String, String> trim =
        String::trim;
java.util.function.Function<String, Integer> length =
        String::length;

java.util.List<Integer> lengths =
        java.util.Arrays.asList(" Notebook ", "  Pen ").stream()
                .map(trim.andThen(length))
                .collect(java.util.stream.Collectors.toList());
// [8, 3] when String.length counts UTF-16 code units.
```

`String.length()` in Java counts **UTF-16 code units**, not "visible characters" under every Unicode standard; in this example, the chosen strings contain single-code-unit characters matching the expected result. If business rules require counting **code points** or graphemes, choose a different API and definition.

### 15.1. Beware of Changing Mapping Semantics

In the current exercise, `sku` must be **preserved as-is**; do not call `upperSku` just because you wrote a helper. Adding:

```java
product -> new ProductCard(
        upperSku(product.sku()),
        product.name().trim(),
        Math.multiplyExact(
                (long) product.stock(), product.unitPriceCents()
        )
)
```

is **no longer equivalent** to the original `toCard` on lowercase SKUs.

### 15.2. Lazy Streams Do Not Mean Zero Allocation

Chaining `filter` and `map` can avoid materializing two intermediate lists, yet:

- The Stream pipeline and lambdas have implementation overhead.
- `String.trim` may allocate a new string when whitespace is stripped.
- Each resulting `ProductCard` is a new object.
- Terminal `collect(toList())` must allocate the result structure because the API requires a `List`.

If you only need a count or sum, a terminal reduction can be cheaper than building cards and counting them. If cards are needed for display, those cards are **required results**, not "bad allocations."

## 16. Further Practice: Refactoring a Filtered Sum Loop

Given the same product source and policy, suppose we want the **total inventory value** of eligible products. A loop:

```java
long total = 0L;
for (Product product : products) {
    if (eligible(product, policy)) {
        long value = Math.multiplyExact(
                (long) product.stock(),
                product.unitPriceCents()
        );
        total = Math.addExact(total, value);
    }
}
```

A pipeline that avoids creating `ProductCard` objects:

```java
long total = products.stream()
        .filter(p -> eligible(p, policy))
        .mapToLong(p -> Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents()
        ))
        .reduce(0L, Math::addExact);
```

This extends **filter/map** into **fold/reduce**. It illustrates fusing multiple transformations over a data stream without constructing an intermediate `List`.

### 16.1. Can We Use `sum()`?

```java
long total = products.stream()
        .filter(p -> eligible(p, policy))
        .mapToLong(p -> Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents()
        ))
        .sum();
```

`LongStream.sum()` uses standard `long` addition; on overflow, it **does not throw an error like `Math.addExact`**. If the contract requires overflow detection, the `sum()` version is **not equivalent** on all inputs.

### 16.2. Keep the Same Filter

Do not forget `active` just because the final output is a sum. A common bug is writing an accurate mapper while using different predicates between **the card list** and **the total report**. Extracting `eligible` lets both APIs share **the same selection policy**.

### 16.3. Counting and Summing in a Single Pass

If both the card count and total inventory value are needed, you can build a **Summary** holding `count` and `total`, then merge with an appropriate collector. In that case, you must prove the accumulator/combiner is correct if parallelizing; do not pass a shared mutable object as the `reduce` identity.

## 17. Thinking in Property-Based Tests for Invariants

Section 10 uses specific assertions. To catch deeper bugs, we can state **properties** that must hold across the entire input domain:

### 17.1. Order-Preservation Property

If product `A` precedes `B` in the input and **both are retained**, then `A`'s card precedes `B`'s card in the output. This is stronger than "the output contains all expected SKUs."

### 17.2. Input Non-Mutation Property

Capture a value snapshot of all product fields before processing, then verify they remain identical afterward. With value objects immutable by design, this property is nearly guaranteed by the API, yet it remains valuable when refactoring from legacy mutable classes.

### 17.3. Adding an Ineligible Element Property

If an ineligible product `x` is appended to the input (with no other side effects and preserving prior element order), the result of `selectCards` **does not change**:

\[
\neg eligible(x,policy)
\Longrightarrow
\operatorname{selectCards}(D,policy)
=\operatorname{selectCards}(D++[x],policy).
\]

In the example, choosing an `inactive` product with huge numbers also verifies **filtering before mapping**.

### 17.4. Threshold Monotonicity Property

When increasing `minPriceCents` while holding all other inputs constant, **the set of retained positions** can only stay the same or shrink; a product excluded by the lower threshold can never newly appear. This is a *monotonicity* property of the predicate with respect to the **price threshold**.

When the result is returned as a `List`, the check here should be "the new sequence is a **subsequence** of the old sequence," not just comparing sizes.

### 17.5. Repeatability Property

Given immutable inputs and no thrown errors:

```java
selectCards(products, policy).equals(
        selectCards(products, policy))
```

must evaluate to `true` under value equality. The lists or card objects across two calls do not need to share object references.

### 17.6. How Should Property-Based Testing Generate Data?

A test generator can produce:

- `active` true/false.
- `stock` equal to 0, exact min, greater than min, near `Integer.MAX_VALUE`.
- `unitPriceCents` equal to 0, exact min, one below min, near `Long.MAX_VALUE`.
- Names with or without leading/trailing whitespace.
- Empty sequences, single elements, multiple elements, duplicate SKUs.

If a generated case can trigger overflow, the test should **expect the contracted exception** rather than arbitrarily discarding the sample. If testing only equivalence on successful values, you may bound the domain of sums/products to avoid overflow, provided you **state the bound explicitly**.

## 18. When Is Stream Not the Best Choice?

A loop calling named `eligible` and `toCard` functions can achieve the same clarity:

```java
for (Product product : products) {
    if (eligible(product, policy)) {
        output.add(toCard(product));
    }
}
```

It is suitable when:

- The team finds loops easier to read.
- There is complex **break/continue logic** or control state awkward to express in a simple pipeline.
- Tight sequential control over resources or errors is required.
- Benchmarks show Stream overhead matters for small data and very lightweight operations.
- The algorithm is no longer an independent elementwise transformation and needs **relationships across multiple positions**.

In those cases, **keep pure helpers and value objects**, and choose a loop if it is clearer. **Functional Programming is a way of organizing dependencies and reasoning, not a contest to delete the `for` keyword.**

### 18.1. Conditional Optimization

On large datasets, a stateless Stream pipeline can avoid temporary lists; yet the JVM incurs lambda, collector, and allocation overhead. To know which is faster, benchmark with:

- Representative source sizes.
- Realistic retention rates.
- Representative mapper cost.
- Allocation, GC, and latency metrics.
- Both loop and pipeline enforcing the **exact same contract**.

When benchmarking on the JVM, tools like JMH handle warm-up, iterations, and multiple runs. Never draw conclusions from a single `System.nanoTime()` measurement under arbitrary load.

### 18.2. Do Not Replace Pure Helpers with Shared Mutable State to "Go Faster"

`static List<ProductCard> cache`, shared builders, or global counters can introduce data races, stale data, and hidden dependencies. Before optimizing, prove where resources are actually spent; do not break a clean contract just to shave a few characters.

## 19. Guided Hands-On Exercise: Build It Stage by Stage

To truly master the transformation, redo the exercise **without looking at the full `FunctionalFilterMapLab`**. Each stage has clear inputs, requirements, and checkpoints.

### 19.1. Stage A — Write the Specification First

**Input:** a `List<Product>` and a `SelectionPolicy`.

**Task:** write three simple sentences:

1. When is a product retained?
2. Which fields does the resulting card have and how are they computed?
3. What **must not be changed**?

**Acceptance criteria:** the specification covers active, stock, price, trim, overflow-checked multiplication, order preservation, no input mutation, and no deduplication.

A specification missing "stock **equal to** threshold is kept" frequently causes `>`/`>=` bugs.

### 19.2. Stage B — Write the Baseline Loop

From the specification, write:

```java
static List<ProductCard> baseline(
        List<Product> products, SelectionPolicy policy
) {
    List<ProductCard> result = new ArrayList<>();

    // TODO: for-each.
    // TODO: skip ineligible elements.
    // TODO: create ProductCard for eligible elements.
    // TODO: return new list.

    return result;
}
```

This is an **exercise skeleton**, not a complete implementation. On the first pass, you may keep logic inline inside the loop. Then capture expected outputs for a dataset and run tests. Do not add I/O logging inside the loop.

**Acceptance criteria:** on the five sample products, the output is P-01 then P-04 with stock values 4,800 and 19,500 respectively.

### 19.3. Stage C — Extract the Predicate

Refactor the three comparisons into:

```java
static boolean eligible(
        Product product, SelectionPolicy policy
) {
    // TODO: return boolean per specification.
    throw new UnsupportedOperationException("Implement me");
}
```

Test **exact threshold**, **below stock threshold**, **below price threshold**, **inactive**, and **all three satisfied** before moving to Stream.

**Acceptance criteria:** no more copying the three condition expressions across different APIs.

### 19.4. Stage D — Extract the Mapper

```java
static ProductCard toCard(Product product) {
    // TODO: normalize title; multiply stock x price with overflow check.
    throw new UnsupportedOperationException("Implement me");
}
```

Test the mapper with whitespace-padded names, valid stock/price, and overflowing multiplication. Verify the source is unmutated.

**Acceptance criteria:** no `setName`, no reading clock/config, no returning `null` to signal exclusion.

### 19.5. Stage E — Replace the Loop with Stream

```java
static List<ProductCard> selectCards(
        List<Product> products, SelectionPolicy policy
) {
    // TODO:
    // 1. validate inputs appropriately.
    // 2. products.stream()
    // 3. filter with eligible(p, policy).
    // 4. map with toCard.
    // 5. collect into List.
    // 6. protect output per contract.
    throw new UnsupportedOperationException("Implement me");
}
```

**Acceptance criteria:** `selectCards` does not mutate `products`, does not use an external list inside `forEach(add)`, and matches the baseline loop output.

### 19.6. Stage F — Write Equivalence Tests

Create the dataset:

```text
P-01: active, stock=4, price=1200
P-02: active, stock=0, price=200
P-03: inactive, stock=8, price=3500
P-04: active, stock=3, price=6500
P-05: active, stock=2, price=400
```

and expected:

```text
[
  ProductCard(P-01, "Notebook", 4800),
  ProductCard(P-04, "Tote Bag", 19500)
]
```

Compare **baseline vs. expected**, **pipeline vs. expected**, and **baseline vs. pipeline**.

**Acceptance criteria:** tests must fail if you deliberately change `>=` to `>` on the exact-threshold case, or if you swap the positions of the two retained cards.

### 19.7. Stage G — Test Failures to Understand Boundaries

Implement two variants:

1. An `inactive` row with `stock=Integer.MAX_VALUE` and `price=Long.MAX_VALUE`. Because filtering happens first, the mapper must not be called and no `ArithmeticException` is thrown from multiplication.
2. An `active` row with `stock=2`, `price=Long.MAX_VALUE`, and a permissive policy. The mapper must catch overflow via `ArithmeticException`.

**Acceptance criteria:** the two cases yield **two intentionally different outcomes**. This is a critical test protecting **filter/map operation ordering**.

### 19.8. Stage H — Explain the Program in Your Own Words

Once complete, explain to yourself:

> "I did not make the program pure by replacing `for` with `stream`; I made decisions depend only on explicit inputs, produced new outputs, and moved I/O operations outside the pipeline."

If you cannot explain that sentence yet, compare:

```java
products.stream().filter(p -> p.isActive());
```

with:

```java
products.stream().filter(p -> {
    externalCounter.incrementAndGet();
    return p.isActive();
});
```

Both callbacks use the same `filter` API, yet only one **carries no external-effect dependency**. Syntax cannot substitute for purity analysis.

## 20. Self-Debugging Common Broken Implementations

Below are common "bug tickets" encountered after refactoring.

### 20.1. Ticket A — Discontinued Products Are Still Exported

```java
.filter(p ->
        p.stock() >= policy.minStock()
        && p.unitPriceCents() >= policy.minPriceCents()
)
```

**Bug:** forgot `p.isActive()`. A discontinued product with enough stock and price is still kept.

**Fix:** reuse the tested `eligible(p,policy)` helper.

### 20.2. Ticket B — Product Exactly at Threshold Is Dropped

```java
.filter(p -> p.stock() > policy.minStock())
```

**Bug:** used `>` instead of `>=`.

**Fix:** verify against the contract and write a `stock == minStock` test.

### 20.3. Ticket C — Result Contains Three Null Elements

```java
.map(p -> eligible(p, policy) ? toCard(p) : null)
.collect(java.util.stream.Collectors.toList());
```

**Bug:** returned `null` instead of excluding elements.

**Fix:** `filter(eligible)` first, then `map(toCard)`.

### 20.4. Ticket D — Sequential Works, Parallel Drops or Reorders Items

```java
List<ProductCard> cards = new ArrayList<>();

products.parallelStream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .forEach(cards::add);
```

**Bug:** multiple workers concurrently write to an `ArrayList` via `forEach`; there is no guarantee of thread safety or result ordering.

**Fix:** use `collect(toList())` with appropriate source/ordering; before parallelizing, verify callbacks are stateless/non-interfering and check parallelization cost. Do not "switch to `synchronizedList`" as a substitute for proving ordering or I/O call counts.

### 20.5. Ticket E — Source Product Name Mutated After Exporting Cards

```java
// ANTI-PATTERN in a mutable Product model:
product.setName(product.name().trim());
```

**Bug:** uses the input as storage for normalized output.

**Fix:** compute `String title = product.name().trim()` and construct a new `ProductCard`.

### 20.6. Ticket F — Money Overflow Bug Occurs Without Any Exception

```java
long value = (long) product.stock()
        * product.unitPriceCents();
```

**Bug:** `long` multiplication silently wraps on overflow.

**Fix:** use `Math.multiplyExact` or pick a numeric type suited to the domain. Do not switch to `double` because money requires an explicit precision contract.

### 20.7. Ticket G — Same Input Gives Different Results Across Two Calls

```java
static boolean eligible(Product p) {
    return p.isActive()
            && p.unitPriceCents()
                    >= liveConfig.currentMinPrice();
}
```

**Bug:** the policy is a **mutable hidden input**. This is an I/O/config boundary, not a pure predicate over `Product`.

**Fix:** read `SelectionPolicy` once in the shell and pass it into `eligible(Product,SelectionPolicy)`. If policies can update mid-batch, define the **unit of consistency** instead of letting each callback read live config.

### 20.8. Ticket H — Expected Logs Do Not Print

```java
products.stream()
        .peek(System.out::println)
        .filter(p -> eligible(p, policy));
```

**Bug:** missing a terminal operation; the lazy pipeline **has not been consumed**. Even with a terminal operation, do not use `peek` for mandatory business auditing because callback invocation counts are subject to optimization and short-circuiting.

**Fix:** for debugging, use appropriate observability tools; for business audits, design an I/O step with an explicit contract outside the pure pipeline.

## 21. Extending the Exercise: Time, Configuration, and Error Results

Once you master the main exercise, try three variants with harder boundaries.

### 21.1. Extension A — Add Expiration Date

Each `Product` gains `Instant expiresAt`. A product is only selected when:

\[
now \le expiresAt.
\]

**Recommended signature:**

```java
static boolean eligible(
        Product product,
        SelectionPolicy policy,
        java.time.Instant now
);
```

Read `now` in the **shell**:

```java
java.time.Instant now = clock.instant();

List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy, now))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

This is a **hypothetical variant**: `Product` and `eligible` in the complete program do not yet have this field or three-argument signature; extend both the model and tests if implementing it. Never call `Instant.now()` **inside the predicate**.

**Test cases:** 1 nanosecond before expiry, exactly at expiry, 1 nanosecond after expiry, and repeated calls with the same input and `now` returning the same result.

### 21.2. Extension B — Policy Changes Between Exports

Add a version to `SelectionPolicy`. The shell has a `PolicyProvider` supplying immutable snapshots.

```text
Request 1: policy version 1 -> selectCards(input, v1)
Admin: updates to version 2
Request 2: policy version 2 -> selectCards(input, v2)
```

**Question:** Does returning different lists on two exports disprove the purity of `selectCards`?

**Answer:** No, because **policy is part of the input**. Given the same products and the same policy version, the computation preserves its output. The shell layer decides when to read a new version.

### 21.3. Extension C — Malformed Product Rows

The input is `RawProduct`, where SKU may be missing or price invalid. Design:

```text
List<RawProduct>
        |
        v
parse/validate (pure)
        |
        +---- Valid(Product) ----> filter eligible -> map toCard
        |
        +---- Invalid(Error) ----> error report
```

**Goal:** retain an **error list with row positions** alongside valid cards, instead of silently filtering out malformed rows. You can use a domain result containing two immutable lists or a labeled `Result`.

**Trade-off:** the pipeline is simpler when data is already validated; when inputs can fail row-by-row, an explicit validation stage is needed before business filtering and mapping.

### 21.4. Extension D — Add an Aggregation

Return simultaneously:

- The list of selected cards.
- The count of eligible products.
- The total inventory value.

**Initial solution:** run `selectCards`, then compute count/sum from the cards with an explicit overflow policy.

**Optimized solution:** design an accumulator/collector with three fields and a valid combine operation, avoiding allocating the card list and re-scanning if not yet needed. If running in parallel, verify **combiner associativity**, identity, container ownership, and encounter-order preservation.

Having multiple metrics does not immediately require a complex collector; start with the understandable version and measure performance when needed.

## 22. Acceptance Criteria and Self-Assessment Rubric

A refactoring exercise is only complete when **both semantics and side-effect boundaries are correct**.

| Criterion | Suggested Weight | What Must Be Proven |
|---|---:|---|
| Specification and filter boundaries | 20% | Covers active/stock/price, uses `>=` accurately |
| Mapper and data types | 15% | Creates new Card, trims name, checks multiplication overflow |
| Purity | 20% | No source mutation, no mutable global/I/O reads in helpers |
| Correct pipeline | 15% | `filter → map → collect`, preserves order and element count |
| Testing | 20% | Independent expected values, empty/boundary/duplicate SKU/overflow cases |
| Design and explanation | 10% | Clearly named functions, distinguishes Stream from purity, understands trade-offs |

**Minimum passing conditions:**

- No bugs that **drop eligible products** or **keep ineligible products**.
- No side effects mutating **inputs**.
- Results preserve **order** and contain no `null` artifacts from filtering.
- Tests include at least one **exact-threshold** case, one **overflow on a selected row**, and one **row dropped before the mapper**.
- Code runs on the stated Java version, or build errors are explicitly reported if the environment does not match.

### 22.1. Three Quality Levels

**Basic level:** the loop is extracted into `eligible` and `toCard`, with a Stream pipeline returning the two sample cards.

**Proficient level:** immutable model, protected output, tests for empty/duplicate/boundary/error cases, and a correct explanation of why a local loop can still be pure.

**Advanced level:** analyzes I/O boundaries, laziness/callbacks, concurrent inputs, and the difference between **correct sequential refactoring** and **correct parallel execution**; includes property tests and a sound benchmarking plan.

### 22.2. Reflection Question Before Submission

> If another developer later converts `Product` into a class with setters, moves the policy to a config service, or enables `parallelStream()`, which assumptions of the computation and test suite must be re-examined?

A strong answer should mention **immutability/snapshots, hidden inputs, thread safety, ownership, encounter order, errors, and aggregation laws**.

## 23. Self-Check Exercises

Attempt these questions after finishing the coding portion. Some check knowledge, while others require **concrete semantic reasoning**, not just recalling API names.

**Question 1.** In the original loop, identify the **four roles**: source, filter condition, mapping transformation, and result collector.

**Question 2.** Why is calling `list.add(...)` on a **local List that does not escape during execution** insufficient to conclude a function is impure?

**Question 3.** Write the `eligible` signature suited to this exercise and state why `SelectionPolicy` should be an explicit input.

**Question 4.** Given `minStock=2` and `minPriceCents=1000`, is a product with `active=true, stock=2, price=1000` retained? Where does an implementation using `stock > minStock` go wrong?

**Question 5.** Write the `toCard` signature and describe the three fields of `ProductCard`. Why create a new Card instead of mutating the source Product?

**Question 6.** Given the sample product list P-01, P-02, P-03, P-04, P-05 from section 1, write the output List in order and compute both `stockValueCents`.

**Question 7.** Write the Java 8 `stream/filter/map/collect` pipeline using the existing `eligible` and `toCard`. Why does `filter` need a one-parameter lambda even though `eligible` takes two parameters?

**Question 8.** Why can `ProductCard::new` not directly replace `toCard` in this exercise?

**Question 9.** If mapping runs before filtering on an inactive product whose multiplication overflows, how might behavior differ from filtering before mapping?

**Question 10.** Does `Stream.map` automatically remove `null` returned by a mapper? How can a pipeline returning `null` to indicate an excluded product produce wrong results?

**Question 11.** Why should `Collectors.toList()` not be described as "always returning an immutable list"? In Java 8, how can you prevent callers from modifying the result through the returned reference?

**Question 12.** Two eligible products share the same SKU. Should you add `distinct()` by default? What must you know before changing that?

**Question 13.** A lambda inside `filter` calls `System.currentTimeMillis()` to decide eligibility. Why is it no longer a pure predicate over Product/Policy? How do you fix it?

**Question 14.** A mapper calls `logger.info` before creating a Card. Why does this code have a side effect even when executed sequentially? How can debug logging be organized differently?

**Question 15.** Why is `parallelStream().forEach(output::add)` with an external `ArrayList` dangerous? How does `collect(toList())` differ by contract?

**Question 16.** Distinguish "preserving **result encounter order**" from "callbacks running in **execution order**." On an ordered parallel stream, must these two orders match?

**Question 17.** Write an inventory-value sum using `mapToLong` and `reduce(0L, Math::addExact)` over filtered products. Why is `sum()` not an exact replacement in all cases?

**Question 18.** If the new code is `products.stream().filter(...).map(...)` without a terminal operation, is any result produced and must the mapper have run?

**Question 19.** A `List<Product>` is wrapped with `Collections.unmodifiableList`, yet another thread retains the original list and mutates it. Is the new List a stable snapshot? If using `new ArrayList<>(source)`, what else must you consider?

**Question 20.** A version of `selectCards` allocates a new `ProductCard` for each retained element. If two calls with identical inputs return Lists equal by `equals` but distinct by `==`, does that violate purity?

**Question 21.** In the extension with `expiresAt`, write the expiration predicate taking `Instant now` for the rule "displayed up to and including `expiresAt`." Name three test points.

**Question 22.** A system's database filter policy can change at runtime. Why shouldn't each `parallelStream` callback read the live policy? How can a batch use one consistent version?

**Question 23.** On a dataset with duplicate SKUs, how does comparing `List<ProductCard>` via `List.equals` differ from comparing `Set<ProductCard>` in terms of preserved information?

**Question 24.** State the property "appending an ineligible product leaves the result unchanged." Which assumptions must hold for that property to be true?

**Question 25.** When only the count of eligible products is needed, why use `filter(...).count()` instead of `filter(...).map(toCard).collect(toList).size()`?

**Question 26.** A teammate proposes rewriting the whole pipeline as a loop because it ran faster in one trial. What additional evidence do you need to decide?

**Question 27.** Given two APIs:

```java
List<ProductCard> exportCards(List<Product> products);

List<ProductCard> exportCards(
        List<Product> products, SelectionPolicy policy
);
```

If the first version reads a mutable global `currentPolicy`, which version is easier to prove pure? Why?

**Question 28.** Why does refactoring from `for` to Stream **not automatically prove** the program is safe under `parallel()`? List at least three conditions to re-check.

<details>
<summary>Answers and Suggested Solutions</summary>

1. The source is `products`; the predicate is active/stock/price; the mapper builds `ProductCard(sku,trim(name),stock×price)`; the collector is `cards.add` into the output List.
2. Because mutation is confined to local implementation state of the invocation, does not alter inputs or the outside world, and does not leak the accumulator mid-construction. With newly constructed output and stable inputs, the result can be reasoned about as a function of values. **Local mutation differs from shared mutable state**.
3. `boolean eligible(Product p, SelectionPolicy policy)`. Policy is an explicit input so the same Product and Policy yield the same result; reading live config inside introduces a mutable hidden input.
4. **Retained**, because both conditions use `>=`. Using `>` drops products sitting right on the boundary and alters business behavior.
5. `ProductCard toCard(Product product)`. The card holds `sku`, `title=name.trim()`, and `stockValueCents=Math.multiplyExact(stock,price)`. Creating a new Card preserves source data and gives the output its own responsibility.
6. `[ProductCard("P-01","Notebook",4800), ProductCard("P-04","Tote Bag",19500)]`. P-02 is out of stock, P-03 is inactive, and P-05 is below the price floor.
7. `products.stream().filter(p -> eligible(p,policy)).map(FunctionalFilterMapLab::toCard).collect(Collectors.toList())`. `filter` requires a single-parameter `Predicate<Product>`; the lambda captures the immutable `policy`.
8. Because the `ProductCard` constructor expects the three already-normalized/computed fields; `toCard` also performs `trim` and overflow-checked multiplication. A constructor reference only fits when signatures and transformations already align.
9. The mapper can throw `ArithmeticException` on an inactive product that should have been excluded. Filtering before mapping avoids evaluating the mapper for unselected rows; ordering also governs what data is available to filter on.
10. No. `map` can emit null elements; a terminal `collect(toList())` can retain them, yielding a list with the wrong element count. Use `filter` first, `map` second.
11. `Collectors.toList()` promises neither List type nor immutability. You can use `Collections.unmodifiableList(new ArrayList<>(collected))`; you still must check whether the contained elements are immutable.
12. Not under the core contract: duplicate SKUs may represent two separate rows. `distinct` uses `Product` equality rather than SKU equality, and deduplicating changes element cardinality.
13. Current time is a hidden input. Read `Instant now` in the shell and pass it to `eligible(product,policy,now)`, testing with fixed timestamps.
14. A logger performs observable I/O/external state changes, so the mapper is not pure. Debug logging can be handled by instrumentation at the boundary or separate tests; mandatory auditing should be modeled as an explicit I/O command, not tucked into a mapper.
15. `ArrayList` is not safe under concurrent `add` calls from multiple workers; `forEach` on a parallel stream makes no guarantee on callback order. `collect(toList())` uses a collector contract that creates and merges accumulators properly; callbacks must still be stateless and non-interfering.
16. Encounter order is the logical order of data/results; execution order is the actual order callbacks run. Parallel workers may process later elements before earlier ones, yet an ordered collection result is still assembled in contract order.
17. `products.stream().filter(p -> eligible(p,policy)).mapToLong(p -> Math.multiplyExact((long)p.stock(),p.unitPriceCents())).reduce(0L,Math::addExact)`. `sum()` does not detect overflow like `Math.addExact`.
18. No. `filter` and `map` are lazy intermediate operations; a Stream with no terminal operation is not consumed and callbacks do not run.
19. An unmodifiable **view** exposes mutations made to the underlying source. A shallow copy captures the structure at copy time if the copy itself is thread-safe, but you must still account for concurrent source mutation during copying and mutable elements.
20. No. A pure function can return newly allocated objects equal by **value**; reference identity is not required. Define `equals` according to domain values.
21. `boolean valid = !now.isAfter(expiresAt)`; test `expiresAt.minusNanos(1)`, `expiresAt` itself, and `expiresAt.plusNanos(1)`. Note this variant is not present in the sample `Product`.
22. Callbacks could observe different policy versions depending on scheduling, and the source could race. Read an immutable policy snapshot **before the pipeline**, pass it to the predicate, and define the batch's unit of consistency.
23. A List preserves **order and multiplicity** (including duplicate records). A Set can lose duplicate counts and ordering since it enforces uniqueness by equality and often makes no encounter-order guarantee.
24. If `eligible(x,policy)=false`, then `selectCards(D,policy)=selectCards(D++[x],policy)` by List equality, assuming stable policy/source, pure predicate/mapper, and no side effects or unexpected errors from the dropped item.
25. `count()` avoids creating `ProductCard` instances or a list just to read its size. It performs only the work needed. Note Java may optimize the pipeline per contract, so never rely on mapper side effects.
26. You need a benchmark with warm-up and multiple iterations on representative data, tracking allocation/GC/latency, and confirming both versions preserve the exact same output and error semantics. Also weigh readability and maintainability.
27. The two-parameter API is easier to prove pure because `policy` is explicit in the input. The single-parameter API may read `currentPolicy` changing between calls, making it impure with respect to `products` alone.
28. You must check source stability, stateless/non-interfering callbacks, result ordering, valid collector and combiner, absence of shared mutable state, parallelization overhead, exceptions, and I/O. Correct sequential refactoring does not prove parallel split/merge trees are correct.

</details>

## 24. Exercise Summary

Review the three implementation forms:

```java
// 1. Logic lives directly inside the loop.
for (Product product : products) {
    if (/* condition */) {
        // create card and append to output.
    }
}

// 2. Logic is extracted into pure helpers.
for (Product product : products) {
    if (eligible(product, policy)) {
        output.add(toCard(product));
    }
}

// 3. Logic is composed into a Stream pipeline.
List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

The second and third forms **share the same pure functions**. Streams express data transformation flows cleanly and avoid some intermediate structures, while loops remain the right choice in many situations. What matters most is **explicit inputs, accurate filtering, non-mutating mapping, and a tested output contract**.

### Key Takeaways

- **Separating predicate and mapper** is the key step: `eligible(Product,Policy)` selects elements; `toCard(Product)` builds new values.
- **Pure functions do not mean "no `for` loops"**; non-leaking local mutation can be an appropriate implementation detail.
- **Contract comes before syntax**: preserve order, get `>=` right, do not silently deduplicate, do not return null instead of filtering, and preserve the overflow reporting policy.
- **Immutable data and stable snapshots** make computations repeatable; `final` on a reference or an unmodifiable wrapper does not automatically guarantee deep immutability.
- **Streams are lazy**: `filter` and `map` do not run merely upon declaration; a terminal operation consumes the data.
- **Do not hide side effects inside callbacks**: time, random, database, audit, HTTP, and mutable state require explicit boundaries.
- **Test by value and property**: independent expected results, empty inputs, exact thresholds, items dropped before mapping, overflow, duplicate SKUs, no input mutation, and repeatability.
- **Get sequential correctness right before considering parallelism**: parallel streams demand non-interfering callbacks, stable sources, and matching reduction/collector contracts.
- **Measure performance instead of guessing**: declarative pipelines can improve readability and avoid temporary lists, but are not automatically fastest.

The desired outcome of this exercise is not just a shorter pipeline. It is the ability to **turn a multi-step data processing task into independent, pure, testable, and composable rules**, while knowing exactly which parts still need to handle state and real-world side effects.
