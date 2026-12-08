# Long Parameter Lists and Data Clumps

A Java call with nine parameters can force readers to open the method definition just to know what each value means. Worse, the same trio `countryCode`, `city`, `postalCode` repeated across many methods can indicate the program is missing an **address** concept. When changing address validation rules, maintainers must locate and update each place individually.

Those two signs are commonly called **Long Parameter List** and **Data Clumps**. They belong to the **Code Smells** chapter of **CODE_QUALITY_FUNDAMENTALS**, the module aimed at understanding the properties that determine whether source code is **reliable, understandable, and easy to change**.

A *code smell* **does not by itself prove a bug exists**. It is a signal to inspect structure: are API callers forced to memorize too many details, do fields share invariants, and does a small change ripple across many method signatures?

## Learning Objectives

After this lesson, you can:

1. Recognize confusing parameter lists and field groups repeated with the same meaning.
2. Distinguish **many yet reasonable parameters** from **parameters hiding a domain concept**.
3. Apply *Introduce Parameter Object*, *Extract Value Object*, and related techniques in the right context.
4. Use Java `record` to encapsulate data, validate invariants, and clarify call-site semantics.
5. Migrate APIs incrementally while preserving behavior and compatibility with existing callers.
6. Avoid overreactions such as a "God parameter object", a configuration object holding everything, or abstractions added solely to reduce parameter count.

## 1. What Is Long Parameter List?

Look at an illustrative call in a hotel-booking application:

```java
Reservation reservation = factory.create(
        "GUEST-42",
        checkIn,
        checkOut,
        2,
        1,
        "VN",
        "Da Nang",
        "550000",
        true
);
```

Readers might guess the two date arguments, yet struggle to answer immediately:

- Does `2` mean adults, children, or nights?
- Does `1` mean rooms or children?
- Does `true` mean prepaid, breakfast included, or email opt-in?
- Is `"VN"` the country code of billing address, stay location, or nationality?
- Can the two dates be equal? Can child count be negative?

At call sites, values of different types are easier to tell apart, while **multiple parameters of the same type** make argument-swapping bugs hard for the compiler to catch:

```java
// Same int type: compiler does not know the order was swapped.
factory.create(
        "GUEST-42",
        checkIn,
        checkOut,
        1,  // Caller thought this was children count.
        2,  // Caller thought this was adults count.
        "VN",
        "Da Nang",
        "550000",
        true
);
```

**Pragmatic definition:** a parameter list becomes a *code smell* when parameter count, type similarity, or relationships among parameters make using and evolving the API error-prone. There is no fixed threshold (such as "more than four parameters") that applies cleanly to every method.

### When Are Many Parameters Not Necessarily Bad?

A pure function for a specialized calculation may need several independent components and have a clear signature. A protocol-boundary API sometimes has to mirror an external schema directly. Creating extra data types just to shorten "length" can force readers through more classes without improving clarity.

Therefore, rather than merely counting, ask **whether parameters form shared semantic groups used together over time**.

## 2. What Are Data Clumps?

**Data Clumps** occur when a group of fields routinely appear side by side across multiple declarations, call sites, data classes, or processing steps, for example:

```java
void validateAddress(
        String countryCode, String city, String postalCode);

void printInvoice(
        String countryCode, String city, String postalCode);

void updateBillingAddress(
        String customerId,
        String countryCode, String city, String postalCode);
```

The three fields `countryCode`, `city`, and `postalCode` repeat with the same meaning: **address**. If business rules require every billing address to have a country code and city, that rule might be checked in the first method yet forgotten in the last.

Another sign is that editing one field often requires touching **the whole group**. For example, changing booking start date often requires checking end date; changing adult/child counts requires checking total guest limits.

### How to Spot Them Semantically

| Sign | Example | What to Consider |
| --- | --- | --- |
| **Travel together** across multiple signatures. | `checkIn`, `checkOut`. | Is there a `StayPeriod` concept? |
| **Passed as a bundle** across many layers. | `street`, `city`, `postalCode`, `countryCode`. | Should there be a `PostalAddress` value object? |
| **Validated together**. | `min`, `max` with condition `min <= max`. | Can a `Range` type uphold the invariant? |
| **Change for the same reason**. | `currency` and `amountMinor`. | Should they be represented together as `Money`? |
| **Risk of swapped positions**. | `startDate`, `endDate` both typed `LocalDate`. | Does a new type name and factory clarify callers? |
| **Own natural behavior**. | Check-in/check-out dates determine nights. | `StayPeriod.nights()` can be behavior of the data group. |

**Suggested test:** if you remove one field from the group, do the remaining fields lose meaning or become impossible to validate? If yes, that is a reason to consider a shared value type. This is only a guiding question, not a strict rule.

## 3. Two Related Smells That Are Not Identical

Long Parameter List focuses on **how many inputs one method takes and how callers understand them**. Data Clumps focus on **which pieces of data repeatedly appear together in multiple places**.

```mermaid
flowchart TD
    A["Many parameters at call site"] --> B{"Are there groups with a shared meaning?"}
    B -->|Yes| C["Consider Value Object / Parameter Object"]
    B -->|No| D["Consider splitting responsibilities, methods, or API"]
    C --> E["Check invariants, behavior, reuse level"]
    D --> E
    E --> F["Evaluate clarity and change impact"]
```

A method may have many parameters with no data clumps at all: it might simply be doing **too many tasks** and need responsibility separation. Conversely, a data clump can appear in many methods with only three parameters: each signature looks short, yet the system still repeats the same data group everywhere.

What should be optimized is not "making signatures look as short as possible", but **creating an API that expresses user intent and reduces the number of places needing synchronization when business rules change**.

## 4. Before Refactoring: Clarify the Actual Contract

Suppose a program builds an **in-memory reservation object** from guest info, stay period, guest counts, billing address, and breakfast option:

```java
Reservation create(
        String guestId,
        LocalDate checkIn,
        LocalDate checkOut,
        int adults,
        int children,
        String countryCode,
        String city,
        String postalCode,
        boolean breakfast);
```

Under this lesson's **illustrative rules**:

1. `guestId` is non-blank.
2. `checkOut` must be after `checkIn`; number of nights is the difference between the two dates.
3. At least one adult; child count is non-negative.
4. Billing address requires non-blank country code, city, and postal code.
5. Room rate is **800,000 smallest currency units per night**; if breakfast is selected, add **50,000 per guest per night**.
6. The method only **constructs a Reservation value**; it does not send email, reserve database stock, or charge money.

These rates only illustrate structure; real systems must model currency, taxes, pricing policies, and availability confirmation appropriately.

The initial signature contains these groups:

| Group | Fields | Candidate Named Concept |
| --- | --- | --- |
| Stay period | `checkIn`, `checkOut` | `StayPeriod`. |
| Guest party | `adults`, `children` | `GuestCount`. |
| Billing address | `countryCode`, `city`, `postalCode` | `BillingAddress`. |
| Identity and booking options | `guestId`, `breakfast` plus the groups above | `ReservationRequest` at the use-case boundary. |

This is an opportunity to **express meaning** and centralize cross-field rules, not merely replace nine parameters with a name like `data`.

## 5. Extracting Data Groups Into Java 17 Value Objects

A Java `record` fits clearly named value groups: it provides constructor, accessors, value-based equality, `hashCode`, and `toString` out of the box.

### 5.1. `StayPeriod`: Two Dates Forming One Invariant

**`StayPeriod.java`:**

```java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public record StayPeriod(LocalDate checkIn, LocalDate checkOut) {
    public StayPeriod {
        Objects.requireNonNull(checkIn, "checkIn");
        Objects.requireNonNull(checkOut, "checkOut");
        if (!checkOut.isAfter(checkIn)) {
            throw new IllegalArgumentException(
                    "Check-out must be after check-in");
        }
    }

    public long nights() {
        return ChronoUnit.DAYS.between(checkIn, checkOut);
    }
}
```

The key change is that **you cannot construct a valid `StayPeriod` whose check-out is before or equal to check-in**. The invariant sits where the data group is created, instead of repeating `if (!checkOut.isAfter(checkIn))` in every method.

Putting `nights()` on `StayPeriod` also makes sense because night count is derived **solely from the two dates**. If night-counting policies also depend on timezones, check-in/out hours, or hotel rules, the model must expand to match the real contract rather than mechanically applying this calculation.

### 5.2. `GuestCount`: Two Counts Carrying Distinct Semantics

**`GuestCount.java`:**

```java
public record GuestCount(int adults, int children) {
    public GuestCount {
        if (adults <= 0 || children < 0) {
            throw new IllegalArgumentException(
                    "At least one adult and no negative child count");
        }
    }

    public long totalGuests() {
        return (long) adults + children;
    }
}
```

`totalGuests()` returns `long` so adding two `int` values cannot overflow. The example does not set a maximum room capacity; that constraint may depend on room tier or hotel policy, so do not invent a hardcoded limit without a requirement.

### 5.3. `BillingAddress`: A Repeated Field Group

**`BillingAddress.java`:**

```java
public record BillingAddress(
        String countryCode,
        String city,
        String postalCode) {

    public BillingAddress {
        if (countryCode == null || countryCode.isBlank()
                || city == null || city.isBlank()
                || postalCode == null || postalCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Billing address fields are required");
        }
    }
}
```

This type expresses **billing address**. Shipping address, residential address, and billing address do not necessarily share the same rules. Merging all of them into a single generic `Address` type just because they have similar fields can erase business distinctions.

Nor does the example claim postal codes across all countries share one format. If per-country validation is needed, define and test a separate policy. A value object should **enforce known invariants**, not invent arbitrary constraints.

### 5.4. `ReservationRequest`: Use-Case Input

**`ReservationRequest.java`:**

```java
import java.util.Objects;

public record ReservationRequest(
        String guestId,
        StayPeriod stay,
        GuestCount guests,
        BillingAddress billingAddress,
        boolean breakfast) {

    public ReservationRequest {
        if (guestId == null || guestId.isBlank()) {
            throw new IllegalArgumentException("Guest ID is required");
        }
        Objects.requireNonNull(stay, "stay");
        Objects.requireNonNull(guests, "guests");
        Objects.requireNonNull(billingAddress, "billingAddress");
    }
}
```

Notice the distinction:

- `StayPeriod`, `GuestCount`, and `BillingAddress` are **concepts with their own invariants**.
- `ReservationRequest` is **a request message** bundling the inputs needed for creating a reservation.

They can be used together; there is no need to force every parameter object into a deep domain entity. A thin request object is still useful when it clarifies **usage boundaries** and has narrow scope.

## 6. After Refactoring: An API That Expresses Intent

Application code can now pass a single named parameter:

```java
ReservationRequest request = new ReservationRequest(
        "GUEST-42",
        new StayPeriod(checkIn, checkOut),
        new GuestCount(2, 1),
        new BillingAddress("VN", "Da Nang", "550000"),
        true);

Reservation reservation = factory.create(request);
```

The call is longer in character count, yet **far less ambiguous structurally**. Values `2` and `1` sit inside `GuestCount`; the two dates sit inside `StayPeriod`; the three address strings have clear scope. When another method also needs the stay period, it takes `StayPeriod` instead of taking two independent `LocalDate`s and re-validating them.

### Full Illustrative Implementation

**`Reservation.java`:**

```java
public record Reservation(
        String guestId,
        StayPeriod stay,
        GuestCount guests,
        BillingAddress billingAddress,
        boolean breakfast,
        long totalMinor) {}
```

**`ReservationFactory.java`:**

```java
import java.util.Objects;

public final class ReservationFactory {
    private static final long ROOM_PER_NIGHT = 800_000L;
    private static final long BREAKFAST_PER_GUEST_NIGHT = 50_000L;

    public Reservation create(ReservationRequest request) {
        Objects.requireNonNull(request, "request");

        long nights = request.stay().nights();
        long roomTotal = Math.multiplyExact(
                nights, ROOM_PER_NIGHT);

        long breakfastTotal = 0L;
        if (request.breakfast()) {
            long guestNights = Math.multiplyExact(
                    nights, request.guests().totalGuests());
            breakfastTotal = Math.multiplyExact(
                    guestNights, BREAKFAST_PER_GUEST_NIGHT);
        }

        return new Reservation(
                request.guestId(),
                request.stay(),
                request.guests(),
                request.billingAddress(),
                request.breakfast(),
                Math.addExact(roomTotal, breakfastTotal));
    }
}
```

The `create` method only constructs a reservation value. It uses `Math.multiplyExact` and `Math.addExact` so it **does not silently return wrong amounts if `long` arithmetic overflows**. If real requirements involve multiple currencies, multiple rooms, or promotions, a different model is needed rather than treating the two constants in the example as production rules.

### What Improved

1. **Data creation points are validated centrally.** You cannot construct a `StayPeriod` with an end date before the start date through its normal constructor.
2. **Callers depend less on ordering same-typed values.** `GuestCount(2, 1)` still requires attention, yet any mistake is confined to one concept rather than a nine-parameter signature.
3. **Method signature reflects the use-case boundary.** `create(ReservationRequest request)` clearly indicates it accepts a reservation request.
4. **Shared rules have an owner.** `nights()` and `totalGuests()` are not duplicated across services.
5. **Future refactorings have clearer scope.** If guest data expands, you can edit the relevant type and callers actually using it.

However, adding a field to `ReservationRequest` can still affect constructors, serializers, and callers. **Creating an object does not automatically guarantee API compatibility or fewer edits**; benefits emerge only when boundaries and grouping rules fit.

## 7. Testing Invariants and Behavior After Refactoring

When grouping parameters, a common risk is **changing value ordering, boundary conditions, or formulas**. Therefore tests comparing outcomes before and after migration are needed.

**`ReservationFactoryTest.java` — JUnit 5:**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ReservationFactoryTest {
    private final ReservationFactory factory = new ReservationFactory();

    @Test
    void createsReservationWithRoomAndBreakfastCost() {
        StayPeriod stay = new StayPeriod(
                LocalDate.of(2026, 11, 16),
                LocalDate.of(2026, 11, 18));
        GuestCount guests = new GuestCount(2, 1);
        BillingAddress address = new BillingAddress(
                "VN", "Da Nang", "550000");

        Reservation result = factory.create(new ReservationRequest(
                "GUEST-42", stay, guests, address, true));

        // 2 nights x 800_000 + 2 nights x 3 guests x 50_000.
        assertEquals(1_900_000L, result.totalMinor());
        assertEquals("GUEST-42", result.guestId());
        assertEquals(stay, result.stay());
        assertEquals(guests, result.guests());
        assertEquals(address, result.billingAddress());
        assertTrue(result.breakfast());
    }

    @Test
    void withoutBreakfastChargesOnlyRoomRate() {
        ReservationRequest request = new ReservationRequest(
                "GUEST-42",
                new StayPeriod(
                        LocalDate.of(2026, 11, 16),
                        LocalDate.of(2026, 11, 18)),
                new GuestCount(2, 0),
                new BillingAddress("VN", "Da Nang", "550000"),
                false);

        assertEquals(1_600_000L,
                factory.create(request).totalMinor());
    }

    @Test
    void stayPeriodRejectsEqualOrReversedDates() {
        LocalDate start = LocalDate.of(2026, 11, 16);

        assertThrows(IllegalArgumentException.class,
                () -> new StayPeriod(start, start));
        assertThrows(IllegalArgumentException.class,
                () -> new StayPeriod(start, start.minusDays(1)));
    }

    @Test
    void guestCountAndAddressEnforceTheirOwnRules() {
        assertThrows(IllegalArgumentException.class,
                () -> new GuestCount(0, 1));
        assertThrows(IllegalArgumentException.class,
                () -> new GuestCount(2, -1));
        assertThrows(IllegalArgumentException.class,
                () -> new BillingAddress("VN", "", "550000"));
    }
}
```

Assertions verify the **stated business rules**, not merely that the method "runs" or returns non-`null`. If a refactoring changed nights calculation to `checkOut - checkIn + 1` or swapped `adults` with `children`, tests with distinct values catch unintended changes.

### What Should Tests Cover?

| Category | Valuable Cases | Why? |
| --- | --- | --- |
| Validity | End date equal to or before start date. | Cross-date invariant. |
| Boundary values | One night, multiple nights, no breakfast. | Verifies non-negative math and option flag. |
| Quantity correlation | At least one adult; no negative child count. | Prevents invalid states. |
| Grouped data | Address has right country, city, postal code. | Detects swapped or dropped fields when constructing objects. |
| API migration | Old and new call styles yield identical contract results. | Protects compatibility during migration. |
| Large values | Multiplication/addition exceeding `long` throws exception. | Avoids silent miscalculation from overflow. |

You do not necessarily need a separate test for **every identical field** if it adds no extra evidence, yet easily swapped fields and cross-field invariants must be tested explicitly.

## 8. Safe Refactoring When an API Already Has Many Callers

Directly changing a public signature from nine parameters to one can break compilation across numerous callers, or even break binary compatibility for released libraries.

An incremental migration path:

1. Write **characterization tests** for existing behavior to preserve; clearly flag any behavior violating requirements so you do not accidentally "freeze" a bug.
2. Create small value objects with intentional invariants.
3. Add the new method taking `ReservationRequest`; temporarily keep the old method as an adapter.
4. Migrate callers gradually to the new API; add comparison and boundary tests.
5. Mark the old method deprecated and announce a removal schedule if external consumers exist.
6. Remove the old API only after the support window ends and owned callers have migrated.

### Compatibility Adapter for Migration

Add the following overload inside `ReservationFactory` from section 6:

```java
@Deprecated(since = "2.0", forRemoval = false)
public Reservation create(
        String guestId,
        java.time.LocalDate checkIn,
        java.time.LocalDate checkOut,
        int adults,
        int children,
        String countryCode,
        String city,
        String postalCode,
        boolean breakfast) {

    return create(new ReservationRequest(
            guestId,
            new StayPeriod(checkIn, checkOut),
            new GuestCount(adults, children),
            new BillingAddress(countryCode, city, postalCode),
            breakfast));
}
```

This is a **method snippet to insert into the class**, not a standalone Java file. `since = "2.0"` is merely an example for a versioning plan; use the actual library version in practice.

The adapter routes inputs through **the same new constructors and invariants**. If the old API previously accepted data that the new API rejects, that may be a **behavior change**, not purely a refactoring. In that case, clarify whether the old contract was right or wrong, how data should convert, and compatibility policies before merging both paths.

### Test Comparing Both Call Paths

```java
@Test
@SuppressWarnings("deprecation")
void oldAndNewApiCreateEquivalentReservation() {
    LocalDate start = LocalDate.of(2026, 11, 16);
    LocalDate end = LocalDate.of(2026, 11, 18);

    Reservation fromOld = factory.create(
            "GUEST-42", start, end, 2, 1,
            "VN", "Da Nang", "550000", true);

    Reservation fromNew = factory.create(
            new ReservationRequest(
                    "GUEST-42",
                    new StayPeriod(start, end),
                    new GuestCount(2, 1),
                    new BillingAddress("VN", "Da Nang", "550000"),
                    true));

    assertEquals(fromNew, fromOld);
}
```

This test snippet assumes placement inside `ReservationFactoryTest`, with `factory` and JUnit 5 / `LocalDate` imports from section 7 available. It detects drift **between the two API paths**, yet **is not enough to prove both are business-correct**, as both could go through one buggy implementation. Keep tests whose expected outputs come from business rules independently.

## 9. Which Technique Fits Each Root Cause?

Not every long parameter list should be solved with a single record.

| Technique | Fits When | Caution |
| --- | --- | --- |
| **Introduce Parameter Object** | Multiple values always travel together in one operation and need a shared name. | Do not create an object holding every unrelated field just for a short signature. |
| **Extract Value Object / Class** | A data group has distinct meaning and invariants, appearing in many places. | Do not confuse concepts that share field shapes yet have different rules. |
| **Preserve Whole Object** | The caller already holds an object containing the exact data the callee needs. | Do not pass an entire entity/aggregate if only two fields are needed; raises coupling. |
| **Replace Parameter with Query** | The callee can reliably derive a value from an object it already receives. | Queries with I/O, side effects, high cost, or hidden dependencies can make code harder to understand. |
| **Extract Method / Split Responsibilities** | The list is long because the method handles multiple distinct tasks. | Do not split mechanically until one use case becomes fragmented and hard to read. |
| **Builder** | Many independent or optional choices need readable call sites. | Builders do not enforce invariants automatically; validate inside `build()`. |
| **Replace boolean with enum** | A flag's meaning is unclear or multiple states are coming. | For one genuinely simple, stable flag, an enum may be overkill. |

Example:

```java
// Hard to read if callers only see raw values:
send(message, true, false, true);

// Better expresses intent when behavior truly has modes:
send(message, DeliveryMode.EXPRESS, ReceiptPolicy.NONE);
```

`DeliveryMode` and `ReceiptPolicy` are illustrative types, not standard Java APIs. If three booleans have **independent** meanings, an options object with clearly named fields may make more sense than an enum mixing all combinations.

### Parameter Object vs. Unbounded "Data Bag"

A poor solution:

```java
class EverythingContext {
    String guestId;
    String countryCode;
    String postalCode;
    boolean breakfast;
    String adminToken;
    java.sql.Connection connection;
    Object debugMetadata;
    // After a few months: dozens of fields from many use cases.
}

void create(EverythingContext context);
```

The new signature looks short, yet:

- Callees can read unrelated data, making dependencies hard to identify.
- Mutable state is shared across many places and lacks shared invariants.
- One object holding both tokens and DB connections raises resource/security risks.
- The same type gets passed into many classes just to avoid declaring explicit parameters.

That merely **shifts complexity out of the signature**, rather than reducing coupling. `ReservationRequest` is better because it holds only data for **one clear use case**, and components keep distinct responsibilities.

## 10. When Should Parameters Stay Separate?

Not every pair of values appearing together warrants creating a new type.

Example:

```java
double interpolate(double start, double end, double factor);
```

These three parameters form one clear mathematical formula; an `InterpolationArguments` class may only lengthen the API without adding invariants or new meaning. If `start` and `end` later get used as an interval with its own rules, only then is there reason to introduce `Range`.

Another example:

```java
void setViewport(int x, int y, int width, int height);
```

This may be a standard graphics API familiar to library users. A `Rectangle` or `Viewport` can help if reuse and `width > 0`, `height > 0` checks are needed, yet benefits must be weighed against API compatibility, data conversion overhead, and actual usage.

### Evaluate by Change Impact

If multiple methods must change together whenever `postalCode` is added, creating `BillingAddress` can **consolidate changes into a named concept**. Yet if only one method takes four rarely changing values with very few callers, adding many records may not improve maintainability.

Good techniques make code **easier to understand at the call site** and leave **fewer places to keep synchronized when requirements change**.

## 11. Immutability, Deep Immutability, and Mutable Data

A Java `record` creates objects whose component fields are `final`, yet **does not automatically make referenced objects deeply immutable**. In the earlier example, `LocalDate` and `String` are immutable types, so they fit nicely.

If a request contains a mutable list:

```java
record BookingBatch(java.util.List<String> guestIds) {
    BookingBatch {
        guestIds = java.util.List.copyOf(guestIds);
    }
}
```

`List.copyOf` produces an unmodifiable list that rejects `null` elements; it **does not guarantee deep immutability** if elements are mutable objects. With `String` in this example, the elements are immutable too. If requirements allow `null` elements, design another contract rather than unconditionally using `List.copyOf`.

### Avoid Passing an Entire Entity Just to Reduce Parameters

```java
// Two values actually needed for the calculation:
long daysBetween(LocalDate start, LocalDate end);

// Not automatically better just to hide two values:
long daysBetween(CustomerAccount entireAccount);
```

Passing an entire aggregate couples a date helper to another entity, ORM lifecycle, or mutable state beyond its needs. **Good encapsulation does not mean passing the largest possible object**.

### Watch API Serialization and Compatibility

When `ReservationRequest` is used in JSON/HTTP or messaging, replacing Java parameters with records may require:

- Updating JSON mappings and required/nullable rules.
- Deciding whether the external schema shape changes; internals can use records while HTTP contracts retain a flat structure.
- Checking legacy clients, versions, backward compatibility, and migrations.
- Avoiding accidentally logging sensitive data via the record's default `toString()`.

In-memory refactoring does not have to alter **external system contracts**. You can use an adapter to map the existing flat JSON into internal value objects until an explicit decision is made to evolve the public API.

## 12. How to Verify Refactoring Truly Improves Quality

Counting parameters before and after is easy, yet **not enough**. Evaluate multiple signals:

| Question | Sign of Improvement | Sign to Revisit |
| --- | --- | --- |
| Do callers immediately understand meaning? | `new StayPeriod(start, end)`, `new GuestCount(2, 1)`. | `new Data(a, b, c, d, e)` with generic names. |
| Are invariants still duplicated? | Date checks live in `StayPeriod`'s constructor. | Every service still keeps the same date checks. |
| How far do changes propagate? | Changing stay rules does not require editing every signature. | Adding unrelated fields to a shared bag triggers mass edits. |
| Did coupling decrease? | Callee only knows `BillingAddress` when needing an address. | Callee receives `BookingContext` containing tokens, DB, flags. |
| Are tests clearer? | Value, boundary, and constructor rules tested cleanly. | Only asserting the object is non-`null`. |
| Are behavior and compatibility preserved? | Boundary/compatibility tests pass, legacy callers migrate cleanly. | Public API breaks unexpectedly. |

A static analyzer can flag methods with too many parameters, yet **cannot decide** whether a group of values shares business meaning. A "Parameter count: 9" warning should start an investigation, not a goal to mechanically collapse every signature into one object.

### Step-by-Step Refactoring Workflow

```mermaid
flowchart TD
    A["Identify confusing calls / repeated data clumps"] --> B["Document contract and behavior tests"]
    B --> C["Extract Value Objects with clear invariants"]
    C --> D["Add API taking Parameter Object"]
    D --> E["Keep temporary adapter for legacy callers"]
    E --> F["Migrate callers incrementally"]
    F --> G["Re-test behavior and compatibility"]
    G --> H["Remove old API per support plan"]
```

If tests are missing, prioritize adding tests for critical behavior before refactoring. If the original code already violates requirements, separate **bug fixes** from **behavior-preserving refactoring**, as the two carry different risks and review criteria.

## 13. Common Mistakes

**"More than four parameters is definitely a code smell."** There is no absolute threshold. Look at semantics, call-site clarity, and cost of change.

**"Putting all parameters into one class solves the problem."** An overly broad data bag can raise coupling and make invariants harder to manage.

**"Two fields of the same type must become a value object."** Not enough. They must share real meaning or related rules of actual value.

**"Fields appearing together in a DTO are always a domain concept."** Protocol-defined DTOs can mix multiple concerns; do not conflate boundary contracts with domain models without thought.

**"Using `record` automatically creates safe immutable data."** `record` does not provide deep immutability for mutable collections or objects; defensive copies and clear contracts are still required.

**"No need for tests because only the signature changed."** Swapping `int` or `String` order, altering validation logic, and serialization changes can still introduce bugs.

**"Add an enum for every boolean."** Enums help clarify intent or handle expanding states, yet are not always necessary.

**"Passing the whole entity cuts down lots of parameters, so it's always good."** It can couple the callee to unnecessary data and entity lifecycles.

**"Add as many invariants to the data group as possible."** Adding constraints absent from requirements can reject valid data. Value objects must match the actual contract.

**"Refactoring is done once the code compiles."** Check behavior, boundary cases, API compatibility, and that values route to the right places.

## 14. Code Review Checklist

When encountering a method with many parameters, ask:

1. **Which parameters always travel together?** Is there a precise domain term for that group?
2. **Which fields are validated together?** Are there invariants like `start < end` or `discount <= subtotal`?
3. **Can callers accidentally swap order?** Especially `String`, `int`, `boolean`, and same-typed arguments.
4. **Is the method handling multiple responsibilities?** If so, creating a parameter object alone may not suffice.
5. **Which layer does the new group belong to?** Domain value object or use-case DTO/parameter object?
6. **Is unnecessary data pulled along?** Avoid passing full entities or overly broad contexts.
7. **Is there a compatibility path for existing callers?** Public APIs and serialized schemas need migration plans.
8. **Does refactoring preserve results and side effects?** Unit, integration, and contract tests must verify the right layers.
9. **Does class count increase without increasing clarity?** Do not add abstractions merely to satisfy a metric threshold.
10. **After the edit, can someone new understand call sites faster?** This is an important practical check.

## 15. Self-Check Questions

**Question 1.** A function takes nine parameters, three of which (`countryCode`, `city`, `postalCode`) always appear together in four other functions. What signs are present?

*Hint:* Long Parameter List at individual call sites and Data Clumps for the address group. You could introduce `BillingAddress` or a contract-appropriate address type, then check usage scope.

**Question 2.** Why is `new GuestCount(2, 1)` usually clearer than passing two adjacent `int`s among nine parameters?

*Hint:* It names the meaning of the pair and centralizes count validation in one spot, though `GuestCount`'s constructor still relies on argument order.

**Question 3.** After refactoring, `create(EverythingContext context)` takes an object holding all application data. The parameter list is short; why might the design still be poor?

*Hint:* Coupling to unrelated data, mutable state, unclear responsibilities, and risk of leaking sensitive fields.

**Question 4.** What relationship between `checkIn` and `checkOut` makes creating `StayPeriod` useful?

*Hint:* The rule that check-out must be after check-in and the night-count calculation only make sense with both values together.

**Question 5.** A Java API is already used by many external modules. Should the nine-parameter method be deleted immediately when adding `ReservationRequest`?

*Hint:* Assess source and binary compatibility, keep a temporary adapter overload, and follow a proper deprecation/migration plan.

**Question 6.** A test suite compares calling the old overload and the new overload, and both results match. Does that prove business correctness?

*Hint:* No. Both could go through buggy logic. Tests with expected values derived from business rules, especially boundary values, are still required.

**Question 7.** An internal formula function takes three independent, clearly named parameters and rarely changes. Must a parameter object be created?

*Hint:* Not necessarily. Introduce a new type only if it clarifies semantics, enforces invariants, or reduces actual change cost.

## Takeaways

- **Long Parameter List** warns about hard-to-use signatures; **Data Clumps** warn about data groups that may be missing a shared name and boundary.
- **Group by meaning, not merely by count.** Value objects should own natural invariants, while parameter objects bundle inputs scoped to one operation.
- Java `record` helps represent small, clear value groups, yet requires attention to validation, deep immutability, and serialization contracts.
- **Do not turn every call into a giant context.** Reducing coupling and improving readability is the goal, not minimizing parameter count at all costs.
- **Refactoring requires evidence:** test outputs, invariants, boundary cases, side effects, and caller compatibility before and after.

**Decision question when extracting parameter groups:** "Do these values together represent a concept that users or developers need to understand, validate, and change as a single unit?"
