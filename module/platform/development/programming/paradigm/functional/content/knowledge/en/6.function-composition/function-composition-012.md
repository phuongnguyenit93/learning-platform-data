# Balancing Small Functions, Clear Naming, and Pipeline Length

A program can be built from pure functions, `map`, `filter`, and `andThen` with zero side effects in its computation core, yet **still be very hard to read**. Often the culprit is not lambda count: we may have split logic into too many meaningless one-liners, chosen vague names, or crammed every step into one sprawling pipeline where readers lose sight of the business rules.

Conversely, stuffing every check, transformation, sort, and error handler into one giant lambda makes testing, reuse, and correctness reasoning painful. **Design balance** means drawing the right boundary between steps that deserve dedicated names and simple transformations best read inline.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its focus is design-level functional thinking: using **pure functions**, immutable data, higher-order functions, and composition to structure readable transformation flows, while weighing abstraction cost, debugging, exceptions, performance, and side-effect boundaries. Examples use Java 8 with `Function`, `Predicate`, and Streams. The aim is not the shortest pipeline or the maximum number of helpers, but **making the important rules crystal clear**.

## Learning Objectives

After completing this lesson, you can:

1. Explain why **splitting into tiny functions** and **function composition** do not automatically guarantee readability.
2. Recognize code handling **multiple business responsibilities** that should be extracted into named functions.
3. Distinguish function names expressing **domain meaning** from names merely echoing technical mechanics.
4. Use `Function.compose`, `Function.andThen`, `Predicate.and`, and Streams in the proper data-flow direction.
5. Decide when to keep a short lambda inline, when to extract a helper, and when to name **an entire pipeline stage**.
6. Design pipelines along clear stages—**validate input → filter → derive → select → present**—in an intentional order.
7. Distinguish a long-yet-clear pipeline from a short pipeline hiding dependencies or side effects.
8. Evaluate trade-offs involving intermediate data types, allocations, lazy evaluation, exceptions, recomputation, and thread safety.
9. Verify equivalence across loops, inline pipelines, and balanced pipelines, including boundary cases.
10. Apply a review checklist to improve code without drifting into **over-abstraction** or **god functions**.

## 1. Line Count Is Not a Quality Metric

Compare three ways to filter a product list:

```java
// A: Lambda packing multiple conditions.
List<Product> selected = products.stream()
        .filter(p -> p.active() && p.stock() >= policy.minStock()
                && p.unitPriceCents() >= policy.minUnitPriceCents())
        .collect(Collectors.toList());

// B: Business-named predicate.
List<Product> selected = products.stream()
        .filter(p -> isEligible(p, policy))
        .collect(Collectors.toList());

// C: Extracting every single comparison into a helper.
List<Product> selected = products.stream()
        .filter(p -> hasActiveFlag(p)
                && hasEnoughStock(p, policy)
                && meetsMinimumUnitPrice(p, policy))
        .collect(Collectors.toList());
```

`Product`, `Policy`, getters, and helpers here are illustrative examples rather than standalone code to copy into a single file. All three can yield identical outputs **when the underlying predicates share semantics**. However, clarity depends on context:

- **A** fits when the rule appears in only one place, stays very brief, and reads effortlessly.
- **B** fits when "eligible" is a domain concept deserving a stable name, reused elsewhere, or tested at boundaries.
- **C** fits when each condition carries distinct domain weight, matches terminology the team discusses, or sees independent reuse. Otherwise, it forces readers to jump across three methods just to read three comparisons.

**No rule like "max five lines per pipeline" or "max ten lines per function" guarantees good design.** Those are useful formatting heuristics, not semantic invariants.

### 1.1. Three Goals to Optimize Together

| Goal | Practical Question |
|---|---|
| **Understandability** | Can readers immediately see the business rules, order, and output meaning? |
| **Changeability** | If a threshold, formula, or ordering shifts, is there one clear place to edit? |
| **Verifiability** | Can individual rules and end-to-end pipeline behavior both be tested cleanly? |

Splitting functions pays off when it **reduces reasoning load** on one or more of these goals. Splitting solely to multiply function counts adds no automatic value.

### 1.2. "Short" Has at Least Three Meanings

A pipeline can be:

1. **Few lines packing dense logic inside lambdas**.
2. **Many lines where each step clearly expresses one stage**.
3. **Few lines calling vaguely named helpers**, forcing readers to open five files.

For example:

```java
items.stream().filter(this::check).map(this::convert)
        .sorted(this::compare).collect(toList());
```

This is short in line count, yet `check`, `convert`, and `compare` **reveal zero business rules**. Readers must guess or jump into every implementation.

### 1.3. The Goal Is Lowering "Cognitive Cost"

A readable pipeline usually lets readers summarize it in one plain sentence:

> "Keep active products with sufficient stock, compute stock value, drop values below threshold, build cards, and sort by descending value."

If readers can only say "call `f1`, then `f2`, then `f3`," naming has erased meaning. If readers must untangle `?:` ternaries, casts, DB calls, and null checks inside one dense expression, logic is overly compressed.

## 2. What Is Function Composition and How Does It Shape Design?

Given:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,
\]

we can compose them into:

\[
g\circ f:A\rightarrow C,\qquad
(g\circ f)(x)=g(f(x)).
\]

In Java 8:

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase =
        text -> text.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> normalizeThenCount =
        trim.andThen(uppercase).andThen(length);

int size = normalizeThenCount.apply("  ab-12  ");
// size = 5.
```

This defines a strongly typed transformation path:

```text
raw String
   | trim
   v
String without leading/trailing whitespace
   | uppercase
   v
uppercase String
   | length
   v
Integer length
```

### 2.1. `andThen` and `compose` Read in Opposite Directions

```java
Function<String, String> clean = String::trim;
Function<String, String> upper =
        x -> x.toUpperCase(Locale.ROOT);

Function<String, String> leftToRight =
        clean.andThen(upper);

Function<String, String> sameResult =
        upper.compose(clean);
```

`clean.andThen(upper)` means "run `clean` **first**, then `upper`." `upper.compose(clean)` also means "run `clean` first, then `upper`." Both match in value across valid domains when their callbacks match semantically.

### 2.2. Associativity and Side Effects

For well-typed pure functions:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

We can alter composition **grouping** without altering results:

```java
Function<String, Integer> a =
        trim.andThen(uppercase).andThen(length);
Function<String, Integer> b =
        trim.andThen(uppercase.andThen(length));
```

When callbacks have side effects, merely regrouping calls that execute once in identical order usually leaves effect order unchanged, yet broader optimizations—skipping calls, retrying, parallelizing, or reordering—**are no longer safe**. Assuming purity allows reasoning directly with composition laws without hidden dependencies.

### 2.3. Composition Is Not Commutative

\[
g\circ f\ne f\circ g
\]

in general. Order matters deeply:

```java
Function<Integer, Integer> plusThree = x -> x + 3;
Function<Integer, Integer> timesTwo = x -> x * 2;

System.out.println(
        plusThree.andThen(timesTwo).apply(4)); // 14.
System.out.println(
        timesTwo.andThen(plusThree).apply(4)); // 11.
```

Any refactoring that swaps `filter`, `map`, `limit`, or `sorted` must prove business equivalence rather than relying on "all functions are pure."

### 2.4. Signatures Are Composition Guardrails

If `f: Product → StockFacts` and `g: StockFacts → Card`, Java allows `f.andThen(g)`. If `g` instead expects `String`, the compiler rejects the composition because **intermediate types mismatch**. That is a major strength: good types prevent nonsensical pipelines at compile time.

Still, `Function<T,R>` does not prove purity; I/O can still hide inside `apply`. Types specify **data shape**, while side effects demand explicit contracts.

## 3. Name by "Why" Rather Than Merely "How"

Compare:

```java
boolean check(Product p, Policy policy);
boolean testStock(Product p, Policy policy);
boolean hasEnoughStock(Product p, Policy policy);
boolean eligibleForListing(Product p, Policy policy);
```

`check` conveys almost nothing. `testStock` describes test mechanics. `hasEnoughStock` expresses an independent condition. `eligibleForListing` captures a **composite business decision**.

### 3.1. Names at Each Level of Responsibility

| Level | Vague Name | Clearer Name |
|---|---|---|
| Atomic condition | `checkFlag` | `isActive` |
| Policy condition | `testValue` | `meetsMinimumStockValue` |
| Composite decision | `validateProduct` | `eligibleForListing` |
| Transformation | `convert` | `toCatalogCard` |
| Calculation | `doMath` | `calculateStockValueCents` |
| Stage | `process` | `buildEligibleStockFacts` |
| Business outcome | `run` | `selectCatalogCards` |

Even **`validateProduct`** can be ambiguous: does it return boolean, validation errors, or throw exceptions? When using "validate," specify **return type** and failure representation. `eligibleForListing` clearly indicates a keep/drop selection rule in a catalog flow.

### 3.2. What Does the Name Say vs. the Signature?

```java
static boolean hasEnoughStock(
        Product product, ListingPolicy policy);
```

The name communicates **intent**: enough stock per policy. Parameters declare **dependencies**: `Product` and `ListingPolicy`. Return type declares **outcome**: `boolean`.

If the method secretly reads global config, the signature no longer explains the rule. Passing config explicitly keeps code testable and naming honest.

### 3.3. Never Over-Promise in Names

`isValid` sounds like "all validity checks passed," even if the body only checks stock count. `toSafeCard` sounds like "sanitized and verified against all threats" when it merely trims titles.

Names should match the **exact invariant enforced**, never offer false reassurance.

### 3.4. Clear Names Reduce Comment Clutter

Compare:

```java
if (p.stock() >= policy.minStock()) {
    // Allow listing when stock is sufficient.
}
```

with:

```java
if (hasEnoughStock(p, policy)) {
    // Branch with clear business meaning.
}
```

Avoid comments that just repeat method names; save comments for **non-obvious reasons** such as "threshold compares confirmed stock rather than projected stock" or "exact expiration boundary counts as valid."

## 4. When Should a Block Become a Separate Function?

Logic deserves its own named function when at least one of these holds:

1. It represents a **domain concept** worth naming: "eligible for listing," "calculate stock value."
2. It enforces a **dedicated contract** for inputs, errors, outputs, or precision: overflow-checked currency multiplication.
3. It is reused in multiple places **with identical meaning**, not merely coincidental syntax.
4. It forms an **axis of change**: fee formulas might evolve independently of result sorting.
5. It benefits from **direct boundary unit testing**.
6. Extracting it lets the pipeline read like a **clear narrative of steps**.
7. It **separates side effects** from the pure core.

### 4.1. Worth Extracting: Overflow-Checked Multiplication

```java
static long calculateStockValueCents(Product product) {
    return Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents());
}
```

`Math.multiplyExact` guarantees `ArithmeticException` when the product exceeds `long`. Keeping that **arithmetic error policy** in one named place avoids silent wraparound bugs from `*` elsewhere.

### 4.2. Not Necessarily Worth Extracting

```java
static String trimString(String value) {
    return value.trim();
}
```

If called once without extra domain rules, `String::trim` or `s -> s.trim()` inline is clearer. Conversely, if `normalizeDisplayTitle` encapsulates specific canonicalization rules, extraction pays off.

### 4.3. Call Count Is Not the Only Criterion

A pure helper called in **only one place** can justify itself by naming a complex business rule and enabling focused tests. Conversely, a vague three-line helper called three times with hidden dependencies can still be a poor abstraction.

### 4.4. Avoid Splitting at Meaningless Technical Seams

```java
static Stream<Product> openStream(List<Product> items) {
    return items.stream();
}

static Stream<Product> applyFilter(
        Stream<Product> stream, Predicate<Product> p) {
    return stream.filter(p);
}
```

Wrappers that merely rename standard Stream calls without adding contracts force readers to hop unnecessarily. Extract at **semantic boundaries**, not around every standard library call.

## 5. When Should a Lambda Stay Inline?

Short lambdas sitting right at the call site communicate quickly:

```java
cards.sort(
        Comparator.comparing(Card::sku));
```

Do not build `sortCardsBySkuComparatorFactory` for a one-line standard ordering with no special rules.

### 5.1. Signals to Keep Inline

- Transformation is readable at a single glance: `x -> x * 2`.
- No independent validation or error contract.
- No domain name clearer than the expression itself.
- Never reused outside the immediate site.
- No retries, shared-state concurrency hazards, or hidden I/O.

### 5.2. Signals to Extract

```java
.map(p -> new Card(
        p.sku(),
        p.name().trim(),
        Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents())))
```

This mapper makes several choices: selecting fields, trimming names, overflow-checked multiplication, and building outputs. Extracting `toCard` or `createStockCard` improves pipeline clarity and lets arithmetic be tested directly.

### 5.3. Avoid Over-Splitting into "Helper Soup"

You rarely need:

```text
toCard
  -> getSku
  -> fetchName
  -> trimValue
  -> getStock
  -> getPrice
  -> multiplyValues
  -> createCard
```

When `fetchName` only delegates to a getter and `multiplyValues` adds no domain rules, function count rises while **useful signal drops**. Keep `toCard` cohesive, extracting `calculateStockValueCents` only where reuse or overflow testing warrants it.

## 6. Long Pipelines: When Are They a Problem?

```java
List<Card> cards = products.stream()
        .filter(p -> p.active())
        .filter(p -> p.stock() >= policy.minStock())
        .map(p -> new StockFacts(
                p, calculateStockValueCents(p)))
        .filter(f -> f.valueCents() >= policy.minValueCents())
        .map(CatalogCompositionDemo::toCard)
        .sorted(byValueDescendingThenSku())
        .collect(Collectors.toList());
```

This pipeline is **fairly long**, yet cleanly structured:

1. Filter out clearly ineligible items cheaply.
2. Compute stock value for surviving candidates.
3. Apply value threshold to derived facts.
4. Project into presentation cards.
5. Sort and collect.

A pipeline is **never wrong solely because it spans several lines**. Judge whether stages are cohesive, well named, and properly ordered.

### 6.1. Signs a Pipeline Should Split into Named Stages

- Readers must scroll repeatedly to grasp one expression.
- Distinct intermediate domain shapes emerge: `RawOrder → ValidatedOrder → PricedOrder → Receipt`.
- One stage performs I/O or follows a distinct exception policy.
- Mid-stage output needs reuse or standalone unit tests.
- Modifying one stage requires reading the entire chain carefully.
- Nested lambdas push indentation too deep.
- Code relies on `peek` or shared mutable accumulators to pass data forward.

### 6.2. Group by Semantic Stage

```text
Source list
      |
      v
   input selection            [eligible basics]
      |
      v
   derive facts               [derive]
      |
      v
   apply final policy         [decide]
      |
      v
   project output             [project]
      |
      v
   sort / collect             [present]
```

You can name **stable stages**, such as `deriveStockFacts` or `selectCatalogCards`, instead of turning every `map`/`filter` into tiny scattered helpers.

### 6.3. "One Pipeline" Does Not Mean "One Statement"

A method may introduce intermediate variables when debugging or clarity benefits:

```java
List<StockFacts> derived = products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .collect(Collectors.toList());

List<Card> result = derived.stream()
        .filter(f -> meetsMinimumValue(f, policy))
        .map(this::toCard)
        .sorted(cardOrder)
        .collect(Collectors.toList());
```

In return, this **materializes an intermediate list**, allocating memory and traversing twice; that is worthwhile when stages need inspection, reuse, or fault isolation. Otherwise, a single Stream pipeline with named helpers stays plenty readable.

### 6.4. Never Pad Pipelines with No-Op Steps

```java
.map(Function.identity())
.filter(x -> true)
.peek(x -> {})
```

These add zero rules, raise cognitive overhead, and invite confusion around laziness and side effects. When debugging temporarily, use proper tests or tooling rather than leaving no-op stages in production code.

## 7. Designing Intermediate Stages with Data Types

A frequent pipeline challenge is **downstream stages needing values computed upstream**. Using only `Product` and `Card` tempts developers to recompute amounts or sneak mutable state between steps.

Suppose we must:

- Keep active products meeting minimum stock.
- Compute `stockValueCents = stock × unitPriceCents`.
- Keep items meeting a minimum stock value threshold.
- Build a `Card` with SKU, trimmed name, and stock value.
- Sort descending by value, then ascending by SKU.

A meaningful intermediate type:

```java
final class StockFacts {
    final Product product;
    final long stockValueCents;

    StockFacts(Product product, long stockValueCents) {
        this.product = product;
        this.stockValueCents = stockValueCents;
    }
}
```

This sketch shows structure only; Section 9's complete program uses **immutable classes, validation, and derivation factories**. `StockFacts` gives downstream steps a **named computed value**, preventing unit-price vs. total-value mix-ups.

### 7.1. A Pipeline Whose Steps Read Like Prose

```java
return products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .filter(f -> meetsMinimumValue(f, policy))
        .map(CatalogCompositionDemo::toCard)
        .sorted(CARD_ORDER)
        .collect(Collectors.toList());
```

`CatalogCompositionDemo` and `CARD_ORDER` come from Section 9's complete example. Reading top to bottom:

**Cheap filter → derive facts → value filter → build card → sort.**

### 7.2. Why Not Compute Stock Value in Both `filter` and `map`?

```java
// Disadvantage if computation is costly or has overflow policy.
.filter(p -> calculateStockValueCents(p)
        >= policy.minValueCents())
.map(p -> new Card(
        p.sku(), p.name().trim(),
        calculateStockValueCents(p)))
```

Every surviving item computes twice. Even when pure, that wastes CPU; if I/O crept inside, results could even diverge. `StockFacts` ensures **compute once, reuse downstream**.

### 7.3. Yet Do Not Create Intermediate Types for Every Primitive

`StockFacts` pays off because it captures meaningful domain facts. Wrapping `map(x -> x + 1)` into `IncrementedNumberContext` bloats code without helping reasoning.

The rule is **semantic payoff**, not one type per operator.

### 7.4. Intermediate Types Surface Contract Changes Cleanly

If policy later shifts to **stock value after subtracting reserved stock**, `StockFacts` expands cleanly with `availableStock`, `reservedStock`, and `stockValueCents` invariants. Downstream steps consume those derived facts rather than duplicating subtraction across lambdas.

Avoid adding speculative fields "just in case"—add structure when real requirements and tests arrive.

## 8. Never Let Pipelines Hide Errors or Missing Data

Short pipelines can silently discard failures:

```java
products.stream()
        .map(this::parse)
        .filter(Objects::nonNull)
        .map(this::toCard)
        .collect(Collectors.toList());
```

If `parse` returns `null` for malformed rows, `filter` drops them quietly—causing **silently missing catalog items without warning**.

### 8.1. Separate "Data Validity" from "Selection Rules"

Two different questions:

| Question | Example | Suitable Outcome |
|---|---|---|
| Is the data valid to enter the domain? | Blank SKU, negative price | Validation error or boundary exception |
| Should a valid product be listed? | Inactive, stock below threshold | `false` or domain `Rejected(reason)` |

Never overload one `Predicate<Product> isValid` to drop both **corrupt CSV rows** and **valid unlisted products**, unless losing bad rows silently is explicitly contracted.

### 8.2. General Shape of a Fallible Pipeline

```text
Raw input
    |
    v
parse / validate
    |
    +---- Valid(Product) ---> filter business rules ---> project
    |
    +---- Invalid(Error) -----------------------------> error report
```

A `Result<Product,ValidationError>` or labeled output list preserves failure reasons; **`Result` is not built into Java 8**. Define a custom sealed/class hierarchy or use a suitable library.

### 8.3. Never Catch Exceptions Inside `map` to Return Fake Defaults

```java
.map(p -> {
    try {
        return calculate(p);
    } catch (RuntimeException e) {
        return 0L; // Wrong if 0 is a valid value.
    }
})
```

This confuses real zero-value inventory with errors and masks bugs. Declare an explicit arithmetic policy—named exception, `Result` error, or wider numeric type—rather than hiding failures to keep a pipeline sleek.

### 8.4. `Optional` Models Absence, Not Arbitrary Failure

`Optional.empty()` expresses "not found" cleanly when absence is expected. Turning a repository timeout into `empty` corrupts meaning. When callers need **rejection reasons**, `Rejected(reason)` beats forcing callers to guess why `empty` appeared.

### 8.5. Functional Composition Needs a Coherent Error Strategy

Before choosing `map`, `flatMap`, `filter`, or helpers, clarify:

1. How are source validation errors reported?
2. Should calculation errors like overflow propagate fast or accumulate?
3. Do I/O failures happen in the shell or inside callbacks?
4. When validating multiple fields, must **all errors** be collected or just the first?
5. If one element fails, should remaining items continue?

Answer these before sculpting pipeline syntax.

## 9. Complete Java 8 Program: Three Ways to Express the Same Rule

Create **one file `CatalogCompositionDemo.java`** with the full code below. No external libraries needed. It compares three implementations:

- **`selectWithLoop`**: straightforward reference loop.
- **`selectInline`**: Stream writing conditions and object construction inline.
- **`selectBalanced`**: Stream using domain-named helpers and `StockFacts`.

All three must uphold the **exact same outputs and error contracts** across the defined input domain.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class CatalogCompositionDemo {
    private CatalogCompositionDemo() {}

    static final class Product {
        private final String sku;
        private final String name;
        private final boolean active;
        private final int stock;
        private final long unitPriceCents;

        Product(
                String sku, String name, boolean active,
                int stock, long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.name = Objects.requireNonNull(name, "name");
            if (sku.trim().isEmpty()
                    || name.trim().isEmpty()
                    || stock < 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid Product");
            }
            this.active = active;
            this.stock = stock;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        String name() { return name; }
        boolean active() { return active; }
        int stock() { return stock; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class ListingPolicy {
        private final int minStock;
        private final long minValueCents;

        ListingPolicy(int minStock, long minValueCents) {
            if (minStock <= 0 || minValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid ListingPolicy");
            }
            this.minStock = minStock;
            this.minValueCents = minValueCents;
        }

        int minStock() { return minStock; }
        long minValueCents() { return minValueCents; }
    }

    // Intermediate type capturing derived facts, with no I/O.
    static final class StockFacts {
        private final Product product;
        private final long stockValueCents;

        private StockFacts(Product product, long valueCents) {
            this.product = Objects.requireNonNull(product);
            if (valueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative stock value");
            }
            this.stockValueCents = valueCents;
        }

        static StockFacts fromProduct(Product product) {
            Objects.requireNonNull(product, "product");
            long value = Math.multiplyExact(
                    (long) product.stock(),
                    product.unitPriceCents());
            return new StockFacts(product, value);
        }

        Product product() { return product; }
        long stockValueCents() { return stockValueCents; }
    }

    static final class Card {
        private final String sku;
        private final String title;
        private final long stockValueCents;

        Card(String sku, String title, long stockValueCents) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.title = Objects.requireNonNull(title, "title");
            if (stockValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative value");
            }
            this.stockValueCents = stockValueCents;
        }

        String sku() { return sku; }
        String title() { return title; }
        long stockValueCents() { return stockValueCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Card)) return false;
            Card that = (Card) other;
            return stockValueCents == that.stockValueCents
                    && sku.equals(that.sku)
                    && title.equals(that.title);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, title, stockValueCents);
        }

        @Override
        public String toString() {
            return "Card(" + sku + ", " + title
                    + ", " + stockValueCents + ")";
        }
    }

    // Domain ordering: value descending, SKU ascending.
    private static final Comparator<Card> CARD_ORDER =
            Comparator.comparingLong(Card::stockValueCents)
                    .reversed()
                    .thenComparing(Card::sku);

    // Helper 1: cheap filter applied before multiplication.
    static boolean eligibleByStatusAndStock(
            Product product, ListingPolicy policy
    ) {
        Objects.requireNonNull(product, "product");
        Objects.requireNonNull(policy, "policy");
        return product.active()
                && product.stock() >= policy.minStock();
    }

    // Helper 2: checks derived facts without multiplying again.
    static boolean meetsMinimumValue(
            StockFacts facts, ListingPolicy policy
    ) {
        Objects.requireNonNull(facts, "facts");
        Objects.requireNonNull(policy, "policy");
        return facts.stockValueCents()
                >= policy.minValueCents();
    }

    // Helper 3: strictly projects StockFacts into a Card.
    static Card toCard(StockFacts facts) {
        Objects.requireNonNull(facts, "facts");
        Product product = facts.product();
        return new Card(
                product.sku(),
                product.name().trim(),
                facts.stockValueCents()
        );
    }

    // Approach 1: explicit sequential loop.
    static List<Card> selectWithLoop(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = new ArrayList<>();
        for (Product product : source) {
            if (!product.active()
                    || product.stock() < policy.minStock()) {
                continue;
            }

            long stockValue = Math.multiplyExact(
                    (long) product.stock(),
                    product.unitPriceCents());
            if (stockValue < policy.minValueCents()) {
                continue;
            }
            cards.add(new Card(
                    product.sku(),
                    product.name().trim(),
                    stockValue
            ));
        }
        cards.sort(CARD_ORDER);
        return Collections.unmodifiableList(cards);
    }

    // Approach 2: inline pipeline, semantically equivalent.
    static List<Card> selectInline(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = source.stream()
                .filter(p -> p.active()
                        && p.stock() >= policy.minStock())
                .map(p -> new StockFacts(
                        p,
                        Math.multiplyExact(
                                (long) p.stock(),
                                p.unitPriceCents()
                        )
                ))
                .filter(f -> f.stockValueCents()
                        >= policy.minValueCents())
                .map(f -> new Card(
                        f.product().sku(),
                        f.product().name().trim(),
                        f.stockValueCents()
                ))
                .sorted(CARD_ORDER)
                .collect(Collectors.toList());

        return Collections.unmodifiableList(
                new ArrayList<>(cards));
    }

    // Approach 3: pipeline with named semantic boundaries.
    static List<Card> selectBalanced(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = source.stream()
                .filter(p -> eligibleByStatusAndStock(p, policy))
                .map(StockFacts::fromProduct)
                .filter(f -> meetsMinimumValue(f, policy))
                .map(CatalogCompositionDemo::toCard)
                .sorted(CARD_ORDER)
                .collect(Collectors.toList());

        return Collections.unmodifiableList(
                new ArrayList<>(cards));
    }

    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static void checkEquals(
            Object expected, Object actual, String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + " but got " + actual);
        }
    }

    public static void main(String[] args) {
        ListingPolicy policy = new ListingPolicy(
                2, 3_000L);

        List<Product> products = Arrays.asList(
                new Product("PR-01", "  Sổ tay  ",
                        true, 4, 1_200L),
                new Product("PR-02", "Bút chì",
                        true, 1, 500L),
                new Product("PR-03", "Bình nước",
                        false, 8, 7_000L),
                new Product("PR-04", "  Túi vải",
                        true, 3, 6_500L),
                new Product("PR-05", "Dây đeo",
                        true, 2, 600L),
                new Product("PR-06", "Hộp giấy",
                        true, 2, 2_400L)
        );

        // Manually calculated expected list so we do not test
        // a helper using itself as its own oracle.
        List<Card> expected = Arrays.asList(
                new Card("PR-04", "Túi vải", 19_500L),
                new Card("PR-01", "Sổ tay", 4_800L),
                new Card("PR-06", "Hộp giấy", 4_800L)
        );

        List<Card> loop = selectWithLoop(products, policy);
        List<Card> inline = selectInline(products, policy);
        List<Card> balanced = selectBalanced(products, policy);

        checkEquals(expected, loop, "Loop");
        checkEquals(expected, inline, "Inline");
        checkEquals(expected, balanced, "Balanced");
        checkEquals(loop, balanced, "Equivalent results");

        // Stock and value right on the boundary are kept.
        Product boundary = new Product(
                "PR-07", "  Đúng ngưỡng  ",
                true, 2, 1_500L);
        checkEquals(
                Arrays.asList(
                        new Card("PR-07", "Đúng ngưỡng", 3_000L)),
                selectBalanced(Arrays.asList(boundary), policy),
                "Boundary"
        );

        // Empty source and no matching elements.
        checkEquals(Collections.emptyList(),
                selectBalanced(
                        Collections.<Product>emptyList(), policy),
                "Empty");
        checkEquals(Collections.emptyList(),
                selectBalanced(Arrays.asList(products.get(1)), policy),
                "All filtered out");

        // Inactive filtered BEFORE multiplication could overflow.
        Product excludedOverflow = new Product(
                "PR-X", "Ngừng bán", false,
                Integer.MAX_VALUE, Long.MAX_VALUE);
        checkEquals(Collections.emptyList(),
                selectBalanced(
                        Arrays.asList(excludedOverflow), policy),
                "Short-circuit before deriving");

        // Active & sufficient stock with overflow must fail loudly.
        Product includedOverflow = new Product(
                "PR-Y", "Tràn giá trị", true,
                2, Long.MAX_VALUE);
        boolean overflowReported = false;
        try {
            selectBalanced(Arrays.asList(includedOverflow), policy);
        } catch (ArithmeticException expectedOverflow) {
            overflowReported = true;
        }
        check(overflowReported, "Overflow contract");

        // Output stays unaffected if caller mutates source
        // AFTER selection completes.
        List<Product> mutableSource = new ArrayList<>(products);
        List<Card> snapshot = selectBalanced(mutableSource, policy);
        mutableSource.clear();
        checkEquals(expected, snapshot, "Snapshot result");

        // Returned list cannot be modified via this API.
        boolean unmodifiable = false;
        try {
            snapshot.add(new Card("X", "X", 0L));
        } catch (UnsupportedOperationException expectedError) {
            unmodifiable = true;
        }
        check(unmodifiable, "Unmodifiable result");

        // Same immutable inputs produce identical outputs.
        checkEquals(
                balanced,
                selectBalanced(products, policy),
                "Repeatability");

        System.out.println(
                "PASS: composition balance; cards=" + balanced);
    }
}
```

### 9.1. How to Run

On JDK 8 or later:

```bash
javac -encoding UTF-8 CatalogCompositionDemo.java
java CatalogCompositionDemo
```

Expected output:

```text
PASS: composition balance; cards=[Card(PR-04, Túi vải, 19500), Card(PR-01, Sổ tay, 4800), Card(PR-06, Hộp giấy, 4800)]
```

Everything lives in **one public class**, requiring no extra Java files. `System.out.println` runs solely in `main` to report test checks outside the pure pipeline.

### 9.2. Trade-Offs Among the Three Approaches

| Approach | Strengths | Trade-Offs |
|---|---|---|
| Loop | Check order and `continue` branches are explicit; trivial breakpoints | Manual accumulator and sort management |
| Inline Stream | Everything visible in one place; quick shape scan | Long mappers, repeated field access; changes harder to review |
| Balanced Stream | Mirrors business narrative; rules testable in isolation | Readers must navigate a few helper methods/types |

No universal readability or speed ranking holds for every team. This lesson highlights **balanced** because helpers align with **named business rules**; for simpler logic, inline or loops may fit better.

### 9.3. Pipeline Order Is Part of the Contract

The first two checks inspect status and stock before computing stock value. Inactive products with huge quantities or prices **never enter overflow-prone multiplication**.

Moving `map(StockFacts::fromProduct)` ahead of `filter(status/stock)` can throw `ArithmeticException` on items meant to be skipped. Never judge equivalence on happy-path inputs alone.

### 9.4. The Comparator Encodes Ranking Rules

`Comparator.comparingLong(Card::stockValueCents).reversed().thenComparing(Card::sku)` specifies:

1. Stock value **descending**.
2. On ties, SKU **ascending** by natural `String` order.

Never subtract amounts and cast like `(int)(b.value-a.value)`—overflow and narrowing corrupt signs and break sort consistency. `Comparator.comparingLong` prevents that bug.

### 9.5. Why `StockFacts` Instead of Recomputing?

`StockFacts` pairs the immutable `Product` with its computed `stockValueCents`. Downstream filters and card builders read that number directly, simultaneously **naming a stage** and avoiding duplicate multiplication.

Do not assume intermediate types allocate intermediate `List`s: in a sequential Stream, `StockFacts` passes item by item between stages as the terminal pulls elements, with **no extra intermediate `List`** created between `map` and `filter`.

### 9.6. Purity with Local Mutation

`selectWithLoop` allocates a local List, calls `add` and `sort`, mutates zero external state or `source`, and returns a wrapped fresh List. With immutable inputs and no escaping mutable aliases, it still acts as a pure value transformation.

**FP does not ban `for` loops or local mutable variables.**

### 9.7. Limits of `Collections.unmodifiableList`

The wrapper prevents callers from mutating the list **through the returned reference**. Here, the backing list is fresh and `Card` is immutable, keeping outputs stable. With mutable elements, `unmodifiableList` **does not confer deep immutability**; against concurrent source mutation during iteration, atomic snapshots require synchronization or concurrent-safe sources.

### 9.8. Correctness Differs from Compilation and Benchmarks

The program checks deterministic outcomes yet **does not benchmark speed** or prove arbitrary parallel execution schedules. Production pipelines still need integration checks for malformed inputs, logging, errors, and policy versions as required by the domain.

## 10. When Should You Name an Entire Pipeline?

When a pipeline computes a cohesive business outcome, a **high-level function** can encapsulate it:

```java
static List<Card> selectCatalogCards(
        List<Product> source,
        ListingPolicy policy
) {
    return source.stream()
            .filter(p -> eligibleByStatusAndStock(p, policy))
            .map(StockFacts::fromProduct)
            .filter(f -> meetsMinimumValue(f, policy))
            .map(CatalogCompositionDemo::toCard)
            .sorted(CARD_ORDER)
            .collect(Collectors.toList());
}
```

This is an **illustrative form** of the Section 9 helper; when promising unmodifiable output, retain the defensive copy/unmodifiable wrapper from full `selectBalanced`.

### 10.1. High-Level Names Stay Stable Across Internal Changes

`selectCatalogCards` expresses **intent to build display cards**. If new listing categories appear later, callers do not care how many internal stages run. That is encapsulation's strength: **stable public contracts allowing internal evolution**.

### 10.2. Yet Never Call It `processCatalog` When Outcomes Are Unclear

Generic `process` hides:

- Does it perform I/O?
- Does it mutate inventory counts?
- What value does it return?
- Which rules apply?

`selectCatalogCards` paired with `List<Product>,ListingPolicy → List<Card>` is vastly clearer. If a method genuinely queries databases and updates stock, both its name and **imperative-shell** placement must reflect those effects.

### 10.3. Each Stage Should Have Distinct Inputs and Outputs

```text
filterEligibleProducts:
  List<Product> × Policy -> List<Product>

deriveStockFacts:
  Product -> StockFacts

projectCatalogCard:
  StockFacts -> Card

selectCatalogCards:
  List<Product> × Policy -> List<Card>
```

Not every stage needs to **materialize a `List`**. Element-wise transformations work cleanly as `Product → StockFacts`; list-taking functions fit sorting, grouping, or whole-batch rules.

### 10.4. Mind Abstraction Level Consistency

Keep steps inside one method at roughly the same level of detail:

```java
// Same business abstraction level:
validateRequest(request);
Decision decision = decideQuote(request, policy);
return renderDecision(decision);
```

Contrast with:

```java
// Mixing domain policy with raw bytes and sockets:
validateRequest(request);
String code = request.code().substring(0, 3);
socket.write(bytes);
Decision decision = decideQuote(request, policy);
```

Jumping from policy to substring slicing to socket I/O forces constant context switching. Moving I/O and encoding into dedicated adapters improves clarity far more than extracting another `String::trim` helper.

## 11. Naming Strategy Guided by Data-Flow Mapping

A clear pipeline can be sketched on paper before coding:

```text
Product
  -- eligibleByStatusAndStock(Product,Policy) --> boolean
  -- StockFacts.fromProduct(Product) ----------> StockFacts
  -- meetsMinimumValue(StockFacts,Policy) -----> boolean
  -- toCard(StockFacts) -----------------------> Card
  -- CARD_ORDER(Card,Card) --------------------> ordering
```

Reading this map, every name communicates its exact role:

- `eligible...` and `meets...` are **predicates**, not actions.
- `fromProduct` and `toCard` are **transformations** building new values.
- `CARD_ORDER` is an **ordering policy**.
- `selectBalanced` is a **business-level pipeline**.

### 11.1. Helpful Naming Prefixes (Not Rigid Grammar)

| Function Kind | Helpful Prefixes | Avoid |
|---|---|---|
| Predicate | `is...`, `has...`, `meets...`, `can...` | `check` when boolean vs. exception is unclear |
| Transformation | `to...`, `normalize...`, `project...` | `convert` without stating target |
| Calculation | `calculate...`, `derive...` | `doCalculation` |
| Value construction | `create...`, `from...`, `of...` | `get` when creating objects alters contracts |
| Stage | `select...`, `build...`, `aggregate...` | Vague `process`/`handle` |
| I/O | `load...`, `save...`, `publish...` | `get...` hiding unexpected network calls |

In Java, `get...` typically implies a cheap accessor; avoid hiding DB writes or HTTP requests behind `get...`. Project conventions vary, yet the ultimate test is whether **callers accurately infer the contract**.

### 11.2. Keep Volatile Implementation Details Out of Names

`filterProductsUsingStreams` couples a public API name to Streams. Switching later to a loop or SQL query with identical business semantics makes the name lie.

`selectEligibleProducts` or `selectCatalogCards` endures because it states the **promised output**.

### 11.3. Overly Broad vs. Overly Narrow Names

`calculate` is too broad. `multiplyLongStockByLongUnitPriceWithExact` leaks mechanics. `calculateStockValueCents` balances **domain meaning** and **units**, while `Math.multiplyExact` overflow behavior belongs in contracts and tests.

### 11.4. Good Naming Exposes Boundary Violations

If `calculateDiscount` sends emails and updates quotas, the name exposes **calculation mixed with side effects**. If `loadProducts` simply returns an in-memory constant list, the name misleads readers into expecting I/O; use `sampleProducts` or `buildProducts` instead.

## 12. Predicate Composition: When One Composite Name Beats Three Filters

Suppose a product must satisfy three simple rules:

```java
Predicate<Product> active = Product::active;
Predicate<Product> inStock =
        p -> p.stock() >= policy.minStock();
Predicate<Product> minimumPrice =
        p -> p.unitPriceCents() >= policy.minUnitPriceCents();

Predicate<Product> eligible =
        active.and(inStock).and(minimumPrice);
```

`Product`, `policy`, and `minUnitPriceCents` belong to this standalone snippet, separate from Section 9's `ListingPolicy`. This illustrates **composition mechanics**, not code to drop straight into the demo.

### 12.1. Predicate Composition Preserves Short-Circuiting

`Predicate.and` **skips the second predicate** if the first returns false. With pure callbacks, that skips needless work. With side effects, invocation counts vary with input values and condition ordering, so reordering alters observable behavior.

### 12.2. A Composite Named Predicate Prevents Policy Drift

```java
boolean eligibleForListing(Product product, Policy policy) {
    return product.active()
            && product.stock() >= policy.minStock()
            && product.unitPriceCents()
                    >= policy.minUnitPriceCents();
}
```

When multiple callers need these same three checks, a named helper prevents one spot from forgetting `active` or confusing `>` with `>=`. That reliability often outweighs assembling `Predicate.and` chains just for FP flair.

### 12.3. When Not to Collapse All Predicates Together

Some predicates depend on **intermediate derived data**—like `meetsMinimumValue` needing `StockFacts`. Forcing everything into `Predicate<Product>` would duplicate multiplication or hide overflow handling.

Clean composition respects **type boundaries** rather than erasing them.

### 12.4. Is Returning Boolean Enough?

If callers ask "why was this product hidden?", `boolean eligibleForListing` loses that reason. A structured result:

```text
ListingDecision =
    Accepted(StockFacts)
  | Rejected(Reason)
```

preserves failure reasons. This is an **output-type decision**, unrelated to pipeline length. Avoid chaining `filter` calls and trying to guess afterward which filter dropped an item.

## 13. Composing `map` and `flatMap`: Keeping Output Shapes Clear

Given `Function<A,B> f` and `Function<B,C> g`:

```java
Function<A, C> combined = f.andThen(g);
```

If `f` returns a container such as `Optional<B>`, `g` (`B → C`) cannot connect directly without **unwrapping the container per its contract**.

### 13.1. `Optional.map` and `flatMap`

```java
Optional<String> maybeCode =
        Optional.of("  ab-12  ");

Optional<String> normalized =
        maybeCode.map(String::trim)
                .map(x -> x.toUpperCase(Locale.ROOT));
```

When a mapper returns `Optional<String>`:

```java
static Optional<String> validateSku(String raw) {
    if (raw == null) return Optional.empty();
    String code = raw.trim().toUpperCase(Locale.ROOT);
    return code.matches("[A-Z0-9_-]+")
            ? Optional.of(code)
            : Optional.empty();
}

Optional<String> result =
        maybeCode.flatMap(raw -> validateSku(raw));
```

`validateSku` must sit in the same enclosing class scope as the caller or be referenced through an appropriate class name. This standalone snippet illustrates `Optional.flatMap` and is **not part of Section 9's program**.

`flatMap` avoids `Optional<Optional<String>>`, yet `Optional.empty()` **cannot tell why validation failed**. When callers need failure messages or multiple errors, use a Result/Validation type.

### 13.2. `Stream.flatMap` for One-to-Many Relations

```java
List<Order> orders = ...; // Hypothetical source.

List<OrderLine> lines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

`flatMap` models **each order having multiple lines**, flattening child lines into one stream. If the goal is "compute total per order," flattening lines prematurely **destroys order boundaries**; map `Order → OrderTotal` before aggregating instead.

Longer pipelines require extra care to **preserve data shape and grouping boundaries**; `flatMap` does not automatically improve every pipeline.

### 13.3. Different Container Types Are Not Interchangeable

`Optional<T>`, `Stream<T>`, `List<T>`, and `CompletableFuture<T>` have **distinct contracts** regarding multiplicity, single-use vs. reusable consumption, execution timing, and errors. Sharing a `map` method name does not make them interchangeable.

### 13.4. Composition Style Can Mask Evaluation Semantics

Monadic `flatMap` chains typically **short-circuit on first failure**, whereas applicative validations **collect all independent errors**. Choose intentionally based on UX/API requirements rather than letting syntax dictate behavior.

## 14. Lazy Evaluation and Naming Consequences

In Java Streams, `filter`, `map`, and similar intermediate operations are **lazy**: they describe a pipeline executed only when a terminal operation consumes it.

```java
Stream<Integer> pipeline = numbers.stream()
        .filter(x -> x > 0)
        .map(x -> x * 2);

// Callbacks need not have executed yet here.
List<Integer> values =
        pipeline.collect(Collectors.toList());
```

### 14.1. A `Stream`-Returning Helper Differs in Contract from a `List`-Returning One

```java
static Stream<Card> streamCards(...);
static List<Card> selectCards(...);
```

These signatures declare different lifecycles:

- `streamCards` constructs an **unevaluated pipeline**, running upon terminal consumption and usable only once.
- `selectCards` returns a **materialized List**, safely inspectable multiple times.

Naming a method `buildCards` while returning an unconsumed `Stream` misleads callers into assuming work has already happened. Match names and return types to **result lifecycle**.

### 14.2. Never Bury I/O Inside a Lazy Stream and Close Resources Early

```java
// Conceptual ANTI-EXAMPLE:
Stream<Row> loadRows() {
    ResultSet rs = openResultSet();
    return streamFromResultSet(rs);
}
```

If callers consume the `Stream` **after the connection/ResultSet closes**, the pipeline fails; forgetting to close leaks resources. Lazy I/O streams demand **explicit resource-ownership/close contracts** belonging inside dedicated imperative shells.

### 14.3. Side-Effecting Callbacks Break Substitutability

```java
Stream<Product> filtered = products.stream()
        .filter(p -> {
            auditPort.record(p.sku());
            return p.active();
        });
```

`auditPort` is a hypothetical I/O port. Nothing logs when declaring the Stream; terminal operations may short-circuit or optimize callbacks away. Never rely on lazy pipelines to guarantee **one audit event per product**.

### 14.4. A Stream Source Is Not Automatically an Immutable List

Even when `Product` is immutable, mutating a backing `products` collection mid-traversal yields inconsistent callbacks or `ConcurrentModificationException`. Relying on purity requires an appropriate **snapshot or ownership** guarantee.

## 15. Abstraction Cost: Small Functions, Lambdas, Intermediate Objects

Some engineers cram logic into one lambda to "avoid overhead"; others extract every line into helpers. Without measurements, both optimize blindly.

### 15.1. Small Functions Rarely Cause Notable Slowdowns

The JVM JIT aggressively inlines small methods and optimizes away many lambdas/temporary allocations depending on workload. Never claim "one more helper adds an expensive call" merely by reading source lines.

### 15.2. Intermediate Value Types Have Real Costs

`new StockFacts(product,value)` allocates an object semantically. Escape analysis may optimize some allocations away, yet **zero allocation is never guaranteed**. Across millions of items where `StockFacts` holds only one trivial integer, benchmark allocations and consider alternatives.

### 15.3. Recomputation Can Cost More Than Passing an Intermediate Object

If `calculateStockValueCents` later grows to compute taxes and currency conversion, running it twice in `filter` and `map` just to dodge an intermediate object **increases total work**. Weigh **computation cost** alongside object allocation.

### 15.4. Materializing Every Stage Is a Deliberate Trade-Off

```text
Single-pass Stream pipeline:
  Product -> filter -> StockFacts -> filter -> Card -> List

Two intermediate Lists:
  Product -> List<StockFacts>
          -> List<FilteredFacts>
          -> List<Card>
```

Intermediate lists aid debugging, checkpoints, retries, and reuse, at the cost of extra memory and passes. **Never materialize lists purely to give each stage a pretty variable** when the single pipeline already reads cleanly.

### 15.5. Optimization Starts from Identical Specifications

When benchmarking implementations, match:

- Filter predicates and exact boundary operators.
- Numeric widths and overflow contracts.
- Sort order and tie-breakers.
- Empty inputs, duplicate SKUs, and invalid payloads.
- Unmodifiable output contracts.
- Concurrency and side-effect guarantees.

Winning a benchmark by **dropping safety checks** is not a valid optimization.

### 15.6. Benchmark Properly on the JVM

One `System.nanoTime()` call proves nothing. Use warm-up iterations, multiple runs, and representative datasets (e.g. JMH), tracking GC, allocation rates, throughput, and latency. Never treat **pipeline line count** as a proxy for speed.

## 16. Debugging and Observability in Longer Pipelines

Multi-step pipelines can be harder to step through with breakpoints than loops:

```java
products.stream()
        .filter(this::isEligible)
        .map(this::derive)
        .filter(this::isValuable)
        .map(this::toCard)
        .collect(Collectors.toList());
```

### 16.1. Named Helpers Are Breakpoint Anchors

When `derive` is a named method, you can:

- Set a breakpoint at method entry.
- Inspect arguments directly in the debugger.
- Run direct unit tests on specific values.
- Isolate overflow or invariant checks.

That is a concrete engineering benefit of meaningful helpers, beyond aesthetics.

### 16.2. Temporary Debug Inspection Can Fit When Scoped Properly

During debugging, `peek` can help inspect items flowing sequentially. Remember **`peek` is not for production auditing**—optimizers or short-circuiting terminals can skip it. Remove temporary `peek` calls once diagnosed, or move observability to proper contracts.

### 16.3. Stage Unit Tests Beat Logging Every Element

When suspecting a boundary bug in `meetsMinimumValue`:

```java
StockFacts facts = StockFacts.fromProduct(
        new Product("P", "Sổ tay", true, 2, 1_500L));

boolean accepted = meetsMinimumValue(
        facts, new ListingPolicy(2, 3_000L));

// accepted == true right at the 3000 boundary.
```

This snippet references `CatalogCompositionDemo`'s nested classes; external test files must qualify outer class names or adjust visibility. Direct unit tests **isolate boundary logic** without needing to run the full pipeline.

### 16.4. When Are Loops Easier to Read and Debug?

When per-element logic has complex branching errors, intricate control state, or custom early exits, an explicit loop calling pure helpers can be clearer. Never shoehorn complex control flow into convoluted `flatMap`/`peek` chains merely to avoid the `for` keyword.

### 16.5. Splitting Stages Must Preserve Cardinality and Order

Never "temporarily" collect mid-pipeline into a `Set` or `Map` if duplicates or input order matter. Container choice changes **semantics**: `Set` deduplicates, keyed `Map` collapses/overwrites duplicates, while `List` preserves multiplicity and order.

## 17. Refactoring Pipelines Without Altering Behavior

Extracting lambdas into helpers is typically **structural**, whereas **reordering** or **adding/removing stages** can change outputs, call counts, exceptions, and side effects.

### 17.1. `filter` and `map` Do Not Commute Freely

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> a = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(Collectors.toList());
// [1, 4].

List<Integer> b = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(Collectors.toList());
// [3, 1, 4].
```

Both use the **exact same pure functions**, yet swapping stage order yields different lists. Purity alone never authorizes reordering pipeline stages.

### 17.2. `filter` and `limit` Do Not Commute Freely

```java
List<Integer> a = numbers.stream()
        .filter(x -> x > 0)
        .limit(1)
        .collect(Collectors.toList());
// [1].

List<Integer> b = numbers.stream()
        .limit(1)
        .filter(x -> x > 0)
        .collect(Collectors.toList());
// [] because the first item is -3.
```

One means "take the first positive number," while the other means "inspect only the first item and keep it if positive"—a stark business difference.

### 17.3. `sorted` and `limit` Define Contract Order

```java
List<Integer> topTwo = numbers.stream()
        .sorted(Comparator.reverseOrder())
        .limit(2)
        .collect(Collectors.toList());
// [4, 1].
```

Running `limit(2)` before `sorted` sorts only **the first two source items**: `[-3,1]` becomes `[1,-3]`, missing the true top two overall.

### 17.4. `map` Can Throw on Elements Intended to Be Filtered Out

Our example calculates stock value using `Math.multiplyExact`. Writing:

```java
products.stream()
        .map(StockFacts::fromProduct)
        .filter(f -> f.product().active())
```

throws `ArithmeticException` on **inactive** products. Filtering inactive items first protects **evaluation order** and the error contract, not just normal-case outputs.

### 17.5. `distinct` Can Drop Valid Domain Items

```java
products.stream()
        .distinct()
        .map(StockFacts::fromProduct)
```

`distinct` relies on `Product.equals`. If business rules preserve separate duplicate lines sharing an SKU, inserting `distinct` breaks multiplicity. Never "deduplicate as an optimization" without an explicit specification.

### 17.6. Fusing Mappers Changes Semantics When Effects Exist

For pure functions `f:A→B`, `g:B→C`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Yet if callbacks log or mutate external state, Stream optimizations, short-circuiting, parallelism, or special terminals can alter **call timing and count**. Keep callbacks stateless and non-interfering to use fusion laws safely.

### 17.7. Pre/Post-Refactor Verification Table

| What Must Hold | Example Check |
|---|---|
| Membership and multiplicity | Never insert `distinct` silently |
| Encounter order | Refactored `sorted` preserves comparator & tie-breakers |
| Boundary comparisons | `>=` vs. `>` |
| Error policy | `Math.multiplyExact` does not degrade to wrapping `*` |
| Error evaluation order | Filtered-out items never enter fallible calculations |
| Immutability | Mappers never mutate source `Product`s |
| I/O boundaries | Zero audit/DB calls hidden in `peek` |
| Output container type | Keep `List` unless `Set`/`Map` is specified |
| Lazy vs. eager timing | Preserve consumption timing expectations |
| Behavioral equivalence | Compare against independent oracles and properties |

## 18. Separating Stages and Isolating Side Effects

A real-world application flow often starts by **reading data** and ends by **persisting outcomes**:

```text
Repository (I/O)
      |
      v
List<Product> snapshot
      |
      v
selectCatalogCards(snapshot, policy)  <- pure core
      |
      v
List<Card> immutable
      |
      v
Publish / audit / HTTP response       <- imperative shell
```

### 18.1. Do Not Embed DB Lookups Inside Mappers for a "One-Shot" Pipeline

```java
// ANTI-EXAMPLE: callback querying DB per element.
products.stream()
        .map(p -> repository.loadCurrentPrice(p.sku()))
        .map(this::toCard)
        .collect(Collectors.toList());
```

`repository` and `toCard` are hypothetical components. This introduces N+1 requests, network latency, consistency drift, retries, exceptions, and thread-scheduling concerns. Stream syntax does not make it pure.

When reading current DB prices, the shell must decide:

- Fetch a **single versioned snapshot** for the whole batch or read per row?
- Batch-query to eliminate N+1 round trips?
- Does one row timeout fail the entire batch?
- If prices mutate mid-loop, is the batch still consistent?

Only then should the pure core compute over **settled snapshot facts**.

### 18.2. Helper Names Must Reflect Effect Boundaries

`calculateStockValueCents` promises pure computation; `loadStockValueFromDatabase` signals I/O. If `toCard` secretly sends emails, its name and signature deceive reviewers. Honest naming paired with separated I/O ports keeps designs reviewable.

### 18.3. `peek` and `forEach` Should Not Replace `collect`

```java
List<Card> out = new ArrayList<>();
products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .map(CatalogCompositionDemo::toCard)
        .forEach(out::add);
```

This mutates an external accumulator. While sequential execution might look okay in narrow cases:

- It loses clear expression of **collecting** results.
- It invites data races if switched to `parallelStream`.
- Parallel `forEach` drops encounter order guarantees.
- It leaks side effects outside the pipeline.

Prefer `collect(Collectors.toList())` when **returning a list**, wrapping output/elements cleanly when immutability is contracted.

### 18.4. "Pure Helpers" Can Still Throw Deterministic Domain Exceptions

`Math.multiplyExact` can throw on overflowing inputs without doing I/O or mutating state—making it a **deterministic partial computation** over `long`. Treat that through explicit **error contracts** rather than conflating every exception with business side effects.

When APIs prefer errors as values, model `Result<StockFacts,OverflowError>` while weighing the added boilerplate.

## 19. Split Helpers Along Axes of Change, Not Line Counts

Suppose requirements evolve:

> Instead of total `stock`, use **available stock** = stock − reserved. List products when available stock meets threshold, and base stock value on available stock.

If earlier code scattered inline expressions:

```java
.filter(p -> p.stock() >= policy.minStock())
.map(p -> new Card(
        p.sku(), p.name().trim(),
        Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents())))
```

you must hunt down **both condition and calculation**, risking stale `stock` usage in one spot.

### 19.1. A Meaningful Facts Model Keeps Changes Consistent

```text
ProductSnapshot:
   sku, name, stock, reserved, unitPrice

StockFacts:
   availableStock = stock - reserved
   availableValue = availableStock * unitPrice
```

A `deriveAvailableStockFacts(product)` helper enforces:

- `reserved >= 0`.
- `reserved <= stock` (or raises a validation error).
- Proper numeric width for subtraction and multiplication.
- Threshold predicates and card mappers consume **the exact same `availableStock`**, preventing mismatched formulas.

### 19.2. Rename When Meaning Changes

When `calculateStockValueCents` switches to **available stock**, the old name turns ambiguous. Update to `calculateAvailableStockValueCents` or clarify fields on `StockFacts`. Never cling to outdated names after contracts shift.

### 19.3. Avoid Premature "Defensive" Abstractions

Building `InventoryAvailabilityStrategyFactoryProvider` just to wrap `stock - reserved` costs far more complexity than it saves. Extract helpers and types for **actual current requirements**, adding polymorphism only when real variants justify it. Speculative abstractions produce empty interfaces, bloated adapters, and fragmented logic.

### 19.4. Another Shift: Currencies and Rounding Rules

If `unitPriceCents` evolves into `Money(currency,amount)` requiring exchange rates, `calculateStockValueCents` must explicitly take currency/conversion snapshots. High-level `selectCatalogCards` keeps its role, while **intermediate signatures** surface `Currency`/`RateSnapshot` explicitly instead of calling live FX APIs inside mappers.

## 20. Code Review: Which of the Three Versions Is Easiest to Maintain?

Apply these questions to Section 9's three variants:

### 20.1. For the Loop

- Do `continue` branches match exact **evaluation order**?
- Is the accumulator created fresh per call?
- Does it avoid mutating `source` or touching shared mutable state?
- Are boundary-equality items tested?
- Should complex arithmetic or conditions extract into pure helpers?

### 20.2. For the Inline Pipeline

- Must any lambda be re-read multiple times to unpack?
- Is the same derived value computed in two places?
- Are side effects or mutable captures hiding inside lambdas?
- Do cheap filters precede expensive or overflow-prone derivations?
- Does sorting enforce business comparators and tie-breakers?

### 20.3. For the Balanced Pipeline

- Do helper names reflect **business rules** rather than repeating API names?
- Do intermediate types carry real domain meaning instead of empty wrappers?
- Must readers jump across too many files for one short rule?
- Is each helper cohesive, clearly typed, and unit-testable?
- Is abstraction depth shallow enough to trace source-to-output cleanly?

### 20.4. Adapt to Team Context

If a team favors explicit loops and algorithms involve intricate branching, loops paired with pure helpers shine. If workflows center on data filtering/mapping and the team reads Streams fluently, balanced pipelines communicate crisply. For two tiny steps, inline lambdas stay cleanest.

Shared invariants remain constant: **accurate contracts, testability, explicit side-effect boundaries, and zero hidden dependencies**.

### 20.5. A Qualitative Review Rubric

| Criterion | Review Question |
|---|---|
| Naming | Does a step's name state its intent without opening the body? |
| Cohesion | Does each helper own one meaningful rule? |
| Coupling | Is the helper free of repositories, UI, and caches? |
| Type boundaries | Do steps pass clean domain objects/snapshots? |
| Readable span | Can the flow fit in working memory without mental strain? |
| Testability | Can arithmetic limits and boundary rules be unit-tested standalone? |
| Edge cases | Are empty inputs, overflow, duplicates, ties, and failures covered? |
| Side effects | Are I/O and logging confined to the shell rather than mappers? |
| Performance | Are optimization claims backed by measurements if needed? |

Do not enforce rigid "10/10" scores forcing identical structure everywhere. Use this rubric to **justify design trade-offs**, not as a mechanical checklist.

## 21. Common Anti-Patterns

### 21.1. Overstuffed One-Line Pipeline

```java
list.stream().filter(x -> x.ok() && x.a() > 3 && !x.b())
    .map(x -> new Result(x.id(), expensive(x), normalize(x)))
    .sorted((a,b) -> complexCompare(a,b))
    .collect(Collectors.toList());
```

When `expensive` and `normalize` carry subtle errors, units, or edge branches, readers miss them. Fix: extract names for **meaningful rules**, not trivial getters.

### 21.2. A Helper Wrapping Every Standard Library Call

```java
openStream(list);
applyMap(stream);
applyFilter(stream);
performCollect(stream);
```

Fix: delete pure boilerplate wrappers lacking distinct contracts; reserve helpers for domain boundaries.

### 21.3. Innocent-Looking Names Hiding I/O

```java
static boolean isEligible(Product p) {
    return remoteApi.currentStock(p.sku()) >= 2;
}
```

`isEligible` sounds like a pure predicate while masking network calls. If live stock is required, perform I/O in the shell, enforce snapshot consistency, and pass `StockSnapshot`/`Policy` into a pure predicate.

### 21.4. Mutating State to Bridge Adjacent Stages

```java
AtomicLong computed = new AtomicLong();

products.stream()
        .filter(p -> {
            computed.set(calculateStockValueCents(p));
            return computed.get() >= policy.minValueCents();
        })
        .map(p -> new Card(
                p.sku(), p.name().trim(), computed.get()));
```

This is an **anti-example**. A single shared `computed` field breaks per-item association. Even sequentially, it depends on execution order; under parallelism or pipeline fusion, items read **another item's computed value**. Use `StockFacts` to **carry derived state alongside each item**.

### 21.5. Mutating Inputs Inside `map`

```java
.map(p -> {
    p.setName(p.name().trim());
    return p;
})
```

If `Product` is mutable, this corrupts caller state and breaks repeatability. Fix: return **fresh value objects**, keeping sources untouched.

### 21.6. Abusing `Optional` to Erase Errors

```java
Optional<Card> maybeCard = ...;
```

`Optional` suits valid presence/absence; `empty` cannot explain **invalid SKU**, **negative price**, **timeout**, or **ineligibility**. Use typed `Result`/`Decision` branches when reasons matter.

### 21.7. Materializing Lists Between Every Stage Without Reason

```java
List<Product> active = products.stream()
        .filter(Product::active)
        .collect(Collectors.toList());
List<Product> stocked = active.stream()
        .filter(p -> p.stock() >= policy.minStock())
        .collect(Collectors.toList());
```

Splitting helps only when checkpoints need independent inspection, reuse, or error boundaries—not merely to cap pipeline line counts. Split stages **intentionally**.

### 21.8. Reaching for `parallelStream` to "Simplify"

`parallelStream` adds scheduling complexity without simplifying logic. Stateful callbacks or non-associative reductions produce subtle bugs. Parallelize only when **semantically valid** and **benchmark-justified**.

## 22. Guided Practice: Refactoring an Unreadable Pipeline

Suppose you inherit legacy catalog code:

```java
List<Card> cards = products.stream()
        .filter(p -> p.active() && p.stock() >= minStock)
        .filter(p -> p.stock() * p.unitPriceCents() >= minValue)
        .map(p -> new Card(
                p.sku(), p.name().trim(),
                p.stock() * p.unitPriceCents()))
        .sorted((a, b) -> (int) (
                b.stockValueCents() - a.stockValueCents()))
        .collect(Collectors.toList());
```

This is an **anti-example** needing refactoring, not recommended code. Problems include:

- Multiplication can **overflow** silently; narrower numeric types risk early wraparound.
- Multiplication executes **twice** per retained item.
- Comparator subtracts `long`s and casts to `int`, causing **overflow and broken ordering**.
- Raw `minStock`/`minValue` lack typed constraints and explicit units.
- Inline mapping logic is hard to unit-test in isolation.
- Output mutability is uncontracted.
- No boundary checks cover inactive overflowing items, exact thresholds, or SKU ties.

Refactor step by step, **without rushing into heavy abstractions**.

### 22.1. Step A — Rewrite the Business Contract

State it clearly in plain words:

> Consider only active products meeting minimum stock. Compute stock value using overflow-checked multiplication, retain items greater than or equal to the minimum value threshold, build cards with SKU and trimmed name, sort descending by stock value with ascending SKU tie-breaking, and return a fresh list callers cannot modify through the API.

**Checkpoint:** does the statement clarify `>=`, filtering before multiplying, and the tie-breaker?

### 22.2. Step B — Name Parameters and Policies

Replace loose `minStock` and `minValue` primitives with:

```java
final class ListingPolicy {
    final int minStock;
    final long minValueCents;
    // Validating constructor and getters.
}
```

Section 9 demonstrates the full implementation. When policies originate from config/DB, snapshot them **before invoking the core** instead of reading live state inside lambdas.

### 22.3. Step C — Extract Exactly the Meaningful Helpers

```java
static boolean eligibleByStatusAndStock(
        Product product, ListingPolicy policy);

static StockFacts deriveStockFacts(Product product);

static boolean meetsMinimumValue(
        StockFacts facts, ListingPolicy policy);

static Card toCard(StockFacts facts);
```

These **signatures** capture clean roles:

- `eligible...`: **input selection rule**.
- `derive...`: **computation enforcing overflow policy**.
- `meets...`: **threshold rule on derived facts**.
- `toCard`: **output value construction**.

Skip trivial helpers like `getSku`, `getStock`, or `runMap` that introduce no business meaning.

### 22.4. Step D — Write the Readable Pipeline

```java
List<Card> cards = products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .filter(f -> meetsMinimumValue(f, policy))
        .map(CatalogCompositionDemo::toCard)
        .sorted(CARD_ORDER)
        .collect(Collectors.toList());
```

Six clear stages, each carrying one clear responsibility—no need for six `Stream`-returning methods just to shrink line count.

### 22.5. Step E — Test Against an Independent Oracle

Never test `selectBalanced` against its own output. Using Section 9's sample dataset, compute the expected result manually:

```text
[
  Card(PR-04, "Túi vải", 19500),
  Card(PR-01, "Sổ tay", 4800),
  Card(PR-06, "Hộp giấy", 4800)
]
```

Assert **values, count, and order**. Checking `size()==3` alone misses ordering and calculation bugs.

### 22.6. Step F — Add Boundary Tests

| Case | Expectation |
|---|---|
| Empty input | Empty list |
| Inactive product | Excluded |
| `stock = minStock − 1` | Excluded before computing stock value |
| `stock = minStock` | Kept unless failing later checks |
| `value = minValueCents − 1` | Excluded |
| `value = minValueCents` | Kept when earlier checks pass |
| Tied stock values | Ordered ascending by SKU |
| Duplicate SKUs in source | Preserved rather than silently deduplicated |
| Inactive + overflowing multiplication | Skipped without multiplying |
| Active & stocked + overflowing multiplication | Fails loudly per contract |
| Source list mutated after call | Earlier output remains unaffected |
| Re-invoked on identical immutable inputs | Value-equal output |

### 22.7. Step G — Audit Post-Refactor Readability

Check:

- Can a reader understand the data flow without opening helper bodies?
- Does any helper merely wrap a plain getter?
- Is there one clear place to edit if `minValueCents` or the stock formula changes?
- Did any side effect sneak into a lambda to save lines?
- Are there any pointless intermediate lists?
- Would a loop fit better if branching complexity grows?

**Passing criteria:** clearly named pipeline, contract-enforcing tests, and every helper justified by domain semantics.

## 23. Testing Composition and Design Assumptions

Unit-testing isolated helpers is not enough; test **composition itself**, since bugs often hide in **stage order** or **intermediate types**.

### 23.1. Testing `Function` Associativity

```java
Function<Integer, Integer> f = x -> x + 2;
Function<Integer, Integer> g = x -> x * 3;
Function<Integer, String> h = x -> Integer.toString(x);

int x = 5;
String left = f.andThen(g).andThen(h).apply(x);
String right = f.andThen(g.andThen(h)).apply(x);

if (!left.equals(right)) {
    throw new AssertionError("Associative composition");
}
```

This tests the law over small pure functions; it does not prove arbitrary user callbacks are pure or exception-free. Test key domains and audit external state separately in production code.

### 23.2. Testing Identity

```java
Function<Integer, Integer> square = x -> x * x;
Function<Integer, Integer> identity = Function.identity();

int value = 7;
int a = identity.andThen(square).apply(value);
int b = square.andThen(identity).apply(value);
int expected = square.apply(value);

if (a != expected || b != expected) {
    throw new AssertionError("Composition identity");
}
```

Within small inputs, `square` avoids overflow; for larger inputs, respect `int` overflow semantics when expressing identity tests.

### 23.3. Testing Filter/Transform Order

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> afterFilter = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(Collectors.toList());

if (!afterFilter.equals(Arrays.asList(1, 4))) {
    throw new AssertionError("Filter-before-map order");
}
```

If someone accidentally swaps to `map(Math::abs).filter(x -> x > 0)`, this test catches the semantic change immediately.

### 23.4. Testing Value Repeatability

```java
List<Card> first =
        CatalogCompositionDemo.selectBalanced(products, policy);
List<Card> second =
        CatalogCompositionDemo.selectBalanced(products, policy);

if (!first.equals(second)) {
    throw new AssertionError("Deterministic result");
}
```

This relies on immutable `products`/`policy` and value-based `Card.equals`, without requiring identical list references.

### 23.5. Testing Input Non-Mutation

Immutable value objects block field mutations structurally. With mutable legacy classes, snapshot **field values** before and after running the pipeline rather than checking only list references.

### 23.6. Property-Style Checks

For `selectCatalogCards` over non-overflowing domains, useful invariants include:

- **No status/stock violations** appear in output.
- **Every `Card`** traces to a retained source item with exact computed stock value.
- **Output count** never exceeds input count.
- **Order** is non-increasing in `stockValue` with ascending SKU tie-breaking.
- **Appending an inactive item** leaves output unchanged (assuming purity and preserved order of existing items).
- **Raising `minValueCents`** never introduces a previously excluded `Card`.
- **Mutating the source list afterward** does not alter returned lists.

Where overflow is possible, state clearly whether properties restrict to **non-overflowing domains** or assert **exact overflow exceptions**.

### 23.7. Why Not Flip on `parallelStream` Automatically?

`parallelStream` alters callback schedules and mandates stateless, non-interfering callbacks. Even when `sorted` + ordered collectors preserve output order, **arithmetic, comparator, and purity guarantees** must be verified first—one matching parallel run proves nothing across arbitrary schedules.

### 23.8. Boundary Failure Tests at Two Levels

Unit tests on `StockFacts.fromProduct` verify overflow detection directly, while full-pipeline tests verify **evaluation order** skips inactive items before multiplication. Both levels reinforce each other.

## 24. Decision Checklist for Granularity

Before extracting a method, ask:

1. **Concept:** Does the helper name a clear business term?
2. **Contract:** Does it encapsulate an input/output/exception policy worth testing?
3. **Axis of change:** Could requirements alter this helper independently of other stages?
4. **Reuse:** Do other callers need **identical domain meaning**, not just matching syntax?
5. **Abstraction level:** Does extraction keep the caller at a consistent conceptual level?
6. **Depth:** Will readers hop across excessive layers for a trivial comparison?
7. **Naming:** Can you give it a concrete name rather than `process`, `transform`, or `check`?
8. **Purity:** Does it depend solely on explicit inputs, avoiding hidden configs/clocks/repos?
9. **Intermediate types:** Are stages recomputing data or passing state via shared mutable fields?
10. **Lifecycle:** If returning a `Stream`, do callers understand laziness and single-use consumption?
11. **Errors:** Are failures silently erased via `null` or `empty`?
12. **Ordering:** Could splitting/merging shift short-circuiting, exceptions, sorting, or limits?
13. **Testing:** Can boundary tests run standalone while end-to-end tests verify wiring?
14. **Performance:** Are intermediate allocations justified and benchmarked if on a hot path?
15. **Team fit:** Does the abstraction clarify things for the next reader, or merely indulge personal style?

### 24.1. Good Decisions Have Concise Explanations

For example:

> "We extracted `StockFacts.fromProduct` because stock value feeds both the threshold filter and card mapper, multiplication carries an overflow contract, and both stages must share the exact same number."

That is a **semantic justification**—unlike "split so every method stays under five lines."

### 24.2. When to Keep a Long Pipeline Intact

An 8–10 stage pipeline remains readable when:

- Each stage has a **clear role and type**.
- No nested unreadable lambdas lurk inside.
- Zero side effects sit in the core.
- Stage order mirrors business steps.
- Reviewers can read top-to-bottom without hopping across files.

Length is a **prompt to inspect**, not an automatic mandate to split.

### 24.3. When to Split Even a Three-Stage Pipeline

A tiny 3-stage pipeline still merits splitting when:

- One stage performs I/O.
- One stage handles rich error paths.
- One stage encodes subtle rounding or overflow rules.
- Business logic needs independent testing and reuse.
- One stage shifts intermediate data semantics without updating types.

Brevity never proves single responsibility.

### 24.4. Quick Team Review Workflow

```text
1. Read requirements; write expected outputs and edge cases.
2. Read the pipeline top to bottom, noting types per stage.
3. Highlight steps with business names or failure policies.
4. Extract helpers at semantic seams; drop pure technical boilerplate.
5. Verify order, overflow, duplicates, and output contracts.
6. Compare against reference oracle and tests.
7. Benchmark only when performance genuinely requires it.
```

This shifts code reviews from subjective "style preferences" toward **contracts and change cost**.

## 25. Self-Check Exercises

These questions connect **function composition** with **decomposition, naming, and pipeline design**. Try answering before expanding the solutions.

**Q1.** Is a three-line pipeline always easier to understand than a ten-line pipeline? Name two criteria besides line count.

**Q2.** Among `check`, `testStock`, and `hasEnoughStock`, which best communicates a business condition? When is `eligibleForListing` even better?

**Q3.** Given `f(x)=x+3` and `g(x)=x×2`, compute `f.andThen(g).apply(4)` and `g.andThen(f).apply(4)`. Are they equal?

**Q4.** Contrast `f.andThen(g)` with `g.compose(f)` in Java 8.

**Q5.** What is composition associativity, and why does purity make applying it safe?

**Q6.** Can `Function<A,B>` and `Function<C,D>` always compose directly? What must hold for intermediate types?

**Q7.** When is keeping `x -> x * 2` inline inside a pipeline better than extracting `multiplyByTwo`?

**Q8.** A `getSku(p)` helper only returns `p.sku()` and is called once. Why can extracting it hurt readability?

**Q9.** Why does `calculateStockValueCents` using `Math.multiplyExact` deserve a name more than a wrapper around `String.trim`?

**Q10.** Describe in plain prose the pipeline `filter(status/stock) → map(StockFacts) → filter(minValue) → map(Card) → sorted → collect`.

**Q11.** Why filter inactive products *before* `Math.multiplyExact`? Which error scenario changes if swapped?

**Q12.** Why is computing `stock × unitPrice` in both `filter` and `map` poor design even when multiplication is pure?

**Q13.** What problem does `StockFacts` solve? Should every `+ 1` step introduce a dedicated intermediate type?

**Q14.** Compare `products.stream().filter(...).map(...).collect(toList())` with splitting into three materialized lists `filtered`, `mapped`, `result`. When does mid-pipeline materialization pay off?

**Q15.** A pipeline runs `filter(x > 0).map(abs)` on `[-3,1,4]`. How does output change if rewritten as `map(abs).filter(x > 0)`?

**Q16.** On `[-3,1,4]`, how does `filter(x>0).limit(1)` differ from `limit(1).filter(x>0)`?

**Q17.** Why is `sorted(desc).limit(2)` not equivalent to `limit(2).sorted(desc)` when selecting the overall top 2?

**Q18.** If `distinct()` is added before collecting to shorten downstream logic, which contracts might change?

**Q19.** A product has `stock=minStock` and `stockValue=minValue`. Under Section 9's contract, is it retained?

**Q20.** Given PR-01 = 4,800 cents, PR-04 = 19,500 cents, and PR-06 = 4,800 cents, write the exact output card order under the lesson's comparator.

**Q21.** Why can `(int)(b.value-a.value)` break as a comparator? What should replace it?

**Q22.** An inactive `Product` has `stock=Integer.MAX_VALUE` and `unitPriceCents=Long.MAX_VALUE`. Should Section 9's balanced pipeline throw an overflow error for it?

**Q23.** An active, sufficiently stocked `Product` overflows on multiplication. Under the contract, should the pipeline emit a negative amount, drop it, or throw?

**Q24.** Why doesn't `Collections.unmodifiableList` guarantee deep immutability? What keeps outputs stable in the immutable `Card` example?

**Q25.** Someone stores `AtomicLong lastValue` inside `filter` so `map` can read the product again. What fails if executed on a parallel Stream?

**Q26.** Why can't `peek(auditPort::record)` guarantee auditing every element?

**Q27.** A helper named `isEligible` queries a database for live stock. How does this affect pure-core assumptions and performance?

**Q28.** Does `Optional.empty()` suffice to represent "ineligible product," "invalid SKU," and "database timeout"? What fits better?

**Q29.** If validation must collect **all** errors rather than stopping at the first, can fail-fast `Result.flatMap` handle that out of the box?

**Q30.** How does a `Stream<Card>`-returning helper differ from a `List<Card>`-returning helper in execution timing and reuse?

**Q31.** If a team wants to split `selectCatalogCards` into five helpers each returning intermediate Lists, what costs and benefits should they weigh?

**Q32.** A pipeline using pure callbacks is refactored to `parallelStream`. Can we assume better speed and identical ordering laws without checking?

**Q33.** Under the new requirement "available stock = stock − reserved," why do `StockFacts` and business-named helpers pay off?

**Q34.** Should we introduce `InventoryAvailabilityStrategyFactory` solely for one formula `stock-reserved`? What guides that decision?

**Q35.** Storing results in `Map<Sku,Card>` instead of `List<Card>`: what changes when two source lines share an SKU?

**Q36.** Why isn't asserting `output.size()` enough to verify sorting pipelines?

**Q37.** State the invariant "adding an inactive product leaves output unchanged" along with its required preconditions.

**Q38.** Two calls to a pure core function with identical immutable inputs return two distinct List instances that compare equal via `List.equals`. Does that violate purity?

**Q39.** A refactor replaces named lambdas with one massive `processEverything` method. Does it improve reviewability? State at least three review criteria.

**Q40.** Propose a concise 3–5 sentence team rule for choosing among **loops**, **inline pipelines**, and **named-helper pipelines** during code review.

<details>
<summary>Suggested Answers and Explanations</summary>

1. No. Evaluate **lambda logic density**, **naming**, **intermediate types**, **side effects**, testability, and helper jump depth; a ten-line pipeline can be effortlessly clear.
2. `hasEnoughStock` states the specific check cleanly. `eligibleForListing` fits when combining checks into a **stable domain decision**; names must match what is truly checked.
3. `f.andThen(g)(4)=g(f(4))=(4+3)×2=14`. `g.andThen(f)(4)=f(g(4))=4×2+3=11`. Unequal: composition is non-commutative.
4. `f.andThen(g)` applies `f` then `g`. `g.compose(f)` also applies `f` then `g`, matching input/output types.
5. `h∘(g∘f)=(h∘g)∘f`. Purity guarantees no side effects or hidden state make regrouping outcomes unpredictable.
6. No. The first function's output type must match the next function's input type (`B` must match `C` appropriately to compose directly).
7. When a one-liner is immediately clear, has no dedicated error policy, isn't reused, and gains no clearer domain name; extracting adds needless navigation.
8. It adds no **meaning or invariant**, forcing readers to open a helper only to find a plain getter. Only extract if canonicalization or policy rules live there.
9. It encodes **currency/unit semantics** and an **overflow policy**, needing boundary tests and potential reuse. `String::trim` already describes itself clearly without extra domain rules.
10. Filter status and stock first; compute stock value facts; enforce minimum value; build display cards; sort; collect output list.
11. Inactive items must be skipped without calculating. Multiplying earlier risks throwing `ArithmeticException` on discarded items, breaking the error contract.
12. Repeats computation for every surviving item, wasting CPU or risking inconsistency if impure. `StockFacts` computes once and reuses.
13. It threads `Product` and derived `stockValueCents` across stages needing both; avoid wrapping trivial `+ 1` arithmetic without domain meaning.
14. Single-pass pipelines avoid intermediate Lists. Materializing helps when needing checkpoints, multi-consumer reuse, error isolation, debugging, or distinct lifecycles—trading memory and passes.
15. Filter-then-abs yields `[1,4]`; abs-then-filter yields `[3,1,4]`. Even pure functions cannot be swapped without semantic proof.
16. Filter-then-limit yields `[1]`; limit-then-filter yields `[]`. Finding the first positive item differs from checking only the first item.
17. Sorting full source then limiting picks the true top 2. Limiting upfront picks the first two elements regardless of rank and sorts only those two.
18. `distinct` drops equal elements per `equals/hashCode`, changing multiplicity and potentially parallel encounter order; it is never a neutral cleanup.
19. Retained when active and other checks pass, since both thresholds use `>=` (`stock>=minStock`, `value>=minValue`).
20. `[PR-04 (19500), PR-01 (4800), PR-06 (4800)]`. On ties, `PR-01` precedes `PR-06`.
21. Subtraction can overflow `long`, and casting to `int` corrupts magnitude/sign and comparator consistency. Use `Comparator.comparingLong(...).reversed().thenComparing(...)` or `Long.compare` with explicit tie-breaking.
22. No. Status/stock filtering runs before derivation, skipping the inactive item before `Math.multiplyExact`.
23. Throws `ArithmeticException` per `Math.multiplyExact`; never silently wraps negative or drops eligible products silently.
24. The wrapper neither freezes mutable elements nor snapshots a shared backing list unless copied. Here, fresh List + immutable `Card` + no external mutable aliases keep outputs stable.
25. `AtomicLong` makes updates atomic per variable, not per Product; concurrent threads overwrite each other's item values. Use `StockFacts` attached to each item.
26. Lazy Streams, short-circuiting, optimizations, and parallel execution can skip or reorder callbacks, while I/O retries need dedicated audit protocols. `peek` never guarantees exactly-once business effects.
27. `isEligible` becomes impure via live DB state and I/O exceptions, risking N+1 queries, timeouts, and inconsistent snapshots; batch-fetch snapshots in the shell first.
28. No. Ineligibility, invalid input, and infra failures mean different things; model them with validation errors, `Rejected` reasons, `Result/Either`, or boundary exceptions.
29. Not out of the box. Monadic `Result.flatMap` short-circuits fail-fast; collecting independent errors requires an **accumulating** validation strategy.
30. `Stream` is lazy and single-use, letting callers choose terminal timing; `List` is materialized and safely traversed repeatedly per its mutability contract.
31. Weigh checkpoint clarity, testing, and reuse against extra allocations, extra traversals, mutable leak risks, and navigation overhead; split only at semantic boundaries.
32. No. Parallelism adds overhead and alters scheduling; verify stateless non-interference, ordered collectors/comparators, stable sources, and real benchmarks.
33. `StockFacts` defines `availableStock` and `availableValue` once so threshold checks and card building agree on the **exact derived values**, while helper names update cleanly.
34. Not automatically. Introduce strategy abstractions when real variants, independent deployment, or module seams demand them; a pure named helper often suffices upfront.
35. Keyed `Map` keeps one entry per SKU—dropping, overwriting, or requiring merges—whereas `List` retains multiplicity. Define duplicate/merge policies before changing containers.
36. Matching size still hides wrong ordering, swapped items, bad computed amounts, or broken tie-breakers. Assert exact expected Lists by value and order.
37. Given `inactive(x)`, adding `x` preserves output provided policies/existing items stay unchanged, callbacks are pure, status filtering precedes multiplication on `x`, and relative order of prior items stays intact.
38. No. Purity governs value outputs and absence of observable side effects, not object identity or memoization. Distinct Lists equal under `List.equals` satisfy purity.
39. Not automatically. Check **naming clarity**, separation/testability of rules, explicit side-effect isolation, cohesion, and ease of change. One giant name hides complexity rather than clarifying it.
40. Sample rule: "Keep lambdas inline when a short expression reads cleanly at a glance. Extract helpers where business rules, error policies, or reusable derivations merit naming and focused tests. Structure pipelines by clear types and semantic stages without materializing intermediate lists solely for style. Pick an explicit loop over pure helpers whenever complex branching hurts Stream readability."

</details>

## 26. Key Takeaways

- **Never optimize for line count.** Brief code can pack dense unreadable logic; longer code can read effortlessly when every step expresses clear intent.
- **Function names must communicate rules and outcomes.** `eligibleForListing`, `calculateStockValueCents`, `toCard`, and `selectCatalogCards` inform readers far better than `check`, `convert`, and `process`.
- **Extract helpers at semantic boundaries** holding invariants, failure policies, units, or distinct responsibilities—never wrap every getter or Stream call solely to inflate helper counts.
- **Composition connects matching types**, not arbitrary permutations. `andThen`, `compose`, `filter`, `map`, `limit`, and `sorted` obey strict ordering contracts.
- **Intermediate types clarify data flow.** `StockFacts` carries derived values forward instead of recomputing or passing shared mutable state across stages.
- **Longer pipelines are fine when clear.** Materialize stages into Lists only for genuine testing, reuse, or lifecycle reasons rather than wasting allocations.
- **Purity makes composition safe to reason about.** Callbacks free of hidden configs/clocks/DB reads and input mutations compose, reuse, and test cleanly.
- **Never bury errors or I/O for pipeline aesthetics.** Validation failures, overflow, nulls, audits, and persistence demand explicit boundary contracts.
- **Verify refactorings by full behavior**—values, multiplicity, ordering, tie-breakers, thresholds, overflow, and immutability—not line counts or single-run timings.
- **Loops do not contradict FP.** A loop accumulating locally from pure helpers can outperform forced pipelines in both clarity and reliability.

Good design does not chase "smallest possible functions" or "shortest possible pipelines." Its aim is helping readers see the **exact business decisions**, trace the **data transformation path**, spot **conditions and side effects that govern outcomes**, and verify each part without holding the entire program in their head at once.
