# Distinguishing Primitive Types, Value Objects, and Domain Identity

In a program, `long` might represent a quantity, a monetary amount, an epoch timestamp, or a database ID. `String` might represent a display name, a customer code, an email address, or an order status. These values **may look identical in storage**, yet differ completely in **business meaning, validity rules, permitted operations, and equality semantics**.

Functional programming thinking helps us shift from asking "which primitive should I use?" to asking **"what does this value represent and what is its contract?"**. That question leads to three concepts that are often conflated: **primitive types**, **value objects**, and **domain/business identity**.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. It focuses on modeling data faithfully to its semantics, creating immutable types that compose cleanly through pure functions, distinguishing value equality from entity identity, and evaluating trade-offs when introducing domain types in Java.

> **Version:** Examples use Java 17 or newer, with `record`. Short snippets illustrate individual points; `DomainTypesLab` is a standalone Java 17 program you can copy to practice. Rules for ID formats, currency, and order lifecycles in the examples are **exercise specifications**, not universal mandates across all systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Java primitive types, wrapper classes, and reference types by usage semantics.
2. Recognize *primitive obsession*: representing distinct domain concepts with raw `String`, `int`, or `long`.
3. Design value objects with **invariants**, **value equality**, immutable data, and domain-meaningful APIs.
4. Distinguish a **value object** from an **entity** whose identity persists across state changes.
5. Understand that **a domain ID can itself be a value object**, even though it identifies an entity.
6. Define `CustomerId`, `OrderId`, `ProductId`, `Money`, `Quantity`, and similar types to prevent parameter-swapping bugs.
7. Distinguish **technical/surrogate IDs**, **display codes**, **business keys**, **natural keys**, and **tenant-scoped identities**.
8. Apply rules around `equals`/`hashCode`, `==` comparison, `null`, and key stability.
9. Choose appropriately among `record`, immutable classes, `enum`, `sealed interface`, and composite data structures.
10. Model immutable entity snapshots without confusing **state equality** with **entity identity**.
11. Keep parsing, validation, and I/O at appropriate boundaries without assuming constructors guarantee unique IDs.
12. Test invariants, value-object operations, scoped uniqueness, and ID-swapping bugs.
13. Evaluate trade-offs involving boxing, allocation, serialization, migration, and API complexity.

## 2. Three Different Questions About a Value

Seeing a variable declaration:

~~~java
long x = 1200L;
~~~

We know **its numeric representation**, yet we still do not know:

- Is it 1,200 **currency minor units**, 1,200 **items**, 1,200 **milliseconds**, or numeric ID 1,200?
- Are negative numbers allowed?
- Does it make sense to add two such values together?
- Do two `1200` values in different tenants refer to **the same entity**?
- Is this a **value** interchangeable with any equal copy, or an **identifier** of an entity?

Orientation table:

| Concept | Core question | Example |
|---|---|---|
| **Primitive** | Which basic storage representation holds the data? | `int`, `long`, `boolean`, `double` |
| **Value object** | What domain meaning, invariants, and equality govern this value? | `Money(1200,VND)`, `DateRange(start,end)` |
| **Domain identity** | **Which entity** is this, even as its state changes? | `OrderId("ORD-0042")` |

These three columns are not mutually exclusive layers. **`OrderId` is typically itself a value object wrapping a primitive or reference value**. The distinction lies in **role**: value objects describe values; IDs establish entity continuity.

## 3. What Are Java Primitives Really?

Java defines eight primitive types:

| Type | Data representation | Example |
|---|---|---|
| `byte` | 8-bit signed integer | `byte status = 1;` |
| `short` | 16-bit signed integer | `short port = 8080;` |
| `int` | 32-bit signed integer | `int quantity = 3;` |
| `long` | 64-bit signed integer | `long cents = 1200L;` |
| `float` | 32-bit IEEE 754 floating point | `float ratio = 0.5f;` |
| `double` | 64-bit IEEE 754 floating point | `double ratio = 0.5;` |
| `char` | Single UTF-16 code unit | `char letter = 'A';` |
| `boolean` | Logical boolean value | `boolean approved = true;` |

Primitive values **are not object instances**, so:

~~~java
int count = 12;
// count.toString();  // Invalid: int has no instance methods.

String label = Integer.toString(count); // "12"
~~~

Primitives describe machine operations and value ranges, **not business rules**. Java allows:

~~~java
long paymentCents = 1000L;
long durationMillis = 500L;
long sum = paymentCents + durationMillis; // Compiles, yet domain-nonsensical.
~~~

The compiler sees two `long` operands; it has no idea one is money and the other is duration.

## 4. Primitives, References, and Wrappers Are Not Equivalent

Java provides wrapper classes:

~~~java
Integer boxed = 42;
Long boxedAmount = 1200L;
Boolean flag = Boolean.TRUE;
~~~

Wrappers are **reference types**. Unlike primitives:

- `Integer` can be `null`; `int` cannot hold `null`.
- Generics like `List<Integer>` operate on reference types; `List<int>` is invalid.
- Wrappers offer helper methods like `Integer.parseInt` and `compareTo`.
- Autoboxing/unboxing can add allocation overhead or throw `NullPointerException`.

~~~java
Integer missing = null;
// int value = missing; // Throws NullPointerException on unboxing.
~~~

**Never assume `Integer` and `int` are interchangeable everywhere.** `Integer` permits absence via `null`, which often blurs API contracts. For domain modeling, represent absence explicitly (for instance `OptionalInt` on return values where appropriate) instead of letting `null` carry ambiguous meanings.

## 5. `==` and `equals` on Primitives vs. References

~~~java
int a = 1200;
int b = 1200;
System.out.println(a == b); // true: compares int values.
~~~

For objects:

~~~java
String first = new String("A");
String second = new String("A");

System.out.println(first == second);      // false: distinct references.
System.out.println(first.equals(second)); // true: equal contents.
~~~

On references, `==` tests **object identity (same instance)**. `equals` is defined by the type—it can compare **content**, or fall back to identity semantics if un-overridden.

**Note:** the `new String(...)` call intentionally creates two separate objects. Java also performs string interning on literals; never use `==` on literals to infer that "`String` `==` compares by value".

For numeric wrappers:

~~~java
Integer left = Integer.valueOf(200);
Integer right = Integer.valueOf(200);
System.out.println(left.equals(right)); // true

// left == right is NOT a reliable value comparison here.
~~~

Some wrapper instances are cached. **Never rely on wrapper object identity in business decisions.**

## 6. Primitive Obsession: An Architecture Issue, Not a Syntax Error

Consider an API:

~~~java
static void charge(
    String customerId,
    String orderId,
    long amount,
    String currency
) {
    // ...
}
~~~

All of these calls are **type-valid in Java**:

~~~java
charge("CUS-7", "ORD-9", 1000L, "VND");
charge("ORD-9", "CUS-7", 1000L, "VND"); // Swapped IDs!
charge("CUS-7", "ORD-9", -1000L, "ABC"); // Domain-invalid.
~~~

When everything is `String` and `long`, the compiler cannot help distinguish:

- Customer ID vs. order ID.
- Monetary amount vs. duration.
- Valid currency codes vs. arbitrary strings.
- Where negative amounts are permitted.

This is **primitive obsession**: using overly wide primitive/String types, forcing callers to keep domain rules straight from memory or comments.

The fix is not wrapping every single `int` in a class; instead, **introduce domain types at boundaries with meaningful invariants or significant mix-up risk**.

## 7. What Is a Value Object?

A **value object (VO)** is an object whose primary importance lies in **the value it represents**, rather than an independent identity separate from that value.

Example with two money values:

~~~java
record Money(long minorUnits, Currency currency) {}

enum Currency { VND, USD }

Money one = new Money(1200, Currency.VND);
Money two = new Money(1200, Currency.VND);

System.out.println(one == two);      // false: distinct record instances.
System.out.println(one.equals(two)); // true: equal components.
~~~

If business logic only cares about **1200 minor units of VND**, two equal instances can **substitute freely for one another** without changing computation semantics.

Expected characteristics:

1. **Value-based equality** across meaningful components.
2. **Contractual immutability** after construction.
3. **Invariants enforced** in constructors/factories.
4. Transformations produce **new values** instead of mutating existing ones.
5. Type and method names express **domain semantics**, not storage mechanics.

No single Java keyword automatically turns a type into a VO; it is a **modeling discipline**.

## 8. Value Equality Must Match the Semantic Contract

~~~java
record Point(int x, int y) {}

Point p1 = new Point(2, 3);
Point p2 = new Point(2, 3);

System.out.println(p1.equals(p2)); // true
~~~

For 2D points, component equality makes sense. Now consider:

~~~java
record Temperature(double value, String unit) {}
~~~

We must decide whether `Temperature(0,"C")` and `Temperature(32,"F")` are equal:

- **Representation equality:** two distinct records.
- **Physical-quantity equality:** considered equivalent after unit conversion, subject to rounding policy.

`record.equals` compares components directly; it **does not convert units or know domain equivalences**. If physical equality differs from representation equality, use canonical storage units or explicit comparison methods with clear rules.

**Avoid treating every comparison as the same kind of equality.** A VO may keep representation-stable `equals` for collections while offering `equivalentWithin(tolerance)` for approximate measurements.

## 9. Value Objects Should Enforce Their Own Invariants

Java `record` compact constructors validate inputs at creation:

~~~java
import java.util.Objects;

record ProductCode(String value) {
    ProductCode {
        Objects.requireNonNull(value, "value");
        value = value.trim().toUpperCase(java.util.Locale.ROOT);

        if (!value.matches("[A-Z0-9]{3,12}")) {
            throw new IllegalArgumentException(
                "Invalid product code"
            );
        }
    }
}
~~~

Usage:

~~~java
ProductCode a = new ProductCode(" ab7 ");
ProductCode b = new ProductCode("AB7");

System.out.println(a.equals(b)); // true
System.out.println(a.value());    // AB7
~~~

The **trim and uppercase** rule is **a specific domain policy for `ProductCode`**. Do not apply it blindly to every ID—especially case-sensitive IDs, Unicode names, cryptographic signatures, or external identifiers.

### Canonicalization must preserve domain semantics

When two inputs mean the same thing in the domain, canonicalization ensures equal values. Yet improper normalization can **strip information** the domain cares about (such as case sensitivity or meaningful whitespace). Every normalization rule should be documented and tested against edge inputs.

## 10. Records Are a Tool, Not a Deep-Immutability Guarantee

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeBasket(List<String> items) {}

List<String> source = new ArrayList<>(List.of("A"));
UnsafeBasket basket = new UnsafeBasket(source);
source.add("B");

System.out.println(basket.items()); // [A, B]
~~~

A `record` makes component fields `final`, yet **holding a list reference does not freeze the list**. When a VO holds a collection:

~~~java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }
}
~~~

`List.copyOf` isolates **the list structure** from well-behaved mutable sources, while elements themselves must be immutable or snapshotted semantically. Since `String` is immutable, this `Basket` maintains a stable value contract.

**If elements are mutable DTOs or arrays**, copying only the list spine is not enough. Deep immutability depends on every reachable node in the object graph.

## 11. Value Objects and Meaningful Domain Operations

A money type should expose valid domain operations:

~~~java
import java.util.Objects;

enum Currency { VND, USD }

record Money(long minorUnits, Currency currency) {
    Money {
        Objects.requireNonNull(currency, "currency");
        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                "This Money type cannot be negative"
            );
        }
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (currency != other.currency) {
            throw new IllegalArgumentException(
                "Currency mismatch"
            );
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currency
        );
    }

    Money times(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity < 0");
        }
        return new Money(
            Math.multiplyExact(minorUnits, quantity),
            currency
        );
    }
}
~~~

`Money`:

- Disallows negative amounts in **this non-negative pricing domain**.
- Forbids adding across mismatched currencies.
- Detects `long` overflow instead of silently wrapping.
- `plus`/`times` return a new `Money`, leaving operands untouched.

**Important:** this models **non-negative amounts bounded by `long`**, not a universal `Money` type for debts, refunds, varying decimal scales, FX conversion, or international accounting.

## 12. Money Is More Than a `long`

~~~java
long amount = 1_200L;
~~~

"1,200" is incomplete without knowing:

- Which **currency**?
- Is the unit minor units (cents/đồng) or major units?
- Can it go negative?
- Does addition require matching currencies or apply FX conversion?
- What rounding rule applies when multiplying by rates?
- Should overflow throw an error or widen numeric precision?

Where high precision is required:

~~~java
record ExactAmount(
    java.math.BigInteger minorUnits,
    Currency currency
) {
    ExactAmount {
        java.util.Objects.requireNonNull(minorUnits);
        java.util.Objects.requireNonNull(currency);
    }
}
~~~

`BigInteger` avoids fixed-width addition/multiplication overflow, while still requiring contracts for **sign and units**. `BigDecimal` is another option, though its `equals` depends on **scale**:

~~~java
var x = new java.math.BigDecimal("1.0");
var y = new java.math.BigDecimal("1.00");

System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
~~~

When using `BigDecimal` inside a VO or map key, explicitly decide between **scale-sensitive equality** and canonicalized representation (such as `stripTrailingZeros()`), testing zero, negative values, and display formatting.

## 13. Dedicated Types for Measurement Units

~~~java
record DurationMillis(long value) {}
record DistanceMeters(long value) {}
record ItemCount(int value) {}
~~~

Then:

~~~java
static long estimatedSpeed(
    DistanceMeters distance,
    DurationMillis duration
) {
    if (duration.value() <= 0) {
        throw new IllegalArgumentException(
            "duration must be positive"
        );
    }
    // Integer division truncates toward zero.
    return distance.value() * 1000 / duration.value();
}
~~~

Domain types **prevent callers from accidentally passing `DurationMillis` where `DistanceMeters` is expected**. However:

- These minimal records lack non-negative validation.
- `distance.value() * 1000` can overflow `long`.
- Result units and rounding rules must be stated explicitly.

Production APIs should validate ranges and use `Math.multiplyExact`, `BigInteger`, or decimals as needed. **Naming a type does not substitute for designing sound arithmetic.**

## 14. Domain Identity: What Makes an Entity Stay the Same Entity?

Suppose an order moves from `DRAFT` to `APPROVED` to `SHIPPED`:

~~~text
Time T1: Order ORD-0042, status=DRAFT,    total=1200
Time T2: Order ORD-0042, status=APPROVED, total=1200
Time T3: Order ORD-0042, status=SHIPPED,  total=1200
~~~

These three states **do not have equal full contents**, yet they represent **three snapshots of the same business order**.

What connects them is a **domain-meaningful identifier**: `OrderId("ORD-0042")`.

Unlike VOs:

- For a VO, **two objects with equal values** are freely interchangeable.
- For an entity, **identical attributes** do not imply the same entity.
- The same entity can change state and accumulate versions while keeping a stable identity.

For instance, two customers with the same name and birthdate **are not automatically the same customer**. They require an identity established by the domain/system rather than inferred from descriptive attributes.

## 15. A Domain ID Can Also Be a Value Object

This relationship is crucial:

~~~java
record OrderId(String value) {}
record CustomerId(String value) {}
~~~

`OrderId` is a **value object representing an identifier**:

- Two `OrderId("ORD-0042")` objects are compared by **identifier value**.
- Two `OrderId` instances with the same value generally equate within **the same identity scope**.
- That ID is used to denote "**which `Order` entity** this is".

Thus:

\[
\text{Domain ID is often a Value Object}
\]

while:

\[
\text{Entity identity is not the same as Entity state equality.}
\]

**Avoid the phrasing:** "a business ID differs from a value object, so it cannot be a value object". More accurately, the **ID object** carries value semantics, while the **entity it identifies** carries continuity of identity over time.

## 16. Distinct ID Types Instead of Shared `String`s

~~~java
import java.util.Locale;
import java.util.Objects;

record OrderId(String value) {
    OrderId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("ORD-[0-9]{4}")) {
            throw new IllegalArgumentException(
                "Order ID must match ORD-0000"
            );
        }
    }
}

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("CUS-[0-9]{3}")) {
            throw new IllegalArgumentException(
                "Customer ID must match CUS-000"
            );
        }
    }
}
~~~

Now:

~~~java
static String describeOrder(OrderId orderId) {
    return "Order " + orderId.value();
}

OrderId id = new OrderId(" ord-0042 ");
String label = describeOrder(id); // "Order ORD-0042".

// describeOrder(new CustomerId("CUS-007"));
// Fails to compile: mismatched ID type.
~~~

**Benefit:** a method expecting `OrderId` cannot accidentally receive `CustomerId` simply because both wrap `String`. This illustrates **encoding domain distinctions into the type system**.

## 17. Not Every String "That Looks Like a Code" Is an Entity ID

Consider:

~~~text
OrderId      : ORD-0042
DisplayCode  : SALE-DEC-42
InvoiceNo    : INV/2026/0058
CustomerName : Company A
~~~

A system might let `DisplayCode` or `CustomerName` change while preserving `OrderId`. `InvoiceNo` may be a **legal/accounting identifier** with separate issuance rules, or assigned only upon billing; follow the **actual domain specification**, not field naming guesses.

A **domain ID** must clarify:

- Which **entity kind** does it identify?
- Within what **scope** is uniqueness guaranteed?
- Across what **lifecycle** does identity persist?
- Can the ID be allocated before database persistence?
- If deleted and recreated, may an ID **be reused**?
- Is an external code trustworthy as the primary ID?

**Never treat an arbitrary string as an identity simply because its name contains "code".**

## 18. Technical IDs, Natural Keys, and Business Keys

Three common categories:

| Kind | Example | Core rule |
|---|---|---|
| **Technical/surrogate ID** | UUID, DB sequence | Generated purely to identify a record/entity stably |
| **Natural key** | Domain-unique code/number | Meaningful outside the system, but must genuinely be stable and unique |
| **Business/display key** | Year/branch-formatted order code | May serve as identity or merely a searchable attribute per domain rules |

Suppose a customer's email is used as their primary key:

~~~text
2025: alice@old.example
2026: alice@new.example
~~~

If email addresses can change, using email as **a lifelong primary identity** causes painful updates across references. Usually cleaner:

~~~text
CustomerId : CUS-007  (stable identity)
Email      : alice@new.example  (mutable attribute)
~~~

There is no absolute rule mandating UUIDs or auto-increment integers everywhere. **Choose identity based on actual domain lifecycle and uniqueness**, not solely database habit.

## 19. Identity Always Has a Scope

Two tenants or systems can both hold:

~~~text
Tenant ACME:   Order 42
Tenant BETA:   Order 42
~~~

If order IDs are unique only **within each tenant**, `OrderId(42)` is **insufficient** globally.

One option:

~~~java
record TenantId(String value) {}
record OrderId(long value) {}

record OrderKey(TenantId tenantId, OrderId orderId) {}
~~~

~~~java
OrderKey a = new OrderKey(
    new TenantId("ACME"), new OrderId(42L)
);
OrderKey b = new OrderKey(
    new TenantId("BETA"), new OrderId(42L)
);

System.out.println(a.equals(b)); // false
~~~

**Note:** this small snippet illustrates **scoped equality** without validation. In real systems, `TenantId` and `OrderId` must guard invariants, and access paths must **verify tenant authorization** rather than trusting caller-supplied IDs.

### Business identity and security

A well-formatted ID is **not proof of ownership**. Knowing `OrderId("ORD-0042")` does not grant permission to view, cancel, or modify that order. **Authentication and authorization** are separate contracts checked against tenant, user, and resource rules.

## 20. Uniqueness Is Not Guaranteed by `record` Constructors

~~~java
record CustomerId(String value) {}

CustomerId a = new CustomerId("CUS-007");
CustomerId b = new CustomerId("CUS-007");

System.out.println(a.equals(b)); // true
~~~

Two equal ID instances **do not mean the program created two distinct customers**. They both represent **one identifier**.

Conversely, merely defining:

~~~java
record CustomerId(String value) {}
~~~

**does not stop two different entities from mistakenly receiving the same ID**. Uniqueness belongs to allocation generators, reservations, repositories/transactions, or database unique constraints.

**Separate two statements:**

1. `CustomerId` allows **comparing ID values**.
2. Entity management guarantees **non-duplicate ID allocation within its declared scope**.

## 21. UUIDs, Auto-Increment Numbers, and Business-Issued Strings

Common strategies:

~~~java
import java.util.UUID;

UUID randomId = UUID.randomUUID();
long databaseId = 42L;
String externalCode = "ORD-0042";
~~~

| Strategy | Typical advantages | Trade-offs |
|---|---|---|
| App-generated UUID | Allocatable before DB writes; negligible collision odds | Size, readability, indexing, and storage conventions |
| DB-generated sequence | Compact; ordered within local sequence | Tied to DB/namespace; easily guessed |
| Business code | Easy to search and communicate with users | Format may evolve; uniqueness/value rules can be complex |

**Avoid misunderstandings:**

- Random UUIDs lower collision probability, yet do not replace a **unique constraint** when strict uniqueness is required.
- Unpredictable IDs **are not authentication tokens**.
- Auto-increment sequences **do not guarantee** business ordering or creation timestamps across distributed writers.
- `UUID.toString()` is one text format; external string inputs still need canonicalization/validation per contract.

## 22. IDs Can Exist Before or After Persistence

Two common lifecycles:

**App allocates ID prior to persistence:**

~~~text
NewOrderCommand
 -> allocate OrderId
 -> build OrderSnapshot
 -> repository.insert
~~~

**Repository allocates ID upon persistence:**

~~~text
NewOrderDraft (no OrderId yet)
 -> repository.insert
 -> SavedOrder(OrderId,...)
~~~

In the second model, never inject **sentinel IDs** like `-1` or `""` just to fit a record requiring `OrderId`. Use **two distinct types for the two stages**:

~~~java
record NewOrderDraft(CustomerId customerId) {}
record SavedOrder(OrderId orderId, CustomerId customerId) {}
~~~

This applies **type-level state**: an unsaved command **cannot be mistaken** for a persisted entity carrying an assigned identity.

### When is `Optional<OrderId>` appropriate?

If a single API object spans both stages, `Optional<OrderId>` can represent "ID not yet assigned". Still, separate `NewOrderDraft` and `SavedOrder` types allow the compiler to reject more invalid paths.

## 23. Entities Change State While Keeping Identity

Model:

~~~java
enum OrderStatus { DRAFT, APPROVED, SHIPPED }

record OrderState(
    OrderId id,
    OrderStatus status,
    long revision
) {}
~~~

~~~java
OrderState draft =
    new OrderState(new OrderId(42L), OrderStatus.DRAFT, 1L);

OrderState approved =
    new OrderState(new OrderId(42L), OrderStatus.APPROVED, 2L);

System.out.println(draft.equals(approved)); // false
System.out.println(draft.id().equals(approved.id())); // true
~~~

These two `OrderState` values are **different snapshot values**; the **Order entity** they describe is **the same order**.

**Common pitfall:** `record.equals` on a snapshot compares **all components**, not "same entity". To test "same order?", compare the **defined domain identity**.

## 24. State Equality Differs from Identity Equality

Three relations often confused:

1. **Reference identity:** `a == b` — the exact same Java object instance?
2. **Value equality:** `a.equals(b)` — equal according to the type's value definition?
3. **Entity identity:** `a.id().equals(b.id())` — same domain entity within ID scope?

Given two snapshots:

~~~text
Snapshot A:
  id=42, revision=1, status=DRAFT

Snapshot B:
  id=42, revision=2, status=APPROVED
~~~

We can have `A != B`, `!A.equals(B)`, yet `A.id().equals(b.id())` (note: matching case `A.id().equals(B.id())`).

A traditional mutable entity class may override `equals` solely on ID. With **immutable snapshot records**, full-state `equals` is usually far more predictable, while `sameEntityAs` or ID comparison expresses entity continuity explicitly.

## 25. When to Override `equals` by ID?

In a classic mutable entity class:

~~~java
final class CustomerEntity {
    private final CustomerId id;
    private String displayName;

    // ...
}
~~~

One option is defining equality by `id`, since display name can change for the same customer.

However, watch out for subtleties:

- Unpersisted entities **without an assigned ID** complicate equality.
- Entities across **tenants** require proper scoping.
- ORM frameworks may use proxies/subclasses; `equals`/`hashCode` must align with persistence lifecycles.
- Mutating an ID while inside a `HashSet`/`HashMap` corrupts lookup.
- Sometimes callers need **snapshot state comparison**, not entity identity comparison.

**No single `equals` override fits every ORM/entity architecture.** With immutable snapshots, it is generally cleaner to **keep `record.equals` for full state equality** and use **typed IDs** as repository keys.

## 26. Revision Belongs to a Version, Not Entity Identity

~~~java
record Revision(long value) {
    Revision {
        if (value < 0) {
            throw new IllegalArgumentException(
                "revision < 0"
            );
        }
    }
}
~~~

`Revision(3)` only means version 3 within some context; **it identifies no entity** without `OrderId`.

A composite version key looks like:

~~~java
record OrderVersion(OrderId id, Revision revision) {}
~~~

Then:

- `OrderId` identifies the entity across its lifecycle.
- `OrderVersion` identifies **one specific version** of that entity.
- `OrderSnapshot` holds the state at that version.

This distinction supports event sourcing, change history, versioned caching, and optimistic locking.

## 27. Optimistic Locking Does Not Come Free with `record`

Two requests read revision 4 concurrently:

~~~text
Reader A: read OrderId=42, revision=4
Reader B: read OrderId=42, revision=4
Reader A: write revision=5, approved
Reader B: write revision=5, cancelled  <- risk of lost update
~~~

Both snapshots are immutable, yet a race still occurs during the **repository write**.

Optimistic locking enforces:

~~~text
update Order
  set state = newState, revision = expectedRevision + 1
  where id = orderId and revision = expectedRevision
~~~

If zero rows are affected, the caller receives a **conflict** and decides whether to retry, merge, or reject.

**Data immutability** keeps observed snapshots stable, but **does not automatically provide transactions, version checks, or uniqueness constraints**.

## 28. Identity Matters When Linking Entities

~~~java
record CustomerId(String value) {}
record OrderId(String value) {}

record OrderRelation(
    OrderId orderId,
    CustomerId customerId
) {}
~~~

Instead of embedding a mutable `CustomerEntity` inside every order, reference it via `CustomerId`:

~~~text
OrderSnapshot
  -> OrderId
  -> CustomerId

CustomerRepository
  -> CustomerId
  -> CustomerSnapshot
~~~

Advantages:

- Prevents dragging a mutable object graph into an immutable snapshot.
- Clarifies **aggregate boundaries** and keeps I/O/loading in the shell.
- Pure functions operate on IDs and value objects without hidden DB reads.

**Trade-off:** boundary lookups are needed to retrieve customer details, and data can be stale without consistency policies. An ID **does not guarantee the referenced entity still exists**.

## 29. Identity Does Not Replace Existence or Authorization Checks

~~~java
static boolean canViewOrder(
    CustomerId requester,
    OrderState state
) {
    // Cannot decide by ID alone if state lacks an owner
    // or the system requires tenant/permission verification.
    return false;
}
~~~

This snippet shows how a signature lacking **owner, tenant, role, or policy** cannot express real authorization rules.

In practice, handling an `OrderId` from a request involves:

1. Parsing and validating format.
2. Checking authenticated principal and tenant.
3. Loading the entity/snapshot from the scoped repository.
4. Evaluating access policy on the current state.
5. Only then performing the read or update.

**A valid ID is not an access pass.** Encoding IDs as UUIDs, Base64, or opaque strings never replaces authorization.

## 30. Request Identity Differs from Entity Identity

A client request to create an order may be retried after a network timeout:

~~~text
CreateOrderRequest:
  idempotencyKey = K-101
  customerId = CUS-007

First attempt: order ORD-0042 created
Retry: same idempotencyKey K-101
~~~

An **idempotency key** identifies **a retried operation intent**, not necessarily the created Order's domain ID.

~~~java
record IdempotencyKey(String value) {}
record OrderId(String value) {}
~~~

Systems must define policies for key scope (user/tenant), TTL, stored outcomes, conflicting payloads reusing a key, and transactional deduplication.

**Never assume** a random request key can directly substitute for `OrderId`. These are two identities serving different **identified subjects**.

## 31. Case Study: Orders, Money Values, and Typed IDs

Build a focused domain model with:

~~~text
OrderId("ORD-0042")      <-- identifies Order entity
CustomerId("CUS-007")    <-- identifies Customer entity
ProductId("SKU-A")       <-- identifies Product entity

Money(250,VND)           <-- monetary value object
OrderLine(ProductId,Money,quantity)
                          <-- a value composing an order

OrderSnapshot:
  id: OrderId
  customerId: CustomerId
  lines: List<OrderLine>
  status: DRAFT | APPROVED
  revision: long
~~~

**Required operations:**

1. Create a new order as a `DRAFT` snapshot.
2. Add an order line by returning **a new snapshot**, without mutating the old list.
3. Transition status to `APPROVED` via a new snapshot.
4. Keep `OrderId` identical across all revisions.
5. Compare snapshot **state equality** via `equals`, and **entity identity** via ID.
6. Use `Money.plus` and `times` to enforce currency matching and overflow protection.
7. Use `OrderId` as a `Map` key simulating an **in-memory** repository without confusing keys with entities.

### Expected invariants

\[
\text{OrderSnapshot.id stays unchanged across version updates.}
\]

\[
\text{revision}_{new}=\text{revision}_{old}+1
\]

for successful state transitions in the example.

An approved order must contain at least one line; all lines within one snapshot must share the same currency; and `lines` must remain protected from external mutation aliasing.

## 32. Standalone Java 17 Code: `DomainTypesLab`

Place the following code in `DomainTypesLab.java` **to practice outside the lesson workspace**. It includes all imports, records, and `main` needed to run standalone.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class DomainTypesLab {
    private DomainTypesLab() {}

    enum Currency { VND, USD }
    enum OrderStatus { DRAFT, APPROVED }

    record OrderId(String value) {
        OrderId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("ORD-[0-9]{4}")) {
                throw new IllegalArgumentException(
                    "Order ID must match ORD-0000"
                );
            }
        }
    }

    record CustomerId(String value) {
        CustomerId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("CUS-[0-9]{3}")) {
                throw new IllegalArgumentException(
                    "Customer ID must match CUS-000"
                );
            }
        }
    }

    record ProductId(String value) {
        ProductId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
                throw new IllegalArgumentException(
                    "Invalid product ID"
                );
            }
        }
    }

    record Money(long minorUnits, Currency currency) {
        Money {
            Objects.requireNonNull(currency, "currency");
            if (minorUnits < 0) {
                throw new IllegalArgumentException(
                    "Money must be non-negative in this example"
                );
            }
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (currency != other.currency) {
                throw new IllegalArgumentException(
                    "Cannot add different currencies"
                );
            }
            return new Money(
                Math.addExact(minorUnits, other.minorUnits),
                currency
            );
        }

        Money times(int quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException(
                    "Quantity cannot be negative"
                );
            }
            return new Money(
                Math.multiplyExact(minorUnits, quantity),
                currency
            );
        }
    }

    record OrderLine(
        ProductId productId,
        Money unitPrice,
        int quantity
    ) {
        OrderLine {
            Objects.requireNonNull(productId, "productId");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
        }

        Money lineTotal() {
            return unitPrice.times(quantity);
        }
    }

    record OrderSnapshot(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        OrderStatus status,
        long revision
    ) {
        OrderSnapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(customerId, "customerId");
            Objects.requireNonNull(status, "status");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Revision must be >= 0"
                );
            }
            if (status == OrderStatus.APPROVED
                    && lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Approved order cannot be empty"
                );
            }

            // Each snapshot permits at most one currency.
            if (!lines.isEmpty()) {
                Currency currency =
                    lines.get(0).unitPrice().currency();
                for (OrderLine line : lines) {
                    if (line.unitPrice().currency() != currency) {
                        throw new IllegalArgumentException(
                            "Mixed currencies in one order"
                        );
                    }
                }
            }
        }

        // Returns a new version without mutating the original.
        OrderSnapshot append(OrderLine line) {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException(
                    "Only DRAFT can accept new lines"
                );
            }
            Objects.requireNonNull(line, "line");

            List<OrderLine> nextLines =
                new ArrayList<>(lines);
            nextLines.add(line);

            return new OrderSnapshot(
                id,
                customerId,
                nextLines,
                status,
                Math.addExact(revision, 1L)
            );
        }

        OrderSnapshot approve() {
            if (status != OrderStatus.DRAFT
                    || lines.isEmpty()) {
                throw new IllegalStateException(
                    "Cannot approve this order"
                );
            }
            return new OrderSnapshot(
                id,
                customerId,
                lines,
                OrderStatus.APPROVED,
                Math.addExact(revision, 1L)
            );
        }

        Money total(Currency expectedCurrency) {
            Objects.requireNonNull(
                expectedCurrency, "expectedCurrency"
            );
            Money sum = new Money(0L, expectedCurrency);
            for (OrderLine line : lines) {
                sum = sum.plus(line.lineTotal());
            }
            return sum;
        }

        boolean sameEntityAs(OrderSnapshot other) {
            return other != null && id.equals(other.id);
        }
    }

    static void assertEqual(
        Object expected,
        Object actual,
        String context
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                    + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        OrderId inputId = new OrderId(" ord-0042 ");
        OrderId canonicalId = new OrderId("ORD-0042");
        assertEqual(canonicalId, inputId, "ID normalization");

        CustomerId customerId = new CustomerId("CUS-007");
        ProductId productA = new ProductId("sku-a");
        ProductId productB = new ProductId("SKU-B");

        OrderLine first = new OrderLine(
            productA,
            new Money(250L, Currency.VND),
            2
        );
        OrderLine second = new OrderLine(
            productB,
            new Money(100L, Currency.VND),
            1
        );

        OrderSnapshot draft = new OrderSnapshot(
            inputId,
            customerId,
            List.of(first),
            OrderStatus.DRAFT,
            0L
        );

        OrderSnapshot expanded = draft.append(second);
        OrderSnapshot approved = expanded.approve();

        assertEqual(0L, draft.revision(), "draft revision");
        assertEqual(1L, expanded.revision(), "expanded revision");
        assertEqual(2L, approved.revision(), "approved revision");
        assertEqual(1, draft.lines().size(), "draft unchanged");
        assertEqual(2, expanded.lines().size(), "new snapshot");
        assertEqual(
            new Money(600L, Currency.VND),
            approved.total(Currency.VND),
            "order total"
        );

        // Two snapshots differ in state yet share the same entity.
        assertEqual(true,
            draft.sameEntityAs(approved),
            "same Order identity");
        assertEqual(false,
            draft.equals(approved),
            "different snapshot states");

        // In-memory repository illustration only, no transactions.
        Map<OrderId, OrderSnapshot> repository = new HashMap<>();
        repository.put(draft.id(), draft);
        repository.put(approved.id(), approved);

        assertEqual(1, repository.size(), "one entity key");
        assertEqual(
            approved,
            repository.get(new OrderId("ORD-0042")),
            "lookup by typed ID"
        );

        System.out.println(draft);
        System.out.println(approved);
        System.out.println("All domain type checks passed");
    }
}
~~~

### Reading the case study

`OrderId`, `CustomerId`, and `ProductId`:

- Are **value objects serving as typed identity values**.
- Define dedicated formats and canonicalization.
- Compare by value, not object memory address.

`Money` and `OrderLine`:

- Are **value objects describing amounts/items**.
- Enforce invariants and provide transformations producing new values.
- Carry no independent lifecycle identity of their own.

`OrderSnapshot`:

- Is a **value snapshot** describing the state of an **Order entity**.
- Compares `record.equals` across **full state**.
- Compares `sameEntityAs` by **`OrderId`**.
- Advances state via **new snapshots preserving the existing ID** and incrementing revision.

`Map<OrderId,OrderSnapshot>`:

- Holds **one current snapshot per ID** in the demo.
- **Is not a production repository**; it provides no atomic updates, auth, transactions, persistence, or concurrency control.

## 33. Results and Limitations of the Case Study

Given:

~~~text
Order ORD-0042 / Customer CUS-007

Snapshot v0: DRAFT
  SKU-A: 250 × 2 = 500 VND

Snapshot v1: DRAFT
  SKU-A: 250 × 2 = 500 VND
  SKU-B: 100 × 1 = 100 VND

Snapshot v2: APPROVED
  subtotal = 600 VND
~~~

Both versions share `OrderId` while differing in `revision`, `lines`, or `status`, so:

~~~java
draft.sameEntityAs(approved) // true
draft.equals(approved)       // false
~~~

**Currency note:** `VND` here is modeled with integer `minorUnits`. In real payment systems, currencies have distinct decimal rules, rounding, and conversion; this exercise performs no FX conversion and makes no automatic scale assumptions.

**Purity note:** `append`/`approve` have no side effects on the source object. Yet persisting a new version in a real system still requires repository I/O, version checks, and contractual error handling.

## 34. Why Is a Typed ID a Value, Not a "Mini Entity"?

~~~java
OrderId id1 = new OrderId("ORD-0042");
OrderId id2 = new OrderId("ORD-0042");

assert id1.equals(id2);
~~~

Equality between two ID objects **does not** turn them into two entities. Nor does order state live inside `OrderId`; it only holds a key for looking up and correlating the entity.

~~~text
OrderId("ORD-0042") ---> identifies ---> Order entity
                                              |
                           +------------------+------------------+
                           |                  |                  |
                      snapshot v0        snapshot v1         snapshot v2
~~~

**Never pack entity attributes into the ID object**, such as totals or status. IDs should stay stable; entity state belongs in snapshots or entity structures.

## 35. What Makes Equality Consistent Over Time?

For an immutable VO:

~~~java
Money first = new Money(100L, Currency.VND);
Money second = new Money(100L, Currency.VND);
~~~

We expect:

\[
first.equals(second)=true
\]

and compatible hash codes:

\[
first.equals(second)\Rightarrow
first.hashCode()=second.hashCode().
\]

`record` derives `equals`/`hashCode` from its components. When a component is mutable, equality and hash codes can **drift over time**:

~~~java
record BadKey(List<String> tags) {}

List<String> source = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(source);

Map<BadKey, Integer> index = new HashMap<>();
index.put(key, 1);
source.add("B");

// index.get(key) may now fail to locate the stored entry.
~~~

**Conclusion:** value objects used as keys must have **stable equality/hash components**, especially when stored in caches or maps.

## 36. Floating-Point Equality Has Subtle Edge Cases

`double` is a primitive, yet does not match idealized mathematical real numbers:

~~~java
double x = 0.1 + 0.2;
double y = 0.3;

System.out.println(x == y); // false, due to binary rounding.
~~~

With `NaN`:

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false.
~~~

Java specifies record equality for `double` components consistently with floating-point wrapper comparisons (`Double.equals`); **never assume** `double`-backed record equality matches `==` across every edge value such as `NaN` and signed zero.

When modeling **measured quantities**:

- Define precision and tolerance per domain.
- Distinguish hash-safe `equals` from tolerance-based `approximatelyEqual`.
- When **exact arithmetic** is required, use integer minor units or appropriate decimal representations.

**Never override `equals` using an epsilon tolerance:** "approximately equal" is not transitive and breaks hash collections and equivalence contracts.

## 37. Never Equate Identity with Descriptive Attributes

Two customers:

~~~java
record CustomerSnapshot(
    CustomerId id,
    String displayName
) {}

CustomerSnapshot a = new CustomerSnapshot(
    new CustomerId("CUS-007"),
    "Nguyễn An"
);
CustomerSnapshot b = new CustomerSnapshot(
    new CustomerId("CUS-008"),
    "Nguyễn An"
);
~~~

~~~java
System.out.println(
    a.displayName().equals(b.displayName())
); // true

System.out.println(a.id().equals(b.id())); // false
~~~

**Matching names do not prove identical identity**. Conversely, when a customer updates their display name, their ID remains stable if the system preserves identity across edits.

Attributes like email, phone number, address, or display codes **may act as identifiers in specific domains** when explicitly governed as natural keys, but never become identity merely because they appear unique in a sample dataset.

## 38. Entity Identity and Change History

In an auditable system:

~~~text
OrderId = ORD-0042

Revision 0: CREATED
Revision 1: LINE_ADDED
Revision 2: APPROVED
~~~

**There are two distinct questions:**

- "Is this the same order?" → `OrderId`.
- "Is this the same snapshot?" → `OrderId` + `revision` + state per contract.

If caching by ID:

~~~text
cache[OrderId] = latest snapshot
~~~

then updates must invalidate or replace the entry. If caching historical versions:

~~~text
history[(OrderId, Revision)] = snapshot
~~~

both ID and revision must form the scoped key. That is why **typed ID + typed version** clarify caching and event processing.

## 39. Functional Architecture: Functional Core and Imperative Shell

In a functional architecture:

~~~text
HTTP/DB input
    |
    v
parse & validate at boundary
    |
    v
typed commands / value objects
    |
    v
pure domain transformation
    |
    v
new OrderSnapshot + domain decision
    |
    v
repository transaction / side effects
~~~

Steps inside the **functional core**:

- Enforcing value-object invariants.
- Computing `Money.plus`, `Money.times`.
- `OrderSnapshot.append`, `approve` on stable inputs.
- Comparing IDs or snapshots per contract.

Steps inside the **imperative shell**:

- Allocating unique IDs when uniqueness guarantees are needed.
- Reading/writing repositories.
- Checking access permissions.
- Transactions, retries, optimistic locking, event publishing.
- Reading clocks and building request-scoped context.

**You can keep the core pure while still working with entity identity.** Identity enters the core as typed values; the shell manages entity persistence and external consistency.

## 40. No Need to Pack Everything Inside Mutable Entities

Mutation-heavy designs:

~~~java
// Anti-pattern illustration:
// order.setStatus(APPROVED);
// order.getLines().add(line);
// repository.save(order);
~~~

When the same object reference is shared across layers, in-place mutation alters prior computations unexpectedly.

With immutable snapshots:

~~~java
OrderSnapshot next = current.append(line);
~~~

`current` stays at the old version while `next` captures the new one. This helps with:

- Before/after value testing.
- Auditing and event generation.
- Safe concurrent reads.
- Pure function composition.
- Avoiding getters that leak mutable internal state.

**Caveat:** copying large nested structures on every edit can cost memory and CPU. For large graphs or deep updates, consider persistent data structures or carefully encapsulated local builders while preserving immutable boundaries.

## 41. Parsing Primitives at the Boundary Is Not Domain Validation

~~~java
long raw = Long.parseLong("1200");
~~~

This only verifies that the string parses as a `long`. It **does not prove**:

- Whether the number is in cents or VND.
- Whether it fits business thresholds.
- Whether the currency is valid.
- Which customer owns the record.
- Whether the caller is authorized to use the value.

When parsing an ID:

~~~java
String rawId = " ord-0042 ";
OrderId id = new OrderId(rawId);
~~~

`OrderId`'s constructor validates format and canonicalizes per chosen rules. Yet `new OrderId(...)` **does not prove the order exists in the repository**. Always distinguish:

\[
\text{parse} \ne \text{validate domain rule} \ne \text{lookup existence}.
\]

Many design flaws happen when one `validate` helper tries to do all three, smuggling database I/O into a VO constructor that ought to stay pure and easy to reason about.

## 42. Parsing and `Result`: Invalid Input Is Data You Can Model

Suppose an API only needs to know whether a string forms a valid `OrderId`:

~~~java
static java.util.Optional<OrderId> tryOrderId(String raw) {
    if (raw == null) {
        return java.util.Optional.empty();
    }
    try {
        return java.util.Optional.of(new OrderId(raw));
    } catch (IllegalArgumentException invalid) {
        return java.util.Optional.empty();
    }
}
~~~

`Optional<OrderId>` models "valid formatted ID or absent". However, it drops **why** the input failed.

If the API reports errors to callers, introduce an **algebraic data type**:

~~~java
sealed interface ParseOrderIdResult
    permits ValidOrderId, InvalidOrderId {}

record ValidOrderId(OrderId id)
    implements ParseOrderIdResult {}

record InvalidOrderId(String code, String message)
    implements ParseOrderIdResult {}
~~~

Then a parser returns:

~~~java
static ParseOrderIdResult parseOrderId(String raw) {
    if (raw == null || raw.isBlank()) {
        return new InvalidOrderId(
            "MISSING_ID", "Order ID is blank"
        );
    }
    try {
        return new ValidOrderId(new OrderId(raw));
    } catch (IllegalArgumentException ex) {
        return new InvalidOrderId(
            "INVALID_FORMAT", "Order ID has invalid format"
        );
    }
}
~~~

**This turns a two-outcome parse result into data** (success or failure), avoiding exceptions as routine control flow for expected validation errors.

### Boundary between typed errors and violated preconditions

- VO constructors can **throw exceptions** when callers violate internal contracts or pass unchecked inputs.
- Boundary parsers can convert bad input into tagged **`Result`/`ValidationError` values**.
- Repositories can return `NotFound`, `Forbidden`, `Conflict`, etc. per policy.

**Never place network calls inside `OrderId`'s constructor** to "verify the ID exists": doing so ties a value object to I/O, complicates tests, and breaks pure value construction.

## 43. `null`, `Optional`, and Uncreated States

Primitives cannot be null:

~~~java
long count = 0L;
~~~

References can be null:

~~~java
OrderId orderId = null;
~~~

Yet `null` fails to distinguish:

- ID not yet assigned.
- User omitted the field.
- Malformed input.
- Deleted record.
- Caller forgot to set the field.

Instead of an implicit `OrderId?`, you can:

1. Split `NewOrderDraft` and `SavedOrder`.
2. Return `Optional<OrderId>` when absence is a normal outcome.
3. Return `Result<OrderId,Error>` when failure reasons matter.
4. Use an `enum` or `sealed` hierarchy when multiple mutually exclusive states exist.

**Avoid sentinels:** `id=-1`, `id=""`, or `UUID(0,0)` can travel far through the system and be mistaken for real IDs. Types/states should represent "no ID yet" explicitly.

## 44. When to Choose `enum` and `sealed interface` Over `String`?

Anti-pattern:

~~~java
record OrderSnapshot(String status) {}

// "APPROVED", "Approve", "aprove" all compile.
~~~

When statuses are finite:

~~~java
enum OrderStatus {
    DRAFT,
    APPROVED,
    SHIPPED,
    CANCELLED
}
~~~

When **states carry distinct per-branch data**, use a `sealed interface`:

~~~java
sealed interface PaymentState
    permits Pending, Settled, Failed {}

record Pending() implements PaymentState {}
record Settled(String transactionId) implements PaymentState {}
record Failed(String reason) implements PaymentState {}
~~~

These types:

- Eliminate arbitrary typo strings.
- Isolate fields belonging only to specific states.
- Help compilers and reviewers check branch handling over a closed set of cases.

**Do not confuse them:** `OrderStatus` is a **state value**, not `OrderId`. Status changes during an entity's lifecycle; identity stays constant per domain rules.

## 45. Typed IDs Inside APIs vs. Wire Representations at I/O

HTTP, JSON, and databases usually store IDs as strings or UUIDs:

~~~json
{
  "orderId": "ORD-0042",
  "customerId": "CUS-007",
  "totalMinorUnits": 600,
  "currency": "VND"
}
~~~

This payload uses **external wire types**; inside the boundary:

~~~java
record OrderDto(
    String orderId,
    String customerId,
    long totalMinorUnits,
    String currency
) {}
~~~

and:

~~~java
record OrderView(
    OrderId orderId,
    CustomerId customerId,
    Money total
) {}
~~~

A boundary adapter must:

1. Parse `String -> OrderId`, `String -> CustomerId`.
2. Parse `String currency -> Currency` and determine minor units.
3. Validate monetary bounds.
4. Translate parse failures into appropriate responses.
5. Format outputs cleanly on serialization without leaking sensitive data.

**Do not blindly pass internal domain records straight into public JSON serializers.** DTOs stabilize wire contracts while domain models evolve independently.

## 46. Changing ID Formats Requires a Migration Plan

Suppose legacy records used:

~~~text
OrderId = "42"
~~~

while the new system requires:

~~~text
OrderId = "ORD-0042"
~~~

You cannot simply tighten a regex in the constructor and assume historical data keeps working. Evaluate:

- What formats exist in legacy records?
- Do external links, emails, or API clients still hold old IDs?
- Can old/new mappings collide?
- How should imports map aliases to canonical IDs?
- Do foreign keys across records rely on legacy values?
- Must both formats be accepted during a transition period?

A model can distinguish:

~~~java
record LegacyOrderKey(String value) {}
record OrderId(String canonicalValue) {}
~~~

paired with a **managed mapping at the boundary/repository**, rather than forcing every domain method to guess formats.

**Typed IDs do not solve data migration automatically**, yet clearly separate where translation occurs from where canonical IDs are required.

## 47. Generic Typed IDs: Convenient, Yet Do Not Hide Runtime Semantics

Some codebases define a generic wrapper:

~~~java
record Id<T>(String value) {}

final class OrderTag {}
final class CustomerTag {}

Id<OrderTag> orderId = new Id<>("42");
Id<CustomerTag> customerId = new Id<>("42");
~~~

Under static type checking, `Id<OrderTag>` and `Id<CustomerTag>` are distinct at typed call sites.

Watch out for caveats:

- **Type erasure** strips the generic type argument at runtime.
- `record Id<T>` cannot automatically enforce per-entity regexes or invariants.
- Identical `value` strings cause `equals` to consider wrappers **equal at runtime**, because `record` `equals` cannot compare erased type arguments.
- `OrderTag` is merely a phantom marker, not real `Order` identity.

When runtime equality, serialization, validation, and namespace separation matter, dedicated records like `OrderId` and `CustomerId` are usually **safer and clearer**.

### Beware `equals` on `Id<T>`

~~~java
Id<OrderTag> a = new Id<>("42");
Id<CustomerTag> b = new Id<>("42");

System.out.println(a.equals(b)); // true under record value equality at runtime.
~~~

Saying "the compiler blocks mixing IDs" **does not mean** generic wrappers provide **runtime cross-type identity separation**. If you need both, include an entity kind/scope field in the value or use distinct record classes.

## 48. Domain IDs and Data Security

Consider an endpoint:

~~~text
GET /orders/ORD-0042
~~~

Never assume a caller who knows an order ID has permission to access that order. Order IDs are **identifiers**, not **bearer credentials**.

Separate checks:

1. **Format:** does the string parse as a valid `OrderId`?
2. **Existence:** does that order exist in the repository?
3. **Scope:** does the ID belong to the caller's tenant/namespace?
4. **Permission:** is the authenticated principal authorized to read or modify it?
5. **Version:** does the update match the current revision?

A secure API enforces each layer per its threat model and policy. Unpredictable UUIDs slow down casual enumeration, yet **never replace authorization checks**.

## 49. Choosing Between Primitives and VOs by Cost/Benefit Ratio

Not every integer warrants a record:

~~~java
for (int i = 0; i < 10; i++) {
    // i is a local loop index; int is plenty clear.
}
~~~

By contrast:

~~~java
static Money calculateCharge(
    CustomerId customer,
    OrderId order,
    Money amount
) {
    // Signature communicates domain roles clearly.
    return amount;
}
~~~

Strong candidates for VOs / typed IDs:

- Multiple parameters sharing the same primitive/String type that could be swapped.
- Values carrying invariants validated in multiple places.
- Units, currencies, or timezones that must not be mixed.
- Equality and canonicalization rules needing consistency.
- Widely shared public or internal APIs.
- Map keys or identifiers flowing across modules.

Cases where primitives remain sensible:

- Short, obvious local variables.
- Loop counters and array indices.
- Hot loops performing simple arithmetic where profiling proves wrappers hurt performance.
- Internal modules with typed public boundaries using primitives carefully inside.

**Avoid extremes:** "everything is a primitive" invites domain bugs; "every temporary value is a record" adds boilerplate and overhead without clarity.

## 50. Performance, Boxing, and Memory Layout

Java 17 distinguishes primitives from wrapper objects:

~~~java
long[] primitiveValues = new long[1_000_000];
List<Long> boxedValues = new ArrayList<>();
~~~

A `long[]` stores primitive elements directly in the array layout. `List<Long>` holds references to boxed wrapper objects, potentially increasing memory footprint and indirection depending on workload.

A `record Money(long,Currency)` is also a **reference object** in Java 17, not a zero-cost value primitive; when creating millions of instances, measure allocation/GC overhead. **Do not mistake a domain value object for a VM-level unboxed primitive.**

Metrics worth measuring:

- Batch throughput.
- Allocation rate and retained heap.
- GC pause times.
- Boxing/unboxing and method-dispatch overhead.
- JIT inlining and cache locality.

**Safe optimization:** keep typed values at **API boundaries** to protect semantics; when profiling reveals a genuine bottleneck, optimize internal representations without altering public domain contracts.

## 51. Organizing Values and Identity in Overall Design

Quick taxonomy:

~~~text
Value:
  Money(100,VND)
  DateRange(2026-01-01,2026-01-31)
  Temperature(20,C)

Domain ID (often also a value object):
  CustomerId("CUS-007")
  OrderId("ORD-0042")
  TenantOrderKey(TenantId,OrderId)

Entity snapshots:
  CustomerSnapshot(CustomerId,name,email,revision)
  OrderSnapshot(OrderId,lines,status,revision)
~~~

**Observations:**

- Value objects equate **state with value meaning**.
- Domain IDs hold **values used to pinpoint an entity**.
- Entity snapshots are **immutable values capturing the state** of an identified entity.
- Repositories/transactions remain responsible for existence, tenant scoping, and current revision.

Keeping roles distinct lets you compose pure value functions without losing sight of identity constraints at system boundaries.

## 52. Testing Value Equality and Typed IDs

Add to `DomainTypesLab`:

~~~java
static void testTypedIdentity() {
    OrderId a = new OrderId("ord-0042");
    OrderId b = new OrderId(" ORD-0042 ");

    assertEqual(a, b, "canonicalized OrderId values");
    assertEqual(a.hashCode(), b.hashCode(), "hash contract");

    CustomerId customer = new CustomerId("CUS-007");
    assertEqual(false,
        a.equals(customer),
        "different domain ID types");

    Map<OrderId, String> cache = new HashMap<>();
    cache.put(a, "order");
    assertEqual("order", cache.get(b), "typed ID map lookup");
}
~~~

This verifies:

- Differently formatted valid `OrderId` inputs **canonicalize to equal values**.
- Equal objects produce equal `hashCode`s.
- `OrderId` and `CustomerId` do not compare equal.
- Immutable typed IDs behave reliably as map keys.

**Limitation:** `OrderId` enforces a prefix in this exercise. Type separation relies on **distinct record classes**, not an assumption that matching UUIDs across two unrelated systems refer to the same entity.

## 53. Testing Invariants: Invalid Inputs Must Be Rejected

Inside `DomainTypesLab`:

~~~java
static void expectIllegalArgument(
    Runnable action,
    String context
) {
    try {
        action.run();
    } catch (IllegalArgumentException expected) {
        return;
    }
    throw new AssertionError(
        "Expected IllegalArgumentException: " + context
    );
}

static void testInvalidInputs() {
    expectIllegalArgument(
        () -> new OrderId("NOT-AN-ORDER"),
        "invalid OrderId"
    );

    expectIllegalArgument(
        () -> new Money(-1L, Currency.VND),
        "negative price"
    );

    expectIllegalArgument(
        () -> new OrderLine(
            new ProductId("SKU-A"),
            new Money(100L, Currency.VND),
            0
        ),
        "zero quantity"
    );

    expectIllegalArgument(
        () -> new OrderSnapshot(
            new OrderId("ORD-0042"),
            new CustomerId("CUS-007"),
            List.of(),
            OrderStatus.APPROVED,
            0L
        ),
        "empty approved order"
    );
}
~~~

`Objects.requireNonNull` normally throws `NullPointerException` rather than `IllegalArgumentException`, so null-rejection tests must **assert the exact expected exception contract** instead of reusing the helper above for everything.

~~~java
static void testNullId() {
    try {
        new OrderId(null);
        throw new AssertionError("null ID accepted");
    } catch (NullPointerException expected) {
        // Constructor rejected null.
    }
}
~~~

In real projects, JUnit `assertThrows` expresses these checks concisely and lets you inspect messages or error codes.

## 54. Testing `Money` Against Algebraic Value Laws

With matching currencies and no overflow:

\[
(a+b)+c=a+(b+c)
\]

\[
a+0=a=0+a.
\]

The example uses `Math.addExact`, so there is **no silent overflow**. For non-negative amounts whose sums remain within `long` bounds:

~~~java
static void testMoneyLaws() {
    Money a = new Money(100L, Currency.VND);
    Money b = new Money(200L, Currency.VND);
    Money c = new Money(300L, Currency.VND);
    Money zero = new Money(0L, Currency.VND);

    assertEqual(a, a.plus(zero), "right identity");
    assertEqual(a, zero.plus(a), "left identity");

    assertEqual(
        a.plus(b).plus(c),
        a.plus(b.plus(c)),
        "associativity within valid long range"
    );

    assertEqual(
        a.times(3),
        a.plus(a).plus(a),
        "multiplication by 3"
    );
}
~~~

Testing currency mismatch:

~~~java
static void testCurrencyMismatch() {
    Money vnd = new Money(100L, Currency.VND);
    Money usd = new Money(100L, Currency.USD);

    expectIllegalArgument(
        () -> vnd.plus(usd),
        "cross-currency sum"
    );
}
~~~

**Do not misinterpret:** "equal `minorUnits` implies equal `Money`". Currency is part of the value; `Money(100,VND)` differs from `Money(100,USD)`.

## 55. Testing Identity Across Revisions

~~~java
static void testSnapshotIdentity() {
    OrderId id = new OrderId("ORD-0042");
    CustomerId customer = new CustomerId("CUS-007");
    OrderLine line = new OrderLine(
        new ProductId("SKU-A"),
        new Money(100L, Currency.VND),
        1
    );

    OrderSnapshot before = new OrderSnapshot(
        id, customer, List.of(line), OrderStatus.DRAFT, 0L
    );
    OrderSnapshot after = before.approve();

    assertEqual(true,
        before.sameEntityAs(after),
        "same entity");
    assertEqual(false,
        before.equals(after),
        "different snapshot state");
    assertEqual(0L, before.revision(), "original version");
    assertEqual(1L, after.revision(), "next version");
    assertEqual(OrderStatus.DRAFT,
        before.status(), "original unchanged");
    assertEqual(OrderStatus.APPROVED,
        after.status(), "approved state");
}
~~~

This explicitly verifies:

~~~text
Same OrderId
  != same object instance
  != same state
  != same revision
~~~

`before.equals(after)` returning `false` does not mean "two different orders". Matching IDs returning `true` does **not mean two revisions share identical contents**.

## 56. Testing Defensive Copying on Snapshots

~~~java
static void testLineIsolation() {
    OrderLine line = new OrderLine(
        new ProductId("SKU-A"),
        new Money(100L, Currency.VND),
        1
    );
    List<OrderLine> source = new ArrayList<>();
    source.add(line);

    OrderSnapshot snapshot = new OrderSnapshot(
        new OrderId("ORD-0042"),
        new CustomerId("CUS-007"),
        source,
        OrderStatus.DRAFT,
        0L
    );

    source.clear();

    assertEqual(1, snapshot.lines().size(),
        "source mutation must not leak");

    try {
        snapshot.lines().clear();
        throw new AssertionError("list was mutable");
    } catch (UnsupportedOperationException expected) {
        // Cannot mutate through accessor.
    }
}
~~~

In this example, `OrderLine`, `Money`, and typed IDs have no mutable children, so copying the list spine preserves snapshot immutability per contract. If `OrderLine` held `StringBuilder`, `byte[]`, or mutable DTOs, **deeper snapshotting** beyond `List.copyOf` would be required.

## 57. Property-Based Testing: Generating Clear Value Domains

Property testing fits well because VOs and typed IDs obey concise, stable laws:

~~~text
For every valid OrderId raw input:
  parse(normalize(raw)) == parse(raw)

For every valid Money a, b of same currency:
  a.plus(b) uses same currency
  a.plus(zero) == a
  sum is exact or explicitly fails on overflow

For every valid OrderSnapshot s:
  s.approve() (when allowed) keeps s.id
  s.approve() does not mutate s
  next.revision == s.revision + 1

For every CustomerId c and OrderId o:
  methods requiring one domain ID cannot receive the other
  in statically typed Java code
~~~

**Key generator considerations:**

- Generate both regex-valid and intentionally malformed IDs.
- Generate duplicates differing only before canonicalization.
- Include boundary `minorUnits`: `0`, `1`, and `Long.MAX_VALUE`.
- Pair mismatched currencies to verify addition rejection.
- Include revisions `0` and `Long.MAX_VALUE` to test overflow protection.
- Generate empty lists, singletons, and multi-line orders.

For properties involving `Math.addExact`, **bound the domain** or state "returns the exact sum **or fails explicitly on overflow**". Never write a property claiming every `long` pair adds without overflow.

### Runtime checks vs. compile-time guarantees

Consider:

~~~java
static String showOrder(OrderId id) {
    return id.value();
}

// showOrder(new CustomerId("CUS-007")); // compiler error.
~~~

Runtime tests cannot "run invalid code expecting it to return false when it won't compile". That is a **static type guarantee**; you can use compile-fail test harnesses if supported, or rely on the compiler and API review. In this lesson, we present examples and contracts without claiming a compiler/build run.

## 58. Questions Not to Muddle in a Single Comparison Helper

Given:

~~~text
OrderSnapshot a = <valid snapshot A>
OrderSnapshot b = <valid snapshot B>
~~~

Choose comparisons according to meaning:

| Question | Meaningful comparison |
|---|---|
| Same Java object reference? | `a == b` |
| Equal snapshot states? | `a.equals(b)` per designed value structure |
| Same order entity? | `a.id().equals(b.id())` within scope |
| Same entity revision? | Both `a.id()` and `a.revision()` equal |
| Same monetary amount and currency? | `money1.equals(money2)` |
| Equivalent across different currencies? | Requires explicit **FX conversion rules and rate timestamp** |
| Valid ID string format? | `OrderId` constructor/parser |
| Entity actually exists? | Boundary repository lookup |
| Caller allowed to modify entity? | Authorization policy with proper context |

Avoid creating one vague `areSame` helper for all of these. Explicit names like `sameEntityAs`, `equals`, `equivalentInCurrency`, and `canUpdate` keep responsibilities clear.

## 59. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Every primitive carries clear business semantics." | `long` alone does not say money, duration, or ID. |
| "`Integer` and `int` behave identically." | Wrappers introduce `null`, boxing, and object semantics. |
| "`==` always compares values." | On reference types, `==` tests object identity. |
| "`String` is a primitive." | `String` is an immutable class, not one of the 8 primitive types. |
| "Every `record` is automatically a deeply immutable VO." | Record fields are `final`, yet child references can be mutable. |
| "Same numeric amount means equal `Money`." | Currency and unit scale are integral parts of the value. |
| "Using `double` for `Money` is mathematically exact." | Binary floating point introduces representation/rounding errors. |
| "Every VO needs a database primary key." | VOs are defined by value equality, not independent entity identity. |
| "A domain ID cannot be a VO." | A typed ID is typically a VO representing the identifier itself. |
| "Two entities with the same name are the same entity." | Display names are rarely stable identity. |
| "Same ID implies identical state everywhere." | An entity's state and revision evolve over time. |
| "`record.equals` tests 'same entity'." | Snapshot records compare full state across all components. |
| "ID constructors guarantee uniqueness." | Uniqueness comes from allocation and repository/DB constraints. |
| "Having a UUID grants access permission." | Identifiers are not authorization credentials. |
| "Well-formatted ID proves existence." | Lookup and scope validation are still needed. |
| "ID 42 in two tenants refers to the same record." | Identity may be scoped within a tenant. |
| "Revision is the same as `OrderId`." | Revision only identifies a version alongside entity identity. |
| "Immutable snapshots stop lost updates alone." | Concurrent writes still require transactions/CAS/version checks. |
| "Generic `Id<T>` isolates types at runtime." | Type erasure omits type tags from default runtime equality. |
| "`Optional.empty` explains why data is missing." | Absence carries no error code or cause. |
| "Every tiny value needs a `record`." | Introduce domain types where invariants or mix-up risk pay off. |
| "VOs have zero runtime cost." | Java 17 records remain reference objects; benchmark hot paths. |

## 60. Practice Exercises

**Exercise 1 — Type classification.** In Java, among `int`, `long`, `double`, `boolean`, `String`, `Integer`, and `Money`, which are true primitives? Why is `String` excluded?

**Exercise 2 — Boxing.** Given `Integer count = null; int n = count;`, what happens at runtime? How does that differ from `int n = 0;`?

**Exercise 3 — Comparisons.** Given two distinct `new String("A")` instances, predict `a == b` and `a.equals(b)`. When should `==` be used on references?

**Exercise 4 — Primitive obsession.** What semantic risks lurk in `send(String customerId,String orderId,long amount)`? Rewrite the signature with domain types.

**Exercise 5 — Value objects.** List at least four desirable traits of a VO and give an example VO that needs no entity ID.

**Exercise 6 — Shallow records.** Why is `record Basket(List<String> items){}` unsafe when callers retain the source `ArrayList`? Write an appropriate compact constructor.

**Exercise 7 — Nested mutation.** If `List.copyOf` wraps mutable `StringBuilder`s, can observed contents still mutate? How do you freeze them?

**Exercise 8 — Money equality.** Compare `Money(100,VND)` with `Money(100,USD)`. Why is equal integer storage insufficient for equal monetary value?

**Exercise 9 — Adding money.** Why must `Money.plus` check currency matching and overflow? What should happen on `Long.MAX_VALUE + 1`?

**Exercise 10 — `BigDecimal`.** Explain the difference between `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` and `compareTo`. Why does this matter when used as a map key?

**Exercise 11 — Units.** Given `long distance=500` and `long duration=1000`, design two records so callers cannot mix them up in a method call.

**Exercise 12 — IDs as VOs.** Why can `OrderId("ORD-0042")` be a VO even though it identifies an `Order` entity? What separates **ID value** from **entity state**?

**Exercise 13 — Typed IDs.** Write `record CustomerId(String value)` and `record OrderId(String value)` with basic validation. Explain which mistake the compiler now blocks compared to `String`.

**Exercise 14 — Canonicalization.** Why do `new OrderId(" ord-0042 ")` and `new OrderId("ORD-0042")` compare equal in the lab? When would auto-uppercasing an ID be wrong?

**Exercise 15 — Uniqueness.** Creating two `new OrderId("ORD-0042")` instances with the same string—does that create two independent `Order` entities or violate uniqueness?

**Exercise 16 — Natural vs. surrogate keys.** An app uses email as its customer identifier. If users can change emails, what breaks? Propose a better identity.

**Exercise 17 — Tenant scoping.** Two tenants both have order number 42. Why is `OrderId(42)` insufficient globally? Design `OrderKey(TenantId,OrderId)`.

**Exercise 18 — UUIDs.** State two benefits and two trade-offs of UUID domain IDs. Why don't UUIDs replace unique constraints or authorization?

**Exercise 19 — Lifecycles.** If the DB assigns IDs only upon insert, should unsaved drafts use `OrderId(-1)`? Propose a cleaner typed model.

**Exercise 20 — Snapshot equality.** Two `OrderSnapshot`s share an ID; one is `DRAFT` at revision 1, the other `APPROVED` at revision 2. What do `record.equals` and ID comparison return?

**Exercise 21 — Equal attributes, distinct entities.** Two customers share `displayName` yet have different `CustomerId`s. Should they be treated as one entity or two? Why?

**Exercise 22 — Versioning.** Distinguish `OrderId`, `Revision`, and `OrderVersion(OrderId,Revision)`. Which identifies an entity, and which identifies a version?

**Exercise 23 — Lost updates.** Two writers read revision 4 and both attempt writing revision 5. Does snapshot immutability prevent lost updates alone? What check must the repository perform?

**Exercise 24 — Map keys.** What goes wrong if a record holding a mutable `List<String>` serves as a `HashMap` key and the list changes? How do you fix it?

**Exercise 25 — Idempotency.** When a client retries order creation with key `K`, why shouldn't `IdempotencyKey` simply equal `OrderId`? What must the system store?

**Exercise 26 — Parsing vs. existence.** Why does `new OrderId("ORD-0042")` succeeding not prove the order exists? Where should existence be verified?

**Exercise 27 — Parse errors.** For empty or regex-invalid `OrderId` inputs, when should you return `Optional<OrderId>` vs. `Result<OrderId,ParseError>`?

**Exercise 28 — Nulls.** A method accepts `OrderId` and gets `null`. Is replacing sentinel `""` with `Optional<OrderId>` enough everywhere? When are two stage-specific types cleaner?

**Exercise 29 — Enums.** What benefits come from replacing `String status` with `OrderStatus`? Is a status enum an order's domain identity?

**Exercise 30 — DTO boundaries.** Why does HTTP JSON carrying `"orderId": "ORD-0042"` not mean the core should accept raw `String`s? Sketch the boundary conversion flow.

**Exercise 31 — Migration.** Moving from `"42"` to `"ORD-0042"`, list at least four issues to resolve before tightening the constructor regex.

**Exercise 32 — Generic `Id<T>`.** With `record Id<T>(String value){}`, why can `Id<OrderTag>("42")` and `Id<CustomerTag>("42")` still be `equals` at runtime? How does type erasure factor in?

**Exercise 33 — Security.** A user holds a properly formatted `OrderId`. Which checks must run before letting them view or edit the order?

**Exercise 34 — Values and purity.** Why is `OrderSnapshot.approve()` returning a new snapshot easier to reason about than mutating shared state? Does it save to the DB automatically?

**Exercise 35 — Case study.** With SKU-A at price 250 qty 2 and SKU-B at price 100 qty 1, what is the `Money` total? After `append` and `approve`, what remains unchanged and what changes?

**Exercise 36 — Choosing granularity.** A loop uses `int i`, while a billing API takes `long amount` and `String currency`. Where should VOs be introduced? Explain benefits and costs.

### Suggested answers

1. `int`, `long`, `double`, and `boolean` are primitives; `String`, `Integer`, and `Money` are reference types. `String` is a class despite common built-in syntax support.
2. Unboxing `null` throws `NullPointerException`. Primitive `int` always holds a numeric `int` value, never `null`.
3. `a == b` is `false` (two distinct objects); `a.equals(b)` is `true` (equal contents). Use `==` on references when testing **exact instance identity**.
4. Risk swapping IDs, misinterpreting currency/units, negative values, or overflow. Refactor to `charge(CustomerId,OrderId,Money)` with validation.
5. Value equality, immutability, enforced invariants, transformations creating new values. Examples: `Money(100,VND)` or `DateRange(start,end)`.
6. The record stores the caller's mutable reference. Add `Basket { items = List.copyOf(items); }`; since `String` is immutable, the observed value stays stable.
7. Yes, callers still mutate `StringBuilder` via aliases. Convert items to immutable `String`s on copy from a stable source before freezing the list.
8. Unequal because currencies differ. Money values require units alongside raw integers.
9. Prevents currency-free addition bugs and silent wrap-around. `Math.addExact` throws `ArithmeticException`; switch to `BigInteger` if exceeding `long` bounds is valid.
10. `equals` is false due to different scale; `compareTo == 0` because numeric values match. VOs used as hash keys need consistent representation equality.
11. E.g. `record DistanceMeters(long value){}` and `record DurationMillis(long value){}`; typed parameters stop callers from swapping arguments.
12. The ID object is compared by identifier value, making it a VO. The entity's mutable/versioned state evolves independently while preserving that ID.
13. Define two distinct records with constructors/regexes. The compiler rejects passing `CustomerId` to a method expecting `OrderId`.
14. The constructor normalizes via `strip` and uppercase per exercise contract. Auto-lowercasing/uppercasing breaks case-sensitive or Unicode-sensitive external IDs.
15. It creates two VO instances denoting the same ID value, not two separate entities. Uniqueness is guarded at allocation/repository level.
16. Changing emails breaks references and history. Use a stable `CustomerId`; keep email as a mutable attribute with its own uniqueness rule.
17. Order IDs are scoped per tenant; wrap in `OrderKey(TenantId,OrderId)` when global uniqueness across tenants is required.
18. UUIDs allow pre-DB generation with negligible collisions; trade-offs include size/readability and no security guarantees. Storage unique constraints prevent duplicates; auth verifies principals.
19. Avoid misleading sentinels. Use `NewOrderDraft` vs. `SavedOrder(OrderId,...)` or explicit tagged state models.
20. `record.equals` is `false` (different status/revision), while `id().equals(...)` is `true` within the same scope.
21. Two separate entities; display names are not inherently unique identities.
22. `OrderId` identifies the Order, `Revision` numbers a version within context, and `OrderVersion` pairs both to identify a concrete snapshot version.
23. No. The repository must execute atomic compare-and-set/optimistic locking such as `where id=? and revision=4` inside a transaction.
24. Hash codes and equality change mid-map, breaking lookups. Snapshot elements into immutable structures before using them as keys.
25. The key identifies a request/retry intent; `OrderId` identifies the resulting entity. Store scope, TTL, mapped outcome, conflict rules for mismatched payloads, and use transactions against races.
26. Constructors only check format/invariants. Lookup happens in the repository/shell alongside tenant scope and authorization.
27. Use `Optional` if only absence matters; use `Result` when callers need to distinguish `MISSING_ID`, `INVALID_FORMAT`, etc.
28. `Optional` expresses presence/absence without detailed causes. `NewOrderDraft`/`SavedOrder` prevent passing an unallocated ID altogether.
29. Enums constrain values and eliminate typos; status is an evolving entity attribute, not its identity.
30. JSON/DTO accepts raw `String`, boundary adapters parse/validate into `OrderId`, the core operates on typed IDs, and repositories enforce scope and access policy.
31. Legacy record formats, saved external links/clients, alias maps, collision checks, dual-read transition period, backfill transactions.
32. Type arguments erase at runtime; generated `record` `equals` checks `value` on the raw class regardless of `OrderTag`/`CustomerTag`. Use separate record classes or explicit runtime tags if needed.
33. Format parsing, existence lookup, tenant scope, authentication/authorization, revision/preconditions, and transactional updates; knowing an ID grants no permissions.
34. Prior snapshots stay intact for tests/audits while new snapshots represent transitioned state. DB writes remain separate shell side effects.
35. `250×2+100×1=600` minor units VND. `OrderId` and `CustomerId` stay unchanged; lines/status/revision evolve in new snapshots without mutating originals.
36. Loop index `int i` needs no wrapper; `Money(amount,currency)` fits the API because it protects units, arithmetic, and invariants. Benchmark allocation/GC if arithmetic loops turn hot.

## 61. Checklist for Designing Primitives, Value Objects, and Domain IDs

1. **Meaning:** Is this variable a count, monetary amount, duration, status, or identifier?
2. **Primitive:** Does it genuinely only need basic arithmetic or storage?
3. **Wrappers:** Do `null`, boxing, or unboxing affect contracts?
4. **Swap risk:** Do multiple adjacent parameters share raw `long` or `String` types?
5. **Value objects:** Are invariants and value equality clearly specified?
6. **Immutability:** Are mutable aliases blocked at constructors and accessors?
7. **Deep immutability:** Are nested arrays, lists, maps, or mutable DTOs present in the graph?
8. **Units:** Are currency, time, and distance units/scales explicit?
9. **Overflow:** Are overflows checked or covered by wider numeric types?
10. **Equality:** Are `equals` and `hashCode` consistent, stable, and semantically accurate?
11. **`BigDecimal`:** Should equality depend on scale or canonical numeric equivalence?
12. **Domain ID:** Which entity type and scope does this identifier address?
13. **ID as VO:** Are `CustomerId`, `OrderId`, and `ProductId` prevented from mixing?
14. **Canonicalization:** Are trim, case, and Unicode rules intentionally specified?
15. **Uniqueness:** Where are IDs allocated and checked against duplicates?
16. **Lifecycle:** Are IDs assigned before or after save, avoiding misleading sentinels?
17. **Business keys:** Are display codes, natural keys, and primary identity clearly separated?
18. **Scoping:** Does tenant, region, or namespace belong in composite keys?
19. **Entity snapshots:** Are full-state `equals` and `sameEntityAs` kept distinct?
20. **Revisions:** Are versions explicitly modeled with optimistic locking?
21. **Idempotency:** Are request idempotency keys kept separate from entity IDs?
22. **Relationships:** Do entity references use typed IDs cleanly instead of mutable graphs?
23. **Existence:** Have you avoided treating a successful format parse as proof of persistence?
24. **Security:** Are well-formed IDs protected by real authentication/authorization?
25. **Errors:** Are `Optional`, `Result`, and exceptions matched to error-detail needs?
26. **Serialization:** Are bidirectional boundary adapters defined between DTOs/JSON and domain values?
27. **Migration:** Do ID format changes account for legacy data and clients?
28. **Generics:** Does `Id<T>` overlook type erasure in runtime `equals`?
29. **Type-level state:** Can `NewOrderDraft`/`SavedOrder` replace nullable IDs?
30. **Functional core:** Are pure domain operations isolated from I/O?
31. **Testing:** Do tests cover edge values, bad formats, currency mismatches, aliasing, and revisions?
32. **Performance:** Should internal hot loops use primitive arrays while keeping VOs at API boundaries?
33. **Readability:** Do new domain types cut down ambiguity and duplicated checks?
34. **Business contract:** Are currency, ID, and identity assumptions documented explicitly?

## 62. Summary

**Primitive types** answer "what basic storage structure holds this data?". `int`, `long`, `double`, and `boolean` are great for math and algorithms, yet **carry no domain meaning on their own**. When multiple IDs, measurements, or amounts share raw `String`/`long`, code suffers from *primitive obsession*: syntactically valid, semantically error-prone.

**Value objects** represent **meaningful values** with explicit invariants and equality semantics. `Money(minorUnits,currency)`, `ProductCode`, and `DateRange` can be built as immutable value objects validating inputs in constructors and producing new values from operations. Java `record` helps reduce boilerplate, yet **does not automatically deep-freeze child collections or arrays**. Value equality must account for units, numeric scale, `hashCode` stability, and aliasing.

**Domain identity** answers "which entity persists across its lifecycle?". `OrderId` can be **a value object of an identifier**, while the **Order entity** it identifies passes through distinct snapshots of state and revision. `OrderSnapshot.equals` normally compares full state; **same entity** compares scoped typed IDs. ID constructors do not guarantee uniqueness, existence, or access rights—those remain duties of ID allocators, repositories, transactions, and security policies.

In functional thinking, **value objects and typed domain IDs** yield functions with expressive signatures that compose cleanly and test easily. Immutable snapshot transitions separate a **functional core** from an **imperative shell** managing I/O, authorization, and versioning. The goal is not wrapping every primitive in a `record`, but **placing explicit types where data semantics need protection**, letting compiler, constructors, tests, and readers work together to keep software right.
