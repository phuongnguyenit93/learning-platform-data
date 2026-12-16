# Pattern Matching and `switch` When Handling Data Variants

## Learning Objectives

When designing software with a **functional programming** mindset, a value may belong to **one of several variants**: a payment is approved, declined, or pending confirmation; a parse operation returns valid data or an error; a delivery request may be home delivery or store pickup. Instead of representing cases with status strings and multiple nullable fields, modern Java lets us model them using **`sealed interface`**, **`record`**, and handle them via **pattern matching for `switch`**.

The strength goes beyond fewer `instanceof` checks and casts. By combining typed data models with **exhaustive `switch expression`s**, we can turn variant handling into functions with clear inputs and outputs, easy exhaustiveness checking, and controlled extensibility.

After this lesson, learners will be able to:

- Distinguish **product types** and **sum types** (data variants).
- Use `record` and `sealed interface` to describe mutually exclusive states in Java's type system.
- Write `switch expression`s with **type patterns**, **record patterns**, guarded `when` branches, and `yield`.
- Explain **exhaustiveness**, **dominance**, pattern variable scope, and `null` handling.
- Read and write pure transformations from data variants to results, while keeping I/O at appropriate boundaries.
- Accurately state limits regarding Java versions, generic type erasure, mutable data, and cases not solvable by pattern matching alone.
- Test business branches and recognize when to return `Result`/`Either` instead of a mere `boolean`.

> **Version:** Examples target **Java 21 and later**, where *pattern matching for switch* (JEP 441) and *record patterns* (JEP 440) are standard features. `switch expression`s arrived in Java 14; `record` became standard in Java 16; `sealed` and pattern matching for `instanceof` became standard in Java 17 and 16 respectively. If running Java 17, do not copy `case Type x ->` or `case Record(...) ->` from this lesson expecting them to compile in standard mode.

## 1. The Problem: When One Value Has Multiple Valid Shapes

Suppose a payment system produces three outcomes:

1. **Approved**: has an order ID and approved amount.
2. **Declined**: has a reason to report.
3. **Pending**: has a ticket ID for follow-up.

A model sharing one class with optional fields might look like:

```java
final class PaymentResponse {
    String status;         // "approved", "declined", "pending"
    String orderId;        // May be null.
    Long amountCents;      // May be null.
    String rejectionCode;  // May be null.
    String ticketId;       // May be null.
}
```

The system must manually enforce that when `status = "approved"`, `orderId` and `amountCents` are populated while `rejectionCode` and `ticketId` hold no misleading values. The Java type above **does not express those constraints**, because any field combination can still be constructed.

Example of a nonsensical state:

```text
status = "approved"
orderId = null
amountCents = null
rejectionCode = "CARD_EXPIRED"
ticketId = "t-123"
```

A better direction gives each variant **the exact data it needs**, and lets language types help verify branch coverage when handling them:

```text
PaymentResult
    ├── Approved(orderId, amountCents)
    ├── Declined(reason)
    └── Pending(ticketId)
```

This mindset connects to **algebraic data types**: a sum type represents a choice among cases; each case can hold a product type made of multiple components.

### 1.1. Product Types and Sum Types

- **Product type:** a value carrying multiple components simultaneously, e.g., `Address(street, city)` or `Approved(orderId, amountCents)`.
- **Sum type:** a value belonging to **one of several variants**, e.g., `Approved | Declined | Pending`.
- **Nesting:** a variant of a sum type often holds a record, and a record can in turn hold other variants.

Java lacks the exact sum-type syntax found in some FP languages, yet combining **sealed hierarchies + records** models this representation naturally.

## 2. Which Building Blocks Does Java 21 Provide?

Before writing larger examples, distinguish the tools:

| Tool | Role | Example |
| --- | --- | --- |
| `record` | Groups fields into a data value with constructor, accessors, `equals`, `hashCode`, `toString` | `record Point(int x, int y) {}` |
| `sealed interface/class` | Restricts which types may directly extend or implement | `sealed interface Result permits Ok, Err {}` |
| `instanceof` pattern | Tests type and binds a variable together | `if (x instanceof String s) ...` |
| `switch expression` | Yields a value from branches; compiler can check completeness | `return switch(x) { ... };` |
| Type pattern in `switch` | Selects branch by runtime type and binds narrowed variable | `case Approved a -> ...` |
| Record pattern in `switch` | Deconstructs record components directly | `case Approved(String id, long amount) -> ...` |
| `when` guard | Adds a condition to a pattern branch | `case Approved a when a.amountCents() > 0 -> ...` |

`record` is a concise way to declare data-carrying classes, yet does not mean the entire object graph is deeply immutable. A record holding a mutable `List` can still see its list modified via aliases.

Likewise, `sealed` does not guarantee only a few objects exist at runtime. It controls **which classes/records may directly implement** a type, helping the compiler know the scope of declared variants.

### 2.1. Expressions Instead of Chains of Cast Statements

The older approach often required:

```java
if (result instanceof Approved) {
    Approved approved = (Approved) result;
    return approved.orderId();
} else if (result instanceof Declined) {
    return "Declined";
} else {
    return "Pending";
}
```

Pattern matching for `instanceof` reduces casting:

```java
if (result instanceof Approved approved) {
    return approved.orderId();
}
```

Pattern matching for `switch` lets us express **the entire classification** as a value-producing expression, rather than manually chaining `if` statements.

## 3. Modeling a Sum Type with `sealed interface` and `record`

The following example uses three clearly typed variants:

```java
enum RejectReason {
    OUT_OF_STOCK,
    INVALID_PAYMENT,
    EXPIRED
}

sealed interface PaymentResult
    permits Approved, Declined, Pending {
}

record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
}

record Declined(
    RejectReason reason
) implements PaymentResult {
}

record Pending(
    String ticketId
) implements PaymentResult {
}
```

At the type level, every valid `PaymentResult` belongs to one of the permitted classes (or a sub-variant opened by a `sealed`/`non-sealed` branch, if designed that way). Here, all three records are implicitly `final`, so the branch set is closed.

For example:

```java
PaymentResult first = new Approved("ord-100", 125_000L);
PaymentResult second = new Declined(RejectReason.EXPIRED);
PaymentResult third = new Pending("ticket-9");
```

You cannot read `amountCents()` directly from `PaymentResult` because not every variant has that field. This is a **helpful restriction enforced by types**: code must determine the variant first.

### 3.1. `record` Is a Data Model, Not Complete Validation

Records generate constructors and accessors, yet values such as `new Approved(null, -1)` can still be created unless checks are added. A *compact constructor* helps:

```java
record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
    Approved {
        java.util.Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Empty orderId");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException("Negative amountCents");
        }
    }
}
```

The snippet above is a **replacement version** of the initial `Approved` declaration, not a second declaration in the same file.

In systems modeling input errors via `Result`/`Validation`, a factory can validate and return success/failure variants rather than letting exceptions propagate out. Records model data; they do not decide error policies.

### 3.2. `sealed` Does Not Mean Every Variant Must Be a `record`

A type directly implementing a sealed interface must follow `final`, `sealed`, or `non-sealed` rules depending on its kind. For example:

```java
sealed interface Event permits SimpleEvent, ExtensibleEvent {}

final class SimpleEvent implements Event {}

non-sealed class ExtensibleEvent implements Event {}
```

Because `ExtensibleEvent` is `non-sealed`, other subclasses can exist. The compiler can treat a case covering `ExtensibleEvent` as complete for that branch, yet **cannot enumerate every concrete subclass beneath it** because the hierarchy was opened.

For exhaustive `switch` over tightly closed business cases, sealed hierarchies with `final`/record leaf variants are easiest to reason about.

## 4. `switch` Expressions: Turning a Choice into a Value

A `switch expression` **produces a result value**, making it especially suitable for pure functions `PaymentResult → String`:

```java
static String summary(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            "Approved: " + a.orderId();

        case Declined d ->
            "Declined: " + d.reason();

        case Pending p ->
            "Pending: " + p.ticketId();
    };
}
```

Calling it:

```java
summary(new Approved("ord-100", 125_000L));
// "Approved: ord-100"

summary(new Declined(RejectReason.EXPIRED));
// "Declined: EXPIRED"
```

In each branch, `a`, `d`, or `p` is a **type-narrowed pattern variable** inferred by the compiler. No manual cast is needed.

Notice `return switch (...) { ... };` includes:

- `return` to return the method's result.
- `switch` as **an expression** computing a value.
- `;` terminating the Java return statement.

### 4.1. Exhaustiveness: Why Is `default` Unneeded?

In the example above, `PaymentResult` is a sealed interface with exactly three final implementations: `Approved`, `Declined`, and `Pending`. The compiler knows these three type branches cover all **non-null** variants of the declared set. Hence, the `switch expression` compiles **without `default`**.

When adding `Refunded` to `permits`, any `switch` that does not handle the new type will **fail to compile** on a clean rebuild. This is a major advantage when evolving a domain model.

Do not mistake switch exhaustiveness for proof of business validity: `Approved` could still carry an invalid amount if unvalidated; `switch` classifies **type variants**, not every domain invariant.

### 4.2. Why `default` Can Mask an Important Signal

```java
static String message(PaymentResult result) {
    return switch (result) {
        case Approved a -> "Success";
        case Declined d -> "Declined";
        default -> "Unknown";
    };
}
```

This handles `Pending`, yet if a new variant is added later, `default` silently absorbs it. When the application requires **handling every variant explicitly**, omit `default` on closed hierarchies so the compiler flags missed updates.

There is no absolute ban on `default`. If the input is truly `Object` or an open type domain, `default` can be the right choice when designed and tested deliberately.

### 4.3. Runtime Exhaustiveness Still Has Binary Evolution Limits

If classes/hierarchies at runtime change incompatibly with compiled assumptions (for instance, a new variant appears due to mismatched library versions), an exhaustive `switch` compiled earlier may match no branch and throw a runtime exception such as `MatchException`. Manage binary compatibility, versioning, and synchronized deployments; **the compiler cannot guarantee the runtime environment never changes**.

## 5. Type Patterns: Handling Each Variant with Automatic Narrowing

Pattern matching in `switch` shines when variants carry distinct payloads:

```java
static long approvedAmountOrZero(PaymentResult result) {
    return switch (result) {
        case Approved approved -> approved.amountCents();
        case Declined ignored -> 0L;
        case Pending ignored -> 0L;
    };
}
```

Instead of `instanceof` checks followed by casts, each branch binds a variable of the exact narrowed type. `approved` is scoped strictly to its `Approved` branch and cannot be accessed outside.

### 5.1. Pattern Type vs. Declared Type

```java
PaymentResult result =
    new Approved("ord-7", 50_000L);
```

`result` has **declared type** `PaymentResult`, while holding an `Approved` instance at runtime. The pattern:

```java
case Approved approved -> ...
```

performs the corresponding runtime type check and binds a name to the matched object. It neither creates a new `Approved` nor copies the object.

### 5.2. Classifying Open Input Types

When input is `Object`, we cannot know all possible classes upfront. `default` is appropriate here:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Missing value";
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other type";
    };
}
```

`case String text` and `case Integer number` are type patterns; `default` catches other instances like `Double`, `List`, or arbitrary objects.

**Note:** pattern matching does not replace validating data from JSON or APIs. It checks Java class shape at one level, while field contents may still violate business constraints.

## 6. `when` Guards: Combining Type Checks with Conditions

Sometimes **the same variant** needs finer classification by its data. Java 21 supports **guarded patterns** with `when`:

```java
static String categorize(PaymentResult result) {
    return switch (result) {
        case Approved a when a.amountCents() >= 1_000_000L ->
            "Large payment";

        case Approved a ->
            "Standard payment";

        case Declined d ->
            "Declined: " + d.reason();

        case Pending p ->
            "Pending: " + p.ticketId();
    };
}
```

Reading the first branch:

1. Check whether `result` is an `Approved`.
2. Bind pattern variable `a` to the matched object.
3. Evaluate `a.amountCents() >= 1_000_000L`.
4. If both hold, yield `"Large payment"`.

If the variant is `Approved` but fails the guard, execution falls through to check the unguarded `case Approved a` branch.

### 6.1. Specific Branches Must Precede General Ones

```java
return switch (result) {
    case Approved a when a.amountCents() > 0 -> "Positive amount";
    case Approved a -> "Zero amount or needs review";
    case Declined d -> "Declined";
    case Pending p -> "Pending";
};
```

Placing `case Approved a` before the guarded branch leaves the guarded branch unreachable, and the compiler reports a **dominated case** error.

A concise rule: **guarded/specific branches first, general branches afterward**.

### 6.2. Guards Can Cause Side Effects

```java
case Approved a when externalService.isPreferred(a.orderId()) -> ...
```

While syntactically valid where types and context allow, calling a service in a guard couples branching to I/O, exceptions, and latency. Worse, reordering branches changes **whether the service is called**.

In a functional core, it is usually cleaner to **pass pre-fetched data from the outer layer** into the decision function, using guards purely for conditions over that data.

## 7. Dominance: Which Branch Shadows Which?

Pattern switches must have reachable cases. A broader pattern placed earlier can **dominate** a later pattern.

Invalid example:

```java
// Does not compile: String branch is dominated by Object.
static String wrong(Object value) {
    return switch (value) {
        case Object anything -> "An object";
        case String text -> "String: " + text;
    };
}
```

`String` is an `Object`, so every string already matches `case Object anything` first. The compiler rejects unreachable `case String text`.

Reorder them:

```java
static String classifyNonNull(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        case Object anything -> "Other object";
    };
}
```

For non-null inputs, this version is valid. However, if `null` can be passed, define the switch's `null` policy explicitly (see next section).

### 7.1. With Guards, the Compiler Does Not Prove Arbitrary Boolean Logic

```java
case String s when s.isBlank() -> "Empty or whitespace";
case String s -> "Other string";
```

This order is valid and clear. However, if you write multiple guards with complex predicates, the compiler is not a general theorem prover checking whether arbitrary guards subsume one another. Do not rely on the compiler to detect every redundant or contradictory guard; write tests for intersections and boundary thresholds.

### 7.2. Useful Branch Ordering Rules

- Test **specific** patterns before broader supertype patterns.
- For the same type pattern, branches **with `when`** typically precede unguarded ones.
- For distinct patterns in a sealed hierarchy, choose an order that helps readers understand business outcomes.
- Put `default` last when the domain cannot or should not be enumerated completely.

## 8. `null` Is Not Automatically Covered by Non-Null Variants

A crucial question: if a switch covers all three variants `Approved`, `Declined`, and `Pending`, what happens when `null` is passed?

Under Java 21 pattern `switch` rules, without an explicit `case null`, switching on `null` **throws `NullPointerException`**. Exhaustiveness over a sealed hierarchy applies to **non-null** values; `null` is not treated as an implicit variant.

Handle it explicitly:

```java
static String safeSummary(PaymentResult result) {
    return switch (result) {
        case null -> "No payment result yet";
        case Approved a -> "Approved " + a.orderId();
        case Declined d -> "Declined: " + d.reason();
        case Pending p -> "Pending: " + p.ticketId();
    };
}
```

If the program contract **forbids `null`**, validate early instead:

```java
static String nonNullSummary(PaymentResult result) {
    java.util.Objects.requireNonNull(result, "result");

    return switch (result) {
        case Approved a -> "Approved";
        case Declined d -> "Declined";
        case Pending p -> "Pending";
    };
}
```

### 8.1. `default` Does Not Automatically Handle `null` as a Normal Variant

A common mistake is thinking `default` makes `null` safe. In standard switches without `case null`, a `null` selector throws `NullPointerException` before reaching `default`. Use `case null` when `null` is a valid input to handle, or reject `null` explicitly at the boundary.

### 8.2. `null` Can Carry Business Meaning, Yet It Is Rarely the Best Choice

If you need to distinguish **not yet requested**, **pending**, and **completed**, modeling a dedicated data variant is clearer than relying silently on `null`:

```java
record NotRequested() implements PaymentResult {}
```

Adding this variant requires updating `permits`, updating `switch` expressions, and clarifying domain rules. The snippet above **merely sketches an additional variant** and cannot be mixed into the three-variant example without updating the hierarchy.

## 9. Record Patterns: Deconstructing Data Directly in the Branch

Record patterns extract **record components** without calling each accessor after matching.

Instead of:

```java
case Approved approved ->
    approved.orderId() + ": " + approved.amountCents()
```

Java 21 allows:

```java
case Approved(String id, long amount) ->
    id + ": " + amount
```

Complete function:

```java
static String details(PaymentResult result) {
    return switch (result) {
        case Approved(String id, long amount) ->
            "Approved " + id + ", " + amount + " cents";

        case Declined(RejectReason reason) ->
            "Declined: " + reason;

        case Pending(String ticket) ->
            "Pending: " + ticket;
    };
}
```

In `Approved(String id, long amount)`, Java checks that the input is an `Approved` record and **deconstructs** its components by position and type.

### 9.1. Comparing Type Patterns and Record Patterns

| Type Pattern | Record Pattern | Trade-off |
| --- | --- | --- |
| `case Approved a` | `case Approved(String id, long amount)` | Type pattern keeps the whole object; record pattern extracts components directly |
| `a.orderId()` | `id` | Fewer accessor calls inside branch |
| Can call any method on `a` | Primarily uses extracted variables | Choose based on needed operations |
| Keeps branch concise when whole object is needed | Keeps branch concise when mostly reading fields | Neither syntax is universally better |

Do not force record patterns if expressions grow long or hard to read. For records with many fields, `case Approved a` with named accessors can be clearer than listing numerous components in the branch header.

### 9.2. Record Patterns Do Not Mutate Data

Deconstructing a record creates no new domain object and mutates nothing. It only binds component values to local variables scoped to that branch. However, if a component is a mutable object, the bound variable still references that same object.

### 9.3. Record Patterns Match Component Types at Runtime

A record pattern specifying concrete component types can **fail to match** if a reference component is `null` and a nested pattern expects a non-null object type. Thus, when using deeply nested patterns, plan a fallback branch for record instances whose nested shape does not match.

## 10. Nested Record Patterns: Handling Deep Data Structures

Suppose delivery requests are either home delivery or store pickup. Home delivery contains a recipient; the recipient contains an address.

```java
record Address(String city, String country) {}

record Recipient(String name, Address address) {}

sealed interface Delivery
    permits HomeDelivery, StorePickup {}

record HomeDelivery(Recipient recipient) implements Delivery {}

record StorePickup(String storeCode) implements Delivery {}
```

We can classify directly by structure:

```java
static String deliveryLabel(Delivery delivery) {
    return switch (delivery) {
        case HomeDelivery(
            Recipient(String name, Address(String city, String country))
        ) when "VN".equals(country) ->
            "Deliver in " + city + " to " + name;

        case HomeDelivery home ->
            "Home delivery (address check required)";

        case StorePickup(String storeCode) ->
            "Store pickup at " + storeCode;
    };
}
```

Explanation:

1. The first branch matches only if it is `HomeDelivery` containing `Recipient` and `Address` matching the nested record patterns, and the guard `"VN".equals(country)` holds.
2. The second branch handles **all remaining `HomeDelivery` cases**, including instances whose nested fields fail to match the first pattern.
3. The last branch handles `StorePickup`.

### 10.1. Watch Out for `null` Components in Record Patterns

In `Address(String city, String country)`, `String country` is a **type pattern**. If `country` is `null`, that nested pattern **does not match**; the guard is never evaluated and the subsequent `case HomeDelivery home` handles the value. This differs from calling `country.equals("VN")` directly on a nullable variable outside a pattern.

The snippet writes `"VN".equals(country)` as a safe constant comparison idiom. However, what actually prevents the first branch from matching a `null` `country` is **type-pattern matching semantics**, not `equals` alone. To forbid `null` at creation time, validate in `Address`'s compact constructor.

Record patterns only deconstruct matched structures; full address validation (country code, city, allowed characters) remains a separate domain rule.

### 10.2. Deeper Nesting Does Not Mean Better Design

When a branch stacks too many nested record patterns, readability suffers. Keep an outer type pattern and extract deep checks into a **named pure function**, such as `isDomesticDelivery(HomeDelivery)`. The essence of FP is breaking computations into easy-to-reason-about pieces, not maximizing the complexity of a single `switch`.

## 11. Using `switch` to Write Pure Transformations

A key application of sum types and pattern matching is writing **per-variant transformation functions**:

```text
render    : PaymentResult → String
auditData : PaymentResult → AuditEvent
isFinal   : PaymentResult → boolean
```

Given the input, these functions can be completely pure: no database, HTTP, clock, or random source needed.

### 11.1. Variant to Presentation Data

```java
record PaymentView(
    String headline,
    String detail
) {}

static PaymentView toView(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            new PaymentView(
                "Payment succeeded",
                "Order ID: " + a.orderId()
            );

        case Declined d ->
            new PaymentView(
                "Payment declined",
                "Reason: " + d.reason()
            );

        case Pending p ->
            new PaymentView(
                "Payment pending",
                "Ticket ID: " + p.ticketId()
            );
    };
}
```

The function returns a presentation record; **it does not render UI, send emails, or write logs itself**. Outer layers can feed `PaymentView` to a CLI, web page, or API and handle I/O separately.

### 11.2. Variant to Commands Modeled as Data

```java
sealed interface FollowUp
    permits ShowReceipt, DisplayError, ScheduleCheck {}

record ShowReceipt(String orderId) implements FollowUp {}

record DisplayError(RejectReason reason) implements FollowUp {}

record ScheduleCheck(String ticketId) implements FollowUp {}
```

Decision function:

```java
static FollowUp nextAction(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            new ShowReceipt(a.orderId());

        case Declined d ->
            new DisplayError(d.reason());

        case Pending p ->
            new ScheduleCheck(p.ticketId());
    };
}
```

`ScheduleCheck` is **a data description requesting a re-check**, without actually scheduling a task yet; `ShowReceipt` is just data requesting receipt display, printing nothing. This separates the **functional core** from the **imperative shell**.

### 11.3. Execution Sits at the Boundary

An outer layer reads the API response, converts it to a validated `PaymentResult`, calls `nextAction`, and interprets `FollowUp` via infrastructure adapters. Keep in mind:

- Network decoders can still fail.
- A described command is not guaranteed to execute successfully.
- Persisting, sending, retrying, and idempotency remain the execution layer's responsibility.
- Pattern matching does not magically turn side-effecting code into pure code.

## 12. Guards, Defaults, and Business Rules

A pattern switch can express a clear chain of business rules:

```java
static String riskLabel(PaymentResult result) {
    return switch (result) {
        case Approved a when a.amountCents() > 10_000_000L ->
            "Large transaction review required";

        case Approved a ->
            "Standard tier";

        case Declined d when d.reason() == RejectReason.INVALID_PAYMENT ->
            "Payment risk";

        case Declined d ->
            "Declined for other reason";

        case Pending p ->
            "Insufficient information";
    };
}
```

Design considerations:

- **Thresholds:** be consistent about `>` vs. `>=` and currency units.
- **Branch order:** guarded specific cases before general type patterns.
- **Typed errors:** decline reason is `enum RejectReason`, not string message matching.
- **Exhaustiveness:** all three variants are covered.
- **Purity:** guards and results depend solely on passed data.

If conditions evolve into complex policies, extract pure helper functions or tested decision tables rather than piling dozens of branches into one `switch`.

## 13. `switch` Expression, `switch` Statement, and `yield`

Java has **switch statements** for control flow and **switch expressions** for producing a value. This distinction matters when designing transformation functions.

### 13.1. `switch` Expression with Arrow Branches

```java
static int severity(PaymentResult result) {
    return switch (result) {
        case Approved a -> 0;
        case Pending p -> 1;
        case Declined d -> 2;
    };
}
```

Each branch produces an `int`; the compiler checks that the switch expression produces a result across all paths.

### 13.2. Using `yield` When a Branch Has Multiple Statements

```java
static String detailedMessage(PaymentResult result) {
    return switch (result) {
        case Approved a -> {
            String id = a.orderId().toUpperCase(
                java.util.Locale.ROOT
            );
            yield "Approved order: " + id;
        }

        case Declined d ->
            "Declined: " + d.reason();

        case Pending p ->
            "Pending: " + p.ticketId();
    };
}
```

Inside a block branch of a **switch expression**, `yield` supplies the value for the `switch` expression. It differs from `return`, which exits the enclosing method.

### 13.3. `switch` Statement When the Goal Is an Effect

```java
static void printStatus(PaymentResult result) {
    switch (result) {
        case Approved a ->
            System.out.println("Approved: " + a.orderId());

        case Declined d ->
            System.out.println("Declined: " + d.reason());

        case Pending p ->
            System.out.println("Pending: " + p.ticketId());
    }
}
```

This is a switch statement with a **console-printing side effect**. It is valid, though in FP-oriented applications it is usually cleaner for the core to return `String` or `PaymentView`, leaving actual printing or sending to the outer layer.

### 13.4. Fall-Through: Why `->` Syntax Is Easier to Reason About

Arrow branches `case ... ->` never fall through into subsequent branches like classic `case:` labels missing `break`. This makes variant classification easier to read and prevents accidentally executing multiple branches.

When reading legacy code, distinguish traditional `case:` from modern `case ->`; do not assume all switch statements share fall-through behavior.

## 14. Pattern Matching and Generics: Limits of Type Erasure

In Java, generics rely primarily on **type erasure**. You cannot arbitrarily match concrete parameterized generic types at runtime.

Invalid example:

```java
// Invalid:
static String wrongGeneric(Object value) {
    return switch (value) {
        case java.util.List<String> names -> "List of names";
        default -> "Other";
    };
}
```

Because runtime loses the `String` type argument on `List<String>`, such a pattern cannot reliably test element types.

You can match with a wildcard:

```java
static String listSummary(Object value) {
    return switch (value) {
        case java.util.List<?> items ->
            "List of " + items.size() + " elements";

        case null ->
            "No data";

        default ->
            "Not a List";
    };
}
```

If you need to verify "every element is a `String`," check list contents or use a stronger domain type:

```java
static boolean allStrings(java.util.List<?> items) {
    return items.stream().allMatch(
        item -> item instanceof String
    );
}
```

Note that `allMatch` returns `true` on an empty list by vacuous truth; if the list must be **non-empty**, check that separately.

### 14.1. Patterns in Generic Hierarchies with Type Constraints

With generic sealed hierarchies, the compiler can deduce exhaustiveness from the **type arguments the switch target can inhabit**, rather than naively counting subclass names. Some branches may be impossible for a specific generic instantiation, while some type patterns cannot test erased type parameters.

Therefore, when designing generic ADTs:

- Use explicit target types where needed.
- Avoid assuming non-reifiable parameterized types can be matched directly.
- Compile and test against your project's actual Java version.
- Favor simple variants and avoid conflating runtime typing with data validation.

## 15. Comparing with `enum`, `if/else`, and Polymorphism

Not every scenario calls for sealed interfaces and record patterns.

| Representation | When Appropriate | Notable Limitations |
| --- | --- | --- |
| `enum` + `switch` | Finite set of labels **with no per-case payload** | Per-label distinct data requires extra design |
| `sealed interface` + `record` | Cases with distinct payloads needing exhaustive handling | Adding variants may require updating multiple consumers |
| `if/else` + `instanceof` | Few branches, older Java versions, or simple checks | Easy to miss branches; repetitive tests/casts |
| Virtual-method polymorphism | Each variant supplies behavior tightly coupled to it | Adding a new operation may require editing many classes |
| Visitor pattern | Need extensible operations across an interface, especially in older Java | Boilerplate-heavy; requires careful extensibility planning |

### 15.1. `enum` When There Is No Per-Case Data

```java
enum JobState {
    CREATED, RUNNING, DONE
}

static String label(JobState state) {
    return switch (state) {
        case CREATED -> "Created";
        case RUNNING -> "Running";
        case DONE -> "Done";
    };
}
```

For three simple labels, `enum` is clearer than a sealed hierarchy of three empty records. When states carry **distinct data** — e.g., `Running(progress)` or `Done(result)` — sum types with records express that better.

### 15.2. Polymorphism vs. External `switch`

If every variant must implement `render()`, placing it on the interface and overriding in each class works well. However, if the application needs many interpretations (UI, logging, CSV, analytics, audit), packing presentation logic into domain classes creates hard-to-maintain dependencies.

Pattern switches keep domain data small and allow writing **multiple external decoders/transformers**:

```text
toView(result)
toAuditEvent(result)
toCsvRow(result)
toMetricLabel(result)
```

Trade-off of this model: **adding a variant** requires updating exhaustive handlers. In return, **adding a new operation** typically means writing one new function. Pick the model matching the axis of change most common in your project.

## 16. Testing Exhaustiveness and Invariants

The compiler catches **missing variants** in sealed hierarchies with switch expressions, yet tests must still verify **correct values** for each branch.

### 16.1. Standalone Assertion Tests

Assuming `PaymentResult` and `summary` above are defined:

```java
static void check(
    boolean condition,
    String message
) {
    if (!condition) throw new AssertionError(message);
}

static void testSummary() {
    check(
        summary(new Approved("o-1", 500L))
            .equals("Approved: o-1"),
        "Approved branch"
    );

    check(
        summary(new Declined(RejectReason.EXPIRED))
            .equals("Declined: EXPIRED"),
        "Declined branch"
    );

    check(
        summary(new Pending("t-9"))
            .equals("Pending: t-9"),
        "Pending branch"
    );
}
```

This tests **three representative variants** without proving all payload values are handled properly. Supplement with boundary amounts, blank IDs, all rejection reasons, Unicode characters, and `null` contracts.

### 16.2. Testing Guards at Boundary Thresholds

For `amountCents >= 1_000_000L`, test cases should include:

| Amount | Expectation |
| ---: | --- |
| `999_999` | Standard branch |
| `1_000_000` | Large payment branch |
| `1_000_001` | Large payment branch |

If code mistakenly uses `>` instead of `>=`, the exact-threshold case catches the bug. Also clarify whether negative or overflowed amounts can construct `Approved`.

### 16.3. Ensuring Input Data Is Not Mutated

`record` encourages reference-immutable data structures, yet does not guarantee deep immutability. For a record holding a mutable collection:

```java
record Cart(java.util.List<String> items) {}

java.util.List<String> source =
    new java.util.ArrayList<>();
source.add("A");

Cart cart = new Cart(source);
source.add("B");

System.out.println(cart.items()); // [A, B]
```

If an immutable snapshot is needed, make an **unmodifiable copy**:

```java
record SafeCart(java.util.List<String> items) {
    SafeCart {
        items = java.util.List.copyOf(items);
    }
}
```

`List.copyOf` returns a list unmodifiable via standard APIs and rejects `null` elements; yet it **does not deep-copy** mutable objects inside the list. That is a separate data-contract decision, not a property of `switch`.

## 17. Complete Runnable Java 21 Example

Place the code below in `PaymentSwitchDemo.java` and compile/run on JDK 21 or later.

```java
import java.util.Objects;

enum RejectReason {
    OUT_OF_STOCK, INVALID_PAYMENT, EXPIRED
}

sealed interface PaymentResult
    permits Approved, Declined, Pending {
}

record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
    Approved {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank() || amountCents < 0) {
            throw new IllegalArgumentException(
                "Invalid Approved data"
            );
        }
    }
}

record Declined(
    RejectReason reason
) implements PaymentResult {
    Declined {
        Objects.requireNonNull(reason, "reason");
    }
}

record Pending(
    String ticketId
) implements PaymentResult {
    Pending {
        Objects.requireNonNull(ticketId, "ticketId");
        if (ticketId.isBlank()) {
            throw new IllegalArgumentException(
                "Empty ticketId"
            );
        }
    }
}

public class PaymentSwitchDemo {

    static String toMessage(PaymentResult result) {
        return switch (result) {
            case null -> "No result yet";

            case Approved(String id, long cents)
                    when cents >= 1_000_000L ->
                "Large payment: " + id;

            case Approved(String id, long cents) ->
                "Success: " + id + " (" + cents + " cents)";

            case Declined(RejectReason reason) ->
                switch (reason) {
                    case OUT_OF_STOCK -> "Out of stock";
                    case INVALID_PAYMENT -> "Invalid payment";
                    case EXPIRED -> "Request expired";
                };

            case Pending(String ticket) ->
                "Pending confirmation: " + ticket;
        };
    }

    public static void main(String[] args) {
        PaymentResult success =
            new Approved("ord-101", 1_500_000L);
        PaymentResult refused =
            new Declined(RejectReason.EXPIRED);
        PaymentResult pending =
            new Pending("ticket-4");

        System.out.println(toMessage(success));
        System.out.println(toMessage(refused));
        System.out.println(toMessage(pending));
        System.out.println(toMessage(null));

        // Large payment: ord-101
        // Request expired
        // Pending confirmation: ticket-4
        // No result yet
    }
}
```

In this example:

- `PaymentResult` is a sum type with three closed variants.
- `Approved`, `Declined`, and `Pending` are record data types.
- `toMessage` is **pure over valid inputs**: it reads no environment state and writes nothing externally.
- `main` is the outer layer performing the `System.out.println` side effect.
- `case Approved(...) when ...` handles the **threshold** business case first.
- Remaining branches exhaustively cover all variants, and `case null` handles `null` explicitly.
- `switch(reason)` over the enum also lists every constant; adding a new enum constant prompts the compiler to flag the expression for update.

### 17.1. Data Flow Through the Model

```mermaid
flowchart TD
    A["PaymentResult"] --> S["switch expression"]
    S --> B["Approved(id, cents)"]
    S --> C["Declined(reason)"]
    S --> D["Pending(ticket)"]
    B --> G{"cents >= threshold?"}
    G -->|Yes| E["Large transaction message"]
    G -->|No| F["Success message"]
    C --> H["Specific error message"]
    D --> I["Pending message"]
```

The diagram illustrates how **data types drive branching** and **record data determines branch output**. Every branch returns a `String`; outer layers decide how to display it.

## 18. Common Mistakes

1. **"Java 17 runs every `case Type x ->` without preview enabled."** False. Pattern matching for `switch` became standard in Java 21; Java 17 only had preview versions and lacks the full Java 21 syntax.
2. **"Using `record` makes all data deeply immutable."** False. Records can hold mutable references; constructors must enforce appropriate invariants.
3. **"`sealed interface` guarantees payloads are valid."** False. It restricts variants, not field values.
4. **"Exhaustive `switch` handles `null` automatically."** False. Add `case null` or enforce a non-null policy; otherwise `null` throws `NullPointerException`.
5. **"Every `switch` needs `default`."** False. On closed sealed hierarchies, omitting `default` lets the compiler warn when variants are added.
6. **"Adding `default` always makes code safer."** Not necessarily; `default` can hide newly added variants whose handling was never designed.
7. **"Pattern matching clones objects."** False. Type patterns match types and record patterns deconstruct values without copying.
8. **"Guards can follow a broader unguarded pattern."** That causes dominance errors because the earlier branch matches every value of that type.
9. **"Guards automatically make conditions pure."** False. Guards can call I/O, read clocks, or throw exceptions.
10. **"`case Object o` before `case String s` is valid."** False: the `String` branch is dominated.
11. **"`switch` expressions and `switch` statements are identical."** False: one produces a value, the other executes statements; block branches in expressions use `yield`.
12. **"You can match `List<String>` directly at runtime via type patterns."** False in general due to generic type erasure.
13. **"Pattern matching replaces all validation."** False. An instance can match the class while its fields violate domain rules.
14. **"Every variant must be a `record`."** False. Sealed hierarchies can include `final`/`sealed`/`non-sealed` classes depending on design.
15. **"Adding a new branch never affects consumers because it is `sealed`."** On the contrary, closure lets the compiler require updating exhaustive handlers; that is a helpful signal requiring API evolution planning.
16. **"A `switch` with patterns is FP even if branches perform I/O."** Not automatically. FP thinking lies in data modeling, purity, and effect boundaries.
17. **"Deeply nested record patterns are always better than helper functions."** No. Prioritize readability, testability, and correctness.
18. **"Sum types eliminate all runtime errors."** False. `null`, malformed input, infrastructure failures, mismatched class versions, or mutable data still require handling.

## 19. Practice Exercises

**Exercise 1 — Designing Variants.** A registration request can succeed with `userId`, fail with `errorCode`, or be pending verification with `verificationId`. Define a sealed interface and three records; explain why this beats a class with all nullable fields.

**Exercise 2 — Type Patterns.** Using `PaymentResult`, write `boolean isFinal(PaymentResult result)` returning `true` for `Approved` or `Declined` and `false` for `Pending`. Use a `switch expression` without `default`.

**Exercise 3 — Guards.** Add a branch classifying large payments from `1_000_000L` upward. Why must the guarded `Approved` branch precede the unguarded `Approved` branch? Test with `999_999`, `1_000_000`, and `1_000_001`.

**Exercise 4 — `null`.** With `summary` in Section 4, what happens on `summary(null)`? Write a variant using `case null` returning `"No data"`.

**Exercise 5 — Record Patterns.** Replace `case Approved a -> a.orderId() + ": " + a.amountCents()` with a record pattern and state the scope of both declared variables.

**Exercise 6 — Dominance.** Why is `case Object x` before `case String s` in a switch over `Object` invalid? Write the right order with a `default`, or explain when `case Object x` serves as the final catch-all branch.

**Exercise 7 — `switch` and `yield`.** Write a `switch expression` returning a `String`; the `Approved` branch computes an intermediate string in a block and uses `yield`. Why does `return` in that block serve a different role?

**Exercise 8 — Nested Records.** For `HomeDelivery(Recipient(Address(...)))`, write a guarded record pattern matching deliveries in Vietnam and a fallback branch for incomplete addresses. Avoid calling `country.equals(...)` when `country` might be `null`.

**Exercise 9 — Generics.** Explain why `case List<String> xs` is not a valid standard runtime type test. Use `case List<?> xs` with an element-wise check.

**Exercise 10 — Pure Core.** Write `PaymentResult → PaymentView` using `switch`. Propose where logging and email sending should live so the transformation function performs no I/O.

**Exercise 11 — `enum` or `sealed`?** A `CREATED/RUNNING/DONE` model has only three labels. When is `enum` enough? If `RUNNING` carries progress and `DONE` carries a result, which option represents it more clearly?

**Exercise 12 — Testing Exhaustiveness.** Add a `Refunded` variant to the hierarchy. Predict which `switch` expressions without `default` the compiler flags upon rebuild. If a `switch` has `default`, what can be hidden?

### Reference Hints

- **Exercise 1:** `sealed interface RegistrationOutcome permits Registered, RegistrationFailed, Verifying {}` with three records holding each branch's payload; eliminates invalid nullable combinations by type.
- **Exercise 2:** `return switch (result) { case Approved a -> true; case Declined d -> true; case Pending p -> false; };`. If `null` is allowed, add `case null` with explicit business semantics.
- **Exercise 3:** The guarded case must come first so it is not dominated by the general case. The three values yield: standard, large, large.
- **Exercise 4:** Without `case null`, the switch throws `NullPointerException`; add `case null -> "No data"`.
- **Exercise 5:** `case Approved(String id, long cents) -> id + ": " + cents`; both variables are scoped to that branch.
- **Exercise 6:** `case Object x` covers `String`, making the subsequent `String` case unreachable; put `case String s` first, then the `Object` or `default` branch last per intended semantics.
- **Exercise 7:** `case Approved a -> { String msg = ...; yield msg; }`. `yield` provides the value of the `switch expression`, whereas `return` exits the enclosing method.
- **Exercise 8:** Use a nested record pattern guarded by `"VN".equals(country)`; add `case HomeDelivery home` to preserve exhaustiveness when nested structure fails to match.
- **Exercise 9:** Type erasure removes `List`'s concrete type argument at runtime. Use `case List<?> xs` and check `xs.stream().allMatch(x -> x instanceof String)`.
- **Exercise 10:** Return `PaymentView` from the pure core; outer layers receive the result to log or send emails via controlled adapters.
- **Exercise 11:** `enum` suffices for payload-free labels; `sealed` + `record` fits when states have distinct data structures.
- **Exercise 12:** Exhaustive `switch expression`s must add the new case on rebuild; `default` can silently accept `Refunded` without forcing the author to decide its meaning.

## Conclusion

**Pattern matching in `switch` combined with `sealed interface` and `record` lets Java represent and handle multi-variant data explicitly.** Sealed hierarchies describe allowed possibilities; records carry per-case payloads; type patterns and record patterns narrow types and deconstruct values; `when` handles specific conditions; `switch expression`s turn classification into a value. **Exhaustiveness** supports maintenance as models evolve, and **dominance** prevents unreachable branches.

In functional programming, this combination excels at building **pure, typed, composable** transformations from an input variant to presentation data, errors, or action descriptions. It does not replace validation, `null` management, mutable-state control, or I/O execution. Keep data contracts explicit, scope variants cleanly, and place side effects at proper boundaries so programs can be reasoned about and tested reliably.
