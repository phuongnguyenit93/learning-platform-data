# Making Illegal States Unrepresentable Through Type Design

A good data model does more than hold information. It also states **which states are allowed to exist** and **which operations make sense in each state**. If an object can represent "an order that is paid but not yet created", "home delivery with no address", or "an order quantity of -3", the system has to repeat `if` checks everywhere. Missing a check in just one branch lets invalid states slip into business logic.

In functional programming, a prominent design principle is **make illegal states unrepresentable**—striving to design a **type's value domain** so meaningless configurations cannot be created through normal valid operations. In Java, we use `enum`, `record`, `sealed interface`, *sum/product types*, value objects, smart constructors, and transition functions; however, Java **lacks** general dependent types or linear ownership guarantees, so not every business condition can be proven at compile time.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, immutability, higher-order functions, and composition with data modeling: when types accurately mirror the domain, functions receiving that data have fewer invalid cases to handle. This topic also lays the groundwork for understanding `Option`/`Result`, *algebraic data types* (ADTs), Functor/Monad, and isolating side effects at system boundaries.

**Expected outcomes:** After this lesson, you will be able to spot "too many flags and nulls" designs, express choices with sum types, group coexisting fields with product types, construct value objects via invariant-checking constructors, parse untrusted input into valid domain data, use types to block operations in the wrong state, test invariants, and recognize **what types alone cannot guarantee** in multi-request, multi-threaded systems.

> **Takeaway:** Do not only ask "where should I validate bad data?". Also ask **"why does this type allow building invalid data in the first place?"**. Put stable rules into type structure; keep rules involving time, databases, and authorization at controlled boundaries.

## 1. Distinguishing Representable States from Meaningful States

Consider a simplified order representation:

~~~java
record OrderBad(
        String id,
        long amountCents,
        boolean pickup,
        boolean delivery,
        String deliveryStreet,
        String pickupStoreId,
        boolean paid,
        boolean cancelled
) {}
~~~

Looking solely at the signature, you can construct:

~~~java
OrderBad impossible = new OrderBad(
        null,
        -10_000L,
        true,
        true,
        null,
        null,
        true,
        true
);
~~~

No Java `record` rule prevents this state on its own. Yet under our assumed business contract:

- `id` must be present and non-empty.
- `amountCents` must be positive.
- An order is **either delivery or store pickup**, not both.
- Delivery requires an address; store pickup requires a store ID.
- Being **paid** and **cancelled prior to payment** cannot simultaneously describe the current state of one entity.

In `OrderBad`, API callers can express many values carrying no valid meaning. As flags increase, boolean combinations grow exponentially:

\[
n\text{ independent Boolean flags}\quad\Rightarrow\quad 2^n\text{ representable combinations}.
\]

With four flags there are \(2^4=16\) combinations; if the domain only permits three, **13 unwanted combinations** remain inside the type's value space. This ratio is illustrative, not a claim that all booleans are bad: only when booleans represent mutually exclusive choices do multiple flags generate meaningless states.

## 2. "Unrepresentable" Differs from "Impossible to Go Wrong Anywhere"

A realistic promise distinguishes three layers:

| Layer | Example | Typical tools |
| --- | --- | --- |
| **Structure / choice kind** | Either delivery or store pickup | `sealed interface` + variants |
| **Value invariants** | Amount must be positive; ID non-blank | Value objects + validating constructors/factories |
| **Context-dependent rules** | Customer has credit; current stock; payment authority | Domain functions, transactions, authorization system |

**Choice structure** can largely be expressed at compile time. **Value invariants** like "amount greater than 0" usually require runtime checks because Java `long` includes negative numbers. **Rules depending on external world state** must be checked against trusted state at the appropriate time.

Therefore, the goal is not "delete every `if` statement", but rather:

1. Once a value has been validated into a domain type, structural checks need not be repeated everywhere.
2. Invalid combinations are blocked directly in the public API.
3. Remaining checks have **clear locations and meanings**.
4. Never claim the compiler proved something the actual system does not guarantee.

## 3. Product Types: Group Only Facts That Truly Coexist

A *product type* holds components **simultaneously**. In Java, `record` is a direct representation:

~~~java
record Coordinates(double latitude, double longitude) {}

record Address(String street, String city) {}
~~~

From a set-theoretic perspective, if the first field has domain \(A\) and the second has domain \(B\), pairs live in:

\[
A\times B.
\]

However, a product type **does not automatically ensure** every pair of values is valid. With `Coordinates`, Java still allows:

~~~java
new Coordinates(999.0, Double.NaN);
~~~

Validation must be added:

~~~java
record Coordinates(double latitude, double longitude) {
    Coordinates {
        if (!Double.isFinite(latitude)
                || !Double.isFinite(longitude)
                || latitude < -90.0 || latitude > 90.0
                || longitude < -180.0 || longitude > 180.0) {
            throw new IllegalArgumentException(
                    "Invalid coordinates");
        }
    }
}
~~~

In short: **records establish product structure; constructors guard value invariants**. Writing a `record` without domain design still lets invalid states pass through.

## 4. Sum Types: Modeling One of Multiple Choices

A *sum type* expresses **one of several variants**, contrasting with a product type that holds **all fields together**.

For example, an order with two fulfillment options:

~~~java
sealed interface Fulfillment
        permits Delivery, Pickup {}

record Delivery(Address address)
        implements Fulfillment {}

record Pickup(String storeId)
        implements Fulfillment {}
~~~

Conceptually:

\[
\operatorname{Fulfillment}
=
\operatorname{Delivery}(\operatorname{Address})
+
\operatorname{Pickup}(\operatorname{StoreId}).
\]

Here the plus sign represents **sum-type alternation**, not arithmetic addition. We do not need `isPickup`/`isDelivery` flags or conditionally null fields for both branches.

A `Fulfillment` value is either `Delivery` **or** `Pickup`. Through a valid instance of that type, it cannot represent both branches simultaneously. Still, `null`s and inner fields must be guarded:

~~~java
import java.util.Objects;

record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
        if (street.isBlank() || city.isBlank()) {
            throw new IllegalArgumentException(
                    "Incomplete address");
        }
    }
}

record StoreId(String value) {
    StoreId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "Blank store ID");
        }
    }
}

record Delivery(Address address)
        implements Fulfillment {
    Delivery {
        Objects.requireNonNull(address);
    }
}

record Pickup(StoreId storeId)
        implements Fulfillment {
    Pickup {
        Objects.requireNonNull(storeId);
    }
}
~~~

Once constructors validate properly, the domain type forces creators to pick **strictly one option** and supply the required data for that branch.

## 5. Why Multiple `Optional` Fields Are Rarely Enough

An alternative design:

~~~java
import java.util.Optional;

record FulfillmentWithOptionals(
        boolean deliver,
        Optional<Address> deliveryAddress,
        Optional<StoreId> pickupStoreId
) {}
~~~

This has three independent components: a boolean and two Optionals. Structurally, you can still create:

~~~java
new FulfillmentWithOptionals(
        true,
        Optional.empty(),
        Optional.of(new StoreId("S-01"))
);
~~~

This specifies delivery with no address while supplying a store ID. `Optional` expresses **absence**; it does not enforce cross-field correlation like "if Delivery then Address must exist; if Pickup then StoreId must exist".

When options are **mutually exclusive**, a sum type states intent directly:

~~~java
Fulfillment shipping =
        new Delivery(new Address("12 Le Loi", "Da Nang"));

Fulfillment collection =
        new Pickup(new StoreId("STORE-01"));
~~~

`Optional` remains useful for attributes that are **truly optional** across branches, such as delivery instructions. Do not banish `Optional` entirely; place it where presence/absence reflects genuine domain meaning.

## 6. Replacing Magic Strings with Enums or Typed Variants

A string-based model:

~~~java
record RawStatus(String status) {}

new RawStatus("PAIDD"); // Typos still construct cleanly.
~~~

If the state space is finite and states **do not carry distinct data**, an `enum` can suffice:

~~~java
enum ReviewDecision {
    APPROVED,
    REJECTED,
    NEEDS_MORE_INFO
}
~~~

If each outcome requires distinct data, a bare enum falls short. For example:

- `Approved` needs `approvalReference`.
- `Rejected` needs `rejectionReason`.
- `NeedsMoreInfo` needs a list of questions.

A sum type with payloads fits better:

~~~java
import java.util.List;

sealed interface ReviewResult
        permits Approved, Rejected, NeedsMoreInfo {}

record Approved(String approvalReference)
        implements ReviewResult {}

record Rejected(String rejectionReason)
        implements ReviewResult {}

record NeedsMoreInfo(List<String> questions)
        implements ReviewResult {}
~~~

**Note:** these records still need non-null/non-blank validation and defensive copying of `questions`. The sum type guards **choice variants**; constructors guard **per-variant details**.

## 7. Protecting Scalar Invariants with Value Objects

"Primitive obsession" relies on indistinguishable `String`s and `long`s:

~~~java
static void transfer(
        String sourceId,
        String destinationId,
        long cents
) {}
~~~

The compiler lets you swap `sourceId` and `destinationId`; negative amounts are also valid `long`s.

Introduce named types:

~~~java
import java.util.Objects;

record AccountId(String value) {
    AccountId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "Empty AccountId");
        }
    }
}

record PositiveCents(long value) {
    PositiveCents {
        if (value <= 0L) {
            throw new IllegalArgumentException(
                    "Amount must be positive");
        }
    }
}
~~~

Then:

~~~java
static void transfer(
        AccountId source,
        AccountId destination,
        PositiveCents amount
) {}
~~~

Callers cannot accidentally pass a raw `String` for `AccountId` or a negative `long` directly into `PositiveCents` without constructing the value object.

**Limitation:** `source` and `destination` still share `AccountId` and could be swapped. If the business requires distinguishing roles at compile time, you can introduce `SourceAccountId` and `DestinationAccountId` or a command record with named fields; avoid creating types differing only in name if doing so makes the API more awkward than helpful.

### Do not assume "0" is always invalid

`PositiveCents` fits payments that must exceed zero. Domains such as **account balance** or **discount amount** can validly be zero; define a separate type/contract like `NonNegativeCents` instead of forcing one money type everywhere.

## 8. Invariant-Checking Constructors: Guarding at Creation Time

With Java 17 records, compact constructors validate values upon construction:

~~~java
import java.util.Objects;

record UserName(String value) {
    UserName {
        Objects.requireNonNull(value, "value");

        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                    "Name must not be empty");
        }
        value = normalized;
    }
}
~~~

Calling `new UserName("  An  ")` assigns the normalized string to the record's `value` component. Every successfully created `UserName` holds a stripped, non-empty string.

Distinguish two strategies:

- **Reject:** fail on inputs violating rules.
- **Normalize:** transform inputs into canonical form before storing.

Normalization must never silently discard meaningful data. For case-sensitive IDs or Unicode identifiers, never lowercase arbitrarily unless specified by contract.

### Should constructors be private?

Java records expose a constructor matching the record's visibility. If invariants live only in a static factory while a public constructor skips validation, callers can bypass the factory.

A sound rule:

> **Every publicly accessible instantiation path must enforce the type's invariants.**

When you want only a factory to control creation without exposing a public constructor, a `final class` with a private constructor may fit better than a record. Even then, serialization, ORM/reflection, and privileged libraries must be accounted for at trust boundaries; Java types are not an impenetrable runtime security barrier.

## 9. Smart Constructors: Turning Raw Data into Meaningful Values

Data from APIs, CSVs, forms, or databases starts out as untrusted strings:

~~~java
record RawPayment(String accountId, String amountText) {}
~~~

Avoid passing `RawPayment` deep through the business core and re-parsing everywhere. A **smart constructor** accepts raw data, validates it, and returns **a validated value** or errors:

~~~text
RawPayment
   |
   +-- parse accountId
   +-- parse amountText
   +-- validate amount > 0
   |
   +-- SUCCESS --> Payment(AccountId, PositiveCents)
   |
   '-- FAILURE --> list of FieldIssue
~~~

Once converted into `Payment`, downstream functions taking `Payment` never need to re-check "is this numeric?" or "is the ID empty?", assuming a closed model whose constructors all guard invariants.

Not every invalid input should crash via exceptions. For expected user-input mistakes, returning a **Result/Validation** type lets callers pinpoint fields and reasons so users can fix them.

## 10. Typed Result with Errors: Strictly One Branch

If a parser returns `null` on failure, callers can forget to check. If it returns both `value` and `error` as independent fields, a "succeeded yet has errors" state can arise.

A sum type expressing **success or failure**:

~~~java
import java.util.List;
import java.util.Objects;

sealed interface Validation<T>
        permits Accepted, Rejected {}

record Accepted<T>(T value)
        implements Validation<T> {
    Accepted {
        Objects.requireNonNull(value);
    }
}

record Rejected<T>(List<FieldIssue> issues)
        implements Validation<T> {
    Rejected {
        issues = List.copyOf(issues);
        if (issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "Rejected must contain at least one error");
        }
    }
}

record FieldIssue(
        String field,
        String code,
        String message
) {
    FieldIssue {
        Objects.requireNonNull(field);
        Objects.requireNonNull(code);
        Objects.requireNonNull(message);
        if (field.isBlank() || code.isBlank()) {
            throw new IllegalArgumentException(
                    "FieldIssue missing field/code");
        }
    }
}
~~~

A `Validation<Payment>` takes strictly one of two shapes:

~~~text
Accepted(Payment(...))
Rejected([FieldIssue(...), ...])
~~~

There is no third "succeeded with issues" branch in this structure. `Rejected` requires **at least one issue**, preventing empty failures. Because `List.copyOf` is a shallow copy, `FieldIssue` itself must also be immutable to keep error reports stable—here the record contains only immutable Strings.

### Fail-fast or accumulate?

If two input fields can be checked independently (such as name and email), you can **accumulate** both errors so the user can fix them in one pass. If step B depends on a valid A (such as needing a valid token to fetch a resource), you normally **fail-fast along dependencies**; you cannot validate step B using an invalid A.

`Result/Either` handles sequential dependent computations; `Validation` can accumulate independent validation failures. The type name alone does not dictate behavior: design `map`, `flatMap`, or `ap` and composition laws explicitly.

## 11. Boundary Data and Core Data Are Not the Same Type

An HTTP DTO may use strings and nullable fields because it reflects **an untrusted input world**:

~~~java
record RawOrder(
        String id,
        String totalCents,
        String fulfillmentKind,
        String street,
        String city,
        String storeId
) {}
~~~

This is **not necessarily bad design** at the boundary. The DTO captures what the user submitted, including incomplete entries needed for error reporting. Problems start when that DTO is passed as a **validated domain type** throughout the system.

A clear boundary:

~~~text
HTTP / CSV / User input
        |
        v
RawOrder (may be invalid, contain nulls)
        |
        v
parse + validate + normalize
        |
        +--> Rejected<FieldIssue> -> return errors safely
        |
        '--> Accepted<DraftOrder> -> domain core
                                |
                                v
                           pure functions
                                |
                                v
                         effectful adapters
~~~

Inside the core, code does not repeat `if (order.fulfillmentKind().equals("DELIVERY"))` everywhere. Instead, the `Fulfillment` sum type guarantees one valid variant.

## 12. Modeling Conditional Fields

Suppose fulfillment mode changes which fields are mandatory. Poor model:

~~~java
record ShippingBad(
        String mode,
        String street,
        String city,
        String storeId
) {}
~~~

Unwanted combinations:

| mode | street/city | storeId | Valid? |
| --- | --- | --- | --- |
| DELIVERY | Present | Empty | Yes |
| DELIVERY | Missing | Empty | No |
| DELIVERY | Present | Present | No if contract forbids extra fields |
| PICKUP | Empty | Present | Yes |
| PICKUP | Present | Present | No if contract forbids extra fields |
| UNKNOWN | Any | Any | No |

A sum type builds this relationship into the **structure**:

~~~java
sealed interface Fulfillment
        permits Delivery, Pickup {}

record Delivery(Address address)
        implements Fulfillment {}

record Pickup(StoreId storeId)
        implements Fulfillment {}
~~~

`Delivery` and `Pickup` constructors must call `Objects.requireNonNull`, and `Address`/`StoreId` must validate their values. Then no valid `Delivery` object can "require a storeId", nor can a valid `Pickup` require an address; they have distinct payload types right in their signatures.

**A separate business choice remains:** if a `RawOrder` DTO includes `street` alongside `PICKUP`, do you **reject** the extraneous field or **ignore** it? Domain types prevent storing contradictory states, while the parser still decides raw-to-domain conversion rules.

## 13. Time-Varying State: Do Not Just Pile On Boolean Flags

An order lifecycle:

~~~text
Draft --submit--> Submitted --pay--> Paid
                       |
                       '--cancel--> Cancelled
~~~

Using `boolean submitted`, `boolean paid`, and `boolean cancelled` permits nonsensical combinations: `paid=true` while `submitted=false`, or `paid=true` and `cancelled=true` when cancellation is only legal prior to payment.

A sounder model represents the **current state as one variant**:

~~~java
sealed interface OrderState
        permits Draft, Submitted, Paid, Cancelled {}

record Draft(/* preparation payload */)
        implements OrderState {}

record Submitted(Draft original)
        implements OrderState {}

record Paid(Submitted original, PaymentRef payment)
        implements OrderState {}

record Cancelled(Submitted original, CancelReason reason)
        implements OrderState {}
~~~

This is an **outline**; Section 18 defines `Draft` and all value objects completely. With this type, a valid `OrderState` is strictly one of four branches. `Paid` always carries the prior `Submitted` snapshot and payment proof; `Cancelled` carries the cancellation reason.

**Important caveat:** constructing a `Paid` object does not prove an actual payment occurred in a database or payment gateway. Types express **the supplied data and relationships**; how trustworthy that proof is depends on boundary verification and creation controls.

## 14. Typestate: Enforcing State Transitions via Tight Input Types

An `OrderState` sum type **distinguishes variants**. You can go further by setting each operation's **input parameter** to the exact permitted state type.

~~~java
static Submitted submit(Draft draft) {
    return new Submitted(draft);
}

static Paid pay(
        Submitted submitted,
        PaymentRef reference
) {
    return new Paid(submitted, reference);
}

static Cancelled cancel(
        Submitted submitted,
        CancelReason reason
) {
    return new Cancelled(submitted, reason);
}
~~~

Then:

~~~java
Draft draft = ...;

// Fails to compile because pay expects Submitted, not Draft:
// Paid paid = pay(draft, new PaymentRef("PAY-001"));

Submitted submitted = submit(draft);
Paid paid = pay(submitted, new PaymentRef("PAY-001"));
~~~

This is a simple form of **typestate**: the current state type determines valid operations. When all actions flow through typed APIs, many out-of-order state calls fail at compile time.

### What Java typestate does not guarantee

Java lacks general **linear/affine ownership types**, so `submit(draft)` **does not consume** `draft`; the caller still holds that reference. Likewise, a caller holding `submitted` can invoke `pay(submitted,...)` twice or call both `pay` and `cancel` on the same reference. Those calls simply create multiple value objects describing diverging histories.

To ensure **each order transitions once** under concurrency, you need a **single source of truth** and optimistic locking/version checks, conditional updates, transactions, or idempotency keys. Typestate keeps APIs and pure computations cleaner; it **never replaces atomic commits**.

## 15. Distinguishing "Object Immutability" from "Business Entity Continuity"

A `Submitted` value object can be immutable: after creation, its fields never change. Yet a business entity "Order O-101" advances across revisions:

~~~text
O-101 @ revision=1  -> Draft
O-101 @ revision=2  -> Submitted
O-101 @ revision=3  -> Paid
~~~

Each version object is immutable, while **the entity's latest state** updates across transactions.

In functional core / imperative shell architecture:

- **Pure core:** takes the verified current state and event/command, returning a new state or typed error.
- **Effectful shell:** reads from the database, checks authorization, captures version, calls the core, and commits conditionally on version.
- **Recording:** stores events/logs/transaction IDs when the transaction succeeds.

This architecture does not erase side effects. It clarifies **the boundary where effects happen**, letting domain decisions be tested without a database.

## 16. Sealed Types Close Variants, Yet All Branches Must Be Handled

A `sealed interface` restricts implementations to those named in `permits`, and direct subtypes must declare inheritance explicitly (`final`, `sealed`, or `non-sealed`). Records are implicitly `final`, making them convenient for payload variants.

Java 17 example without preview pattern-matching `switch`:

~~~java
static String describe(OrderState state) {
    if (state instanceof Draft draft) {
        return "Draft " + draft.id();
    }
    if (state instanceof Submitted submitted) {
        return "Submitted "
                + submitted.draft().id();
    }
    if (state instanceof Paid paid) {
        return "Paid "
                + paid.submitted().draft().id();
    }
    if (state instanceof Cancelled cancelled) {
        return "Cancelled "
                + cancelled.submitted().draft().id();
    }
    throw new IllegalStateException(
            "Unhandled state");
}
~~~

This snippet **illustrates the idea**; see Section 18 for complete `Draft` and `id()` definitions. With Java 17 `instanceof` pattern matching, each branch accesses its payload without manual casts.

**Key distinction:** sealing a type **does not make an `if/else` chain compiler-checked for exhaustiveness** the way total pattern matching works in some FP languages. Pattern-matching `switch` for sealed types varies by JDK version; in Java 17, pattern `switch` is a **preview feature**, so avoid presenting it as default Java 17 code without preview flags. Whenever a variant is added, inspect all state-handling functions and tests.

## 17. Quantitative and Cross-Field Invariants Cannot Rely on Type Names Alone

Suppose an order carries `totalCents` and `currency`. A value object can require positivity:

~~~java
record PositiveCents(long value) {
    PositiveCents {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Value must be positive");
        }
    }
}
~~~

Other rules are harder:

- Total must equal the sum of line items minus discounts plus taxes and fees.
- All monetary lines being added must share the same currency.
- Product SKUs must exist in an active catalog.
- Ordered quantities must not exceed available inventory at commit time.
- Delivery address must lie within supported service zones on the delivery date.

To enforce **same currency**, you can define `Money(long minorUnits, Currency currency)` with a `Currency` enum and have `add` reject currency mismatches. That remains a **runtime invariant** unless distinct types exist per currency with restricted construction. Java generics cannot statically prove that two `String currencyCode` values are equal.

When currencies vary in decimal precision, do not assume every currency uses cents or the same scale; `PositiveCents` here is a simplified fixed-unit money type. Real modeling must reflect product requirements rather than generic assumptions across all payment domains.

## 18. Complete Java 17 Program: From Raw Data to Valid Domain Types

Problem: take a potentially invalid `RawOrder` from a form/JSON payload and turn it into a `Draft`. The order has **one fulfillment mode** (delivery or store pickup) and a positive total. Once parsed, the API only allows `submit(Draft)`, `pay(Submitted,...)`, or `cancel(Submitted,...)`.

Save the code below as **`LegalStatesDemo.java`**. It is self-contained and uses JDK 17; Sections 13–16 sketched fragments, whereas this is a single runnable Java file.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class LegalStatesDemo {
    private LegalStatesDemo() {}

    // 1. Value objects: validated data.
    record OrderId(String value) {
        OrderId {
            Objects.requireNonNull(value, "orderId");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Order ID must not be blank");
            }
        }
    }

    record PositiveCents(long value) {
        PositiveCents {
            if (value <= 0L) {
                throw new IllegalArgumentException(
                        "Amount must be positive");
            }
        }
    }

    record Address(String street, String city) {
        Address {
            Objects.requireNonNull(street, "street");
            Objects.requireNonNull(city, "city");
            if (street.isBlank() || city.isBlank()) {
                throw new IllegalArgumentException(
                        "Incomplete address");
            }
        }
    }

    record StoreId(String value) {
        StoreId {
            Objects.requireNonNull(value, "storeId");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank store ID");
            }
        }
    }

    record PaymentRef(String value) {
        PaymentRef {
            Objects.requireNonNull(value, "paymentRef");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank payment reference");
            }
        }
    }

    record CancelReason(String value) {
        CancelReason {
            Objects.requireNonNull(value, "cancelReason");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank cancellation reason");
            }
        }
    }

    // 2. Sum type for one of two fulfillment modes.
    sealed interface Fulfillment
            permits Delivery, Pickup {}

    record Delivery(Address address)
            implements Fulfillment {
        Delivery {
            Objects.requireNonNull(address, "address");
        }
    }

    record Pickup(StoreId storeId)
            implements Fulfillment {
        Pickup {
            Objects.requireNonNull(storeId, "storeId");
        }
    }

    // 3. Lifecycle sum type and typestates.
    sealed interface OrderState
            permits Draft, Submitted, Paid, Cancelled {}

    record Draft(
            OrderId id,
            PositiveCents amount,
            Fulfillment fulfillment
    ) implements OrderState {
        Draft {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(
                    fulfillment, "fulfillment");
        }
    }

    record Submitted(Draft draft)
            implements OrderState {
        Submitted {
            Objects.requireNonNull(draft, "draft");
        }
    }

    record Paid(
            Submitted submitted,
            PaymentRef payment
    ) implements OrderState {
        Paid {
            Objects.requireNonNull(
                    submitted, "submitted");
            Objects.requireNonNull(payment, "payment");
        }
    }

    record Cancelled(
            Submitted submitted,
            CancelReason reason
    ) implements OrderState {
        Cancelled {
            Objects.requireNonNull(
                    submitted, "submitted");
            Objects.requireNonNull(reason, "reason");
        }
    }

    // 4. Raw boundary input: may be null or invalid.
    record RawOrder(
            String id,
            String amountText,
            String fulfillmentKind,
            String street,
            String city,
            String storeId
    ) {}

    enum ErrorCode {
        MISSING_ORDER_ID,
        INVALID_AMOUNT,
        UNKNOWN_FULFILLMENT,
        MISSING_ADDRESS,
        MISSING_STORE_ID,
        UNEXPECTED_STORE_ID,
        UNEXPECTED_ADDRESS
    }

    record Issue(
            String field,
            ErrorCode code,
            String message
    ) {
        Issue {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
            if (field.isBlank()) {
                throw new IllegalArgumentException(
                        "Empty field name");
            }
        }
    }

    // 5. Sum type: valid value or validation errors.
    sealed interface Validation<T>
            permits Accepted, Rejected {}

    record Accepted<T>(T value)
            implements Validation<T> {
        Accepted {
            Objects.requireNonNull(value, "value");
        }
    }

    record Rejected<T>(List<Issue> issues)
            implements Validation<T> {
        Rejected {
            issues = List.copyOf(issues);
            if (issues.isEmpty()) {
                throw new IllegalArgumentException(
                        "Rejected must contain issues");
            }
        }
    }

    static String cleaned(String text) {
        if (text == null) {
            return null;
        }
        String stripped = text.strip();
        return stripped.isEmpty() ? null : stripped;
    }

    // 6. Smart constructor: parses and validates at boundary.
    static Validation<Draft> parse(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");
        List<Issue> issues = new ArrayList<>();

        String id = cleaned(raw.id());
        if (id == null) {
            issues.add(new Issue(
                    "id",
                    ErrorCode.MISSING_ORDER_ID,
                    "Order ID is required"));
        }

        Long amount = null;
        String amountText = cleaned(raw.amountText());

        if (amountText == null) {
            issues.add(new Issue(
                    "amountText",
                    ErrorCode.INVALID_AMOUNT,
                    "Positive amount is required"));
        } else {
            try {
                long value = Long.parseLong(amountText);
                if (value <= 0L) {
                    issues.add(new Issue(
                            "amountText",
                            ErrorCode.INVALID_AMOUNT,
                            "Amount must be greater than 0"));
                } else {
                    amount = value;
                }
            } catch (NumberFormatException invalid) {
                issues.add(new Issue(
                        "amountText",
                        ErrorCode.INVALID_AMOUNT,
                        "Amount must be a long integer"));
            }
        }

        Fulfillment method = null;
        String kind = cleaned(raw.fulfillmentKind());
        String street = cleaned(raw.street());
        String city = cleaned(raw.city());
        String storeId = cleaned(raw.storeId());

        if ("DELIVERY".equals(kind)) {
            if (street == null || city == null) {
                issues.add(new Issue(
                        "street/city",
                        ErrorCode.MISSING_ADDRESS,
                        "Delivery requires street and city"));
            }
            if (storeId != null) {
                issues.add(new Issue(
                        "storeId",
                        ErrorCode.UNEXPECTED_STORE_ID,
                        "Delivery does not accept storeId"));
            }
            if (street != null && city != null
                    && storeId == null) {
                method = new Delivery(
                        new Address(street, city));
            }
        } else if ("PICKUP".equals(kind)) {
            if (storeId == null) {
                issues.add(new Issue(
                        "storeId",
                        ErrorCode.MISSING_STORE_ID,
                        "Pickup requires storeId"));
            }
            if (street != null || city != null) {
                issues.add(new Issue(
                        "street/city",
                        ErrorCode.UNEXPECTED_ADDRESS,
                        "Pickup does not accept delivery address"));
            }
            if (storeId != null
                    && street == null && city == null) {
                method = new Pickup(new StoreId(storeId));
            }
        } else {
            issues.add(new Issue(
                    "fulfillmentKind",
                    ErrorCode.UNKNOWN_FULFILLMENT,
                    "Only DELIVERY or PICKUP is supported"));
        }

        if (!issues.isEmpty()) {
            return new Rejected<>(issues);
        }

        // Reached only when id, amount, and method are valid.
        return new Accepted<>(
                new Draft(
                        new OrderId(id),
                        new PositiveCents(amount),
                        method
                )
        );
    }

    // 7. State transition functions with tight input types.
    static Submitted submit(Draft draft) {
        return new Submitted(draft);
    }

    static Paid pay(
            Submitted submitted,
            PaymentRef payment
    ) {
        return new Paid(submitted, payment);
    }

    static Cancelled cancel(
            Submitted submitted,
            CancelReason reason
    ) {
        return new Cancelled(submitted, reason);
    }

    static String describe(OrderState state) {
        Objects.requireNonNull(state, "state");

        if (state instanceof Draft draft) {
            return "Draft " + draft.id().value();
        }
        if (state instanceof Submitted submitted) {
            return "Submitted "
                    + submitted.draft().id().value();
        }
        if (state instanceof Paid paid) {
            return "Paid "
                    + paid.submitted().draft().id().value();
        }
        if (state instanceof Cancelled cancelled) {
            return "Cancelled "
                    + cancelled.submitted().draft()
                            .id().value();
        }

        throw new IllegalStateException("Unknown state");
    }

    static void check(
            boolean condition,
            String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RawOrder delivery = new RawOrder(
                "O-101",
                "15000",
                "DELIVERY",
                "28 Hai Ba Trung",
                "Ho Chi Minh City",
                null
        );

        Validation<Draft> parsed = parse(delivery);

        Draft expected = new Draft(
                new OrderId("O-101"),
                new PositiveCents(15_000L),
                new Delivery(new Address(
                        "28 Hai Ba Trung",
                        "Ho Chi Minh City"
                ))
        );

        check(parsed instanceof Accepted<?>,
                "Valid order must parse");

        if (parsed instanceof Accepted<?> accepted) {
            check(expected.equals(accepted.value()),
                    "Parser must return expected Draft");
        }

        Submitted submitted = submit(expected);
        Paid paid = pay(
                submitted, new PaymentRef("P-001"));

        check(describe(paid).equals("Paid O-101"),
                "Order is paid");

        // Does not compile because pay only accepts Submitted:
        // pay(expected, new PaymentRef("P-002"));

        RawOrder invalid = new RawOrder(
                "",
                "-10",
                "PICKUP",
                "Extra street",
                null,
                null
        );

        Validation<Draft> rejected = parse(invalid);
        check(rejected instanceof Rejected<?>,
                "Invalid data must return Rejected");

        if (rejected instanceof Rejected<?> failure) {
            check(failure.issues().size() >= 3,
                    "Must report multiple independent issues");
        }

        Draft pickup = new Draft(
                new OrderId("O-102"),
                new PositiveCents(20_000L),
                new Pickup(new StoreId("STORE-01"))
        );

        Cancelled cancelled = cancel(
                submit(pickup),
                new CancelReason("Customer changed mind")
        );

        check(describe(cancelled)
                        .equals("Cancelled O-102"),
                "Cancel unpaid order");

        System.out.println(
                "PASS: value objects, ADTs, validation, typestate"
        );
    }
}
~~~

### What the code guarantees

1. `Draft` cannot be constructed validly without `OrderId`, `PositiveCents`, and `Fulfillment`.
2. `Delivery` requires an `Address`; `Pickup` requires a `StoreId`.
3. `Paid` carries `Submitted` and `PaymentRef`; `Cancelled` carries `Submitted` and `CancelReason`.
4. `pay` **does not accept `Draft`** by signature; calling it with `Draft` as shown in the comment fails to compile.
5. `RawOrder` may be invalid because it sits at the boundary; `parse` returns `Accepted` or `Rejected` and can accumulate independent field errors.
6. `Rejected`'s error list is immutable; `Issue` carries stable error codes suitable for APIs/tests.
7. `record` provides value equality for these fields; the value objects wrap immutable Strings, numbers, and records.

### What the program does NOT prove

- **Actual payment collected:** `new PaymentRef("P-001")` is only a value; gateway integration, cryptographic verification/proof, and authorization in the shell are still needed.
- **Preventing duplicate payments or cancellations:** a caller holding a `Submitted` reference can call transitions multiple times. Transactions, concurrency control, versioning, and idempotency are required.
- **Address exists in reality:** non-blank strings do not verify physical delivery locations or service coverage.
- **Total matches cart line items:** `PositiveCents` only enforces positivity, not line-item summation.
- **Immunity to all bypasses:** reflection, serialization, or code in the same package can instantiate records differently; constructors guard values locally, whereas authorization is separate.
- **Time-dependent policies:** payment expiration, stock availability, and account limits remain runtime policies.

This is a **modeling core** to learn how to rule out most structurally invalid states, not a full production payment application.

## 19. Reading Models by Asking "Where Do We Check Less?"

Compare two signatures:

~~~java
// Before: flags and nullable fields must be interpreted everywhere.
static void charge(OrderBad order) { /* ... */ }

// After: function requires a concrete state type.
static Paid pay(
        Submitted submitted,
        PaymentRef reference
) { /* ... */ }
~~~

The first version accepts an object where `paid=true` and `cancelled=true` could coexist, forcing `charge` to handle arbitrary combinations. The second never asks **"has this been submitted?"** because the `Submitted` type already states it.

Still, if `pay` needs user authorization and live account checks, it must validate **external preconditions** such as ownership and current transaction state. "Fewer structural checks" does not mean "skip business error handling".

## 20. Deep Immutability: `final` Fields Are Not Enough Around Mutable Objects

A `record` with a `List<Line>` field is often assumed to be an immutable data model. Yet if its constructor stores a mutable list directly:

~~~java
import java.util.List;

record OrderLinesBad(List<String> items) {}

List<String> source =
        new java.util.ArrayList<>(List.of("A"));

OrderLinesBad order = new OrderLinesBad(source);
source.add("B");

System.out.println(order.items()); // [A, B]
~~~

Record fields are `final`, yet **what is held is a reference**, not a snapshot of contents. When a type promises immutability, close aliasing paths:

~~~java
import java.util.List;
import java.util.Objects;

record OrderLines(List<String> items) {
    OrderLines {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException(
                    "At least one line is required");
        }
    }
}
~~~

With immutable `String`s, copying the list suffices for structural and content immutability. If `Line` holds a `MutablePrice` or objects with setters, `List.copyOf` copies only **the List spine**, not elements recursively; each item must be snapshotted into a value object.

**Rule:** Immutability must hold across **the entire observable data graph**, not just outer fields. A business function receiving `OrderLines` can be reasoned about as pure when the object and all accessed components are immutable, free of external state reads, and free of side effects.

## 21. Do Not Replace Every `null` with `Optional` and Call It Done

There are two completely different meanings of "no data":

1. **Valid absence:** A user may skip entering an optional delivery note. `Optional<String>` fits here.
2. **Missing required data:** A `DELIVERY` order without an `Address` must be a **parse/validation error**, not a valid `Delivery(Optional.empty())`.

A poor design:

~~~java
record DeliveryBad(
        java.util.Optional<Address> address
) {}
~~~

If every `Delivery` requires an address, `Optional` widens the type to include a missing-address case and forces every caller to deal with an illegal situation.

Write instead:

~~~java
record Delivery(Address address) {
    Delivery {
        java.util.Objects.requireNonNull(
                address, "address");
    }
}
~~~

When an optional delivery note is genuinely allowed:

~~~java
record DeliveryNote(String text) {}

record DeliveryWithNote(
        Address address,
        java.util.Optional<DeliveryNote> note
) {
    DeliveryWithNote {
        java.util.Objects.requireNonNull(address);
        java.util.Objects.requireNonNull(note);
    }
}
~~~

Here the optional note **is a genuinely meaningful state**. Remember too that `Optional` is itself a reference; callers could pass `null` for the `Optional` field unless the constructor rejects it.

### When should you choose a `sealed` type over `Optional`?

- `Optional<T>` matches "None or Some(T)" semantically.
- When branches have **different behaviors or distinct payloads**, a `sealed` type with domain names like `Pickup`/`Delivery` communicates intent more clearly.
- Avoid creating a dedicated sealed interface for every genuinely optional field; avoid proliferating trivial classes that add no new information.

## 22. Construct Values from a Single Controlled Entry Point

`PositiveAmount` is stronger than raw `long`, yet callers might still bypass checks if multiple open construction paths exist.

An alternative is a `final class` with a private constructor and static factory:

~~~java
import java.util.Objects;

public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress parse(String raw) {
        Objects.requireNonNull(raw, "raw");

        String normalized = raw.strip();

        if (!normalized.contains("@")
                || normalized.startsWith("@")
                || normalized.endsWith("@")) {
            throw new IllegalArgumentException(
                    "Invalid email under sample rule");
        }

        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public String toString() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof EmailAddress email
                && value.equals(email.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

**Note:** the email check here is **a minimal teaching example for factories**, not a standard email parser, and does not verify the address exists or belongs to the user. Production requires domain policy, standards/system rules, and external verification steps.

With a private constructor, normal outside Java code cannot invoke `new EmailAddress("...")`; it must go through `parse`. That establishes **API-level construction control**. It does not replace authorization checks, prevent ORM/deserialization bypasses on its own, or block reflection/unsafe access.

### Should smart constructors throw or return `Result`?

If misuse comes from developer error violating internal preconditions, throwing an exception can be appropriate. If bad inputs come from users and failure is anticipated, a factory like:

~~~java
static Validation<EmailAddress> validateEmail(String raw) { ... }
~~~

reports structured issues cleanly. Either way, **only validated values** should enter the core.

## 23. `enum` vs. `sealed` Hierarchy: Pick Enough Expressiveness Without Overengineering

Suppose a field only takes three payload-less values:

~~~java
enum Currency {
    VND, USD, EUR
}
~~~

An `enum` suffices if variants carry no distinct payloads. By contrast, an identity-verification outcome has different per-branch data:

~~~java
sealed interface VerificationResult
        permits Verified, Failed, Pending {}

record Verified(String reference)
        implements VerificationResult {}

record Failed(String code)
        implements VerificationResult {}

record Pending(long nextCheckAtEpochMillis)
        implements VerificationResult {}
~~~

With per-variant payloads, a `sealed` hierarchy avoids "if `status==VERIFIED` then `reference` must not be null" rules.

| Need | Candidate choice |
| --- | --- |
| Fixed set of labels, no payload | `enum` |
| Each choice carries distinct data | `sealed interface` + records/classes |
| All fields always coexist | `record` / product type |
| Field genuinely optional | `Optional<T>` |
| Untrusted / malformed input | Raw DTO + parser/`Validation` |
| Constrained primitive scalar | Value object + smart constructor |
| Operation restricted to a single phase | Typestate / typed functions |

Not every enum belongs in a class hierarchy; model complexity should match the class of invalid states being eliminated.

## 24. Exhaustive Handling and API Versioning

A closed `sealed` hierarchy lets readers see all current variants. When adding a new variant such as `LockerPickup`:

~~~text
Fulfillment:
  - Delivery(Address)
  - Pickup(StoreId)
  - LockerPickup(LockerId)
~~~

Impacted areas include:

- The DTO-to-Fulfillment parser must recognize the new tag.
- Display, routing, and fee-calculation functions must handle the new variant.
- API/JSON serialization requires compatible schema/version updates.
- Sample tests and property generators must cover the new variant.
- Consumers of the module must update sites handling all branches.

In Java 17, `instanceof` pattern matching inside `if` chains does not trigger compiler exhaustiveness checks. Never add `else return null` to swallow unknown variants silently; throw a clear error or use language-level exhaustive matching in an appropriate Java version.

**Relation to API evolution:** closed sum types reduce unknown runtime cases for a given version, yet adding a subtype in a public library can be a **breaking contract change** for callers matching every variant. Plan versions and migrations carefully rather than simply adding an entry to `permits`.

## 25. Transition Specifications: Right Types Alone Do Not Guarantee Right Commands

Typestate only expresses which methods apply to a given **state type**. It does not answer all domain conditions:

~~~text
Submit Draft:
  - Is inventory sufficient?
  - Are prices finalized?
  - Is the user authorized?
  - Are underlying resources still available?

Pay Submitted:
  - Is there an idempotency key?
  - Does gateway-confirmed amount match?
  - Was the order cancelled by a concurrent transaction?
  - Is the current database revision still Submitted?

Cancel Submitted:
  - Is cancellation within the allowed window?
  - Is there a valid reason?
  - Did a parallel payment already commit?
~~~

Separate functions by responsibility:

~~~java
// PURE CORE: decides from snapshot inputs.
static Validation<Paid> decidePaid(
        Submitted submitted,
        PaymentEvidence evidence
) { /* verify evidence, return result or errors */ }

// IMPERATIVE SHELL: reads DB, calls gateway,
// checks permissions, commits if revision matches.
static void executePayment(
        PaymentCommand command,
        Dependencies dependencies
) { /* I/O, transaction, retry/idempotency */ }
~~~

These are **illustrative signatures**, not a complete Java 17 implementation. `PaymentEvidence` and `Dependencies` must be defined per application; typed values and core validation do not magically make external inputs trustworthy.

For real requests, invariants like "at most one successful payment per order" usually require **storage constraints, transactions, and idempotency**, even when in-memory value objects are immutable.

## 26. Java Lacks General Dependent Types: Acknowledge the Boundary

Certain invariants depend directly on runtime values:

- `Vec<N,T>` has exactly N elements.
- `start <= end`.
- An invoice total equals the sum of line items.
- A list is sorted under a specific comparator.
- Two strings share the same account key.
- A `Submitted` reference is consumed strictly once.

Java generics do not statically prove such value-level predicates via general dependent types the way stronger type systems might. Even with generic phantom markers, runtime validation remains required in places.

Example of a range type:

~~~java
record ClosedRange(int from, int to) {
    ClosedRange {
        if (from > to) {
            throw new IllegalArgumentException(
                    "from must be <= to");
        }
    }
}
~~~

Once constructed through valid paths, every `ClosedRange` satisfies `from <= to`; that is a **runtime invariant enforced at the boundary**, not compiler arithmetic inference between two `int`s.

### Are phantom/typestate generics worth using?

Another technique:

~~~java
sealed interface Phase
        permits DraftPhase, SubmittedPhase {}

final class DraftPhase implements Phase {}
final class SubmittedPhase implements Phase {}

// API sketch:
// Order<DraftPhase> submit(...)
// Order<SubmittedPhase> pay(...)
~~~

This can catch wrong-phase calls at compile time in tightly closed designs, yet it cannot prevent callers from holding stale references, using raw types/unchecked casts, or forging state via open paths. It can also make APIs more complex than distinct state records.

**Guideline:** choose the simplest type design that eliminates real bugs. Do not construct multi-layered generic machinery just to avoid one clear boundary `if`.

## 27. Event-Driven State Machines: Separating Events from State

Another model defines a pure transition function:

\[
\operatorname{transition}:State\times Event
\rightarrow Result(State,Error).
\]

Example events:

~~~java
sealed interface OrderEvent
        permits SubmitRequested,
                PaymentConfirmed,
                CancellationRequested {}

record SubmitRequested() implements OrderEvent {}

record PaymentConfirmed(String paymentRef)
        implements OrderEvent {}

record CancellationRequested(String reason)
        implements OrderEvent {}
~~~

Benefits:

- The transition function can be tested **without I/O**.
- Event sequences can be simulated to expose invalid transitions.
- Replaying valid event streams reconstructs state (when contracts/versions stay compatible).
- Events provide clear audit records when persisted atomically in a transaction.

However, a general `transition(OrderState,OrderEvent)` function can still receive **invalid pairs** (such as `Draft + PaymentConfirmed`), so it must return `Rejected` or a typed error rather than assuming every pair is valid.

Combining both styles works well:

- **Typed methods** such as `pay(Submitted,...)` for statically typed calls inside the core.
- **`State × Event -> Result`** at boundaries receiving dynamic events from databases or queues whose variants are unknown at compile time.

This balances **static type safety** with **integration flexibility**.

## 28. Side Effects, Purity, and Reasoning

Well-typed data models make pure functions easy to write:

~~~java
static long totalWithFee(
        PositiveCents amount,
        long nonNegativeFee
) {
    if (nonNegativeFee < 0L) {
        throw new IllegalArgumentException(
                "Fee must not be negative");
    }
    return Math.addExact(amount.value(), nonNegativeFee);
}
~~~

It reads no global state, uses no clock, and mutates no inputs. Given identical valid values within non-overflow range, it produces identical results.

If the output should remain **modeled as positive money**, return `PositiveCents` or an appropriate `Money` type rather than widening back to `long`:

~~~java
static PositiveCents totalPositive(
        PositiveCents amount,
        long nonNegativeFee
) {
    if (nonNegativeFee < 0) {
        throw new IllegalArgumentException(
                "Fee must not be negative");
    }
    return new PositiveCents(
            Math.addExact(
                    amount.value(), nonNegativeFee));
}
~~~

Typed return values **preserve invariants across transformations**, not merely at inputs. A sound pipeline avoids validating once up front only to downgrade everything back to raw `String`/`long` downstream.

**Caution:** when `Math.addExact` throws on overflow, that edge behavior must be covered by the contract. Pure functions may still throw on out-of-domain inputs; if failure should be modeled as a value, return `Result`/`Validation` rather than letting callbacks throw unexpectedly.

## 29. When Incomplete Unvalidated Data Still Needs to Be Saved

Sometimes an application must save an **incomplete draft** of a user form—for example, before a shipping address is entered. Do not force all UI states into a submission-ready `DraftOrder`.

You can model **two distinct phases**:

~~~text
EditingForm
    (may omit fields, needs inline feedback)
        |
        | validate
        v
SubmitReadyOrder
    (carries all required fields and invariants)
        |
        | submit
        v
SubmittedOrder
~~~

An incomplete editing form **is not necessarily an illegal state**; it is a valid state of the **editing workflow**. Design bugs arise when an incomplete form type is confused with an order ready for payment or fulfillment.

### Distinguishing domains by stage

| Type | May omit fields? | Where used? |
| --- | --- | --- |
| `EditingForm` | Yes, per UI UX | Form input and draft saving |
| `RawOrder` | Yes or malformed | HTTP/CSV boundary |
| validated `Draft` | No required fields missing | Core order preparation |
| `Submitted` | Full submission data present | Core downstream workflow |
| `Paid` | Carries contract payment proof | Paid state reporting |

"Make illegal states unrepresentable" always depends on **illegal in which context**. A work-in-progress form lacking an email can be valid UX; a payment command lacking an account ID is invalid to execute.

## 30. Testing Invariants: Try Constructing Bad Data, Not Only Happy Paths

A test that only creates:

~~~java
var amount = new LegalStatesDemo.PositiveCents(100L);
~~~

does not prove the constructor rejects negative numbers. You must test **invalid construction paths** directly:

~~~java
boolean rejected = false;

try {
    new LegalStatesDemo.PositiveCents(-100L);
} catch (IllegalArgumentException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError(
            "PositiveCents accepted a negative value");
}
~~~

Example for `Delivery`:

~~~java
boolean rejectedNullAddress = false;

try {
    new LegalStatesDemo.Delivery(null);
} catch (NullPointerException expected) {
    rejectedNullAddress = true;
}

if (!rejectedNullAddress) {
    throw new AssertionError(
            "Delivery accepted address=null");
}
~~~

Nested types in `LegalStatesDemo` (Section 18) are package-private; tests like these must sit in the **same package** as the demo class or adjust visibility accordingly. Not every test belongs inside `main`; use a dedicated test class with JUnit in real projects.

### Recommended test matrix

| Invariant | Valid example | Invalid input that must fail |
| --- | --- | --- |
| `OrderId` non-blank | `"O-001"` | `null`, `""`, `"   "` |
| `PositiveCents` positive | `1`, `15000` | `0`, `-1` |
| `Address` complete | `"A","B"` | null or blank street/city |
| `Fulfillment` single variant | `Delivery(Address)` | `Delivery(null)` |
| `Draft` three required fields | Valid object | null id/amount/method |
| `RawOrder` parser | DELIVERY with address | DELIVERY missing street |
| `RawOrder` parser | PICKUP with store ID | PICKUP with delivery address |
| `Validation` exclusive | `Accepted(value)` | `Accepted(null)` |
| `Rejected` non-empty errors | `Rejected([issue])` | `Rejected([])` |
| `pay` requires Submitted | `pay(submitted,ref)` | `pay(draft,ref)` fails to compile |
| `OrderState` sum | One valid variant | Cannot represent Paid and Cancelled in one value |

**Note:** "fails to compile" is a different kind of check from runtime tests. You can keep negative compilation fixtures or rely on API review/compile checks; never leave intentionally non-compiling code in standard test sources where it breaks the normal build.

## 31. Property-Based Testing: Generating Domain-Valid Values to Test Laws

A generator testing `PositiveCents` should generate positive longs directly for properties over **valid values**. With jqwik 1.x (requires dependency and JUnit Platform setup), you can write:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class DomainInvariantProperties {

    @Provide
    Arbitrary<Long> validAmounts() {
        return Arbitraries.longs()
                .between(1L, 1_000_000L);
    }

    @Property(tries = 250)
    void positiveAmountInvariant(
            @ForAll("validAmounts") long amount
    ) {
        var money =
                new LegalStatesDemo.PositiveCents(amount);

        if (money.value() <= 0L) {
            throw new AssertionError(
                    "PositiveCents was not positive");
        }
    }

    @Property(tries = 250)
    void validPickupInputAccepted(
            @ForAll("validAmounts") long amount
    ) {
        var raw = new LegalStatesDemo.RawOrder(
                "O-TEST",
                Long.toString(amount),
                "PICKUP",
                null,
                null,
                "STORE-TEST"
        );

        var result = LegalStatesDemo.parse(raw);
        if (!(result instanceof LegalStatesDemo.Accepted<?>)) {
            throw new AssertionError(
                    "Valid input was rejected: " + result);
        }
    }
}
~~~

The generator above primarily varies amounts; it does **not** yet exercise ID characters, field combinations, nulls, or both `Fulfillment` branches. To uncover deeper bugs, build targeted generators for:

- Complete `Delivery` payloads.
- Complete `Pickup` payloads.
- Missing/null/blank values across every field.
- Cross-branch mismatches (`storeId` on `Delivery`; `street` on `Pickup`).
- Zero, negative, non-numeric, and `long`-overflow amounts.
- Multiple simultaneous validation errors.
- Mutating source issue lists after creating `Rejected`.

**Separate test groups:** to test **laws over valid types**, generators must produce domain-valid inputs. To test **parsers/constructors rejecting bad inputs**, intentionally generate invalid inputs. Do not treat an expected exception during invalid fixture setup as a counterexample showing `Draft` is broken.

## 32. Shrinking: Minimal Counterexamples Must Preserve Failure Conditions

Suppose a parser bug occurs only when a `PICKUP` order has **both `storeId` and `street`**, causing the parser to ignore `street`. Input:

~~~text
RawOrder(
  id="O-101",
  amount="15000",
  kind="PICKUP",
  street="Some street",
  city="",
  storeId="S-01"
)
~~~

A good shrinker can shorten `id` and `amount` while keeping **both `storeId` and `street` populated**, because that is what violates "PICKUP forbids address".

If shrinking sets `street=null`, the failure vanishes; that is **no longer a counterexample**, even though the input is smaller. Property-based testing keeps simpler candidates **only while the property still fails**.

For typed domain states, shrinkers must also preserve type preconditions when testing `pay(Submitted,...)`; shrinking `Submitted` into `Draft` wouldn't even fit the signature and is meaningless for that property.

### Metamorphic properties

You do not always have a full reference oracle for every output. You can assert **information-preservation laws**:

- Parse a valid `RawOrder` and inspect the resulting `Draft`: `OrderId` and `amount` must match the normalized inputs.
- `submit(draft).draft().equals(draft)` by value equality.
- `pay(submitted,ref).submitted().equals(submitted)`.
- `cancel(submitted,reason).submitted().equals(submitted)`.
- No `Rejected` instance ever holds an empty issues list.
- `Rejected`'s issue list remains unchanged if the caller mutates its original source list.

These properties verify **structural and value contracts**, not real payment transactions.

## 33. Migrating Incrementally from Multi-Flag Models to Domain Types

In large codebases, you do not have to rewrite every endpoint at once. A safe migration path:

1. **Gather real invariants:** from domain experts, production data, bug reports, and storage constraints. Never assume two flags are mutually exclusive without checking refund or partial-cancellation rules.
2. **Document the current state table:** valid branches, legacy anomalies present in stored data, and error cases.
3. **Introduce value objects** for key scalars (IDs, quantities, money, timestamps).
4. **Introduce sum types** for mutually exclusive choices (Pickup/Delivery).
5. **Build parsers/adapters** mapping legacy DTOs/DB rows to the new model with contextual errors.
6. **Migrate core functions** to accept validated types and return tight result types.
7. **Keep adapters at legacy boundaries** so the whole system need not shift in a single commit.
8. **Add regression tests** for historically buggy flag combinations.
9. **Define data migration:** legacy invalid rows need quarantine, repair, or controlled exceptional representation.
10. **Update API/schema versioning** for events, JSON, and database serialization.
11. **Measure impact:** remaining `if (isPaid && !isCancelled)` sites, NPE incidents, and misrouted branches.
12. **Remove legacy models** only after all callers migrate per plan.

One of the biggest migration pitfalls is **silently coercing ambiguous historical rows into a single state via arbitrary defaults**. For instance, if both `delivery` and `pickup` flags are true, never default silently to `Pickup` just so parsing succeeds; that risks overriding user intent or misrouting deliveries. Without reliable resolution rules, route ambiguous rows to manual review or explicit errors.

## 34. When Does Type Design Add Unjustified Complexity?

Not every string needs a wrapper class, and not every pair of booleans requires a sealed hierarchy. Questions to weigh:

| Criterion | Favor richer domain types | Favor keeping it simple |
| --- | --- | --- |
| Consequence of invalid state | Payments, permissions, bookings, inventory | Ephemeral display values with no side effects |
| Rule stability and reuse | Stable rules duplicated across call sites | Experimental, rapidly shifting prototypes |
| Distinct payloads across branches | `sealed` type | A single `enum` suffices |
| Risk of parameter swapping | Dedicated ID types | Small private helper with obvious args |
| Multiple untrusted input sources | Centralized parser/`Validation` | Single internal caller already typed |
| Clear lifecycle ordering | Typestate / state machine | Single isolated operation |
| Allocation-sensitive hot paths | Benchmark and use appropriate wrappers | Do not optimize prematurely |
| Framework compatibility | Clear boundary adapters | Special ORM/serializer constraints apply |
| Team readiness | Clear docs, conventions, examples | Overly clever generics/ADTs invite bugs |

Too many wrapper types can increase boilerplate, complicate serialization, clutter generics, and make framework debugging harder. Favor types that **eliminate a concrete class of bugs**, rather than multiplying names for their own sake.

**Pragmatic test:** a new type should clearly answer "which invariant does it guard?", "what mistake can callers no longer make?", and "where does runtime validation still belong?". If you cannot answer those, the type may add noise without clarifying the model.

## 35. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Avoiding `null` eliminates all invalid states." | Flag combinations, negative numbers, and cross-field rules can still break. |
| "Records are deeply immutable." | Record fields can still point to mutable Lists, arrays, or objects. |
| "Sealed types enforce all business rules." | Sealing only closes subtypes; payloads and runtime context still need checks. |
| "Enums are never good enough for domains." | Enums fit finite label sets without distinct payloads well. |
| "`Optional` enforces cross-field dependencies." | `Optional` models absence, not correlations between separate fields. |
| "Booleans are simpler to maintain." | For mutually exclusive states, invalid combinations grow exponentially. |
| "The compiler proves `PositiveCents` is > 0." | The constructor checks at runtime; Java `long` still includes negatives. |
| "Having a `parse` factory removes the need for constructor checks." | If a public constructor skips checks, invariants can still be bypassed. |
| "Having a `Submitted` type prevents double payment." | Java has no linear consumption; atomic commits and idempotency are still needed. |
| "A `Paid` object proves the gateway captured funds." | An in-memory value is not trusted external proof without verification. |
| "No `if` statements remain in the core." | Branch handling, boundary checks, and contextual rules still exist. |
| "Every business nuance requires a new class." | Pick the right granularity; avoid type explosion. |
| "Having `null`s in `RawOrder` means bad code." | Raw boundary DTOs intentionally capture incomplete/invalid user inputs. |
| "An incomplete form is an illegal state." | `EditingForm` can be completely valid in the UI editing workflow. |
| "`List.copyOf` deep-copies every item." | It only copies the List spine; elements must also be immutable. |
| "Java 17 `sealed` `if` chains get compiler exhaustiveness checks." | No; exhaustive pattern `switch` depends on JDK version (preview in 17). |
| "Currying/`map`/Monad fixes broken domain types." | Composition cannot rescue a model that permits nonsensical states. |
| "Validation must always fail-fast." | Independent field checks can accumulate errors; dependent steps fail-fast. |
| "All data errors should throw `RuntimeException`." | Expected user input errors work better as `Validation`/`Result` values. |
| "A typed core replaces authorization." | Permissions and external state must be checked at trusted boundaries. |
| "In-memory immutability guarantees DB consistency." | Transactions, versioning, and concurrency control remain separate duties. |

## 36. Type-Design Checklist for a Business Domain

1. **List valid states in domain terms** before creating classes.
2. **Identify mutually exclusive flags** and consider replacing them with a sum type.
3. **Spot branch-specific fields** and move them into the corresponding variant payloads.
4. **Replace finite magic strings/status codes** with enums or sealed types.
5. **Identify constrained scalars** such as positive amounts, valid dates, or non-blank IDs.
6. **Separate raw/untrusted DTOs from validated domain values**.
7. **Guard every public construction path** via constructors or controlled factories.
8. **Keep data immutable** and defensively copy mutable structures at every level needed.
9. **Express transitions via typed signatures** to prevent out-of-order state calls.
10. **Identify rules that still require runtime checks**: inventory, permissions, time, database state.
11. **Avoid confusing a state value with transaction history**; revisions and idempotency may be needed.
12. **Define clear parser semantics** for missing fields and extraneous cross-branch fields.
13. **Report errors with stable field names and codes**, not vague messages or `null`.
14. **Plan version evolution** whenever sealed hierarchies or JSON schemas expand.
15. **Test both invalid and happy paths** across constructors, parsers, and transitions.
16. **Apply property-based tests** to explore wide ranges of valid and invalid inputs.
17. **Weigh readability and maintenance cost** before layering complex generics.
18. **Keep the domain core pure and testable**, leaving I/O, auth, and commits in the shell.

## 37. Practice Exercises

The exercises move from **spotting bad domains** to **designing types and transitions**. Each answer should include at least one valid example, one rejected invalid example, and an explanation of how the type reduces bugs. You may use Java 17 with `record`, `sealed interface`, `enum`, and `List.copyOf` as in `LegalStatesDemo`.

**Exercise 1 — multiple boolean flags.** How many combinations does `DeliveryOption(boolean express, boolean standard, boolean pickup)` permit? If strictly one mode can apply, what is wrong? Propose an `enum` or sum type.

**Exercise 2 — nulls acting as fake choice.** `Order(String address, String storeId)` permits both fields to be null or both populated. Write a `sealed interface Fulfillment` with two variants holding proper payloads.

**Exercise 3 — product vs. sum.** Given `record Point(int x,int y)` and `sealed interface Command permits Move,Stop`, explain which models "both values together" and which models "one of the cases".

**Exercise 4 — scalar invariant.** Create `record PositiveQuantity(int value)` accepting only positive numbers. Write tests for `1`, `0`, and `-1`.

**Exercise 5 — currency units.** Why can `long cents` be ambiguous across currencies? Design `Money(long minorUnits,Currency currency)` and explain what checks are needed when adding two `Money` values.

**Exercise 6 — record compact constructor.** Write a compact constructor for `record UserName(String value)` rejecting null/empty inputs and trimming leading/trailing whitespace. Should every `UserName` automatically be lowercased?

**Exercise 7 — `Optional`.** A `DELIVERY` order requires an `Address`, yet `Optional<Address>` still admits `empty`. What type should replace it? When is `Optional` genuinely appropriate?

**Exercise 8 — smart constructor.** Write a parser from `String amountText` to `Validation<PositiveCents>`, returning a coded `FieldIssue` when non-numeric or non-positive.

**Exercise 9 — error accumulation.** A form requires valid `userName` and `email` independently. Write a parser returning both issues if both are wrong. Why not stop at the first error?

**Exercise 10 — dependent failure.** Accessing an account requires a successfully parsed `AccountId`. If `AccountId` fails parsing, why shouldn't you still query the database and accumulate speculative errors?

**Exercise 11 — sum type with payloads.** Design `ReviewResult` containing `Approved(reference)`, `Rejected(reason)`, and `NeedsMoreInfo(questions)`. Write constructors validating required payloads and defensively copying the `List`.

**Exercise 12 — typestate.** Define `Draft`, `Submitted`, `Paid`, plus `submit(Draft)` and `pay(Submitted,PaymentRef)`. Show a call passing `Draft` that fails to compile.

**Exercise 13 — limits of typestate.** Even though `pay` only accepts `Submitted`, why can a caller still invoke it twice on the same object? What mechanism protects real transactions?

**Exercise 14 — `RawOrder`.** Given `RawOrder("O-1","100","PICKUP","Some street",null,"S-1")`, under `LegalStatesDemo`'s parser contract, is the outcome `Accepted` or `Rejected`? Why?

**Exercise 15 — deep immutability.** `record Cart(List<MutableItem> items)` uses `List.copyOf`. A caller mutates `MutableItem.quantity`. Is `Cart` deeply immutable? Propose an immutable snapshot model.

**Exercise 16 — state transitions.** Given `Draft -> Submitted -> Paid` or `Submitted -> Cancelled`, suppose `PaymentConfirmed` arrives while still in `Draft`. What should the transition function do?

**Exercise 17 — Java 17 `sealed`.** Write `describe(Fulfillment)` using `instanceof` pattern matching. Why does an `if` chain not guarantee exhaustiveness when a new variant is added?

**Exercise 18 — UI forms.** A user's partially completed form is missing an address. Is it necessarily an illegal state? Name two types distinguishing the editing draft from the submission-ready order.

**Exercise 19 — property-based tests.** Propose a generator for valid `RawOrder` inputs and a generator targeting amount, fulfillment, or cross-branch errors. What must a shrinker preserve for counterexamples to remain valid?

**Exercise 20 — system design.** A payment service must verify authorization, inventory, current revision, `Submitted` status, and gateway confirmation. Divide responsibilities across domain types, pure core, imperative shell, database transactions, and idempotency keys.

### Reference solutions

1. \(2^3=8\) combinations; if only one choice is allowed, use an enum or distinct variants so two flags cannot be true simultaneously.
2. `Delivery(Address)` or `Pickup(StoreId)`, with constructors rejecting `null`.
3. `Point` is a product type; `Command` is a sum type.
4. `if (value <= 0) throw...` inside the compact constructor; `1` passes, `0` and `-1` fail.
5. Currencies differ in scale/subunits; addition must verify matching currencies and handle overflow/rounding per domain policy.
6. `Objects.requireNonNull`, `strip`, `isBlank`; lowercase only if business contracts allow normalizing case.
7. `Delivery(Address)` with non-null `Address`; `Optional` belongs on genuinely optional data like delivery notes.
8. Catch `NumberFormatException`, check `> 0`, return `Accepted` or `Rejected([Issue(...)])`.
9. Two independent checks can emit two `FieldIssue` items inside one `Rejected`.
10. The DB step depends on a valid ID, so skip it when preconditions fail and return the parse failure at the boundary.
11. `sealed` + variant records, non-null/non-blank constructors, and `List.copyOf(questions)` checking non-empty if required.
12. `pay(new Draft(...), ref)` does not match `pay(Submitted,ref)`.
13. Java lacks linear consumption; use version-conditioned updates, transactions, and unique/idempotency keys.
14. `Rejected`, because the lab's `Pickup` policy forbids supplying `street`/`city` even when `storeId` is valid.
15. Not yet; `List.copyOf` does not clone `MutableItem`. Convert each item to an immutable value record before freezing the list.
16. Return an invalid-transition error rather than creating `Paid` directly from `Draft`.
17. `if (v instanceof Delivery d) ... else if (v instanceof Pickup p)...`; adding a new subtype does not trigger compiler errors for missing `if` branches.
18. `EditingForm` can legitimately lack fields in the UI; validated `SubmitReadyOrder`/`DraftOrder` must have all required fields.
19. Generate structurally valid inputs for valid properties; keep target failures intact for invalid tests. Shrinking must continue violating the property within the test domain.
20. Domain types protect structure and stable invariants; pure core computes decisions; shell checks auth/gateway; transactions/revisions/idempotency guarantee single valid state commits.

## 38. Extension Exercise: From Data Modeling to a Reliable API

After the 20 core exercises, build a mini-project tying everything together:

**Requirement:** Design an order-creation API supporting only `Delivery` or `Pickup`, requiring a positive total and at least one order line, supporting `Draft`/`Submitted`/`Paid`/`Cancelled`, and returning structured parse errors.

Steps:

1. Define `OrderId`, `Quantity`, `Money`, `Address`, and `StoreId`. Document each type's invariants.
2. Create the `Fulfillment` sum type; each variant holds only its required payload.
3. Define immutable `OrderLine` and `NonEmptyLines` built from defensively copied lists.
4. Compute order totals using pure functions, handling overflow, currency matching, and quantity consistency.
5. Implement `parse(RawOrder)` returning `Validation<Draft>` with stable field names and error codes.
6. Implement `submit(Draft)`, `pay(Submitted,PaymentEvidence)`, and `cancel(Submitted,CancelReason)` in the core; ensure `pay` cannot be invoked on `Draft`.
7. In the shell, simulate a revisioned repository where commits succeed only if the stored revision matches.
8. Add request idempotency so payment retries do not record duplicate transactions.
9. Write both test suites: unit/property tests for invariants, and integration tests for versioning/transactions.
10. Document **which bugs can still occur despite strong types**.

**Completion criteria:** Core domain calls never inspect contradictory Delivery/Pickup flags; constructors reject negative quantities; bad input reports exact fields; wrong states cannot pass transition signatures; concurrent commits are guarded in storage; and pure functions are tested without I/O.

Avoid stuffing every rule into Java generics. A design with **a few well-chosen expressive types** beats dozens of thin primitive aliases that enforce no real invariants.

## 39. Summary: Use Types to Shrink the Invalid Space, Not Replace Runtime Truth

~~~text
OUTSIDE WORLD
Raw DTO / form / database / message queue
            |
            | parse + validate + normalize
            v
      Validation<T>
        /       \
  Rejected     Accepted
    |              |
    v              v
Typed errors    DOMAIN MODEL
               +-------------------------+
               | Product: coexisting     |
               | Sum: one of variants    |
               | Value objects/invariant |
               | Immutable snapshots     |
               +-------------------------+
                          |
                 pure transitions
                          |
                 new typed state
                          |
                          v
                IMPERATIVE SHELL
                 I/O, auth, DB,
                 transactions/revisions,
                 idempotency
~~~

**Three complementary layers of protection:**

- **Type shape:** make meaningless combinations hard or impossible to construct via normal operations—using `sealed`, `record`, `enum`, and function signatures.
- **Runtime validation:** check scalar ranges, cross-field constraints, raw inputs, and conditions beyond standard type checking.
- **Effect boundaries:** verify authorization, inspect current persisted state, synchronize with the source of truth, commit transactions, and handle retries/idempotency.

A model like `Draft(PositiveCents,Fulfillment)` is far easier to reason about than `OrderBad` packed with booleans and nulls. Still, it is only as strong as **the invariants enforced by its constructors**, deep immutability of its contents, and callers respecting the contract. Incomplete UI forms can remain valid **within `EditingForm`**, whereas execution paths require validated domain types.

**Remember:** "Making illegal states unrepresentable" does not mean deleting all runtime checks. It is the craft of **moving stable invariants out of scattered `if` blocks into type structures and creation boundaries**, giving functions cleaner input domains and surfacing errors early in the right place. Whenever rules involve time, databases, permissions, or concurrency, pair strong types with transactions and validation—types prevent coding mistakes, not external-world realities.
