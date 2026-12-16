# Sum Types for Representing Mutually Exclusive Choices

A business workflow often has multiple outcomes that **cannot occur at the same time in a single execution**. For example, a checkout preview request might be:

- **Ready**: the data is valid and can proceed to the ordering step.
- **Rejected**: the data or a business rule is not satisfied.
- **Needs review**: the data is valid, but requires a risk assessment step.

These are not three independent boolean attributes. They are **three mutually exclusive alternatives**: at any point in time, the result value belongs to **exactly one** case.

An error-prone model looks like this:

```java
final class CheckoutStatus {
    boolean ready;
    boolean rejected;
    boolean needsReview;

    Quote quote;
    String reason;
}
```

It allows `ready=true` **and** `rejected=true`, or all three to be `false`; even `ready=true` with `quote=null`. Meaningless states appear simply because the data type permits them.

A **sum type** (also called a *tagged union* or *variant type* in some languages) expresses this directly:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

The `|` symbol means **"one of these alternatives"**, not a bitwise/logical OR among three flags that can be turned on simultaneously. If the model and construction mechanism are tightly designed, a valid `CheckoutDecision` contains **a payload suited specifically to the selected branch**.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. The overall goal is to understand functional programming thinking at the language-modeling level: pure functions, immutable data, higher-order functions, composition, and reasoning about side effects. Sum types are the foundation for expressing typed data branches such as `Option`, `Either`, `Result`, workflow states, commands, and events; they compose naturally with `map`, `flatMap`, pattern matching, and pure business rules.

**Version used:** the main hands-on program uses **Java 8+**, requiring no third-party libraries. Java 8 does not have `sealed class`, `record`, or pattern matching in `switch`, so the standalone runnable example uses a base class with closed construction scope and a **Visitor**. A separate `sealed` example uses Java 17+, and full `switch` pattern matching uses Java 21+. Other short snippets are explicitly marked as pseudocode or require a context with illustrative types.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a **sum type** from a **product type**.
2. Read the expression `T = A | B | C` as a set of **mutually exclusive choice branches**.
3. Explain addition and multiplication of cases for finite data types.
4. Recognize designs using multiple boolean/nullable fields that create **meaningless states**.
5. Design a sum type with **tags/variants and dedicated payloads per variant**.
6. Distinguish payload-less `enum`s from sum types with differently typed payloads.
7. Implement a Java 8 sum type using a hierarchy + Visitor to handle all branches exhaustively.
8. Place invariants inside constructors/factories and keep value objects immutable.
9. State the limitations of Java 8 compared to Java 17 `sealed` and Java 21 pattern `switch`.
10. Recognize `Option<T>`, `Either<E,T>`, and `Result<T,E>` as special cases of sum-type thinking.
11. Write pure functions that accept a sum type and dispatch **by branch**, rather than relying on `null` or cross-cutting flags.
12. Model business state transitions and structured errors using sum types.
13. Check **branch exhaustiveness** and detect forgotten branches when extending a system.
14. Recognize limitations imposed by serialization, versioning, Java generics, and external environments.
15. Weigh readability, type-level complexity, performance, and I/O boundaries before choosing an abstraction.

## 1. Two Ways to Combine Data Types: "And" and "Or"

In algebraic data types (ADT), the two fundamental composition operations are:

- **Product type**: a value consisting of **components that coexist together**. Written `A × B`.
- **Sum type**: a value that is **one of the alternative options**. Written `A + B`.

Example of a product type:

```text
Point = Double × Double

A Point consists of:
  x: Double
  y: Double
```

Java:

```java
final class Point {
    final double x;
    final double y;

    Point(double x, double y) {
        this.x = x;
        this.y = y;
    }
}
```

A `Point` has **both** `x` and `y`; there is no question of "either x or y".

Example of a sum type:

```text
SearchOutcome
  = Found(Document)
  | NotFound(Query)
  | Failed(SearchError)
```

Here there is only **one** result branch for each search call. The `Found` branch carries a `Document`, the `NotFound` branch carries `Query` data, and the `Failed` branch carries an error. The branches **do not share the same payload**.

### Why the names "sum" and "product"?

For finite types, the number of possible values is calculated as:

\[
|A \times B| = |A| \times |B|
\]

\[
|A + B| = |A| + |B|
\]

That is, "and" creates **combinations**; "or" creates **alternatives**. This is the algebraic meaning of the names, not advice to apply arithmetic addition to product data.

## 2. Counting Helps Uncover Unwanted States

Suppose:

```text
Boolean = False | True
```

If `Boolean` has 2 values, three independent booleans have:

\[
2 \times 2 \times 2 = 8
\]

combinations.

A business state requiring only three cases:

```text
Ready | Rejected | NeedsReview
```

has **3** choices, not 8. The 5-combination discrepancy is a sign that the `boolean ready, rejected, needsReview` design has introduced meaningless states.

| ready | rejected | needsReview | Meaning |
| --- | --- | --- | --- |
| true | false | false | Ready |
| false | true | false | Rejected |
| false | false | true | Needs review |
| false | false | false | Undefined |
| true | true | false | Contradiction |
| true | false | true | Contradiction |
| false | true | true | Contradiction |
| true | true | true | Contradiction |

A sum type with three branches directly represents the **three valid rows**, eliminating the need to run a `validateFlags()` function everywhere.

**Note:** simply replacing three flags with an `enum` is sufficient if no distinct payloads are needed. If each case requires its own data, you need a **sum of products** model, not just an `enum`.

## 3. Adding Case Counts When Each Branch Has a Payload

If `Result<A,E>` is described as:

```text
Result<A,E> = Ok(A) | Err(E)
```

and suppose `A` has 4 values and `E` has 3 values, then the number of tagged values of `Result` is:

\[
|Result<A,E>| = |A| + |E| = 4 + 3 = 7
\]

Because `Ok(x)` and `Err(x)` are **two distinct branches**, even if their payload contents look identical, the two values still differ by their **branch tag**.

A branch containing multiple fields is a **product type** inside a sum:

```text
OrderEvent
  = Created(orderId: Id, at: Time)
  | Paid(orderId: Id, paymentId: Id, at: Time)
  | Cancelled(orderId: Id, reason: Reason)
```

The number of cases, if the components are finite, is:

\[
|OrderEvent| =
|Id|\cdot|Time|
+ |Id|\cdot|Id|\cdot|Time|
+ |Id|\cdot|Reason|
\]

This is a **sum of products**, which is the origin of the term "algebraic data type".

### Do not apply counting naively to infinite data

In an abstract model, `String` can have a very large or infinite number of values depending on the specification. We do not need an exact count to understand sum/product structure. Cardinality formulas help reason about the **shape of the value space** and spot data types that represent more states than the business domain requires.

## 4. What Does "Make Illegal States Unrepresentable" Mean?

A well-known goal of data type design is:

> Design types so that contradictory states or states missing required data are difficult to construct.

With a sum type:

```text
ApprovalResult
  = Approved(receipt)
  | Rejected(rejection)
```

`Approved` does not need a `rejection=null` field; `Rejected` does not need a `receipt=null` field. Each branch holds **only the data meaningful to that branch**.

Compared to:

```java
final class ApprovalResult {
    boolean approved;
    Receipt receipt;       // Null when rejected?
    Rejection rejection;   // Null when approved?
}
```

the latter code must manually maintain invariants:

```text
approved == true  => receipt != null && rejection == null
approved == false => receipt == null && rejection != null
```

If object creation is open to every caller, you can end up with:

```text
approved = true
receipt = null
rejection = null
```

Sum types reduce **the number of states that must be forbidden via runtime checks**.

### Practical limits

A sum type does not guarantee that all contents are valid: `Approved(receipt)` can still contain a malformed receipt if `Receipt`'s constructor does not validate. Constructors and value objects must uphold internal invariants; at boundaries, external data validation, authorization, and business checks are still necessary.

**"Unrepresentable" applies within the bounds of a closed API and valid values**, not against reflection, arbitrary JSON payloads, or unchecked code passing `null` or casting.

## 5. Comparison with Types Having Multiple Nullable Fields

One way to represent three outcomes:

```java
final class Response {
    Quote quote;            // Present only when ready.
    Rejection error;        // Present only when rejected.
    ReviewCase reviewCase;  // Present only when needsReview.
}
```

Each field has two states (**absent/present**); combinations alone already create many invalid states:

```text
quote != null
error != null

quote == null
error == null
reviewCase == null
```

Even with a constructor checking that "exactly one field is non-null", callers still have to continually decode via null-checks, and the compiler provides little help forcing handling of new branches.

A sum type:

```text
CheckoutDecision =
    Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

carries an explicit **discriminator/tag**. A `CheckoutDecision` variable holds one concrete variant; callers choose how to handle it by variant.

| Factor | Multiple nullable fields | Sum type with variants |
| --- | --- | --- |
| Valid branches | Invariants live in convention/runtime | Variants describe them directly |
| Payload | Lumped into a shared object | Dedicated to each branch |
| Contradictory states | Easy to create if checks are missed | Hard to create through closed factories |
| Extending branches | Easy to forget updating null-checks | Compiler can prompt via visitor/sealed switch |
| Reading code | Many `if (x != null)` | `match`/`switch`/visitor |
| External data interaction | Still needs validation | Still needs validation |

## 6. `enum` Is a Tag-Only Sum Type, Not Always Sufficient

A Java `enum`:

```java
enum State {
    READY,
    REJECTED,
    NEEDS_REVIEW
}
```

is indeed a model of **three mutually exclusive choices**, when no distinct payloads are needed.

However, a `READY` branch often needs a `Quote`, `REJECTED` needs an error code and field, and `NEEDS_REVIEW` needs data to route to a review queue. Keeping only an enum forces you to attach nullable fields elsewhere.

Shared status labels can be expressed as:

```text
CheckoutStatus = READY | REJECTED | NEEDS_REVIEW
```

but the **complete outcome** requires:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

### When is an enum a good choice?

- A pure tag-based status or classification.
- Identical payload shape across branches with simple invariants.
- No need for each case to carry separate data.
- No risk of meaningless states caused by nullable fields.

**Do not build a thirty-class hierarchy for a simple set of labels.** A sum type with payloads is a tool for modeling real structural differences across cases.

## 7. Variants and Dedicated Payloads

For example:

```text
Ready(Quote)
Rejected(Rejection)
NeedsReview(ReviewCase)
```

We should place distinct information into each payload:

```text
Quote:
  sku
  quantity
  totalCents

Rejection:
  code
  field

ReviewCase:
  quote
  reviewReason
```

With `Ready`, the caller does not have to guess whether `quote` is null; with `Rejected`, the caller receives a structured error; with `NeedsReview`, the caller receives the context of the decision requiring review.

### Variant identity is part of the data

`Ready(Quote(total=7000))` and `NeedsReview(Quote(total=7000))` are not the same state. The price payload may be equal, but **a different tag** changes what the workflow is allowed to do next.

This explains why you should not just return `Quote` and let callers infer the status from `totalCents`; the review policy can change, and the decision must have its own explicit branch.

## 8. Sum Types Express Outcomes, Not Execute Side Effects

A pure function:

```text
decide(request, catalogSnapshot, riskPolicy)
    -> CheckoutDecision
```

only produces a **decision**. It **does not charge money, reserve inventory, write to a database, or send emails**.

Afterward, the shell handles:

```text
CheckoutDecision
  -> Ready(Quote)         -> allow order confirmation step
  -> Rejected(Rejection) -> return appropriate error
  -> NeedsReview(Case)   -> create review request per policy
```

In a real system, persisting the order also requires transactions, inventory versioning, and authorization, even though the pure decision function computed the right result from the snapshot.

**Sum types describe possibilities, not transaction/rollback mechanisms.** FP thinking helps separate *"what was decided"* from *"how effects are executed"*.

## 9. Shared vs. Branch-Specific Parts

A design question: does the request ID belong to every branch or only one branch?

If every branch shares the exact same `requestId`, you can choose:

```text
DecisionEnvelope =
    requestId × CheckoutDecision
```

This is a **product containing a sum**. An envelope avoids repeating `requestId` in every variant.

Conversely, if each state needs a different identifier, keep it inside the corresponding payload:

```text
Ready(quoteId, quote)
Rejected(errorCode, field)
NeedsReview(caseId, draftQuote)
```

No single structure is always best. Look at the invariants and consumer responsibilities:

- Does the caller always need `requestId`?
- Is there any state that does not have a `quoteId` yet?
- Does a `ReviewCase` need its own `reviewTicket`?
- Is success-only data being stuffed into failure branches as nulls?

**Sums and products are complementary operations.** A real-world model is usually a tree combining both.

## 10. Designing a Sum Type API in Java 8

Java 8 lacks the `sealed` keyword and pattern `switch`. One way to emulate a closed set of choices is:

1. An abstract base class with a private constructor, defined inside the same outer class as the variants.
2. Each variant is a `final` subclass holding its own payload.
3. Allow creation only through static factories, without exposing arbitrary subclassing.
4. Declare a Visitor with **one method per branch**.
5. Each variant invokes its corresponding method when matched.

Idea:

```java
abstract class CheckoutDecision {
    abstract <R> R match(Cases<R> cases);

    interface Cases<R> {
        R ready(Quote quote);
        R rejected(Rejection rejection);
        R needsReview(ReviewCase reviewCase);
    }
}
```

This is only a sketch; to close subclassing in Java 8, constructors and variants must be structured appropriately. **The complete program in Section 11** uses nested classes and private constructors to achieve this without the `sealed` keyword.

### What does the Visitor help with?

A caller that wants to transform a decision into a `String` must supply **all three branches** in an object implementing `Cases<String>`. If the `Cases` Visitor contract adds a new method and the developer updates the API, the compiler will flag any visitors that have not implemented the new method.

**Limitation:** Java 8 does not verify sum-type exhaustiveness as strongly as Java 21 pattern switch; the Visitor is a **compiler-assisted design convention**, not a built-in sealed sum type feature. Nor can it force every call site to use the Visitor: callers can still resort to `instanceof`, casts, or unsafe escape hatches if the design is overly open.

## 11. Complete Java 8 Program: `SumTypeCheckoutDemo.java`

This lab builds a pure **decision preview** function operating on a data snapshot without placing a real order. It has exactly three choices:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

Processing flow:

```mermaid
flowchart TD
    A["CheckoutRequest + CatalogSnapshot + RiskPolicy"] --> B["Normalize SKU"]
    B --> C{"Valid SKU?"}
    C -->|No| X["Rejected"]
    C -->|Yes| D["Validate quantity"]
    D --> E{"Valid quantity?"}
    E -->|No| X
    E -->|Yes| F["Look up product in snapshot"]
    F --> G{"Exists and enough stock?"}
    G -->|No| X
    G -->|Yes| H["Multiply price and quantity safely"]
    H --> I{"Overflow?"}
    I -->|Yes| X
    I -->|No| J{"Total exceeds review threshold?"}
    J -->|No| K["Ready(Quote)"]
    J -->|Yes| L["NeedsReview(ReviewCase)"]
```

Assumptions:

- `BOOK-1` costs `1_000` cents and has `10` units available.
- `HUGE` costs `Long.MAX_VALUE` cents, used to test arithmetic overflow.
- Valid quantities lie in the range `[1,1000]`.
- The risk review threshold is **above 5_000 cents**; exactly 5_000 is still `Ready`.
- Snapshot data is copied in the constructor, and `Product` instances are immutable value objects.
- `Ready` only means **eligible according to the snapshot to proceed**; it does not deduct stock or confirm payment.
- Invalid input cases are represented with `Rejected`, while programming errors or invalid policy construction may throw exceptions at the boundary. This is an **example-specific policy**.

Save as `SumTypeCheckoutDemo.java`, using JDK 8+:

```text
javac SumTypeCheckoutDemo.java
java SumTypeCheckoutDemo
```

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class SumTypeCheckoutDemo {

    // Payload types for each variant.
    static final class Quote {
        final String sku;
        final int quantity;
        final long totalCents;

        Quote(String sku, int quantity, long totalCents) {
            this.sku = Objects.requireNonNull(sku, "sku");
            if (sku.isEmpty() || quantity <= 0 || totalCents < 0L) {
                throw new IllegalArgumentException("Invalid Quote");
            }
            this.quantity = quantity;
            this.totalCents = totalCents;
        }

        @Override
        public String toString() {
            return sku + " x " + quantity
                + " = " + totalCents + " cent";
        }
    }

    enum RejectionCode {
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_SKU,
        INSUFFICIENT_STOCK,
        AMOUNT_OVERFLOW
    }

    static final class Rejection {
        final RejectionCode code;
        final String field;

        Rejection(RejectionCode code, String field) {
            this.code = Objects.requireNonNull(code, "code");
            this.field = Objects.requireNonNull(field, "field");
        }

        @Override
        public String toString() {
            return code + "[field=" + field + "]";
        }
    }

    enum ReviewReason {
        HIGH_VALUE
    }

    static final class ReviewCase {
        final Quote quote;
        final ReviewReason reason;

        ReviewCase(Quote quote, ReviewReason reason) {
            this.quote = Objects.requireNonNull(quote, "quote");
            this.reason = Objects.requireNonNull(reason, "reason");
        }
    }

    // SUM TYPE: only the private subclasses below can be
    // constructed via static factories.
    static abstract class CheckoutDecision {
        private CheckoutDecision() { }

        interface Cases<R> {
            R ready(Quote quote);
            R rejected(Rejection rejection);
            R needsReview(ReviewCase reviewCase);
        }

        abstract <R> R match(Cases<R> cases);

        static CheckoutDecision ready(Quote quote) {
            return new Ready(Objects.requireNonNull(quote));
        }

        static CheckoutDecision rejected(Rejection error) {
            return new Rejected(Objects.requireNonNull(error));
        }

        static CheckoutDecision needsReview(ReviewCase info) {
            return new NeedsReview(Objects.requireNonNull(info));
        }

        private static final class Ready
                extends CheckoutDecision {
            private final Quote quote;

            private Ready(Quote quote) {
                this.quote = quote;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .ready(quote);
            }
        }

        private static final class Rejected
                extends CheckoutDecision {
            private final Rejection rejection;

            private Rejected(Rejection rejection) {
                this.rejection = rejection;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .rejected(rejection);
            }
        }

        private static final class NeedsReview
                extends CheckoutDecision {
            private final ReviewCase reviewCase;

            private NeedsReview(ReviewCase reviewCase) {
                this.reviewCase = reviewCase;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .needsReview(reviewCase);
            }
        }
    }

    // Input may contain a null rawSku so the domain
    // decision can return a named Rejected branch.
    static final class CheckoutRequest {
        final String rawSku;
        final int quantity;

        CheckoutRequest(String rawSku, int quantity) {
            this.rawSku = rawSku;
            this.quantity = quantity;
        }
    }

    // Immutable product snapshot (immutable fields only).
    static final class Product {
        final String sku;
        final long unitPriceCents;
        final int available;

        Product(
            String sku,
            long unitPriceCents,
            int available
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");

            if (sku.isEmpty()
                    || unitPriceCents < 0L
                    || available < 0) {
                throw new IllegalArgumentException(
                    "Invalid Product"
                );
            }

            this.unitPriceCents = unitPriceCents;
            this.available = available;
        }
    }

    static final class CatalogSnapshot {
        private final Map<String, Product> products;

        CatalogSnapshot(Map<String, Product> source) {
            Objects.requireNonNull(source, "source");
            Map<String, Product> copy = new HashMap<>();

            for (Map.Entry<String, Product> entry
                    : source.entrySet()) {
                String key = Objects.requireNonNull(
                    entry.getKey(), "catalog key"
                );
                Product product = Objects.requireNonNull(
                    entry.getValue(), "catalog product"
                );

                if (!key.equals(product.sku)) {
                    throw new IllegalArgumentException(
                        "Catalog key does not match SKU"
                    );
                }

                copy.put(key, product);
            }

            this.products =
                Collections.unmodifiableMap(copy);
        }

        Product find(String sku) {
            return products.get(sku);
        }
    }

    // Policy is passed as a value object.
    static final class RiskPolicy {
        final long reviewAboveCents;

        RiskPolicy(long reviewAboveCents) {
            if (reviewAboveCents <= 0L) {
                throw new IllegalArgumentException(
                    "reviewAboveCents must be positive"
                );
            }
            this.reviewAboveCents = reviewAboveCents;
        }
    }

    static CheckoutDecision reject(
        RejectionCode code,
        String field
    ) {
        return CheckoutDecision.rejected(
            new Rejection(code, field)
        );
    }

    // Functional core: does not read clock or DB,
    // write audit logs, or mutate inputs.
    static CheckoutDecision decide(
        CheckoutRequest request,
        CatalogSnapshot catalog,
        RiskPolicy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        String sku = request.rawSku == null
            ? ""
            : request.rawSku.trim()
                .toUpperCase(Locale.ROOT);

        if (sku.isEmpty()) {
            return reject(RejectionCode.INVALID_SKU, "sku");
        }

        if (request.quantity <= 0
                || request.quantity > 1000) {
            return reject(
                RejectionCode.INVALID_QUANTITY,
                "quantity"
            );
        }

        Product product = catalog.find(sku);

        if (product == null) {
            return reject(RejectionCode.UNKNOWN_SKU, "sku");
        }

        if (request.quantity > product.available) {
            return reject(
                RejectionCode.INSUFFICIENT_STOCK,
                "quantity"
            );
        }

        final long total;
        try {
            total = Math.multiplyExact(
                product.unitPriceCents,
                (long) request.quantity
            );
        } catch (ArithmeticException ex) {
            return reject(
                RejectionCode.AMOUNT_OVERFLOW,
                "total"
            );
        }

        Quote quote = new Quote(
            product.sku,
            request.quantity,
            total
        );

        if (total > policy.reviewAboveCents) {
            return CheckoutDecision.needsReview(
                new ReviewCase(
                    quote,
                    ReviewReason.HIGH_VALUE
                )
            );
        }

        return CheckoutDecision.ready(quote);
    }

    // Visitor reduces the three branches into a String.
    static String summarize(CheckoutDecision decision) {
        return decision.match(
            new CheckoutDecision.Cases<String>() {
                @Override
                public String ready(Quote quote) {
                    return "READY:" + quote.sku
                        + ":" + quote.totalCents;
                }

                @Override
                public String rejected(Rejection error) {
                    return "REJECTED:" + error.code
                        + ":" + error.field;
                }

                @Override
                public String needsReview(
                    ReviewCase info
                ) {
                    return "REVIEW:" + info.quote.sku
                        + ":" + info.quote.totalCents
                        + ":" + info.reason;
                }
            }
        );
    }

    static void assertEquals(
        String expected,
        String actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        Map<String, Product> products = new HashMap<>();

        products.put("BOOK-1",
            new Product("BOOK-1", 1_000L, 10));

        products.put("HUGE",
            new Product("HUGE", Long.MAX_VALUE, 5));

        CatalogSnapshot snapshot =
            new CatalogSnapshot(products);

        // Caller mutates the original map after creating the snapshot:
        // decisions still use the captured snapshot.
        products.put("BOOK-1",
            new Product("BOOK-1", 1_000L, 0));

        RiskPolicy policy = new RiskPolicy(5_000L);

        CheckoutDecision ready = decide(
            new CheckoutRequest(" book-1 ", 3),
            snapshot,
            policy
        );

        CheckoutDecision review = decide(
            new CheckoutRequest("BOOK-1", 7),
            snapshot,
            policy
        );

        CheckoutDecision rejectedStock = decide(
            new CheckoutRequest("BOOK-1", 11),
            snapshot,
            policy
        );

        CheckoutDecision rejectedInput = decide(
            new CheckoutRequest("BOOK-1", 0),
            snapshot,
            policy
        );

        CheckoutDecision rejectedSku = decide(
            new CheckoutRequest(null, 3),
            snapshot,
            policy
        );

        CheckoutDecision rejectedUnknown = decide(
            new CheckoutRequest("UNKNOWN", 3),
            snapshot,
            policy
        );

        CheckoutDecision rejectedOverflow = decide(
            new CheckoutRequest("HUGE", 2),
            snapshot,
            policy
        );

        CheckoutDecision thresholdBoundary = decide(
            new CheckoutRequest("BOOK-1", 5),
            snapshot,
            policy
        );

        assertEquals(
            "READY:BOOK-1:3000",
            summarize(ready)
        );

        assertEquals(
            "REVIEW:BOOK-1:7000:HIGH_VALUE",
            summarize(review)
        );

        assertEquals(
            "REJECTED:INSUFFICIENT_STOCK:quantity",
            summarize(rejectedStock)
        );

        assertEquals(
            "REJECTED:INVALID_QUANTITY:quantity",
            summarize(rejectedInput)
        );

        assertEquals(
            "REJECTED:INVALID_SKU:sku",
            summarize(rejectedSku)
        );

        assertEquals(
            "REJECTED:UNKNOWN_SKU:sku",
            summarize(rejectedUnknown)
        );

        assertEquals(
            "REJECTED:AMOUNT_OVERFLOW:total",
            summarize(rejectedOverflow)
        );

        assertEquals(
            "READY:BOOK-1:5000",
            summarize(thresholdBoundary)
        );

        System.out.println(summarize(ready));
        System.out.println(summarize(review));
        System.out.println(summarize(rejectedStock));
        System.out.println("All 8 checks passed");
    }
}
```

**Expected output:**

```text
READY:BOOK-1:3000
REVIEW:BOOK-1:7000:HIGH_VALUE
REJECTED:INSUFFICIENT_STOCK:quantity
All 8 checks passed
```

The program consists of a sum type **closed by design**, three `private final` branch classes, a three-method Visitor, pure decision logic, and eight checks covering success, error, needs-review, and boundary cases.

### Scope of immutability

The `Product`, `Quote`, `Rejection`, and `ReviewCase` objects have `final` fields and contain only immutable types or primitives; `CatalogSnapshot` copies the Map structure. Therefore, within **this specific example's model**, the snapshot does not change when the caller modifies the source Map. If `Product` had a mutable `List` or returned mutable references, explicit deep immutability would be required.

### What does the program not do?

It does not place orders, reserve inventory, charge payment, or write to a database. `Ready` is purely **an analytical result on the snapshot**. Executing transactions, checking conflicts, and handling security are the responsibility of the outer layer.

## 12. Tracing the `Ready` Branch

Input:

```java
new CheckoutRequest(" book-1 ", 3)
```

Steps:

| Step | Information | Result |
| --- | --- | --- |
| Normalization | `" book-1 "` | `"BOOK-1"` |
| Quantity | `3` | Valid |
| Lookup | `"BOOK-1"` | Product price 1000, stock 10 |
| Stock check | `3 <= 10` | Sufficient per snapshot |
| Amount calculation | `1000 × 3` | `3000` cents |
| Threshold comparison | `3000 > 5000` | False |
| Construct branch | `Ready(Quote)` | One decision |

Inside `Ready`, the caller can process `Quote` **without checking whether error or reviewCase fields are null**. Reason: those payloads are not part of the `Ready` branch structure in the first place.

This is a bigger benefit than eliminating a few `if` statements: **the model makes explicit which information exists in each state**.

## 13. Tracing the `Rejected` Branch

With:

```java
new CheckoutRequest("BOOK-1", 11)
```

the catalog has `available=10`, so:

```text
Rejected(
    Rejection(
        INSUFFICIENT_STOCK,
        field="quantity"
    )
)
```

If the SKU is blank, the result is `Rejected(INVALID_SKU)`. If the SKU does not exist, the result is `Rejected(UNKNOWN_SKU)`. Because each decision returns **one branch**, there is no contradiction where `ready=true` coexists with an error.

### Error ordering is a rule

For a request with both an empty SKU and an invalid quantity, the code checks **SKU first**. Thus the observed error is `INVALID_SKU`, not `INVALID_QUANTITY`. A sum type expresses outcomes, **but does not automatically define error precedence**; the validation order lives inside `decide`.

If a product needs to **return all independent errors**, an error-accumulating `Validation` strategy or a sum-type payload carrying multiple errors may fit better than a `Rejected` branch holding only the first error. Do not confuse "errors are explicitly represented" with "all errors have been collected".

## 14. Tracing the `NeedsReview` Branch

With:

```java
new CheckoutRequest("BOOK-1", 7)
```

against the same snapshot, `totalCents` equals `7000`, exceeding the threshold `5000`. Then:

```text
NeedsReview(
    ReviewCase(
        quote = Quote(BOOK-1, 7, 7000),
        reason = HIGH_VALUE
    )
)
```

It differs from `Rejected`: the input data and arithmetic are valid, yet **policy requires an extra step**. It also differs from `Ready`: it does not yet have permission to skip review in the workflow.

A model using `boolean isRejected` could easily conflate "not ready because review is needed" with "rejected"; a sum type forces **a distinct branch name**.

## 15. Visitor for Handling All Cases in Java 8

A `CheckoutDecision` exposes:

```java
<R> R match(Cases<R> cases);
```

`Cases<R>` requires three handlers:

```java
interface Cases<R> {
    R ready(Quote quote);
    R rejected(Rejection error);
    R needsReview(ReviewCase reviewCase);
}
```

In code:

```java
String status = decision.match(
    new CheckoutDecision.Cases<String>() {
        public String ready(Quote quote) {
            return "READY";
        }

        public String rejected(Rejection error) {
            return "REJECTED";
        }

        public String needsReview(ReviewCase info) {
            return "REVIEW";
        }
    }
);
```

An anonymous class that fails to implement all abstract methods of `Cases` **will not compile**. This reduces the risk of missing a branch at call sites that handle the type via the Visitor.

### Why use `<R>`?

The same decision can be transformed into different result types:

```text
CheckoutDecision -> String
CheckoutDecision -> HttpResponse
CheckoutDecision -> NextAction
CheckoutDecision -> AuditEvent
```

This is a **higher-order operation** in the sense that the caller supplies per-branch behavior. However, in a real program `HttpResponse`, `NextAction`, and `AuditEvent` are application-defined types; `match` neither creates side effects by itself nor prevents callbacks from causing side effects.

### Branch inspection is not the same as transferring money

A visitor can return the next intended action without executing it:

```text
Ready(Quote)          -> ProceedToConfirmation(Quote)
Rejected(Rejection)  -> ShowProblem(Rejection)
NeedsReview(Case)    -> CreateReviewRequest(Case)
```

Note that here `CreateReviewRequest` is a **value describing a task**, not a guarantee that a request has already been sent to an external system. The boundary decides whether and when to execute it.

## 16. Each Branch Has a Clear Processing Path

```mermaid
flowchart LR
    D["CheckoutDecision"] --> R["Ready(Quote)"]
    D --> E["Rejected(Rejection)"]
    D --> V["NeedsReview(ReviewCase)"]
    R --> A["Proceed to confirmation"]
    E --> B["Render business error"]
    V --> C["Schedule review by shell"]
```

A `CheckoutDecision` cannot be all three branches at once **through the example's valid factories**. The program does not inspect fields like `decision.quote != null` to identify the tag.

**Do not overuse `instanceof` when the API already provides `match`.** The Visitor keeps branch handling together in one place. In Java 17/21, sealed types and exhaustive pattern matching can reduce this boilerplate.

## 17. Exhaustiveness: Handling Every Valid Case

In a **closed** sum type with three branches, every valid value belongs to one of those three branches. Therefore, a complete handler function can be expressed as:

```text
handle(Ready(...))       = ...
handle(Rejected(...))    = ...
handle(NeedsReview(...)) = ...
```

**Exhaustiveness** means leaving no option unhandled within the defined branch space.

### Why does this matter for maintenance?

Today there are only three branches. Later the business adds:

```text
Cancelled(Cancellation)
```

If legacy code has:

```java
if (status == READY) { ... }
else if (status == REJECTED) { ... }
else { ... } // Implicitly treats everything else as NEEDS_REVIEW.
```

then `CANCELLED` could mistakenly be processed as needing review. Adding a branch must be accompanied by **new decisions at every handling site**.

With Visitor, updating `Cases<R>` to four methods forces implementations missing `cancelled(...)` to be updated to compile. With Java 21 sealed pattern switches without `default`, the compiler reports warnings/errors for missing branches across the permitted hierarchy.

### Limits of exhaustiveness

Type-level exhaustiveness **does not guarantee that the business logic inside each branch is correct**. For instance, `ready()` could return `false` instead of `true` even though every branch is handled. Unit tests and policy reviews are still required.

If an object is constructed illegally via invalid deserialization, or `null` arrives at a boundary, **external input validation** work also remains necessary.

## 18. Java 17: Sealed Interfaces and Records

Since **Java 17**, Java has `sealed` to restrict which classes or interfaces may extend or implement a type. `record` (standardized in Java 16) concisely describes **product types**.

A Java 17 example independent of the Java 8 program:

```java
public final class DeliveryDemo {
    sealed interface DeliveryOutcome
            permits Delivered, Undeliverable, InTransit {
    }

    record Delivered(String receiptId)
            implements DeliveryOutcome {
    }

    record Undeliverable(String reason)
            implements DeliveryOutcome {
    }

    record InTransit(String trackingId)
            implements DeliveryOutcome {
    }

    static String describe(DeliveryOutcome outcome) {
        if (outcome instanceof Delivered) {
            Delivered value = (Delivered) outcome;
            return "Delivered:" + value.receiptId();
        }

        if (outcome instanceof Undeliverable) {
            Undeliverable value = (Undeliverable) outcome;
            return "Undeliverable:" + value.reason();
        }

        InTransit value = (InTransit) outcome;
        return "InTransit:" + value.trackingId();
    }
}
```

This is a sum type expressed via a `sealed interface`, with three `record`s serving as payload variants. `describe` uses `instanceof` to avoid relying on pattern-switch syntax not yet finalized in Java 17.

**Academic note:** the final branch in the example casts to `InTransit` after two manual checks, so if `outcome==null` or the checks are written incorrectly, runtime errors can still occur. Java 17 `sealed` restricts subclasses, but hand-written `if/else` chains are **not syntactically exhaustive switches**. With Java 17, you can use a Visitor or other constructs permitted by your JDK version and project settings.

### Records are not automatically deeply immutable

`record Address(String city, List<String> tags)` has final fields by the record contract, but `tags` can still be a mutable list whose reference the caller holds. Defensive copying and invariants are still needed for true deep immutability.

**`sealed` restricts branches; `record` describes payloads.** The two features complement rather than replace each other.

## 19. Java 21: Pattern Matching in `switch`

Pattern matching for `switch` was finalized in **Java 21**. With a `sealed` hierarchy, the compiler can check branch exhaustiveness.

Java 21 example:

```java
public final class NotificationDemo {

    sealed interface Notification permits Email, Sms {
    }

    record Email(String address) implements Notification {
    }

    record Sms(String phoneNumber) implements Notification {
    }

    static String channel(Notification notification) {
        return switch (notification) {
            case Email email ->
                "EMAIL:" + email.address();

            case Sms sms ->
                "SMS:" + sms.phoneNumber();
        };
    }

    public static void main(String[] args) {
        System.out.println(
            channel(new Email("user@example.com"))
        );
        System.out.println(
            channel(new Sms("000000"))
        );
    }
}
```

**No `default` branch is needed** because the two existing variants cover the declared hierarchy. If `Push` is later added to `permits`, switches will need updating to handle `Push` upon recompilation.

If `notification` is `null`, a switch without `case null` can throw `NullPointerException`; Java pattern `switch` **does not make null data valid**.

### When `default` can hide extension bugs

If code always writes:

```java
return switch (notification) {
    case Email email -> "email";
    default -> "other";
};
```

adding a new `Sms`/`Push` variant may not trigger a missing-branch compiler error here. For closed sum types, **avoid catch-all `default` clauses when you want the compiler to force an explicit decision per variant**.

Parsing JSON from external partners is a different case: payloads might contain unknown tags, so the boundary must have a branch that **handles unsupported tags**, rather than silently falling back into a valid domain branch.

## 20. Implementation Comparison Across Java Versions

| Criterion | Java 8 hierarchy + Visitor | Java 17 sealed + record | Java 21 sealed + pattern switch |
| --- | --- | --- | --- |
| Sum type with payloads | Yes, hand-rolled | Yes, language restricts branches | Yes |
| Subclass restriction | Private constructors/nesting | `sealed`/`permits` | `sealed`/`permits` |
| Boilerplate | Relatively high | Lower thanks to records | Concise branch handling |
| Exhaustive handler | Visitor via `Cases` interface | Visitor or manual design | Exhaustive pattern switch |
| `null` handling | Manual | Manual | Manual |
| Automatic deep immutability | No | No | No |
| Available in JDK 8 | Yes | No | No |

A team on Java 8 **does not need to wait for Java 21** to benefit from sum-type modeling. You can use a Visitor, a chosen ADT library, or a tightly closed hierarchy. When upgrading JDK versions, you can trim boilerplate while preserving the same domain contracts.

## 21. `Option<T>` Is the Sum of "Absent" and "Present"

Structurally:

```text
Option<T> = None | Some(T)
```

If `T` has \(n\) valid values, `Option<T>` has:

\[
|Option<T>| = 1 + |T|
\]

`None` has exactly one absent state. `Some(T)` carries one value of `T`.

In Java 8, `Optional<T>` models **a value that may be present or absent**:

```java
Optional<String> customerEmail =
    Optional.of("user@example.com");

Optional<String> missing =
    Optional.empty();
```

`Optional` is a library API without `None | Some` syntax like languages with native ADTs; however, the **meaning of mutually exclusive alternatives** is analogous.

### `Optional.ofNullable` is not a detailed error branch

```java
Optional<String> value =
    Optional.ofNullable(input);
```

If `input==null`, we get `empty`. The caller cannot tell whether it is absent due to `NOT_FOUND`, `NOT_AUTHORIZED`, `TIMEOUT`, or `INVALID_INPUT`.

If the caller needs a reason, use `Result<T,E>` or an appropriate domain sum type. Do not force every "absent" case into an error if the domain truly only needs optionality.

### Java `Optional` and `null`

In Java, `Optional.of(null)` throws `NullPointerException`; `Optional.ofNullable(null)` returns `empty`. An `Optional.map` returning `null` also yields `empty`. These quirks matter when reasoning about functor laws and `null`; do not assume every Java callback is pure or a total function.

## 22. `Either<L,R>` Is a Sum Type with Two Payloads

Model:

```text
Either<L,R> = Left(L) | Right(R)
```

Unlike `Option`, **both branches carry payloads**. Example:

```text
parseQuantity(text)
    -> Either<ParseError,Integer>
```

A common convention is:

```text
Left(error)
Right(value)
```

yet **Left and Right themselves do not inherently mandate error/success**. You can use `Either` for two peer outcome kinds such as:

```text
Contact = EmailContact(Email) | PhoneContact(Phone)
```

When domain-specific branch names are clearer than `Left`/`Right`, a dedicated sum type can be more readable.

### Generics preserve branch type information

An `Either<Error,User>` is not an `Object` that arbitrarily holds either type. Callers must inspect the branch through `Either`'s API, a Visitor, or pattern matching, and the compiler knows the appropriate payload type for the branch being handled.

**Avoid casting from `Object` based on manual string tags** when a strict sum type can model the contract.

## 23. `Result<T,E>` Is an `Either` with Domain-Labeled Outcomes

Model:

```text
Result<T,E> = Ok(T) | Err(E)
```

When a computation **can fail as part of its contract**, `Result` turns failure into **typed data** instead of relying solely on exceptions.

Example:

```text
parseQuantity : String -> Result<Integer,ParseError>

Ok(3)
Err(INVALID_FORMAT)
Err(NON_POSITIVE)
```

Here the `Err` branches can be refined further via a `ParseError` carrying a code and position information; this is a **nested sum type inside the error payload**.

### `map` and `flatMap` on Result

Suppose a hand-rolled API or library provides:

```text
map : Result<T,E> × (T -> U)
   -> Result<U,E>

flatMap : Result<T,E> × (T -> Result<U,E>)
       -> Result<U,E>
```

Standard behavior:

```text
Ok(value).map(f)      = Ok(f(value))
Err(error).map(f)     = Err(error)

Ok(value).flatMap(f)  = f(value)
Err(error).flatMap(f) = Err(error)
```

The sum type keeps each call in **a single branch**. Because the error branch preserves the error and skips the success callback, code can chain dependent computations in a *fail-fast* style.

**Not every sum type is automatically a Monad.** `Result` has a well-established `flatMap`; a type like `CheckoutDecision` with three branches does not automatically have a single meaningful `flatMap` for all operations. Having a Functor/Monad requires designing operations and verifying the corresponding laws.

### Do not confuse `Err` with catching all exceptions

A callback inside `flatMap` that throws an exception can still propagate out; naming a type `Result` does not guarantee catching every `Throwable`. Pick expected data/domain failures to model as `Err`, and keep boundaries clear for infrastructure failures and programming bugs.

## 24. Sums Inside Sums, Products of Sums: Expressing Absence vs. Error Accurately

Consider:

```text
Result<Option<User>, LookupError>
```

It distinguishes three important situations:

```text
Err(LookupError)           -> lookup failed
Ok(None)                  -> lookup succeeded, no user exists
Ok(Some(User))            -> lookup succeeded, user found
```

Returning plain `Optional<User>` risks conflating `Err` and `Ok(None)` if exceptions are swallowed. Returning `Result<User,Error>` without defining `NOT_FOUND` leaves callers uncertain whether absence is an error.

Another model:

```text
LookupResult =
    Found(User)
  | NotFound
  | Failed(LookupError)
```

Both approaches express the same three observable outcomes. The choice depends on your API conventions and how the application composes operations.

### `List<Option<T>>` vs. `Option<List<T>>`

| Type | Question |
| --- | --- |
| `List<Option<T>>` | Can each element in the list be missing? |
| `Option<List<T>>` | Can the entire list itself be absent? |
| Empty `List<T>` | Does the list exist, currently holding zero elements? |
| `Result<List<T>,E>` | Did building the list succeed or fail with an error? |

Ordering sum and product combinations differently **changes the data model and contract**, not merely generic syntax.

## 25. `null` Is a Technical State, Not a Clear Domain Branch

If a Java API allows:

```java
CheckoutDecision decision = null;
```

then code must deal with input outside the sum type's contract. That does not invalidate sum types, but reflects that Java reference types can still hold `null` unless controlled.

The sample program reduces the chance of constructing branches missing payloads via:

```java
static CheckoutDecision ready(Quote quote) {
    return new Ready(Objects.requireNonNull(quote));
}
```

This **does not** turn Java into a language with globally verified non-null types. Callers can still pass `null` as an entire `CheckoutDecision` to a method unless constrained further.

Complementary safeguards:

- Validate payloads inside constructors/factories.
- Use nullability annotations and static analysis in your toolchain.
- Validate inputs at public API boundaries.
- Do not encode a genuine "Unknown" **business state** with `null`; add a named variant if needed.
- Test deserialization, configuration, and DB mapping before building domain values.

**Sum types eliminate meaningless field combinations, but do not solve all of Java's null-safety issues on their own.**

## 26. Modeling Business Lifecycles with Mutually Exclusive States

An order can be:

```text
OrderState
  = Draft(DraftData)
  | Submitted(SubmissionData)
  | Paid(PaymentReceipt)
  | Cancelled(CancellationReason)
```

Do not model this loosely with:

```java
boolean draft;
boolean submitted;
boolean paid;
boolean cancelled;
```

if the business only permits **one state at a time**.

### Each branch owns stage-appropriate data

| State | Meaningful data | Data that should not exist yet |
| --- | --- | --- |
| `Draft` | Cart items, shipping draft | `paymentReceipt` |
| `Submitted` | Order ID, submission timestamp, version | Receipt for an unmade payment |
| `Paid` | Receipt, payment ID | Cancellation reason when not cancelled |
| `Cancelled` | Reason, cancellation time | Assumption of completed payment |

Splitting payloads by stage reduces API reliance on `null` and prose-documented invariants.

### Sum types alone do not guarantee valid state transitions

A function accepting any state:

```text
cancel : OrderState -> OrderState
```

can still be called on `Paid` even if business rules forbid cancellation after payment.

A tighter signature in an expressive type system:

```text
submit : Draft -> Result<Submitted,SubmitError>
```

shows that **only a draft** is allowed as input at the type level, and the transition can return a structured error.

A Java 8 application service can use a Visitor to dispatch `OrderState`, or separate methods taking concrete state inputs. However, when persisting state updates in a database, optimistic locking, transactions, and concurrency control are still required; **sum types do not lock external state**.

## 27. Commands and Events Are Also Sum Types

An API receives **one of several commands**:

```text
OrderCommand
  = CreateOrder(CreateData)
  | AddItem(AddItemData)
  | ApplyCoupon(CouponCode)
  | CancelOrder(CancelReason)
```

This is a sum type of **requests**. A dispatcher can `match` on it to pick the appropriate handler.

A domain event log:

```text
OrderEvent
  = OrderCreated(Id, Time)
  | ItemAdded(Id, Sku, Quantity)
  | CouponApplied(Id, Coupon)
  | OrderCancelled(Id, Reason)
```

is also a sum type; however, an event represents **what has already happened**, whereas a command represents **what is being requested to happen**. Never emit `OrderCancelled` when only an unaccepted `CancelOrder` has arrived.

### Separating pure decisions from event emission

```text
decide : (State, Command) -> Result<List<Event>, DomainError>
evolve : (State, Event)   -> State
```

This is a conceptual model; in real systems, the correctness of `evolve`, emitted events, versioning, and persistence bring additional responsibilities. A `List<Event>` can contain multiple events because one command may produce several decided changes.

**Sum types help `decide`/`evolve` handle each command/event type explicitly.** They do not automatically guarantee exactly-once event persistence or remove the need for an outbox/transaction.

## 28. Sum Types for Domain Errors

Errors often have different **data shapes**:

```text
DomainError
  = InvalidField(field, code)
  | MissingEntity(entityType, id)
  | Conflict(expectedVersion, actualVersion)
  | InsufficientStock(sku, requested, available)
```

If only a `String` is used, callers have to parse prose text to decide how to react. An error sum type with per-variant payloads enables:

```text
InvalidField       -> attach error to UI field
MissingEntity      -> return 404 per policy
Conflict           -> prompt reload/retry
InsufficientStock  -> suggest a lower quantity
```

HTTP status codes are a **boundary policy**, not an intrinsic meaning of `DomainError`.

### No need to turn every error into a variant

An `IOException` from a failing storage disk is not necessarily `MissingEntity`. If the system models infrastructure failures, it can keep a separate `InfrastructureError` type or let exceptions propagate to the responsible layer.

An error sum type pays off when branches have **distinct handling paths**. If 30 error cases share the exact same payload and handling behavior, an `enum ErrorCode` and a common error class/record may suffice.

### Preserving root errors when mapping across boundaries

```text
ParseError
  -> ValidationError
  -> ApiError
```

Errors can be translated via named pure functions. When appropriate, preserve original codes, fields, correlation IDs, or causes per policy, avoiding collapsing everything into `UNKNOWN`.

## 29. Passing Sum Types Over JSON or Messaging

In memory, variants are distinguished by **class type/tag**. When serialized, the discriminator must be represented explicitly as data.

JSON example:

```json
{
  "kind": "ready",
  "quote": {
    "sku": "BOOK-1",
    "quantity": 3,
    "totalCents": 3000
  }
}
```

Another branch:

```json
{
  "kind": "rejected",
  "rejection": {
    "code": "INSUFFICIENT_STOCK",
    "field": "quantity"
  }
}
```

The `"kind"` field is the **sum-type tag**. The caller/decoder must verify:

- The tag is a supported value.
- The payload matching the tag contains all required fields.
- No incoherent content exists, such as `"ready"` paired only with `"rejection"`.
- Types and value domains are valid (`quantity > 0`, `totalCents >= 0`, etc.).
- Schema version matches producer/consumer expectations.

### Unknown tags need an explicit error policy

A producer sends:

```json
{"kind": "expired", "expiredAt": "2026-12-07T10:00:00Z"}
```

If a consumer only knows `ready/rejected/needs_review`, it **must not** coerce `"expired"` into `"rejected"` via a trailing `else`. The boundary should return a named decode failure such as:

```text
Err(UnknownVariant("expired"))
```

or use a **transport-layer `Unknown` branch** if the contract requires preserving raw data. Never promote unvalidated data directly into a domain variant carrying invariants.

### Schema evolution is a design concern

Adding a new variant can break older consumers:

```text
v1 = Ready | Rejected | NeedsReview
v2 = Ready | Rejected | NeedsReview | Expired
```

Compatibility planning must consider versioning, feature flags, unknown tags, fallback policies, and rollout order. **Compile-time branch exhaustiveness does not ensure network compatibility across deployed versions.**

## 30. Closed Sum Types vs. Open Plugin Systems

Closed sum types shine when **the set of cases is relatively stable domain knowledge**:

```text
PaymentResult = Approved | Declined | Pending
```

If an API requires third parties to add arbitrary implementations, a `sealed` hierarchy or private constructors may be **unsuitable**. You have to choose between:

- **Closed-world modeling**: known list of variants, exhaustive handling.
- **Open-world extensibility**: external contributors can add implementations; callers rely on fallbacks or open dispatch.

Neither is universally better. Closed gives stronger compiler checks; open lets plugins extend behavior without modifying core types, at the cost of making exhaustive matching over an unknown variant set harder.

### A hybrid approach

Keep a **closed core sum type** for core business cases, while one branch carries validated extension data:

```text
Operation =
    Standard(StandardCommand)
  | Extension(PluginId, ValidatedPayload)
```

This creates a **controlled open boundary**: the core still has two explicit branches to handle, while plugin logic is delegated to a registry with its own contract. Avoid dumping everything into `Object payload` and calling it type-safe.

## 31. Trade-offs of Sum Types

| Topic | Benefit | Cost or limitation |
| --- | --- | --- |
| State correctness | Fewer meaningless combinations | Must design variants/invariants |
| Exhaustive handling | Unhandled branches stand out | Adding a branch may touch multiple call sites |
| Clear payloads | Avoids shared nullable fields | More classes/records |
| Pure functions | Pattern matching makes logic easy to test | Side effects still managed separately |
| Serialization | Explicit tag and payload | Requires schema versioning |
| Java 8 | Supported via Visitor | Relatively high boilerplate |
| Java 21 | Concise sealed + switch | Requires JDK/toolchain upgrade |
| Performance | Enables branch-specific logic | Allocation/dispatch cost depends on workload |
| Plugin API | Easy to verify closed core branches | Harder to extend arbitrarily at runtime |

### Never assume it is always faster or slower than enum + fields

Variant objects can incur allocation, and Visitors can involve callbacks/anonymous classes and virtual dispatch. Yet JIT compilers can optimize hot paths aggressively. Conversely, `enum` + nullable fields may allocate fewer classes while adding checks and bug surface.

**Choose sum types primarily because they model the state space accurately.** When performance is critical, benchmark realistic workloads instead of guessing from class counts or `|` symbols.

## 32. How to Design a Sum Type from Business Requirements

Practical workflow:

1. **List genuinely mutually exclusive situations.** Write a complete sentence for each variant.
2. **Separate shared data from branch-specific data.** Shared fields can go in an envelope/product; branch-specific fields go in the variant payload.
3. **Name variants by domain meaning.** `Ready`, `Rejected`, `NeedsReview` are clearer than `Type1`, `Type2`, `Other`.
4. **Look for impossible states.** Can `ready` and `rejected` both be true? Can a valid branch lack a receipt?
5. **Enforce invariants in payload constructors/factories.** Reject `null` or invalid data forbidden by the domain.
6. **Design the matching mechanism.** Java 8 Visitor, Java 21 sealed switch, or your chosen library API.
7. **Decide error ordering and validation rules.** Sum types do not choose which error takes precedence.
8. **Separate pure decisions from I/O.** Use snapshot and policy inputs where appropriate.
9. **Write tests covering every variant and boundary.**
10. **Design serialization/versioning** if the type crosses network or storage boundaries.
11. **Evaluate extensibility.** Is the variant set truly closed? Are external plugins needed?
12. **Keep code simple.** For 2–3 payload-less labels, an `enum` may suffice.

```mermaid
flowchart TD
    A["Analyze business outcomes"] --> B{"Are states mutually exclusive?"}
    B -->|No| C["Use product/collection or re-analyze"]
    B -->|Yes| D["List variants"]
    D --> E{"Do variants have distinct payloads?"}
    E -->|No| F["An enum may be enough"]
    E -->|Yes| G["Sum type with payloads"]
    G --> H["Close constructors + invariants"]
    H --> I["Visitor / sealed match"]
    I --> J["Test each branch + boundaries"]
    J --> K["Check I/O and schema versions"]
```

## 33. Anti-Patterns When Modeling Choices

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Three booleans for three unique states | Many contradictory combinations | One three-variant sum type |
| `enum` plus shared nullable payload fields | Meaningless fields for several tags | Variants with dedicated payloads |
| `null` used as a business state | Untagged absence, NPE risk | `None`/`NotFound`/named variant |
| Using `Object` and casting | Loses payload and type checking | Variant interface or tagged union |
| Catch-all `default` for remaining tags | New branches silently mishandled | Exhaustive match, explicit unknown-tag branch |
| "Ready" allowed to hold a rejection | Ambiguous invariants | `Ready(Quote)` only |
| One `Result` swallowing all exceptions | Loses cause and error distinction | Structured expected errors |
| Merging `Pending` into `Rejected` | Breaks review workflow | Separate variant |
| Adding a variant without API versioning | Old consumers break | Schema evolution plan |
| Open public subclasses on a closed sum | Cannot assume finite variants | Sealed / private constructors |
| Constructor allowing null payloads | Valid state becomes empty | Factory invariants |
| `match` callbacks writing DB directly | Side effects leak into core | Shell owns effects |
| Defining an unorganized 100-branch sum type | Hard to read and maintain | Group into nested sums and domain modules |
| Using a sum type where an enum suffices | Excessive boilerplate | Choose just enough abstraction |
| Testing only the happy-path branch list | Misses error/edge behaviors | Variant coverage and boundary tests |
| Assuming unknown serialized tags are valid | Produces invalid states | Decode into `Result<Variant,DecodeError>` |

**A good design is not just having three subclasses.** It has meaningful variant names, domain-accurate payloads, controlled construction, and exhaustive handling.

## 34. Exercises with Solutions

### Exercise 1. Product or sum?

A `Point(x,y)` holds both an x-coordinate and a y-coordinate. Which kind of type is this?

**Solution:** Product type, because `x` and `y` coexist in every `Point`: `Point = X × Y`.

### Exercise 2. Choice set of an authentication result

An authentication check returns one of `Authorized`, `Denied`, or `NeedsMfa`. Which kind of type is this?

**Solution:** A three-variant sum type. Each call results in exactly one of those three cases.

### Exercise 3. Counting boolean states

A class has 4 independent boolean flags. How many combinations exist?

**Solution:** \(2^4 = 16\). If the business only permits one of four states, the flags allow many invalid combinations.

### Exercise 4. Counting sum-type cardinality

Suppose `A` has 3 values and `B` has 5 values. How many values exist in `A + B` when tags are distinct?

**Solution:** `3 + 5 = 8`.

### Exercise 5. Counting product-type cardinality

With the same `A` and `B`, how many values exist in `A × B`?

**Solution:** `3 × 5 = 15`, because every `A` pairs with every `B`.

### Exercise 6. Why isn't `enum` enough for every outcome?

```text
ResultState = OK | ERROR
```

Suppose `OK` needs a `User`, and `ERROR` needs `ErrorDetails`.

**Solution:** An enum only represents tags; splitting payloads onto a shared object often introduces nullable fields. Use `Ok(User) | Err(ErrorDetails)` so payloads attach directly to the right branch.

### Exercise 7. Contradictory state of three booleans

```text
ready=true, rejected=true, review=false
```

**Solution:** If the three states are mutually exclusive, this combination is nonsensical. A sum type only permits constructing one variant per value.

### Exercise 8. Naming variants with dedicated payloads

A job can end successfully with output, fail with an error, or be cancelled with a reason.

**Solution:**

```text
JobOutcome =
    Succeeded(Output)
  | Failed(JobError)
  | Cancelled(CancelReason)
```

No class with three flags and three nullable fields is needed.

### Exercise 9. Distinguishing `Ready` from `NeedsReview`

Both branches contain a `Quote`; why not merge them?

**Solution:** Their workflow semantics differ: `Ready` allows proceeding to confirmation, while `NeedsReview` requires approval. Identical payload types do not make two tags equivalent.

### Exercise 10. What must constructors validate?

`Ready` is constructed from a `Quote` supplied by a caller.

**Solution:** If `Quote` is a required payload, the factory must forbid `null`. `Quote` itself must uphold invariants such as non-empty SKU, positive quantity, and non-negative total.

### Exercise 11. What can a Visitor return?

Can `match(Cases<R>)` return `String` and `Boolean`?

**Solution:** Yes, per call site and `Cases<R>` implementation. The generic `R` is the return type of processing the branches, not a fixed field of the sum type.

### Exercise 12. Why does Visitor reduce missed branches?

A `Cases<R>` declares three abstract methods, but an anonymous class only implements two.

**Solution:** The anonymous class does not fulfill the interface contract and fails to compile. When `Cases` is intentionally extended, implementations must be updated.

### Exercise 13. Does Java 17 have standardized exhaustive pattern switch?

**Solution:** Full pattern matching for `switch` was finalized in **Java 21**. Java 17 supports `sealed`/`record`, so do not write Java 21 pattern switch code and claim it runs without preview flags on JDK 17.

### Exercise 14. Why can adding `default` be disadvantageous?

A sealed switch handles `Email` and `Sms`, and the team later adds `Push`.

**Solution:** A catch-all `default` branch can mask the missing `Push` handler. When exhaustive handling over a closed variant set is desired, let the compiler surface new branches whenever possible.

### Exercise 15. Unknown tag in JSON input

```json
{"kind": "expired"}
```

The consumer only recognizes `ready`, `rejected`, and `needs_review`. What should happen?

**Solution:** Return a named decode error, or preserve an unknown branch at the transport layer per contract. Never treat an unknown tag as an existing known business state.

### Exercise 16. What forms does `Option<T>` take?

**Solution:** `None` or `Some(T)`. In a finite-cardinality model, it has `1 + |T|` values.

### Exercise 17. Is `Either<L,R>` only for errors?

**Solution:** No. `Left`/`Right` are simply two branches of a sum; error/success is just a common convention. For two peer domain alternatives, dedicated variant names can be clearer.

### Exercise 18. How many meaningful outcomes does `Result<Option<User>,Error>` have?

**Solution:** Three: `Err(error)`, `Ok(None)`, and `Ok(Some(user))`. It separates lookup failures from valid lookups that found no user.

### Exercise 19. Are `Option<List<T>>` and `List<Option<T>>` the same?

**Solution:** No. The first means **the entire list may be absent**; the second means **each slot in the list may be absent**.

### Exercise 20. Does `Result.flatMap` automatically catch all exceptions?

**Solution:** No. A callback throwing an exception can still escape unless the implementation catches it. `Result` models designed failures, not blanket `catch(Throwable)`.

### Exercise 21. Is every sum type a Monad?

**Solution:** No. `Result` and `Option` have familiar `flatMap` operations, but an arbitrary sum type does not automatically possess a meaningful, law-abiding `flatMap`.

### Exercise 22. Does a `Ready` decision mean inventory is reserved?

**Solution:** Not in the lab program. The decision is a value computed over a catalog snapshot; placing orders and reserving stock require transactions/adapters at the boundary.

### Exercise 23. Error precedence

SKU is empty and quantity is `0`. Which error branch does `decide` return first?

**Solution:** `Rejected(INVALID_SKU)`, because the code normalizes and checks SKU before quantity. Sum types do not sort errors automatically.

### Exercise 24. Outcome right at the threshold

Unit price `1000` cents, quantity `5`, review threshold `5000`. Which branch?

**Solution:** `Ready(Quote(total=5000))`, because the policy reviews when `total > 5000`, not `>=`.

### Exercise 25. Numeric overflow

`Product.unitPriceCents = Long.MAX_VALUE`, quantity `2`. What happens?

**Solution:** `Math.multiplyExact` throws `ArithmeticException`, which `decide` maps explicitly to `Rejected(AMOUNT_OVERFLOW)`.

### Exercise 26. `enum` or sum type?

A connection state only needs `CONNECTED`, `DISCONNECTED`, `CONNECTING` without branch-specific payloads.

**Solution:** An `enum` is likely sufficient. If `CONNECTED` requires a `Session` and `DISCONNECTED` requires a `DisconnectReason`, consider a sum type with payloads.

### Exercise 27. Business state pair

An `Approved` record has an `approvalId`, whereas `Draft` does not. What model fits?

**Solution:**

```text
DocumentState =
    Draft(DraftData)
  | Approved(ApprovalId, ApprovedData)
```

No nullable `approvalId` on a shared object is needed. State transitions still require validation, authorization, and concurrency checks.

### Exercise 28. Mistake when extending an enum

A team adds `ARCHIVED`, while an existing `switch` has `default -> ACTIVE`.

**Solution:** If `ARCHIVED` is not equivalent to `ACTIVE`, `default` hid an unhandled branch. Update and test every handler whose contract distinguishes `ARCHIVED`.

### Exercise 29. Does "closed world" fit dynamic plugins?

An API lets external plugins define arbitrary new command kinds.

**Solution:** A closed sum type directly may be too restrictive. Choose an extension interface/open dispatch, or an `Extension(pluginId,payload)` branch in the core sum with strict validation.

### Exercise 30. Why not compare every variant by `toString()`?

**Solution:** `toString()` is a display formatting string that may change or omit fields. Tests should compare tags, payloads, and invariants via value semantics or a visitor. Using a summary string in the demo is merely a lightweight convenience.

### Exercise 31. Using `null` for an "unknown" state

A system has a genuine `Unknown` state because an external source has not responded yet.

**Solution:** If `Unknown` is a meaningful business case, add an `Unknown` or `WaitingForSource` variant instead of encoding it as `null` and forcing callers to guess.

### Exercise 32. How to test all branches thoroughly

Each variant has its own factory/constructor; what should be tested?

**Solution:** Construct at least one valid value per variant, pass it through every handler, assert the exact output, and verify no handler assumes fields of another branch. Add null/invalid payload cases, unknown schema tag tests, and extension tests when adding a new variant.

## 35. Acceptance Test Matrix

For `SumTypeCheckoutDemo` and the catalog defined above:

| ID | Request | Expected |
| --- | --- | --- |
| T01 | SKU `" book-1 "`, quantity `3` | `Ready(total=3000)` |
| T02 | SKU `"BOOK-1"`, quantity `7` | `NeedsReview(total=7000,HIGH_VALUE)` |
| T03 | SKU `"BOOK-1"`, quantity `11` | `Rejected(INSUFFICIENT_STOCK)` |
| T04 | SKU `"BOOK-1"`, quantity `0` | `Rejected(INVALID_QUANTITY)` |
| T05 | SKU `null`, quantity `3` | `Rejected(INVALID_SKU)` |
| T06 | SKU `"UNKNOWN"`, quantity `3` | `Rejected(UNKNOWN_SKU)` |
| T07 | SKU `"HUGE"`, quantity `2` | `Rejected(AMOUNT_OVERFLOW)` |
| T08 | SKU `"BOOK-1"`, quantity `5` | `Ready(total=5000)` |
| T09 | SKU `"  "`, quantity `0` | `Rejected(INVALID_SKU)` due to precedence |
| T10 | SKU `"BOOK-1"`, quantity `-1` | `Rejected(INVALID_QUANTITY)` |
| T11 | SKU `"BOOK-1"`, quantity `1001` | `Rejected(INVALID_QUANTITY)` |
| T12 | Mutate original Map after snapshot creation | Decision still uses old snapshot |
| T13 | Factory `ready(null)` | Rejects null payload |
| T14 | `Quote` constructor with quantity `0` | Rejects invalid value |
| T15 | Visitor missing `needsReview` handler | Fails to compile |
| T16 | Java 21 adds variant without case or `default` | Compiler checks exhaustiveness |
| T17 | Unsupported JSON tag `"expired"` | Decode error per policy |
| T18 | Same output payload but different tags | Two distinct business outcomes |

T01–T08 have direct assertions in the complete program. T09–T18 are **extended test cases or API/toolchain verification scenarios** to be added per project requirements. This lesson does not claim to have executed the test suite or compiler checks on the reader's behalf.

### Useful property/invariant tests

- Every decision returned by `decide` belongs to **exactly one** variant.
- In `Ready`, `Quote` has a non-empty SKU, positive quantity, and non-negative total.
- In `Rejected`, `RejectionCode` and `field` are non-null.
- In `NeedsReview`, the quote is valid and the reason is non-null.
- Given the same catalog and policy snapshot, pure `decide` produces identical results by **tag and payload**.
- Adding/editing entries in the source Map **after** creating `CatalogSnapshot` does not change decisions computed from that snapshot.
- Visitor handlers can distinguish `Ready`, `Rejected`, and `NeedsReview` without inspecting null fields.

**Note:** the demo code does not implement value-based `equals` across all decision/payload types; tests can compare via Visitor/fields or implement proper `equals`/`hashCode` contracts. Do not compare two separate decision objects with `==` and conclude a pure function is broken.

## 36. Sum-Type Design Checklist Before Implementation

1. Are there genuinely multiple **mutually exclusive** cases?
2. Are all contract cases enumerated completely?
3. Does an older model permit meaningless "all flags off" or "multiple flags on" states?
4. Does the sum type's name reflect the business domain?
5. Do variant names clearly distinguish their meanings?
6. Is any variant merely a dummy placeholder to dodge `null` without clear semantics?
7. Does each branch's payload hold the exact fields it needs?
8. Should shared data live in an outer envelope or inside each payload?
9. Are coexisting fields grouped cleanly in product types?
10. Do constructors/factories guard payloads against invalid `null`s?
11. Does each payload enforce explicit domain invariants?
12. Is data deeply immutable enough to be shared safely?
13. Is an `enum` used instead when only payload-less tags are needed?
14. In Java 8, is there a Visitor or exhaustive branch dispatch mechanism?
15. In Java 17+, does the sealed hierarchy list all intended variants?
16. In Java 21+, are switches exhaustive and free of catch-all `default` clauses hiding new variants?
17. Is there a strategy for `null` at public boundaries?
18. Are external inputs validated before constructing variants?
19. Are `Result`/`Optional` being misused when the caller needs the reason for absence?
20. Are `Err` and `Ok(None)` kept distinct?
21. Are `Sum` and `Product` confused when nesting collections/optionals?
22. Is check ordering and error precedence explicitly documented?
23. Are there cases requiring error accumulation rather than fail-fast?
24. Are infrastructure errors prevented from being swallowed into fake domain codes?
25. Are pure decisions separated from databases and transactions?
26. For state transitions, is the source state validated?
27. Is optimistic locking/versioning protecting against concurrent updates?
28. Is a discriminator tag included in serialized formats?
29. Do unknown tags or malformed payloads yield explicit decode errors?
30. Is there a schema evolution strategy when adding new variants?
31. Does the API require dynamic plugins that make a closed type unsuitable?
32. Are there tests covering at least one case per branch and boundary conditions?
33. Are snapshot immutability and payload construction tested?
34. Are handlers/Visitors verified for exhaustiveness when variants are added?
35. Have allocation, dispatch, and latency been considered under high load?
36. Does the abstraction make the code clearer than the existing enum/null-check approach?

## 37. Summary: Express What Can Happen Directly in the Types

A product type expresses **"A and B coexist"**:

\[
Product(A,B) = A \times B
\]

A sum type expresses **"A or B, strictly one choice"**:

\[
Sum(A,B) = A + B
\]

In practice, a sum type typically has **multiple branches carrying dedicated payloads**:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

That model prevents contradictory flag combinations, clarifies what data exists in each state, and lets callers write a **match** covering every option. Java 8 can use a Visitor and tightly closed hierarchy; Java 17 provides `sealed`/`record`; Java 21 supports pattern `switch` with appropriate exhaustiveness checking.

`Option<T> = None | Some(T)`, `Either<L,R> = Left(L) | Right(R)`, and `Result<T,E> = Ok(T) | Err(E)` are foundational applications of sum-type thinking. They turn absence and failure into **typed data**, enabling function composition and case-by-case reasoning.

**However, sum types do not verify every business rule automatically.** Constructors must protect invariants, boundaries must validate data, serialization must manage tags/versions, and side effects still need transactions and cancellation per contract. A purely computed `Ready` branch only states that **given the input snapshot**, the request qualifies—not that payment was collected or inventory was reserved.

**Conclusion:** use sum types when a domain has mutually exclusive choices and each option requires distinct data or handling. Combining **sum types for alternatives**, **product types for coexisting fields**, and **pure functions/Visitors/pattern matching** for logic makes invalid states harder to express, branches easier to test, and system evolution safer to control.
