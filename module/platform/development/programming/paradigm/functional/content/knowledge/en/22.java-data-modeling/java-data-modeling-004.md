# Sealed Classes and Sealed Interfaces for Finite Choices

When designing data in Java, some values **belong to one of a small set of predefined cases**: an order is picked up at the store or delivered by courier; a payment succeeds or fails for different reasons; a processing request can be queued, running, or finished. Using multiple Boolean flags and optional fields makes it easy to construct nonsensical combinations, such as "store pickup" while requiring a shipping address.

Since Java 17, `sealed class` and `sealed interface` have been standard language tools to **restrict which types may directly extend or implement a base type**. Combining `sealed interface` with `record` lets us express a sum type (*tagged union*) clearly, facilitating case-by-case reasoning and writing data-transformation functions with minimal side effects.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will cover `sealed`/`permits` syntax, the differences among `final`, `sealed`, and `non-sealed`, modeling variants with records, exhaustive case handling in Java 17 and Java 21, controlling immutability, applications with `Result`, state and pure functions, and trade-offs when evolving an API.

**Upfront takeaway:** `sealed` **constrains the direct type hierarchy**; it does not mean a type has only finitely many values, self-validates, is deeply immutable, or has no side effects.

## 1. Why Represent a Finite Choice?

Consider two fulfillment options in an ordering system:

1. **Store pickup**: requires a store ID.
2. **Courier delivery**: requires a shipping address and recipient name.

A model with many optional fields is easy to write yet admits too many invalid combinations:

~~~java
record FulfillmentBad(
        boolean pickup,
        String storeId,
        String address,
        String recipient
) {}
~~~

This type allows constructing values like:

~~~java
var a = new FulfillmentBad(true, null, null, null);
var b = new FulfillmentBad(false, "S-1", null, null);
var c = new FulfillmentBad(true, "S-1", "Hà Nội", "Lan");
~~~

In `a`, the system records store pickup without knowing which store. In `b`, it records courier delivery with no address. In `c`, the model holds shipping info even though pickup was requested. All three are still **type-valid**.

Programmers must remember to check a set of combined conditions in many places:

~~~text
pickup == true  -> storeId must be present; address/recipient unneeded
pickup == false -> address and recipient must be present
~~~

A better model gives **each valid case its own data type**, then groups them under one shared type representing the choice.

## 2. Product Types and Sum Types: The Foundation for Sealed

In data modeling, two ways of combining types appear constantly.

A **product type** expresses "having **all of** these pieces of data at once." For example, an address consisting of street and city:

~~~java
record Address(String street, String city) {}
~~~

An `Address` value has both `street` **and** `city`.

A **sum type** expresses "being **one of** these cases":

~~~text
Fulfillment
   = Pickup(storeId)
   | Courier(address, recipient)
   | Digital(email)
~~~

Conceptually:

\[
\text{Fulfillment}
=
\text{Pickup}
+
\text{Courier}
+
\text{Digital}.
\]

The plus sign here is **not arithmetic addition**; it states that a value is one of the variants, each with its own structure.

In Java, `sealed interface` is a way to create a **controlled variant hierarchy**. Implementing `record`s carry the data required for each variant.

## 3. Basic Model with `sealed interface` and `record`

The example below targets Java 17 and later. The types reside in the same package; `record`s cannot be extended further because records are implicitly `final`.

~~~java
import java.util.Objects;

sealed interface Fulfillment
        permits Pickup, Courier, Digital {
}

record Pickup(String storeId) implements Fulfillment {
    Pickup {
        Objects.requireNonNull(storeId, "storeId");
        storeId = storeId.trim();
        if (storeId.isEmpty()) {
            throw new IllegalArgumentException("Missing store ID");
        }
    }
}

record Courier(Address address, String recipient)
        implements Fulfillment {
    Courier {
        Objects.requireNonNull(address, "address");
        Objects.requireNonNull(recipient, "recipient");
        recipient = recipient.trim();
        if (recipient.isEmpty()) {
            throw new IllegalArgumentException("Missing recipient");
        }
    }
}

record Digital(String email) implements Fulfillment {
    Digital {
        Objects.requireNonNull(email, "email");
        email = email.trim();
        if (email.isEmpty()) {
            throw new IllegalArgumentException("Missing email");
        }
    }
}

record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(city, "city");
        street = street.trim();
        city = city.trim();
        if (street.isEmpty() || city.isEmpty()) {
            throw new IllegalArgumentException("Invalid address");
        }
    }
}
~~~

What this structure expresses:

- `Fulfillment` is the **base type** representing the choice.
- `permits Pickup, Courier, Digital` lists the **types permitted to directly implement** `Fulfillment`.
- Each `record` holds exactly the fields needed for its corresponding variant.
- Record constructors check several **data invariants** upon object creation.
- States like "pickup but missing store ID" no longer exist when objects are built through valid constructors.
- `Address` is a product type with two required fields, reused by the `Courier` variant.

Creating values:

~~~java
Fulfillment a = new Pickup(" HN-01 ");
Fulfillment b = new Courier(
        new Address("12 Trần Phú", "Hà Nội"),
        "Lan"
);
Fulfillment c = new Digital("user@example.com");

System.out.println(((Pickup) a).storeId()); // "HN-01"
~~~

The final cast is only to illustrate accessing a variant's field. In real applications, we typically **branch by variant** using `instanceof` or pattern matching instead of unchecked casts.

### What Is "Finite"?

The number of **permitted direct variant types** is finite at declaration time: `Pickup`, `Courier`, `Digital`. Yet the number of **values** is vast: you can construct many `Pickup` instances with different store IDs or many `Courier` instances with different addresses.

Thus, `sealed` does not mean the type has only three values; it means **the set of direct cases in the hierarchy is restricted**.

## 4. How `sealed`, `permits`, and Direct Inheritance Restrictions Work

Simple syntax:

~~~java
sealed interface Message permits TextMessage, ImageMessage {}

record TextMessage(String text) implements Message {}

record ImageMessage(String url) implements Message {}
~~~

A type not listed in `permits` cannot arbitrarily implement the base type directly:

~~~java
// DOES NOT COMPILE: NotPermitted is not in permits.
// record NotPermitted(String value) implements Message {}
~~~

Key rules:

1. A `sealed class` or `sealed interface` specifies which **direct subtypes** may be declared.
2. Every permitted direct subtype must explicitly declare its continuation status via `final`, `sealed`, or `non-sealed`, unless already implicitly fixed by the language (for example, `record` is implicitly `final`).
3. In a **named module**, permitted subtypes must reside in the **same module** as the sealed type; in an **unnamed module**, they must reside in the **same package**.
4. A subtype named in `permits` must **directly extend or implement** the sealed type, not merely be an indirect descendant.
5. Writing `permits` is not always mandatory: Java can infer the list from direct subtype declarations in the **same compilation unit** where language rules allow. For lessons and multi-file APIs, writing `permits` explicitly is usually clearer to read.

These rules are enforced by the compiler and JVM; they are stronger than a comment like "please do not add more subtypes." Even so, the validity of **data inside each subtype** remains the responsibility of constructors or validation logic.

## 5. `final`, `sealed`, and `non-sealed`: Three Ways to Continue a Hierarchy

A direct subtype of a sealed type must declare how far classes below it can extend it.

| Keyword | Inheritance Meaning |
| --- | --- |
| `final` | Disallows further subclassing from this class |
| `sealed` | Continues restricting its own direct subtypes |
| `non-sealed` | Reopens unrestricted extension/implementation from this branch |

Example:

~~~java
sealed interface Event permits Login, SystemEvent, ExtensionEvent {}

record Login(String userId) implements Event {}

// This branch stays closed, permitting two child variants.
sealed interface SystemEvent extends Event
        permits Started, Stopped {
}

record Started(long timestamp) implements SystemEvent {}
record Stopped(String reason) implements SystemEvent {}

// This branch intentionally opens up to new subtypes.
non-sealed interface ExtensionEvent extends Event {}

record VendorEvent(String vendor, String description)
        implements ExtensionEvent {}
~~~

Observations:

- `Login` is a record, so it has no child subtypes.
- `SystemEvent` is sealed, allowing only `Started` and `Stopped` directly.
- `ExtensionEvent` is `non-sealed`, so another type like `VendorEvent` can implement it without modifying `permits` on `Event`.

**A sealed interface with a `non-sealed` branch does not form a fully closed set of concrete leaf variants.** It only closes the list of direct subtypes at the declared level.

This has practical consequences for exhaustive handling. If you want a **truly closed** choice model for analyzing every concrete case, limit or avoid `non-sealed` unless intentional extensibility is needed.

## 6. When to Use `sealed class` vs. `sealed interface`

Both restrict the inheritance hierarchy, yet suit different models.

### 6.1. `sealed interface`: Flexible with Records and Multiple Data Shapes

~~~java
sealed interface Outcome permits Approved, Declined {}

record Approved(String confirmation) implements Outcome {}

record Declined(String reason) implements Outcome {}
~~~

Advantages:

- Variants can be concise `record`s.
- A record can still implement additional interfaces.
- The base type describes a **role or set of cases** rather than sharing concrete state.
- Well suited for `Result`, business statuses, events, and classifications.

Notably, a `record` **cannot extend a user-defined base class**: a record already extends `java.lang.Record` and is a `final` class. If variants should be records, a sealed interface is the natural design.

### 6.2. `sealed class`: Useful When Shared State or Behavior Needs Protection

~~~java
import java.util.Objects;

abstract sealed class TaskState
        permits Queued, Running, Finished {

    private final String taskId;

    protected TaskState(String taskId) {
        this.taskId = Objects.requireNonNull(taskId);
    }

    public final String taskId() {
        return taskId;
    }
}

final class Queued extends TaskState {
    Queued(String taskId) {
        super(taskId);
    }
}

final class Running extends TaskState {
    Running(String taskId) {
        super(taskId);
    }
}

final class Finished extends TaskState {
    private final boolean success;

    Finished(String taskId, boolean success) {
        super(taskId);
        this.success = success;
    }

    boolean success() {
        return success;
    }
}
~~~

Here `TaskState` holds the shared `taskId` and validates it in the base constructor. Subclasses can add state appropriate for each status.

The advantage is sharing **implementation code, constructors, and state**. The trade-off is coupling the hierarchy to **class inheritance**, which is less concise than records and imposes tighter construction rules.

**Selection rule:** if you mainly need "one of several data shapes," prefer `sealed interface` + `record`; if there is genuinely shared state or base-class behavior to encapsulate, consider `abstract sealed class`.

## 7. Java 17: Handling Variants via Pattern Matching for `instanceof`

In Java 17, **pattern matching for `instanceof`** is a standard feature. You can test the type and bind a variable in the same expression:

~~~java
static String fulfillmentLabel(Fulfillment fulfillment) {
    Objects.requireNonNull(fulfillment, "fulfillment");

    if (fulfillment instanceof Pickup pickup) {
        return "Store pickup: " + pickup.storeId();
    }

    if (fulfillment instanceof Courier courier) {
        return "Deliver to: "
                + courier.address().street()
                + ", " + courier.address().city()
                + " — recipient: " + courier.recipient();
    }

    if (fulfillment instanceof Digital digital) {
        return "Send digitally to: " + digital.email();
    }

    throw new IllegalStateException("Unhandled variant");
}
~~~

Unlike:

~~~java
if (fulfillment instanceof Pickup) {
    Pickup pickup = (Pickup) fulfillment;
    // ...
}
~~~

the pattern `instanceof Pickup pickup` makes the check and type narrowing cleaner, avoiding repeated casts.

**Java 17 limitation:** the `if` chain above **is not checked by the compiler for exhaustiveness** merely because the base type is sealed. If a new permitted variant is added later, the method still compiles while missing that branch; the `throw` branch catches the omission only at runtime.

Therefore, on Java 17, thoroughly test all variants or consider another dispatch pattern such as a visitor if additional compile-time checking is desired.

## 8. Java 21: Pattern Matching for `switch` and Exhaustiveness Checking

From **Java 21**, pattern matching in `switch` is a standard feature (no preview flag needed). When the selector has a sealed type with a suitable set of subtypes, the compiler can verify whether a `switch expression` covers all cases.

**Java 21 example**, using the same `Fulfillment` from Section 3:

~~~java
static String label21(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup p ->
                "Store: " + p.storeId();

        case Courier c ->
                "Delivery: " + c.address().street()
                        + ", " + c.address().city();

        case Digital d ->
                "Email: " + d.email();
    };
}
~~~

Because `Pickup`, `Courier`, and `Digital` are all permitted direct branches and are final `record`s, these cases cover every **valid non-null value** of `Fulfillment`.

If `ScheduledDelivery` is added to `permits` as a new variant, non-exhaustive `switch` sites can become **compile-time errors** upon recompilation. This is a major benefit when evolving a closed hierarchy.

### Java 17 and Java 21 Do Not Share the Same `switch` Syntax

| Feature | Java 17 | Java 21 |
| --- | --- | --- |
| `sealed class/interface` | Standard | Standard |
| `record` | Standard | Standard |
| Pattern matching for `instanceof` | Standard | Standard |
| Type patterns in `switch` | Preview only; do not assume default availability | Standard |
| Record patterns in `switch` | Not yet standard | Standard |

The `label21` example **must not be presented as Java 17 code runnable without preview flags**. When teaching or writing in a codebase, always state the JDK version level and corresponding compiler flags.

### `null` Still Requires Attention

`null` is not a variant of a sealed type. If `fulfillment` is `null`, a `switch` without a `null` handler still throws `NullPointerException` under Java semantics.

If `null` is a permitted input, Java 21 lets you handle it explicitly:

~~~java
static String nullableLabel21(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case null -> "No fulfillment method selected";
        case Pickup p -> "Store " + p.storeId();
        case Courier c -> "Deliver to " + c.address().city();
        case Digital d -> "Email " + d.email();
    };
}
~~~

If `null` is disallowed, check at the boundary or use `Objects.requireNonNull` so the contract is clear. **`sealed` does not automatically guarantee non-null.**

## 9. Avoid `default` When You Want the Compiler to Flag New Variants

A `switch` with `default` handles all remaining cases:

~~~java
// Java 21:
static String coarseLabel(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup p -> "Store pickup";
        default -> "Other method";
    };
}
~~~

This is reasonable if all remaining cases genuinely **share one policy**. However, if the goal is forcing code to handle every variant explicitly, `default` **hides part of the benefit** of a sealed hierarchy: when adding a variant, the compiler will not report a missing branch because `default` absorbs everything else.

Guideline:

- For **coarse summary display**, `default` can be an intentional choice.
- For **variant-specific business obligations**, prefer explicit cases so adding a variant forces maintainers to review every handler.
- Do not add `default` merely to "make it compile" when case safety is still required.

For a sealed hierarchy containing a `non-sealed` branch, a case covering that `non-sealed` type may be needed; not every concrete subtype beneath it can be enumerated finitely.

## 10. Sum Types Help Separate Data and Behavior Purely

A sealed interface can serve as an **input data model**, with business calculations placed in separate pure functions.

Java 21 example:

~~~java
static long shippingFeeCents(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup ignored -> 0L;
        case Courier c ->
                c.address().city().equals("Hà Nội") ? 25_000L : 35_000L;
        case Digital ignored -> 0L;
    };
}
~~~

This is an **illustrative fee policy**, not a real shipping calculation algorithm. The function makes no network calls, writes no logs, and only reads `Fulfillment`; when input values are kept immutable, it can be treated as a pure value computation.

Multiple computations can operate over **the same variant hierarchy**:

~~~text
Fulfillment
  |-- label(fulfillment)           -> String
  |-- shippingFeeCents(...)        -> long
  |-- needsAddress(...)            -> boolean
  '-- buildReceiptLine(...)        -> String
~~~

This is an advantage of organizing around **data + transformation functions**: adding a new operation only requires writing a new function without editing the records describing the data.

### Side Effects Still Need Separate Control

The same `switch` could still call HTTP, write to a database, or send emails inside each case. `sealed` does not automatically make code pure.

A clean design typically separates:

~~~text
Validated data
         |
         v
   Fulfillment (sealed)
         |
         v
  Pure business functions
         |
         v
  Pure plan / result
         |
         v
 Adapters executing I/O
 (database, email, HTTP)
~~~

Separating **describing data and decisions** from **executing effects** makes testing easier and curtails hidden dependencies.

## 11. Modeling Failure Outcomes with a Sealed Interface

`sealed` is not only for UI states. It fits outcomes with multiple **mutually exclusive cases**.

Example of a stock reservation operation:

~~~java
record Stock(long available) {
    Stock {
        if (available < 0) {
            throw new IllegalArgumentException("Negative stock");
        }
    }
}

sealed interface ReserveOutcome
        permits Reserved, OutOfStock, InvalidQuantity {
}

record Reserved(Stock next, long reserved)
        implements ReserveOutcome {
}

record OutOfStock(long requested, long available)
        implements ReserveOutcome {
}

record InvalidQuantity(long requested)
        implements ReserveOutcome {
}

static ReserveOutcome reserve(Stock current, long requested) {
    Objects.requireNonNull(current, "current");

    if (requested <= 0) {
        return new InvalidQuantity(requested);
    }
    if (requested > current.available()) {
        return new OutOfStock(requested, current.available());
    }

    return new Reserved(
            new Stock(current.available() - requested),
            requested
    );
}
~~~

The `reserve` function **does not mutate `current`**. It computes the outcome from the old data and new request, returning one of three variants.

~~~java
ReserveOutcome a = reserve(new Stock(8), 3);
// Reserved(next = Stock(5), reserved = 3)

ReserveOutcome b = reserve(new Stock(8), 12);
// OutOfStock(requested = 12, available = 8)

ReserveOutcome c = reserve(new Stock(8), 0);
// InvalidQuantity(requested = 0)
~~~

Each branch carries **its own data**:

- `Reserved` carries the new stock snapshot.
- `OutOfStock` carries the requested and available quantities.
- `InvalidQuantity` carries the invalid input quantity.

No `success` flag paired with multiple `null` or dummy fields is needed.

### Purity Does Not Equal Concurrency-Safe Stock Updates

`reserve` computes only against **one `Stock` snapshot**. Two concurrent requests could both read stock `8`, both compute `Reserved`, and both write results. To decrement real inventory, the system needs **transactions or conditional version-checked writes** at the storage layer. `sealed` models business outcomes; it does not replace concurrency control or data access locking.

## 12. Sealed + Generics: A Simple `Result<T>` Model

We can also define a result type carrying a generic success value `T`:

~~~java
sealed interface Result<T> permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(String code, String message)
        implements Result<T> {}
~~~

With this model:

~~~java
Result<Long> success = new Ok<>(25_000L);

Result<Long> failure =
        new Err<>("INVALID_PRICE", "Invalid price");
~~~

`Result<Long>` has two cases: a `Long` value or error details. Type names may vary—`Outcome`, `Either`, `Validated`—across libraries. What matters is **the semantics of the variants and handling contract**, not just the name `Result`.

A higher-order function can **fold** the two cases in Java 17:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <T, R> R foldResult(
        Result<T> result,
        Function<? super T, ? extends R> onOk,
        BiFunction<String, String, ? extends R> onErr
) {
    if (result instanceof Ok<?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return onOk.apply(value);
    }

    if (result instanceof Err<?> err) {
        return onErr.apply(err.code(), err.message());
    }

    throw new IllegalStateException("Missing Result variant");
}
~~~

**Generic type erasure note:** at runtime, Java does not retain full type information for `Result<T>`'s type parameter `T`; the illustration above requires a cast in the `Ok<?>` branch. In a production API, `fold` can be made an **abstract method on `Result<T>` itself** implemented in `Ok<T>`/`Err<T>` to avoid casts at call sites, or handled via Java 21 pattern `switch` depending on the design.

### How Do Functor and Monad Relate?

On success results, we can write `map` to apply a pure function to `T`, while `Err` preserves the error. With `flatMap`, the callback has shape `T -> Result<U>`; it runs **only when the input succeeded**, passing its result to the next step.

The sealed data structure distinguishes `Ok` from `Err`, yet **Functor/Monad laws** also depend on how `map`, `flatMap`, `pure`, and result equivalence are implemented. **Having `sealed` does not automatically give you a law-abiding Monad.**

## 13. Comparing Sealed Hierarchies with Enums

Java has long had `enum`. When do we need `sealed` instead of an enum?

~~~java
enum OrderPhase {
    CREATED,
    PAID,
    CANCELLED
}
~~~

`enum` fits when choices are **named constants** needing little or no per-case data.

However, if each case carries different information:

~~~text
OrderStatus
  CREATED(createdAt)
  PAID(receiptId, paidAt)
  CANCELLED(reason, cancelledAt)
~~~

then sealed + record can express it more clearly:

~~~java
sealed interface OrderStatus
        permits Created, Paid, Cancelled {}

record Created(long createdAt) implements OrderStatus {}

record Paid(String receiptId, long paidAt)
        implements OrderStatus {}

record Cancelled(String reason, long cancelledAt)
        implements OrderStatus {}
~~~

| Criterion | `enum` | `sealed interface` + record |
| --- | --- | --- |
| Number of case kinds | Finite | Can restrict branches to a finite set |
| Values per case | Usually one enum constant per name | Many distinct record instances per variant |
| Variant-specific data | Possible via fields/constructors/methods, but less flexible for varying payloads | Natural: each record has its own fields |
| Extending case set | Add enum constant | Add subtype and update `permits` |
| Exhaustive `switch` checking | Yes with appropriate `switch expression` | Yes with appropriate Java 21 pattern `switch` |
| Fit for simple statuses | Excellent | May be over-engineered |
| Fit for choices with varied payloads | Usable, yet often verbose | Usually clearer |

**Do not use `sealed` just to replace a three-constant enum with no per-case data.** Abstraction should stay proportional to requirements.

## 14. How Does `sealed` Differ from an Ordinary Open Base Type?

With an unsealed interface:

~~~java
interface Notification {}
~~~

any accessible class can write `implements Notification` under normal visibility rules. That is an **open contract**: libraries and users can add new notification types.

With `sealed interface Notification permits EmailNotification, SmsNotification`, the library author controls which types can implement it directly. This is an **intentionally closed contract**.

The distinction is an architectural choice:

- **Closed models** fit when variants belong to a well-defined domain, exhaustive analysis is desired, and consistency must be controlled.
- **Open models** fit extension points, plugins, integration providers, or mechanisms where library consumers must supply their own implementations.

If an interface is meant for third-party plugins, sealing it **breaks extensibility**. A `non-sealed` branch can be provided for extensions, accepting that closure is then limited.

## 15. API Evolution: Adding a Variant Exposes Missing Handlers

Suppose the first version only has:

~~~text
Fulfillment = Pickup | Courier | Digital
~~~

A later version adds:

~~~text
ScheduledCourier(address, timeWindow)
~~~

Changes to review:

1. Update the base type's `permits` list and declare the new record.
2. Add validation rules for the new variant's data.
3. Review classification, fee calculation, label formatting, persistence, and DTO mapping functions.
4. In Java 21, recheck exhaustive `switch expression`s **that do not hide cases behind `default`**, as the compiler can report missing branches upon recompilation.
5. In Java 17, audit `instanceof` chains and tests, since the compiler does not verify exhaustiveness for those chains.
6. Check compatibility with pre-compiled callers, external libraries, and serialized data; do not assume adding a variant is always backwards-compatible.

**Decide intentionally upfront:** will you add new cases frequently, or add new operations frequently? With a closed sealed model, **adding new processing functions** is usually easy; **adding a new variant** requires reviewing exhaustive handlers. This is a fundamental trade-off of algebraic data design.

### Do Not Treat Compile Errors Purely as a Drawback

When adding a variant causes incomplete `switch` expressions to fail compilation, that is a **useful maintenance signal**: places exist where the new variant's meaning must be decided. Omitting `default` is not mere syntax preference—it turns the type system into a checklist of business obligations.

## 16. Immutability, `null`, and the Limits of Records

`record` is ideal for holding each variant's data, yet **a record does not equate to deep immutability**.

~~~java
import java.util.List;

record Batch(List<String> ids) {
    Batch {
        ids = List.copyOf(ids);
    }
}
~~~

`List.copyOf` keeps `Batch` from retaining a mutable list passed in by callers. However, if list elements are **mutable objects**, they can still change via another reference. This example uses `String`, which is safer regarding element immutability.

Distinguish clearly:

- **`sealed`**: restricts direct inheriting classes/interfaces.
- **`record`**: represents a data class with explicit components; instance fields are `final`, yet reference values can point to mutable objects.
- **Constructors/validators**: verify invariants such as non-null fields, non-empty strings, or non-negative amounts.
- **Encapsulation and defensive copies**: protect snapshots from mutation through shared references.

For example, `Pickup(null)` can be caught and rejected by a constructor, yet without constructor checks, `sealed` **does not eliminate `null` inside records**. Likewise, Java permits a variable of type `Fulfillment` to hold `null`, whether the hierarchy is sealed or not.

When data arrives via HTTP, JSON, or a database, validate and normalize it **before or during record construction**, rather than trusting types produced by deserialization frameworks alone.

## 17. External Data Boundary: Parse Before Creating Variants

In real applications, fulfillment data may arrive as a DTO with a `kind` field and optional fields. Do not let raw DTOs become your permanent domain model.

~~~text
JSON / HTTP request
     |
     v
DTO (kind + potentially missing fields)
     |
     | parse, validate, normalize
     v
Fulfillment (sealed + record)
     |
     | pure business functions
     v
Shipping label / fee / outcome
     |
     v
Adapters: database, email, API
~~~

Basic boundary example:

~~~java
record FulfillmentRequest(
        String kind,
        String storeId,
        String address,
        String city,
        String recipient,
        String email
) {}

static Fulfillment parseFulfillment(
        FulfillmentRequest request
) {
    Objects.requireNonNull(request, "request");

    if ("pickup".equals(request.kind())) {
        return new Pickup(request.storeId());
    }

    if ("courier".equals(request.kind())) {
        return new Courier(
                new Address(request.address(), request.city()),
                request.recipient()
        );
    }

    if ("digital".equals(request.kind())) {
        return new Digital(request.email());
    }

    throw new IllegalArgumentException(
            "Unsupported fulfillment kind");
}
~~~

The snippet throws exceptions on invalid input to keep the focus on the sealed model. An API that reports errors to users can return **`Result<Fulfillment, ValidationError>`** and accumulate per-field errors instead of throwing during validation.

Once a `Fulfillment` is constructed, business functions can rely on conditions actually checked by its constructors. Still, be cautious with methods reading external data or checking time-dependent rules: stock availability, permissions, transactions, and network state cannot be proved merely by a previously constructed sealed value.

## 18. Do Not Equate `sealed` with a Complete Error-Handling Model

A sealed `Result<T>` can describe `Ok` and `Err`, yet **it does not catch exceptions, manage I/O, or handle timeouts on its own**. For example:

~~~java
static Result<Long> parsePositive(String raw) {
    try {
        long value = Long.parseLong(raw);
        if (value <= 0) {
            return new Err<>("NOT_POSITIVE", "Must be greater than 0");
        }
        return new Ok<>(value);
    } catch (NumberFormatException ex) {
        return new Err<>("INVALID_NUMBER", "Not a valid long integer");
    }
}
~~~

Here, numeric syntax errors become an `Err` variant, while success becomes `Ok`. For `null`, `Long.parseLong` throws `NumberFormatException`, so the `catch` block in this example also maps it to `Err`. If business logic needs to distinguish **missing input** from **malformed string input**, check `null` separately beforehand and return distinct error codes.

Similarly, if a function makes a network call and returns `Result<T>`, it still performs network side effects. **Representing result cases via a sum type** and **managing execution effects** are two distinct responsibilities.

## 19. Testing Designs by Case

Sealed models lend themselves well to **per-variant behavioral tests**. For `Fulfillment`, verify:

| Data / Variant | What to Verify |
| --- | --- |
| `Pickup("HN-01")` | Has `storeId`, store pickup label, and right fee |
| `Courier(Address(...), "Lan")` | Has address and recipient; fee follows rules |
| `Digital("user@example.com")` | Requires no shipping address |
| Whitespace-only `storeId` | Constructor rejects per contract |
| Address missing city | Constructor rejects per contract |
| `null` selector | Null policy is handled explicitly |
| Adding a new variant | All `switch` sites and tests are reviewed |

For `ReserveOutcome`, three corresponding test paths apply:

~~~java
ReserveOutcome ok = reserve(new Stock(10), 3);
ReserveOutcome shortage = reserve(new Stock(2), 3);
ReserveOutcome bad = reserve(new Stock(10), -1);

System.out.println(ok instanceof Reserved);           // true
System.out.println(shortage instanceof OutOfStock);    // true
System.out.println(bad instanceof InvalidQuantity);    // true
~~~

To test **purity**, also verify old snapshots are unmodified and equal inputs yield equal contents. To test **compiler behavior** when adding a variant, rebuild with the target JDK; do not rely solely on a runtime test suite when changing API hierarchies.

## 20. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "`sealed` means only a few objects can ever be created." | `sealed` restricts **permitted subclasses**, not instance counts. |
| "Any record can automatically subclass any sealed interface." | It must directly implement an interface that permits it; records cannot bypass `permits`. |
| "`sealed` guarantees all contained data is valid." | Constructors, validators, and domain rules must still be written. |
| "`sealed` makes objects deeply immutable." | No; mutable data inside can still change. |
| "Java 17 has standard `switch` pattern matching like Java 21." | No; Java 17 has standard `instanceof` pattern matching, while pattern `switch` was preview. |
| "`non-sealed` still closes all branches beneath it." | `non-sealed` reopens inheritance/implementation from that branch. |
| "Every sealed type should have `default` in `switch`." | If exhaustiveness is desired, `default` can hide newly added missing branches. |
| "Adding a new variant does not affect API consumers." | Branching logic, serialization, tests, and API clients may need updates. |
| "`sealed` replaces `enum` in every scenario." | `enum` is simpler for fixed constants without per-case payloads. |
| "`sealed` makes computations pure." | Side effects depend on function behavior, not the `sealed` modifier. |
| "Using a sealed `Result` eliminates exception handling." | Runtime error, I/O, cancellation, retry, and concurrency policies are still needed. |

## 21. Practice Exercises

**Exercise 1 — Turning Flags into a Sum Type.** A payment DTO has `boolean byCard`, `String cardToken`, `String bankAccount`, and many `null`s. Design a `sealed interface PaymentMethod` with two records `CardPayment` and `BankTransfer`. Explain which invalid combinations are eliminated.

**Exercise 2 — Understanding `permits`.** Write `sealed interface Command permits Create, Delete` and the two records. Try adding `record Update(...) implements Command` without editing `permits`. Why does the compiler reject it?

**Exercise 3 — Choosing `final`, `sealed`, `non-sealed`.** An `Event` hierarchy has a closed `Login`, `SystemEvent` needing two child subtypes, and `PluginEvent` open for external implementations. Choose the modifier for each branch and explain the exhaustiveness trade-off.

**Exercise 4 — `sealed class` or `sealed interface`?** For task states sharing `taskId` and a validating constructor, when is `abstract sealed class` appropriate? When does `sealed interface` + `record` simplify the model?

**Exercise 5 — Branching in Java 17.** Write `describe(ReserveOutcome)` using `instanceof` pattern matching. Why is a fallback throw branch or thorough testing needed when adding new subtypes?

**Exercise 6 — Java 21 `switch`.** Write a `switch expression` returning labels for `Pickup`, `Courier`, and `Digital` without `default`. When adding `ScheduledCourier`, what issue does the compiler detect upon rebuild?

**Exercise 7 — `null` and Immutability.** Why does `sealed interface Fulfillment` not forbid `Fulfillment f = null`? Why is a record holding `List<MutableItem>` not deeply immutable? Describe boundary validation and copying steps.

**Exercise 8 — Modeling Business Outcomes.** Use `ReserveOutcome` to represent: success with remaining stock; out of stock with available count; invalid requested quantity. Compare with a design returning `boolean success` and multiple optional fields.

**Exercise 9 — `sealed` and Monads.** Define `Result<T>` with `Ok<T>` and `Err<T>`. Sketch `map` and `flatMap`; why is a `sealed` definition alone insufficient to prove those operations obey Monad laws?

**Exercise 10 — Open API Design.** A library wants users to implement new `NotificationChannel`s. Should this interface be directly `sealed`? If you want internal variants closed while supporting plugins, propose a structure with an open branch.

**Exercise 11 — Dynamic Conditions.** Two concurrent requests call `reserve(Stock(10), 7)` and both receive `Reserved`. Why do `sealed` and pure functions not guarantee real inventory is decremented safely? Propose a transaction or version-check strategy.

**Reference Hints:** Exercise 1 uses `PaymentMethod = CardPayment(token) | BankTransfer(account)`; each variant holds its required field, still needing string validation. Exercise 2 fails because the new subtype is absent from `permits`. Exercise 3 uses `Login` final/record, `SystemEvent` sealed, `PluginEvent` non-sealed; the open branch does not close concrete leaf subtypes. Exercise 4 favors `sealed class` for shared state/constructor; `sealed interface` suits records. Exercise 5 highlights Java 17 lacks compiler exhaustiveness checking on `if instanceof` chains. Exercise 6 uses `switch` without `default` to catch missing new cases at compile time. Exercise 7 relies on null checks, validating constructors, and defensive copying/element immutability. Exercise 8 gives three payload-specific variants without an ambiguous `success` flag. Exercise 9 requires lawful operation definitions, not just the data layout. Exercise 10 favors an open interface or an intentional `non-sealed` branch. Exercise 11 requires data-source synchronization, not only snapshot checks.

---

**Key Takeaway:** `sealed class` and `sealed interface` let Java model **a controlled set of choices** by restricting direct subtypes. `sealed interface` combined with `record` is a natural way to represent sum types: each variant owns its data and invariants, while pure functions handle them case by case. Java 17 supports pattern matching with `instanceof`; Java 21 enables exhaustive pattern `switch` over sealed hierarchies. However, **sealing does not replace validation, deep immutability, I/O management, concurrency control, or API extensibility design**.
