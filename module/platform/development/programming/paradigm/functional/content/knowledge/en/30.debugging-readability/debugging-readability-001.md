# Naming Transformations by Business Semantics

In a functional-style program, we often describe work as a chain of transformations: **receive data → validate → normalize → calculate → aggregate → return result**. Syntax like `map`, `filter`, `flatMap`, `reduce`, and `collect` expresses *how* steps are combined, but does not by itself tell the reader **why** those steps exist in the business domain.

For example:

~~~java
var result = rows.stream()
    .map(this::f)
    .filter(this::p)
    .map(this::g)
    .toList();
~~~

The snippet above is structurally valid, but cannot be read as a business rule. Renaming `f`, `p`, and `g` to names that express **semantics and contracts** can make a huge difference:

~~~java
var result = rows.stream()
    .map(this::parseImportedOrderLine)
    .filter(this::isEligibleForDiscount)
    .map(this::calculateDiscountedLine)
    .toList();
~~~

The reader immediately sees that this is **import order line → filter eligible lines → calculate discounted line**. However, clear names are only the starting point: if `parseImportedOrderLine` secretly writes to a database, or `calculateDiscountedLine` mutates the input object, the name can mislead the maintainer. **A good name must match actual behavior, data types, invariants, and side-effect boundaries.**

This lesson belongs to the **Debugging and Readability** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply *pure function* thinking, immutable data, higher-order functions, composition, and side-effect control to design function names that help **read, reason about, debug, test, and change software**. Examples use **Java 17**, including Java Streams, records, Optional, and standard functional interfaces.

Short code snippets illustrate individual ideas in their own context; where a snippet needs types or services introduced earlier, this will be stated explicitly. When assembling into a standalone program, keep only one definition per type and add the corresponding imports and enclosing class.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

- Name transformations after **domain actions and concepts**, rather than relying solely on `map`/`filter` operators.
- Distinguish the meanings of **parse, normalize, validate, qualify, derive, calculate, enrich, project, aggregate, format**.
- Use **input/output types** and record names to represent the states passed through a pipeline.
- Name predicates, reducers, and policies so that business conditions are readable.
- Write pipelines with **named pure functions** and identify where I/O, time, randomness, or mutable state exist.
- Distinguish **not found**, **invalid**, **infrastructure error**, and **pending** through names and types.
- Know when to use an inline lambda, method reference, named helper, or domain functional interface.
- Refactor an unreadable pipeline into easily testable steps without breaking order or semantics.
- Use function/variable names, checkpoints, and tests to isolate bugs instead of sprinkling arbitrary logs inside `map`.
- Avoid overly long names, overly technology-specific names, or names that promise guarantees the function does not uphold.

## 2. A Function Name Answers Three Questions

A useful transformation name should help the reader infer:

1. **What does the input mean right now?** A raw record from an external system, a valid customer ID, a calculated amount?
2. **What does the output change?** Data types parsed, format normalized, domain checked, totals summed?
3. **Does the function do anything besides transforming values?** Read from a database, send a notification, mutate state, read the current time?

Examples of different names for different contracts:

| Name | Reasonable expectation from the reader |
| --- | --- |
| `parseQuantity` | Convert text data into a number or report a syntax error |
| `validateQuantity` | Check a number against domain rules, e.g., must be positive |
| `normalizeSku` | Bring an SKU code into an agreed canonical form |
| `calculateLineSubtotal` | Compute line amount from quantity and unit price |
| `applyDiscountPolicy` | Compute result after applying a discount policy |
| `loadCustomerById` | May perform I/O to retrieve data |
| `toCustomerView` | Project domain data into a display representation |
| `sumPayableCents` | Aggregate payable amounts in cents |
| `saveOrder` | Has a side effect of persisting data |

Names do not replace function signatures. `calculateLineSubtotal` is better when returning a `Money` type or a `long` with a unit-specific name, rather than `Object`. Conversely, strong types cannot rescue a generic name like `processData` when the entire business logic lives inside one large method.

## 3. Distinguishing Algorithmic Vocabulary from Business Vocabulary

Reading:

~~~java
items.stream()
    .map(...)
    .filter(...)
    .reduce(...);
~~~

tells us the **shape of the computation**, but not yet the **business purpose**. Algorithmic vocabulary and domain vocabulary should complement each other:

| Algorithmic vocabulary | Question it answers | Possible domain names |
| --- | --- | --- |
| `map` | What is each element transformed into? | `toOrderSummary`, `calculateTax` |
| `filter` | Which elements are kept? | `isActiveSubscription`, `isPaymentOverdue` |
| `flatMap` | Which elements are expanded/flattened? | `lineItemsOfOrder`, `validationErrorsFor` |
| `reduce`/`fold` | How are elements combined? | `sumPayableCents`, `combineInventoryTotals` |
| `collect` | What result structure is built? | `groupOrdersByCustomerId` |
| `sort` | In what order? | `sortInvoicesByDueDate` |
| `anyMatch` | What existence condition? | `hasOverdueInvoice` |

A name like `mapProducts` still mostly names the **operator**, not the specific transformation. `toProductCard` indicates the *output*; `calculatePriceAfterPromotion` indicates the *rule*. However, there is no need to force every tiny lambda into a separate method when the expression is already clear:

~~~java
orders.stream()
    .map(Order::id)
    .toList();
~~~

`Order::id` already expresses extracting the order ID accurately. Adding an `extractOrderId` wrapper is only useful if that spot needs an additional contract/check or meaningful reuse.

## 4. Verb Table by Business Semantics

The following word groups are **not mandatory standards** in Java; they are working conventions that help a team align on meaning:

| Verb | Expectation | Example |
| --- | --- | --- |
| **parse** | Convert syntax/representation into a structured type | `parseQuantityText` |
| **normalize** | Bring the same meaning to a canonical representation | `normalizeSku` |
| **validate** | Check domain conditions; may return an error | `validateOrderLine` |
| **qualify** | Determine whether criteria/policy are met | `qualifyForPromotion` |
| **derive** | Infer new data from existing information | `deriveBillingPeriod` |
| **calculate** | Compute a quantity according to a rule | `calculateSubtotalCents` |
| **apply** | Apply a policy/rule to a value | `applyLoyaltyDiscount` |
| **project / to** | Select/reshape output data structure | `toInvoiceSummary` |
| **aggregate / sum / count** | Combine multiple values into a result | `sumPaidCents` |
| **group** | Group by a meaningful key | `groupOrdersByRegion` |
| **format** | Produce a human-readable/display representation | `formatMoneyForLocale` |
| **enrich** | Augment information from another source | `enrichOrderWithCustomer` |
| **load / fetch** | Retrieve data, usually involving I/O | `loadOrderById` |
| **persist / save / publish** | Cause an external side effect on the system | `persistValidatedOrder` |

### Boundaries between words matter deeply

`parseAmount("12.50")` might convert text into `BigDecimal`; `validatePositiveAmount` checks whether it is positive; `calculateTax` uses the valid amount; `formatAmountForDisplay` creates a string. If we lump all of these into `convertAmount`, it becomes hard to tell whether a failure occurred in syntax, business constraints, tax calculation, or display formatting.

**Do not use the word “normalize” to hide a meaning-changing conversion.** For example, converting a price from VND to USD at the current exchange rate is not merely normalizing representation: it is a **unit conversion with exchange-rate and time dependencies**, and must be named explicitly.

## 5. A Running Example: From Imported Order Line to Payable Amount

Suppose the system imports order line data via CSV/API. The input has `sku`, quantity, and unit price as strings. The business rules state:

- SKU is non-empty, **case-insensitive**, and stored in uppercase.
- Quantity is a positive integer.
- Unit price is provided **in cents** and cannot be negative.
- Line subtotal equals quantity multiplied by unit price, checking for `long` overflow.
- Lines with a pre-discount subtotal of **100,000 cents** or more receive a **10%** discount, using integer division rounded down to the nearest cent.
- Validated SKU and quantity must be preserved; no external data writes may occur during calculation.

This is the **hypothetical policy of the example**. In a real project, product codes might be case-sensitive; you must not convert `"abc"` to `"ABC"` if the contract forbids it.

Conceptual flow:

~~~text
RawLine
   │ parseRawLine
   ▼
ParsedLine
   │ normalizeSku
   ▼
ParsedLine (SKU in canonical form)
   │ validateOrderLine
   ▼
ValidatedLine
   │ calculatePricedLine
   ▼
PricedLine
   │ sumPayableCents
   ▼
long total cents
~~~

Each arrow's name describes **a small promise**. When a test fails, we know whether to inspect number parsing, SKU normalization, validation, the discount formula, or aggregation.

## 6. Data Modeling with Records Exposes Pipeline Stages

~~~java
record RawLine(
    String sku,
    String quantityText,
    String unitPriceCentsText
) {}

record ParsedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record ValidatedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    ValidatedLine {
        if (sku == null || sku.isBlank() ||
            quantity <= 0 || unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "invalid validated order line"
            );
        }
    }
}

record PricedLine(
    String sku,
    long subtotalCents,
    long discountCents,
    long payableCents
) {}
~~~

`RawLine` and `ParsedLine` do not claim to have passed domain rules. `ValidatedLine` has a compact constructor enforcing certain invariants, so **it is impossible to construct a `ValidatedLine` with a blank SKU or negative quantity** via the standard constructor. `PricedLine` carries calculated amounts, not a record meant for arbitrary price edits.

### Type names are part of the transformation name

Compare two signatures:

~~~java
Object process(Object data);

ValidatedLine validateOrderLine(ParsedLine line);
~~~

The second signature reveals the **before/after state of the transformation**. It lets the compiler check that the right step is called, lets the IDE display types, and helps tests write clear assertions.

**Note:** `ValidatedLine` in this example only checks non-blank, quantity, and unit price. It does **not yet** check that the SKU is uppercase per policy. If the type must guarantee *normalization as well*, you can add the invariant to the constructor or create a separate `NormalizedSku` type so no one bypasses the normalization step. Type names are only useful if invariants are actually enforced.

## 7. Writing Each Named Pure Transformation

The example below uses the records from section 6:

~~~java
import java.util.Locale;
import java.util.Objects;

final class OrderLineTransforms {
    private OrderLineTransforms() {}

    static ParsedLine parseRawLine(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        int quantity = Integer.parseInt(
            Objects.requireNonNull(
                raw.quantityText(), "quantityText"
            ).trim()
        );

        long unitPriceCents = Long.parseLong(
            Objects.requireNonNull(
                raw.unitPriceCentsText(), "unitPriceCentsText"
            ).trim()
        );

        return new ParsedLine(
            raw.sku(),
            quantity,
            unitPriceCents
        );
    }

    static ParsedLine normalizeSku(ParsedLine line) {
        Objects.requireNonNull(line, "line");

        String sku = Objects.requireNonNull(
            line.sku(), "sku"
        ).strip().toUpperCase(Locale.ROOT);

        return new ParsedLine(
            sku,
            line.quantity(),
            line.unitPriceCents()
        );
    }

    static ValidatedLine validateOrderLine(
        ParsedLine line
    ) {
        Objects.requireNonNull(line, "line");
        return new ValidatedLine(
            line.sku(),
            line.quantity(),
            line.unitPriceCents()
        );
    }

    static PricedLine calculatePricedLine(
        ValidatedLine line
    ) {
        Objects.requireNonNull(line, "line");

        long subtotal = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        );

        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;

        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PricedLine(
            line.sku(),
            subtotal,
            discount,
            payable
        );
    }

    static long sumPayableCents(
        java.util.List<PricedLine> lines
    ) {
        Objects.requireNonNull(lines, "lines");
        return lines.stream()
            .mapToLong(PricedLine::payableCents)
            .reduce(0L, Math::addExact);
    }
}
~~~

In the steps above, **there is no logging, HTTP, database access, clock reading, or mutation of input data**. For the same input, each function returns the same value or the same kind of error per Java 17 semantics. Throwing an exception on invalid input is a deterministic failure contract; it does not turn `validateOrderLine` into an external write operation.

### Names state exactly what is performed

| Function name | Input | Output / meaning |
| --- | --- | --- |
| `parseRawLine` | `RawLine` | `ParsedLine`, numeric fields parsed |
| `normalizeSku` | `ParsedLine` | `ParsedLine` with SKU in policy-defined canonical form |
| `validateOrderLine` | `ParsedLine` | `ValidatedLine` or domain error |
| `calculatePricedLine` | `ValidatedLine` | `PricedLine` with pre- and post-discount amounts |
| `sumPayableCents` | List of `PricedLine` | Total payable amount, in cents |

**Names must not “overpromise”.** `parseRawLine` does not verify SKU validity yet. `normalizeSku` does not check quantity. `validateOrderLine` does not perform pricing math. `calculatePricedLine` does not persist the order.

### Overflow checks in both line calculation and summation

`Math.multiplyExact` and `Math.addExact` throw `ArithmeticException` if the `long` range is exceeded. This is an intentional error policy for the example; in complex monetary systems, you must explicitly specify money types, rounding, bounds, and possibly use `BigDecimal` or named value objects.

## 8. Composing Pipelines Using Business Names

~~~java
import java.util.List;

List<RawLine> rawLines = List.of(
    new RawLine(" sku-1 ", "2", "60000"),
    new RawLine("sku-2", "1", "10000")
);

List<PricedLine> priced = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .map(OrderLineTransforms::normalizeSku)
    .map(OrderLineTransforms::validateOrderLine)
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();

long payableTotal =
    OrderLineTransforms.sumPayableCents(priced);

System.out.println(payableTotal); // 118000
~~~

Mental check:

- `SKU-1`: `2 × 60,000 = 120,000` cents, 10% discount = `12,000`, payable `108,000`.
- `SKU-2`: `1 × 10,000 = 10,000` cents, no discount, payable `10,000`.
- Total: `118,000` cents.

The names `priced` and `payableTotal` distinguish the **list of priced lines** from the **total payable amount**. Avoid naming a list `data2` or a total `result` when clearer domain terms exist.

### Why do method references fit?

The functions are single-argument transformations, for example:

\[
\operatorname{parseRawLine}: RawLine\rightarrow ParsedLine
\]
\[
\operatorname{validateOrderLine}: ParsedLine\rightarrow ValidatedLine
\]
\[
\operatorname{calculatePricedLine}:
ValidatedLine\rightarrow PricedLine
\]

`Stream.map` takes a corresponding `Function<T,R>`, so method references make the pipeline read like a sequence of **named steps**. You do not have to turn everything into subclasses or invent a custom pipeline framework.

## 9. Naming When Composing with `Function`

We do not always need a `Stream`. Higher-order functions allow composing transformations on **a single value**:

~~~java
import java.util.function.Function;

Function<RawLine, PricedLine> priceImportedLine =
    ((Function<RawLine, ParsedLine>)
        OrderLineTransforms::parseRawLine)
    .andThen(OrderLineTransforms::normalizeSku)
    .andThen(OrderLineTransforms::validateOrderLine)
    .andThen(OrderLineTransforms::calculatePricedLine);

PricedLine line = priceImportedLine.apply(
    new RawLine("sku-1", "2", "60000")
);
~~~

The name `priceImportedLine` expresses the **goal of the whole composition**, while the component names express **each processing step**. The type `Function<RawLine,PricedLine>` defines the outer contract.

### When not to turn it into a `Function`?

If the same pipeline is only called once and constructing a `Function` reduces readability, a regular method works fine:

~~~java
static PricedLine priceImportedLine(RawLine raw) {
    ParsedLine parsed =
        OrderLineTransforms.parseRawLine(raw);

    ParsedLine normalized =
        OrderLineTransforms.normalizeSku(parsed);

    ValidatedLine valid =
        OrderLineTransforms.validateOrderLine(normalized);

    return OrderLineTransforms.calculatePricedLine(valid);
}
~~~

A plain method is also a good abstraction. **Functional programming does not require storing every transformation in a `Function` variable**; what matters is separating well-defined behavior, making dependencies explicit, and avoiding unnecessary side effects.

## 10. `parse`, `normalize`, `validate` Are Not Synonyms

Suppose the input has `" 00012 "` for quantity and `" sku-7 "` for SKU.

**Parse** converts a representation into a type:

~~~java
int quantity = Integer.parseInt(" 00012 ".trim()); // 12
~~~

**Normalize** chooses a canonical representation for the same meaning:

~~~java
String sku = " sku-7 "
    .strip()
    .toUpperCase(java.util.Locale.ROOT); // SKU-7
~~~

**Validate** checks whether the data satisfies domain constraints:

~~~java
static int requirePositiveQuantity(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "quantity must be positive"
        );
    }
    return quantity;
}
~~~

Naming a single function `parseAndValidateAndSave` may match a rough description, but is usually a sign that **multiple responsibilities are lumped together**. When parsing fails, a syntax error must be distinguished from a positive-quantity violation; when saving fails, that is a separate I/O error.

### Invariants differ by order of execution

Some conditions must be checked **after** normalization. For example, SKU `"  "` becomes empty after `strip`, and then `validate` rejects it. If you validate characters first and normalize afterward, two versions might produce different outcomes.

**Clear step naming exposes business ordering**, rather than implying steps can be swapped arbitrarily.

## 11. Normalization Should Follow Stable Rules, Often Idempotent

An ideal normalization typically satisfies:

\[
\operatorname{normalize}(\operatorname{normalize}(x))
= \operatorname{normalize}(x)
\]

That is **idempotence**: normalizing a second time does not change a value already in canonical form.

For example:

~~~java
import java.util.Locale;

static String normalizeSkuText(String raw) {
    return java.util.Objects.requireNonNull(raw)
        .strip()
        .toUpperCase(Locale.ROOT);
}

String first = normalizeSkuText(" sku-7 ");
String second = normalizeSkuText(first);

System.out.println(first.equals(second)); // true
~~~

In a domain that specifies SKUs are case-insensitive, this operation makes sense. But `normalizeCustomerName` may need to preserve diacritics, spacing, and specific casing; forcing an entire person's name to uppercase can **lose information** and is no longer acceptable normalization.

### Naming after what is being normalized

- `normalizeSkuText`: clear name for an SKU string.
- `normalizePhoneNumberToE164`: use only when the implementation actually conforms to E.164 rules.
- `canonicalizeEmailDomain`: if only the domain part is normalized, do not call it `normalizeEmailAddress` in a broad sense without documenting the contract.
- `normalizeInvoiceStatus`: must specify legacy values and valid mappings.

The more specific standard a name carries, **the more strictly tests must verify that standard**. A function that merely calls `trim()` should not be named `toE164PhoneNumber`.

### When rules are versioned

Normalization or data classification policies can change over time. Parameters or configurations can be named explicitly:

~~~java
record SkuNormalizationPolicy(
    boolean caseInsensitive
) {}
~~~

If rules genuinely have multiple business versions, express the **policy** or **version** in data and tests; avoid creating a proliferation of `V2`, `New`, `Final` suffixes that do not explain the difference.

## 12. Predicates Should Read Like True/False Questions

Predicate names should reflect that the result is boolean, commonly using:

- `is...` — a property or state.
- `has...` — existence of an attribute.
- `can...` — permission or capability under a rule.
- `should...` — a policy decision.
- `matches...` — satisfies a pattern or condition.

Example:

~~~java
record Invoice(
    String id,
    long outstandingCents,
    boolean cancelled
) {}

static boolean isCollectible(Invoice invoice) {
    return !invoice.cancelled()
        && invoice.outstandingCents() > 0L;
}

long count = invoices.stream()
    .filter(InvoiceRules::isCollectible)
    .count();
~~~

`InvoiceRules` and `invoices` represent a class/list defined at the call site. Naming it `isCollectible` is more meaningful than `checkInvoice`, because it states the **selection rule**. Note explicitly that *collectible* in this example means “not cancelled and has a positive outstanding balance”; if the domain requires checking due dates, blocklists, or collection permissions, the name may remain, but **the implementation must fulfill the full contract**.

### Distinguishing `isValid` from `isEligible`

- `isValidOrderLine`: data satisfies basic constraints to continue processing.
- `isEligibleForPromotion`: valid data **qualifies for a promotion**.

An order can be **valid yet ineligible for a promotion**. Using `valid` for both meanings makes it easy for tests and readers to miss an important check.

### Sometimes a boolean is not enough

~~~java
boolean eligible = isEligibleForPromotion(order);
~~~

If the business needs to state the **rejection reason**, a named result type (such as `EligibilityDecision` containing a reason code) may be better than a boolean. Then `evaluatePromotionEligibility` communicates that the function **produces an informed decision**, not merely true/false.

## 13. Negative Names and Combined Conditions: Reducing Reading Load

Compare:

~~~java
if (!isNotAllowed(order)) {
    // Double negation hurts readability.
}
~~~

with:

~~~java
if (canSubmitOrder(order)) {
    // Affirmative condition is clearer.
}
~~~

Avoid double-negative names like `isNotInvalid`. If the domain term itself is genuinely negative (such as `isNonRefundable` by regulation), prefer the team's standard terminology and write tests for both branches.

### Composing predicates with higher-order functions

~~~java
import java.util.function.Predicate;

Predicate<Invoice> hasOutstandingBalance =
    invoice -> invoice.outstandingCents() > 0L;

Predicate<Invoice> isNotCancelled =
    invoice -> !invoice.cancelled();

Predicate<Invoice> isCollectible =
    hasOutstandingBalance.and(isNotCancelled);
~~~

`Predicate.and` expresses ordered **short-circuiting**: the second predicate is only called when the first returns true. For pure predicates, this mainly affects cost; for predicates with logging, network calls, or state mutation, **timing and effect counts** can differ.

Do not use a `Predicate` to perform a business action just because a method returns boolean. For example, `isPaymentProcessed` must not **quietly submit a payment request** when the reader expects a status check.

## 14. `map` Changes Values; `flatMap` Unwraps One Layer of Context

In Java, two operations look similar but have different contracts:

~~~java
import java.util.Optional;

record CustomerWithNickname(
    String id,
    Optional<String> nickname
) {}

CustomerWithNickname customer = new CustomerWithNickname(
    "c-1",
    Optional.of("An")
);

Optional<Optional<String>> nested =
    Optional.of(customer).map(CustomerWithNickname::nickname);

Optional<String> flat =
    Optional.of(customer).flatMap(CustomerWithNickname::nickname);
~~~

`map` preserves the structure of the returned value, so it can produce `Optional<Optional<String>>`. `flatMap` flattens when the mapper already returns an Optional.

### Method names must signal the right context type

~~~java
static Optional<Customer> findCustomerById(String id) {
    // Query via repository provided at the integration layer.
    throw new UnsupportedOperationException("illustrative");
}
~~~

If not found is a normal case, `find...` typically fits `Optional<Customer>`. If absence is a mandatory error, `requireCustomerById` may fit a contract that returns `Customer` or throws a meaningful error.

However, **verbs do not create a Java-wide standard contract**: teams may use `get...` with Optional or `find...` that throws an exception. What matters is **consistency across the codebase and clear documentation of behavior**.

### Using `flatMap` to traverse an optional relation

~~~java
import java.util.Optional;

record UserProfile(Optional<String> displayName) {}

static Optional<String> displayNameOf(
    Optional<UserProfile> profile
) {
    return profile.flatMap(UserProfile::displayName)
        .filter(name -> !name.isBlank());
}
~~~

The name `displayNameOf` describes the value extracted from the profile, while `Optional<String>` expresses that it may be absent. Do not call it `requireDisplayName` because in reality it **does not raise an error when the name is missing**.

## 15. Distinguishing Missing Data, Corrupt Data, and I/O Errors

Three situations can prevent a pipeline from producing a `Customer`:

1. No matching record exists.
2. A record exists, but its data is malformed.
3. The data source is unreachable.

If a method:

~~~java
Optional<Customer> loadCustomer(String id);
~~~

returns `Optional.empty()` for all three, the caller cannot tell **not found** apart from **system broken**. A distinct name like `findCustomerById` helps express absence, while **the signature/exception policy** must clarify the other two failure modes.

### Using a named error type when needed

~~~java
sealed interface CustomerLookupResult
    permits CustomerLookupResult.Found,
            CustomerLookupResult.NotFound,
            CustomerLookupResult.Failed {

    record Found(Customer customer)
        implements CustomerLookupResult {}

    record NotFound(String requestedId)
        implements CustomerLookupResult {}

    record Failed(String errorCode)
        implements CustomerLookupResult {}
}
~~~

A function named `lookupCustomer` returning `CustomerLookupResult` lets the caller branch explicitly. Still, `Failed` does not state whether the error belongs to **data** or **infrastructure**; if that distinction matters, use `InvalidData` and `Unavailable` variants or typed error codes.

### Avoiding an overly generic `Result` type

`Result<Object,String>` can reduce self-documentation if every error is just an arbitrary string. A `CustomerLookupResult` with named variants allows the compiler and IDE to participate in checking possible outcomes.

In **Functional Programming**, missing values and errors are treated as part of the data model where appropriate. **Names + types** must convey the policy together; good names cannot disguise an overly vague return type.

## 16. Naming Aggregations by Unit and Combination Rule

`reduce`/`fold` is a computation pattern, not a business name:

~~~java
long result = pricedLines.stream()
    .mapToLong(PricedLine::payableCents)
    .sum();
~~~

The name `result` does not say what is being aggregated. When the result is used in multiple places, we can write:

~~~java
long payableCents = pricedLines.stream()
    .mapToLong(PricedLine::payableCents)
    .reduce(0L, Math::addExact);
~~~

Or extract it into:

~~~java
static long sumPayableCents(
    java.util.List<PricedLine> lines
) {
    return lines.stream()
        .mapToLong(PricedLine::payableCents)
        .reduce(0L, Math::addExact);
}
~~~

`sumPayableCents` is better than `reduceLines` because the name states both the **aggregation operation** and the **unit**.

### Associativity contracts also matter for parallelization

For Java integer addition, grouping can affect overflow behavior if using `Math.addExact`; if all intermediate additions and totals remain within valid range, the result is unchanged. `double` exhibits rounding differences depending on grouping order, because floating-point addition is not strictly associative.

A name like `calculateAveragePrice` must specify whether it is weighted by quantity:

\[
\operatorname{weightedAverage}
=
\frac{\sum_i quantity_i \times unitPrice_i}
     {\sum_i quantity_i}
\]

This differs from the simple arithmetic mean of unit prices. If the business requires a weighted average, `calculateWeightedUnitPrice` is more accurate than `averagePrice`.

### Keeping identity values and domain errors explicit

For an empty list, `sumPayableCents` returns `0L` per the additive identity. For an average over an empty list, `0` cannot be picked as a default if the contract forbids it; return `OptionalDouble.empty()` or a typed error.

## 17. Names for Grouping, Sorting, and Data Selection

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Order(String orderId, String customerId, long totalCents) {}

static Map<String, List<Order>> groupOrdersByCustomerId(
    List<Order> orders
) {
    return orders.stream().collect(
        Collectors.groupingBy(Order::customerId)
    );
}
~~~

The name indicates the **grouping key**. A method named `groupOrders` does not say whether it groups by customer, status, country, or date.

### Is ordering part of the contract?

~~~java
import java.util.Comparator;
import java.util.List;

static List<Order> sortOrdersByTotalAscending(
    List<Order> orders
) {
    return orders.stream()
        .sorted(Comparator.comparingLong(Order::totalCents))
        .toList();
}
~~~

The name `sortOrdersByTotalAscending` clarifies both the field and sort direction. If you want a deterministic order when two totals are equal, add a tie-breaker:

~~~java
.sorted(
    Comparator.comparingLong(Order::totalCents)
        .thenComparing(Order::orderId)
)
~~~

This snippet is a **replacement for the `sorted(...)` call** in the previous example, not a standalone statement. If the business requires equal totals to be ordered by ascending ID, reflect the secondary order in the name or document it in the contract/tests.

### Naming by purpose rather than mechanics

`getTopTenOrdersByValue` can be clearer than `sortOrdersThenLimit` when **“top 10”** is business terminology. Still, the definition of “top” must clarify descending order, tie-breaking criteria, and whether cancelled orders are excluded. A short name does not replace specifying the rule.

## 18. Using Intermediate Variable Names to Isolate Bugs

Not every pipeline must be a single multi-line expression.

~~~java
List<ParsedLine> parsed = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .toList();

List<ParsedLine> normalized = parsed.stream()
    .map(OrderLineTransforms::normalizeSku)
    .toList();

List<ValidatedLine> validated = normalized.stream()
    .map(OrderLineTransforms::validateOrderLine)
    .toList();

List<PricedLine> priced = validated.stream()
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();
~~~

In a simple chain, this creates extra intermediate collections that may be unnecessary. However, when **investigating a bug** in SKU normalization or discounts, the variables `parsed`, `normalized`, `validated`, and `priced` serve as **logical checkpoints** to compare each stage's result.

**The choice is a trade-off**, not an absolute rule:

- **Short, clear production pipeline:** chain directly to reduce boilerplate.
- **Business flow with many important rules:** splitting functions/naming steps can improve readability.
- **In tests/debugging:** separating checkpoints helps pinpoint which step is wrong.
- **Under heavy workloads:** weigh the cost of intermediate collections; measure when it matters.

### Variable names must indicate the state already achieved

`validated` is only accurate if validation **has already succeeded** on every element. Do not name raw data `validatedOrders` just because “it will be validated in the next step”.

If validation returns a collection of errors rather than throwing an exception, name the result `ValidationReport` or `List<ValidationResult]`, rather than `validated` when invalid records remain inside.

## 19. Data Projections Should State Output Purpose

A transformation from domain to view/DTO can be named:

~~~java
record OrderSummary(
    String orderId,
    long totalCents
) {}

static OrderSummary toOrderSummary(Order order) {
    return new OrderSummary(
        order.orderId(),
        order.totalCents()
    );
}
~~~

`toOrderSummary` reveals that this is a **data projection**; it creates no side effects and does not mutate the order. A name like `convertOrder` is less informative because it does not say **what form** it converts into.

### Distinguishing mapping from publishing actions

~~~java
OrderSummary view = toOrderSummary(order);
publisher.publishOrderSummary(view);
~~~

Two distinct steps:

1. `toOrderSummary`: pure, returns data.
2. `publishOrderSummary`: performs the side effect of sending a message.

Do not name a method `toOrderSummary` if it both maps and sends a message, because readers will not expect side effects from the verb `to`.

### Avoid overusing technology-coupled names

If the same projection is reused in multiple places, `toOrderSummary` may be more stable than `toKafkaOrderMessage`. But if the schema is Kafka-specific and versioned independently of the domain, `toOrderCreatedEventV1` may be more accurate.

Name according to the **actual data contract**, not mechanically after a framework.

## 20. Distinguishing `enrich`, `derive`, and `load`

All three can “add data”, yet have different costs and dependencies:

~~~java
record Customer(String id, String tier) {}
record OrderWithCustomer(Order order, Customer customer) {}
~~~

**Derive**: compute from what is already present.

~~~java
static boolean isPriorityCustomer(Customer customer) {
    return "GOLD".equals(customer.tier());
}
~~~

**Enrich**: combine data from multiple sources **already in hand**, which can be pure:

~~~java
static OrderWithCustomer enrichOrderWithCustomer(
    Order order,
    Customer customer
) {
    return new OrderWithCustomer(order, customer);
}
~~~

**Load**: retrieve data from an external source, typically involving I/O:

~~~java
interface CustomerRepository {
    java.util.Optional<Customer> findById(String id);
}
~~~

If `enrichOrderWithCustomer` calls the repository itself, the name is not necessarily wrong in every codebase, but it obscures the I/O source; you can use `loadAndAttachCustomer` or separate the two calls explicitly:

~~~java
Customer customer = repository.findById(order.customerId())
    .orElseThrow(() ->
        new IllegalArgumentException("customer not found")
    );

OrderWithCustomer enriched =
    enrichOrderWithCustomer(order, customer);
~~~

Here `repository` is an externally injected implementation; naming it `load...`/`find...` is a **project convention**. Separating I/O from data combination makes it possible to test the transformation without a database.

### Heavy computations can still be pure

A function computing a large matrix from its inputs can be CPU-intensive yet still pure. A function reading a cache in a few microseconds can be impure because it depends on mutable state. **Cost is not the criterion for purity**; names should indicate dependencies or effects when they matter.

## 21. Names Must Expose Side-Effect Boundaries

Compare:

~~~java
Invoice result = processInvoice(invoice);
~~~

`processInvoice` is too generic: it might only compute amounts, or it might update status or send an email. If the actual behavior is **deducting inventory and persisting an invoice**, express it with a clearly named API:

~~~java
InvoiceDecision decision = calculateInvoiceDecision(invoice);
invoiceRepository.save(decision.invoice());
eventPublisher.publish(decision.event());
~~~

`InvoiceDecision`, `invoiceRepository`, and `eventPublisher` are illustrative application-layer types/objects. The key point is making clear **where calculation happens** and **where external writes happen**.

### Never let `calculate` hide a write call

~~~java
// Counter-example:
static long calculateBalance(Account account) {
    account.setBalance(account.getBalance() - 100L);
    return account.getBalance();
}
~~~

The method `calculateBalance` **mutates** `account`; callers might think they are only reading a value without modifying the account. If the business genuinely requires an update, `debitAccount` or `applyDebit` matches the behavior better, while also calling attention to immutability, transactions, and state ownership.

### Command–query separation as a code-reading convention

| Category | Example | Expected observation |
| --- | --- | --- |
| **Query** | `findInvoiceById`, `getAvailableBalance` | Reads/returns data; does not arbitrarily mutate business state |
| **Pure transformation** | `calculateDueCents`, `toInvoiceView` | Input → output; no I/O |
| **Command** | `persistInvoice`, `publishPaymentEvent` | Has effects on external systems |

A query like `findInvoiceById` **may still read a database**, so it is not a pure function. “Query” does not mean “no I/O”; it primarily means **making no business state changes** per its contract.

Clear names aid debugging: if a balance is modified unexpectedly, inspect commands; if an amount is miscalculated, inspect calculation functions first.

## 22. Time and Randomness: Tie Names to Passed-In Values

A function named `isExpired` might read the system clock:

~~~java
static boolean isExpired(java.time.Instant expiresAt) {
    return java.time.Instant.now().isAfter(expiresAt);
}
~~~

This check's result depends on when it is called, so it is not pure with respect to `expiresAt`. To make it easy to reason about and test:

~~~java
import java.time.Instant;

static boolean isExpiredAt(
    Instant expiresAt,
    Instant checkedAt
) {
    return !checkedAt.isBefore(expiresAt);
}
~~~

The name `isExpiredAt` and parameter `checkedAt` make the **reference point in time** explicit. The policy here considers a token expired **right at `checkedAt == expiresAt`**.

~~~java
import java.time.Instant;

Instant expiresAt =
    Instant.parse("2026-01-01T12:00:00Z");

System.out.println(isExpiredAt(
    expiresAt,
    Instant.parse("2026-01-01T11:59:59Z")
)); // false

System.out.println(isExpiredAt(
    expiresAt,
    Instant.parse("2026-01-01T12:00:00Z")
)); // true
~~~

At the orchestration layer, you can obtain `Instant now = clock.instant()` and pass it into the pure core. `clock` belongs to the supplied dependencies rather than appearing secretly inside `isExpiredAt`.

### Randomness is also a dependency

A `generateOrderId` function reading a random number generator is not deterministic with respect to its inputs. You can separate:

~~~java
static String formatOrderId(long sequenceNumber) {
    return "ORD-" + sequenceNumber;
}
~~~

`formatOrderId` merely formats an existing value into a string. Generating a safe sequence across concurrent requests is **a separate responsibility**, typically residing in a repository or ID service.

**Do not merely rename `randomOrderId` to `pureOrderId` to make it pure.** Purity comes from how data is used, not from the label.

## 23. Units and Rounding Policies Must Appear in Names or Types

The variable:

~~~java
long amount = 1000L;
~~~

does not say whether 1000 means **cents, VND, USD, seconds, or milliseconds**. In a monetary domain, use value objects or specific variable/field names:

~~~java
record MoneyCents(long amountCents) {
    MoneyCents {
        if (amountCents < 0L) {
            throw new IllegalArgumentException(
                "negative amount"
            );
        }
    }
}

MoneyCents shippingFee = new MoneyCents(500L);
~~~

When working with multiple currencies, a record with only `long amountCents` lacks a **currency**. Use a type containing `Currency` and minor-unit rules; never assume every currency has two decimal places.

### Function names should state rounding mode when it is a critical policy

~~~java
static long calculateTenPercentDiscountRoundedDown(
    long subtotalCents
) {
    if (subtotalCents < 0L) {
        throw new IllegalArgumentException("negative subtotal");
    }
    return subtotalCents / 10L;
}
~~~

`calculateTenPercentDiscountRoundedDown` is fairly long, yet in a domain with multiple rounding policies it states what is essential. If the system defines `DiscountPolicy.STANDARD` with a documented rounding contract, `calculateDiscountCents` combined with a named policy may be easier to maintain.

### Avoid names that conflate pre- and post-discount totals

| Ambiguous name | More specific name |
| --- | --- |
| `price` | `unitPriceCents` |
| `total` | `subtotalCents` or `payableCents` |
| `discount` | `discountCents` or `discountRate` |
| `time` | `issuedAt`, `expiresAt`, `processingDurationMillis` |
| `count` | `eligibleOrderCount` |
| `rate` | `taxRate`, `exchangeRateAtSettlement` |

Notice that `discountRate` may be a decimal like `0.10`, while `discountCents` is an absolute monetary amount. Clear names reduce the risk of **multiplying by a rate by mistake or subtracting a discount twice**.

## 24. Higher-Order Functions and Domain Policies: Naming a Behavior Object

When multiple places share a policy, you can define a functional interface:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    long calculateDiscountCents(long subtotalCents);
}
~~~

Naming `DiscountPolicy` and `calculateDiscountCents` carries richer semantics than `Function<Long,Long>` in a domain with many `long` quantities. Implementations:

~~~java
DiscountPolicy tenPercentIfEligible = subtotalCents ->
    subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;

DiscountPolicy noDiscount = subtotalCents -> 0L;
~~~

A higher-order function using the policy:

~~~java
static long calculatePayableCents(
    long subtotalCents,
    DiscountPolicy policy
) {
    long discount = policy.calculateDiscountCents(subtotalCents);

    if (discount < 0L || discount > subtotalCents) {
        throw new IllegalArgumentException(
            "discount is outside allowed range"
        );
    }

    return Math.subtractExact(subtotalCents, discount);
}
~~~

`calculatePayableCents` does not need to know whether the policy computes discounts by membership tier, promo code, or subtotal threshold. It only enforces the invariant: **discount is non-negative and does not exceed subtotal**.

### Naming policies by actual conditions

`tenPercentIfEligible` is still somewhat vague: *eligible* based on what? If the threshold is domain-fixed, `tenPercentForSubtotalsAtLeast100000Cents` may be more exact, though long. A balanced option is:

~~~java
DiscountPolicy highValueOrderDiscount = subtotalCents ->
    subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;
~~~

and defining `highValue` in documentation and policy tests. When the threshold is configurable, name the data `minimumEligibleSubtotalCents`.

**You do not need a `HighValueOrderDiscountPolicyImpl` class if a named lambda with a clear contract suffices.** However, if the policy has a lifecycle, stateful memory, multiple operations, or DI/authorization requirements, a richer class or interface may be justified.

## 25. Function Names and Error Messages Must Agree

An error like:

~~~text
Exception in thread "main":
  java.lang.IllegalArgumentException: invalid data
~~~

does not show which step or field failed. Clear function names already help the stack trace, and errors should also carry **the right level of information**:

~~~java
static int parseQuantityText(String text) {
    try {
        return Integer.parseInt(
            java.util.Objects.requireNonNull(text).trim()
        );
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "quantityText must be an integer", ex
        );
    }
}
~~~

The name `parseQuantityText` matches a syntax error. This function **does not yet** check for positivity; the `quantity <= 0` error belongs in `validatePositiveQuantity`.

### Error codes should have stable names

In systems with APIs, UIs, or multiple languages, domain errors can use:

~~~java
enum OrderLineErrorCode {
    INVALID_QUANTITY_FORMAT,
    QUANTITY_NOT_POSITIVE,
    NEGATIVE_UNIT_PRICE,
    INVALID_SKU,
    SUBTOTAL_OVERFLOW
}
~~~

Stable error codes are more useful than forcing callers to parse message strings. `NumberFormatException` and `ArithmeticException` can be translated into domain error types at an **appropriate boundary**, without having to catch every exception inside each small lambda.

### Avoid writing sensitive data into error messages

Do not include passwords, access tokens, card numbers, or full user requests in messages or logs. The function name and error code are usually enough to identify the **failure category**; sensitive details must be redacted per system policy.

## 26. Using Names to Debug Without Turning `Stream.map` into a Logger

Sometimes authors write:

~~~java
stream.peek(System.out::println)
    .map(this::calculatePrice)
    .toList();
~~~

`peek` can be useful for temporary observation in some situations, but is unsuitable as a **mandatory audit or logging mechanism**. Streams are lazy; terminal operations may short-circuit or optimize away steps, and parallel pipelines may run callbacks out of order.

### Do not use `peek` to uphold a business invariant

~~~java
long count = java.util.stream.Stream.of("A", "B", "C")
    .peek(value -> audit(value))
    .count();
~~~

This is a **counter-example** with an illustrative `audit` call. With a sized Stream source and certain operation combinations, the implementation is allowed to optimize `count` without traversing every element; you must not rely on `peek` to guarantee `audit` was called three times.

Instead, a pure pipeline returns values or commands, and the **imperative shell** handles logging/auditing under an explicit contract.

### Log at boundaries with business identifiers

~~~java
PricedLine priced = priceImportedLine(raw);

logger.debug(
    "priced order line, sku={}, payableCents={}",
    priced.sku(),
    priced.payableCents()
);
~~~

Here `logger` is a dependency of the orchestration layer, not a hidden field inside `OrderLineTransforms`. The log confirms **completion of the pricing step**, while pure tests verify the computed values.

If prices or SKUs are sensitive data in a given system, replace them with appropriate correlation IDs or redacted identifiers; do not assume every business field is safe to log.

## 27. Test Checkpoints Are More Reliable Than Ad-Hoc Logs

A systematic debugging approach is to write tests for **each named transformation**:

~~~java
RawLine raw = new RawLine(" sku-1 ", "2", "60000");

ParsedLine parsed = OrderLineTransforms.parseRawLine(raw);
if (parsed.quantity() != 2) {
    throw new AssertionError("parse quantity");
}

ParsedLine normalized =
    OrderLineTransforms.normalizeSku(parsed);
if (!"SKU-1".equals(normalized.sku())) {
    throw new AssertionError("SKU normalization");
}

ValidatedLine validated =
    OrderLineTransforms.validateOrderLine(normalized);

PricedLine priced =
    OrderLineTransforms.calculatePricedLine(validated);

if (priced.subtotalCents() != 120_000L ||
    priced.discountCents() != 12_000L ||
    priced.payableCents() != 108_000L) {
    throw new AssertionError("pricing policy");
}
~~~

This test pinpoints **the exact step** that fails. If parsing fails, you do not need to suspect the database; if pricing is wrong, inspect `calculatePricedLine`.

### Test names should state scenario and outcome

Example with JUnit (illustrative method names):

~~~java
// @Test
// void normalizeSku_removesSurroundingWhitespaceAndUppercases() { ... }
//
// @Test
// void validateOrderLine_rejectsNonPositiveQuantity() { ... }
//
// @Test
// void calculatePricedLine_appliesTenPercentAboveThreshold() { ... }
//
// @Test
// void sumPayableCents_rejectsOverflow() { ... }
~~~

Avoid naming every test `test1`, `test2`, or `shouldWork`. When CI reports a failure, the test name should tell the team **which promise was just broken**.

### Reading tests is also reading the business specification

If the requirement says “reaches the threshold from 100,000 cents”, then **99,999, 100,000, and 100,001** must all be tested. A test using only 120,000 can miss a `>` vs `>=` bug.

## 28. Property-Based Thinking: Checking Laws, Not Just Examples

Named functions allow stating **testable laws**:

### Law 1 — Idempotent normalization

\[
\forall s,\quad normalizeSkuText(normalizeSkuText(s))
= normalizeSkuText(s)
\]

(over the valid input domain permitted by the contract).

### Law 2 — Payable equals subtotal minus discount

\[
payableCents = subtotalCents - discountCents
\]

with `0 ≤ discountCents ≤ subtotalCents`.

### Law 3 — Non-negativity

\[
quantity>0,\ unitPriceCents\geq0
\Longrightarrow
subtotalCents\geq0
\]

under the condition that multiplication **does not overflow** `long`.

### Law 4 — Independent line summation

If line totals are in valid range and do not overflow:

\[
sumPayableCents(A\mathbin{+\!\!+}B)
= sumPayableCents(A)+sumPayableCents(B)
\]

where `+\!\!+` denotes list concatenation.

These laws do not mean a `long` addition using `Math.addExact` always yields the same result if an intermediate sum overflows: **the non-overflow precondition must be stated explicitly**.

### A check in plain Java

~~~java
import java.util.List;

static void verifyPricingInvariants() {
    List<RawLine> samples = List.of(
        new RawLine(" a ", "1", "99999"),
        new RawLine("b", "1", "100000"),
        new RawLine("c", "3", "50000")
    );

    for (RawLine raw : samples) {
        PricedLine line = priceImportedLine(raw);

        if (line.payableCents() !=
            line.subtotalCents() - line.discountCents()) {
            throw new AssertionError("payable invariant");
        }

        if (line.discountCents() < 0L ||
            line.discountCents() > line.subtotalCents()) {
            throw new AssertionError("discount invariant");
        }
    }
}
~~~

This checks a fixed sample set and is not itself a property-based testing framework. A tool like jqwik can generate many cases and shrink counter-examples, yet **the laws belonging to the business contract** still have to be defined by the author.

## 29. Refactoring an Unreadable Pipeline Without Changing Semantics

An initial snippet:

~~~java
List<PricedLine> priced = rawLines.stream()
    .map(x -> {
        int q = Integer.parseInt(x.quantityText().trim());
        long p = Long.parseLong(x.unitPriceCentsText().trim());
        String s = x.sku().strip().toUpperCase(
            java.util.Locale.ROOT
        );

        if (s.isBlank() || q <= 0 || p < 0) {
            throw new IllegalArgumentException("invalid");
        }

        long t = Math.multiplyExact((long) q, p);
        long d = t >= 100_000L ? t / 10L : 0L;
        return new PricedLine(s, t, d, t - d);
    })
    .toList();
~~~

It may work for sample data, but a large lambda forces the reader to:

- Deduce the meanings of `q`, `p`, `s`, `t`, and `d`.
- Find where parsing ends and domain checks begin.
- Spot the SKU uppercase rule.
- Identify the discount threshold and rounding rule.
- Trace overflow and `NumberFormatException`, `NullPointerException`, `IllegalArgumentException` paths.

A version split into existing steps:

~~~java
List<PricedLine> priced = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .map(OrderLineTransforms::normalizeSku)
    .map(OrderLineTransforms::validateOrderLine)
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();
~~~

### Renaming does not mean changing behavior

Both versions **must be tested for equivalence** on valid inputs, invalid inputs, and boundary values. Differences can arise in:

- Exception location/type when an input has multiple errors.
- Handling of a null SKU.
- Subtraction overflow checking (the refactored version uses `Math.subtractExact`).
- Timing of callback invocations if the terminal operation or pipeline changes.
- Trim/strip, Unicode, or uppercase policies.

Splitting steps is an opportunity to **clarify the contract**, not license to silently alter requirements. When old behavior is unclear, write tests capturing intended behavior first, and agree on which changes are **bug fixes** versus pure **refactors**.

### Safe refactoring sequence

1. **Capture the existing contract** with tests for values, errors, and important effect ordering.
2. **Name temporary variables** by unit/concept for immediate readability.
3. **Extract pure helpers** first, without mixing in I/O.
4. **Separate parse, normalize, validate, calculate** when they are distinct responsibilities.
5. **Name records for data states** and enforce invariants at boundaries.
6. **Reassemble the pipeline** using method references or a named orchestration function.
7. **Re-verify correctness** on normal, boundary, and error cases.
8. **Measure performance** if the change adds copying/boxing or sits on a hot path.

Avoid changing SQL, caching, retries, or business rules in the same change just to “simplify” review.

## 30. Function and Type Names Must Be Consistent Across Layers

A system often has:

~~~text
HTTP/CSV input
    │
    ▼
RawOrderLineDto
    │ parseOrderLineDto
    ▼
ParsedOrderLine
    │ normalizeOrderLine
    ▼
NormalizedOrderLine
    │ validateOrderLine
    ▼
ValidatedOrderLine
    │ calculateOrderLinePrice
    ▼
PricedOrderLine
    │ toOrderLineResponse
    ▼
OrderLineResponse
~~~

Record names may be long, yet they expose **before/after** state. A small system does not necessarily need seven records; create them only when distinguishing states prevents real bugs or improves the API.

### Especially ambiguous names

| Name | What to ask before using? |
| --- | --- |
| `Order` | Is the order draft, pending, paid, or cancelled? |
| `Price` | Unit price, post-discount price, line total, or order total? |
| `Balance` | Current, available, or reserved balance? |
| `User` | Auth identity data, user profile, or DB record? |
| `Status` | Provider status or normalized domain status? |
| `Result` | Success value, error, or multi-line report? |
| `Date` | Calendar date in which timezone, or an absolute instant? |
| `Count` | Input element count, valid count, or processed count? |

For example, a payment processing pipeline might need:

~~~java
record PaymentRequested(String requestId, long amountCents) {}
record PaymentAuthorized(String authorizationId) {}
record PaymentCaptured(String captureId) {}
~~~

These names expose **distinct business states**, not three arbitrary labels for the same object. If an `authorizePayment` function returns `PaymentCaptured`, that is a sign the contract may be wrong or the function name misrepresents the action.

### Do not “type” via casts instead of validation

Writing `(ValidatedOrderLine) data` or using an unchecked public constructor to “rename a state” does not actually validate the data. **Invariants must be established by behavior**, not merely by type names.

## 31. Maintain a Shared Business Glossary Within the Team

Naming is valuable when **maintainers share the same meaning**. This connects to *ubiquitous language* in Domain-Driven Design: terminology in code, tests, documentation, and discussions with domain experts should be consistent.

Example terms a team should agree on:

| Term | Definition in the example domain |
| --- | --- |
| **Subtotal** | Total before subtracting promotions |
| **Discount** | Reduction amount, calculated in cents |
| **Payable** | Amount due after discounts |
| **Eligible** | Meets criteria for a policy |
| **Validated** | Satisfies defined input constraints |
| **Normalized** | Brought into canonical form; not necessarily valid |
| **Committed** | State persisted/recorded per policy |
| **Published** | Message dispatched/recorded per publisher contract |

A project might use `netAmount` instead of `payableCents`, provided it has a clear definition: in accounting, “net” can mean different things depending on taxes, fees, and promotions.

### Names are also contracts that need review

When a requirement changes from “10% off subtotal” to “10% off after tax”, reviewers should check whether names like `calculateDiscountCents` or `applyPromotionBeforeTax` are still accurate. A name that no longer matches its implementation raises the risk of **debugging under false assumptions**.

### Keep terminology consistent

Whether a team writes identifiers in English or another agreed language, what matters is **one term per stable meaning**. Avoid calling the same entity `customer` in one place, `client` in another, and `member` in a third when no business distinction exists.

## 32. When to Use Inline Lambdas vs. Named Extractions?

Optimizing readability does not mean creating lots of tiny methods:

~~~java
// Clear and short; no helper needed:
orderIds.stream().map(String::trim).toList();
~~~

Compared to:

~~~java
// Extraction is only useful if domain policy is added:
orderIds.stream()
    .map(OrderIds::normalizeExternalId)
    .toList();
~~~

If `normalizeExternalId` only calls `trim` and the project attaches no special normalization semantics to it, the new name can introduce unnecessary **indirection**. But if the rule also checks characters, Unicode normalization, casing, or partner format, a named helper becomes very valuable.

### Practical rules for extracting

Consider extracting when:

1. An expression represents a **named business rule**.
2. The same rule appears in multiple places.
3. There are error/boundary cases worth testing independently.
4. The expression contains multiple operations that obscure the pipeline's main intent.
5. The new name clarifies **behavior, units, or dependencies**.
6. The team frequently needs to debug at that specific step.

Do not extract solely because a lambda exceeds one line, or to obey a rule like “every method has at most one statement”. Optimize for **time to understand correctly and change safely**.

### Avoid names that restate the entire statement

`addOneToIntegerAndReturnResult` is hardly better than `increment`. `filterListByNotCancelledAndPositiveOutstandingAmount` may be too verbose if the domain already has the concept `collectibleInvoice`.

A short name grounded in domain terminology with clear tests and contracts is usually better than a long, vague English sentence.

## 33. Readability and Performance Are Not Opposite Extremes

In Java, extracting functions does not automatically mean significant runtime call overhead: **the JIT can inline** small methods. Still, do not treat that as a guarantee that every wrapper or closure is free.

Trade-offs include:

- **A fused Stream pipeline** can avoid allocating multiple intermediate collections.
- **List checkpoint variables** improve observability, yet can increase allocation on large datasets.
- **Primitive streams** such as `IntStream`/`LongStream` can reduce boxing compared to `Stream<Integer>`.
- **Named functions** are often easier to profile semantically than one giant lambda, though profiler method display still depends on the compiler and JIT.
- **Pure functions** are easier to parallelize than state-mutating callbacks, though parallelization still carries overhead and resource limits.
- **Keeping I/O at the boundary** helps separate database slowness from pricing calculation slowness.

### Name steps so you measure the right code

~~~java
long subtotalCents = calculateSubtotalCents(validatedLine);
long discountCents = discountPolicy
    .calculateDiscountCents(subtotalCents);
long payableCents = Math.subtractExact(
    subtotalCents,
    discountCents
);
~~~

This snippet clarifies **three stages**; when metrics show timeouts in the repository, do not optimize `calculateSubtotalCents` before measuring. Conversely, if profiling proves the calculation runs millions of times and boxing dominates, you can refactor while preserving domain names using primitive APIs.

Benchmarks must preserve **the same results and dependencies** before concluding one version is faster. Names help the team identify *which operation is being measured*, not serve as proof of speed.

## 34. Naming Selection Matrix by Contract

| Question | Good phrasing | Avoid |
| --- | --- | --- |
| External representation into Java type? | `parseImportedQuantity` | `fixData` |
| Bring code into canonical form? | `normalizeSku` | `cleanAll` |
| Check invariants? | `validateOrderLine` | `doCheck` |
| Select eligible items? | `isEligibleForPromotion` | `flag` |
| Compute amount for one line? | `calculateLineSubtotalCents` | `transformLine` |
| Aggregate amounts across lines? | `sumPayableCents` | `reduceData` |
| Project domain to response? | `toOrderSummary` | `changeOrder` |
| Augment with already-known data? | `enrichOrderWithCustomer` | `updateOrder` if not mutating |
| Load from storage? | `findOrderById`/`loadOrderById` | `mapOrder` |
| Send message? | `publishOrderCreatedEvent` | `processOrder` |
| Check expiration at a timestamp? | `isExpiredAt` | `isExpired` with hidden clock |
| Compute via a policy? | `calculateDiscountCents` | `applyFunc` |
| Return typed error? | `lookupCustomer` → `CustomerLookupResult` | `getData` → `Object` |

This matrix is a guide for **how to think**, not a rigid rule forcing prefixes on every method. Sometimes `Order::totalCents` suffices, sometimes `convertTo...` is the team's agreed term, and sometimes an operation needs permission or transaction details in its contract.

## 35. Common Naming Mistakes

| Mistake | Why it hurts readability/debugging | How to fix |
| --- | --- | --- |
| `process`, `handle`, `doWork` everywhere | Does not state output or side effects | Name specific domain behavior |
| `f`, `g`, `x1`, `data2` in long logic | Reader must infer meaning from implementation | Use `validated`, `priced`, `payableCents` |
| `mapOrders` when actually calling DB | Hides I/O behind Stream | Separate `load...` and `to...` |
| `isValid` when actually checking promo eligibility | Conflates validation with eligibility | `isEligibleFor...` |
| `normalize` that applies FX rates or discounts | May alter data meaning | `convert...`/`apply...` with explicit policy |
| `parse` that also writes data | Mixes syntax with side effects | Separate `parse...` and `persist...` |
| `calculate` that mutates mutable input | Violates pure-function expectation | Return new value or use a clear command name |
| Assuming `get`/`find` are always pure | Queries can read external systems | Document I/O and failures |
| `require...` returning empty Optional | Name promises a mandatory value | Use `find...` or change error policy |
| `amount`, `total`, `duration` without units | Easy to miscalculate or mis-sort | `amountCents`, `durationMillis` |
| `totalPrice` for both subtotal and payable | Ambiguous when promotions change | Distinguish pre- and post-discount |
| `isNotInvalid` | Double negation causes misreading | Use affirmative predicate |
| `OrderV2NewFinal` | Does not describe contract differences | Meaningful state/schema/version names |
| `calculateAverage` when using weighted mean | Wrong business definition | `calculateWeightedAverage...` |
| `toDto` that makes HTTP calls | Hides I/O and infrastructure failures | Separate mapping from transport |
| `validated` for unchecked data | Misleading state name | Assign only after validation succeeds |
| `enrich` with hidden N+1 queries | Hard to spot bottleneck | Design batch loading, separate I/O |
| Overly long yet vague method name | Adds boilerplate without clarity | Standardize terms in glossary |
| Renaming without updating tests/docs | Team members hold conflicting interpretations | Review contracts alongside code and tests |
| Using good names instead of invariant checks | Function can still return bad results | Add proper types, validation, and assertions |

**No prefix convention automatically produces readable code.** Naming only succeeds when the logic, data types, and side effects actually fulfill the promise made by the name.

## 36. Practice Exercises

Exercises use **Java 17**. Start by writing the **input/output contract**, then choose names and implement. When an exercise asks for refactoring, compare results before and after on valid, boundary, and error cases. Short snippets in the exercises are examples **in their own context**: identically named records or methods across sections represent illustrative alternatives, not pieces meant to be pasted together verbatim into a single Java file.

### Exercise 1 — Naming from actual behavior

Given the functions:

~~~java
int f(String text);
boolean check(Order order);
long run(List<PricedLine> lines);
OrderView convert(Order order);
~~~

Suppose they respectively parse a quantity, check if an order qualifies for a promotion, sum total payable cents, and project to a display DTO. Rename them to show **purpose and units**. State what additional information is missing to pick an even more accurate name.

### Exercise 2 — Separating three responsibilities

A function `fixSkuAndQuantity` takes `RawLine`, trims/uppercases SKU, parses quantity, and rejects non-positive quantities. Split it into **parse → normalize → validate**, name the input/output types, and choose where invariants live. Compare both versions on whitespace SKUs and quantity `"0"`.

### Exercise 3 — When normalization alters meaning

A customer ID is case-sensitive: `"Ab1"` and `"ab1"` are **two distinct IDs**. Evaluate a `normalizeCustomerId` function that calls `toUpperCase(Locale.ROOT)`. What is wrong with the contract? If only leading/trailing whitespace may be removed, choose a proper name and write matching tests.

### Exercise 4 — Idempotence of normalization

Write `normalizeSkuText` and verify:

~~~java
normalizeSkuText(normalizeSkuText(raw))
    .equals(normalizeSkuText(raw))
~~~

on valid inputs including mixed case, spaces, Unicode, and already-canonical strings. Explain why idempotence **alone is insufficient** to prove normalization preserves domain meaning.

### Exercise 5 — Business predicates

Given an invoice with `cancelled`, `outstandingCents`, and `dueAt`, write two separate predicates: `isUnpaid` and `isOverdueAt(invoice, checkedAt)`. Create `isCollectibleAt` according to a policy you specify. Why should `isValid` not be reused for all three conditions?

### Exercise 6 — Negation and short-circuiting

Compare `!isNotAllowed(order)` with `canSubmitOrder(order)`. Design a predicate requiring two conditions: `hasValidAddress` and `isWithinCreditLimit`. Use `Predicate.and` on pure callbacks; then make the second callback log and describe how **call order and invocation count** can be affected by short-circuiting.

### Exercise 7 — Names and Optional

Design:

~~~java
Optional<Customer> findCustomerById(String id);
Customer requireCustomerById(String id);
~~~

Specify behavior for not found, corrupt provider data, and provider timeout. Why should not all failures become `Optional.empty()`? Propose named error types or a sealed result type.

### Exercise 8 — Map and flatMap

Given `UserProfile(Optional<String> displayName)` and `Optional<UserProfile>`, write `displayNameOf` using `flatMap`. Explain the result type when replacing it with `map`, and pick a clear name for a function returning a **mandatory** name instead of an Optional.

### Exercise 9 — Naming aggregations

Given a list of `PricedLine`, write `sumPayableCents` without ignoring overflow. Also write `countDiscountedLines` and `groupPricedLinesBySku`. Explain why `aggregateData` is insufficient. What does each function return on an empty list?

### Exercise 10 — Units and rounding

A program has `double rate`, `long amount`, and `long total`. Redesign names/types to distinguish `taxRate`, `subtotalCents`, and `payableCents`. Specify money rounding when multiplying by the rate, and write tests at thresholds and non-divisible values. Why can `calculateTotal` be too vague?

### Exercise 11 — Separating I/O and transformations

Given a `CustomerRepository` and an `Order`, design:

1. `findCustomerById` to read from the external source.
2. `enrichOrderWithCustomer` to build the combined value.
3. `toOrderSummary` to build the response.

Identify which steps are **pure** and which may block on I/O. Write tests for the pure steps **without a real repository**.

### Exercise 12 — Turning a condition into a named policy

The system gives a 10% discount for order lines from 100,000 cents. Define `DiscountPolicy` as a functional interface and a lambda implementation. Name the policy to reveal the condition. Write `calculatePayableCents` enforcing `0 ≤ discount ≤ subtotal`. Explain why passing `Function<Long,Long>` can be less clear in a domain with many monetary quantities.

### Exercise 13 — Extracting time dependency

A function `isExpired(expiresAt)` calls `Instant.now()` internally. Refactor it to `isExpiredAt(expiresAt, checkedAt)` and write tests for before expiration, **at the exact expiration instant**, and after expiration. Why is injecting `Clock` at the orchestration layer easier to test than using sleep to wait for time to pass?

### Exercise 14 — Debugging with checkpoints

Given a long order import pipeline with three unnamed `map` calls, a bug causes the discount to be applied **twice**. Extract `parseRawLine`, `normalizeSku`, `validateOrderLine`, and `calculatePricedLine`, inspect each output, and write threshold tests for 99,999 / 100,000 / 100,001 cents.

Show how checkpoint variable names pinpoint the stage with the numerical error. After fixing, decide whether to keep intermediate collections in production or fuse the pipeline back together.

### Exercise 15 — Do not use `peek` for auditing

A pipeline uses `peek(auditService::record)` and terminal `count()`. Explain why you cannot conclude auditing always runs for every element. Rewrite the core as a transformation **returning command data**, and let the orchestrating service record audits with explicit error and idempotency policies.

### Exercise 16 — Behavior-preserving refactoring

A 25-line `map` lambda parses, normalizes, validates, and calculates fees. Write characterization tests before extracting; cover malformed inputs, nulls, overflow, and discount policies. Then refactor commit by commit, changing only names/structure without altering business rules.

### Exercise 17 — Choosing abstraction level

Compare two forms:

~~~java
orders.stream().map(Order::id).toList();
orders.stream().map(OrderTransforms::extractOrderId).toList();
~~~

Decide when `extractOrderId` is needed. If it only calls `order.id()`, what value does it add? If the business requires **normalizing external IDs** before export, what name clarifies the new responsibility?

### Exercise 18 — Business glossary

One team uses `total`, `net`, and `finalAmount` for the same number; another uses `total` for **pre-tax** money. Write a short glossary defining `subtotalCents`, `taxCents`, `discountCents`, and `payableCents`, and name functions converting between stages. Plan the renaming across code, tests, and docs to avoid unintended API breaks.

### Exercise 19 — Names, errors, and security

A function `parsePaymentToken` throws an exception containing the entire input token when parsing fails. Rename it if it actually **verifies the signature**, distinguish parse/validate/verify, and replace the error message with an error code that does not leak the secret. Write a test proving the error message does not contain the token.

### Exercise 20 — Reviewing a real-world pipeline

Given the snippet:

~~~java
var result = rows.stream()
    .map(this::convert)
    .filter(this::check)
    .map(this::process)
    .peek(this::log)
    .collect(java.util.stream.Collectors.toList());
~~~

Interview the author with **five questions**: what is the input data, what defines validity, does `process` do I/O, what is the final result, and is `log` mandatory? Propose new names, intermediate types, effect boundaries, and tests for at least two rules. If business information is missing, **do not invent logic** just to rename things.

## 37. Checklist Before Naming or Refactoring Transformations

1. **Does the name convey domain semantics?** Or does it merely echo `map`, `filter`, `process`?
2. **What stage are input/output in?** Raw, parsed, normalized, validated, priced, persisted?
3. **Does the verb match the behavior?** Parse, normalize, validate, calculate, project, enrich, save?
4. **Does the name promise more than is verified?** E.g., `validated` before validation ran?
5. **Are validation and eligibility separated?** “Valid” differs from “qualifies for a policy”.
6. **Do predicates read like boolean questions?** Avoid double negatives and generic names.
7. **Are units, direction, and rounding policies present?** Cents, rate, timestamp, sort order?
8. **Are time/randomness dependencies hidden?** If so, pass timestamps or generators explicitly?
9. **Does the function mutate state or do I/O?** Do names expose side effects and ownership boundaries?
10. **Does each step check its invariants?** Do types/records/validations enforce what names promise?
11. **How are absence and failure distinguished?** Optional, Result, or exceptions with clear contracts?
12. **Does the aggregation name specify the operation?** Sum, count, weighted average, group by which key?
13. **Does pipeline ordering matter?** Normalize before validate, discount before/after tax?
14. **Is the function independently testable?** Are there threshold, error, and property cases per name?
15. **Are you adding unnecessary abstraction?** Is a simple lambda already self-explanatory?
16. **When creating checkpoint Lists, did you weigh intermediate data cost?** Don't optimize blindly; measure when needed.
17. **Are Stream callbacks used for mandatory auditing?** Move effects out to the orchestration layer.
18. **Is terminology consistent across the codebase?** Code, tests, docs, and domain experts agree?
19. **Does refactoring preserve observable behavior?** Don't mix rule changes with renaming.
20. **Do names and types help debug the right step?** Can you see where to check from stack trace/test failure?
21. **Are errors and logs security-safe?** No leaked tokens, personal data, or sensitive payloads.
22. **Is public API compatibility preserved?** Renaming/schema changes at boundaries may need migration.

## 38. Key Takeaways

**A good transformation name states a business rule and data contract, not just the Java operator being used.** `parseRawLine`, `normalizeSku`, `validateOrderLine`, `calculatePricedLine`, and `sumPayableCents` show **which state data moves from and to**, where errors can arise, and where invariants are checked.

**Names must match actual behavior.** A `calculate` method should not silently write to a database; `isValid` must not be mixed with promotional eligibility; `normalize` must not arbitrarily alter data meaning; `find`/`require` must have clear missing-value policies. Named data types, explicit inputs, immutable records, domain functional interfaces, and contract-driven tests back up those promises.

In **FUNCTIONAL_PROGRAMMING**, pure functions and composition give us the opportunity to name each step as a **unit of reasoning**. They help refactor long pipelines, isolate bugs via checkpoints and tests, and separate side effects like load/save/publish into orchestrated boundaries. You do not need a helper for every lambda or a framework just to add names: the goal is to be **clear enough to read accurately, debug quickly, test precisely, and change rules safely**.
