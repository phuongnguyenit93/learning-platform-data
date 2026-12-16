# Modeling Money, Addresses, Identifiers, and Time Intervals

## 1. Why Do We Need Value Objects?

In an ordering system, a developer might start with four parameters:

```java
void placeOrder(String orderId, long amount, String address,
                String start, String end);
```

The short signature hides many important questions:

- Is `amount = 10000` **10,000 VND**, **10,000 USD**, or **10,000 cents**?
- Is `address` a shipping address in Vietnam, a billing/tax address, or a free-form string entered by a user?
- Could `orderId` be accidentally passed as `customerId` since both are `String`?
- What time zone do `start` and `end` use, can they be equal, and are two adjacent booking windows considered overlapping?

These ambiguities are not just naming problems. They cause **data semantics and validity conditions** to be scattered across controllers, use cases, and the database. When the UI, storage technology, or integration systems change, the codebase easily uses wrong units, wrong formats, or misses validation.

A **Value Object (VO)** turns a business concept into a **data type with its own rules**: data paired with meaningful comparison, validation, and operations. Instead of passing ambiguous strings and numbers, we pass `Money`, `ShippingAddress`, `OrderId`, and `BookingWindow`.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module, the goal is to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**. Value Objects help entities and use cases express policies in business language; adapters are responsible for converting HTTP, SQL, or SDK data into these types, while the composition root wires components together.

**After this lesson, learners will be able to** build immutable Value Objects, distinguish VOs from entities and DTOs, properly model monetary units, addresses, identifiers, and time; use them at Clean Architecture boundaries; write unit tests; and identify decisions that belong to adapters or use cases.

## 2. Core Characteristics of a Value Object

A Value Object typically has the following properties:

1. **Identified by value, not by a separate identity.** Two `Money(50000, VND)` values are equal if they have the same amount and currency; no unique ID is needed for each copy.
2. **Immutable after creation.** To change a value, create a new VO; do not call setters that mutate a shared object.
3. **Valid from the moment of creation.** The constructor/factory checks core conditions: a time interval has its end after its start; an address has required fields; an identifier has a valid structure.
4. **Has behavior tied to the concept.** `Money.add` checks for the same currency, `BookingWindow.overlaps` determines whether two intervals intersect, `OrderId.parse` validates code syntax.
5. **Performs no I/O to self-validate.** Do not let `Money` query an exchange rate service, `ShippingAddress` call a geocoding API, or `BookingWindow` read a database to check existing bookings.

### 2.1. How Are Entity, Value Object, and DTO Different?

| Characteristic | Entity | Value Object | DTO |
| --- | --- | --- | --- |
| Primary role | Represents a business object with **identity and lifecycle** | Represents a **semantically meaningful, immutable value** | Transfers data between components/boundaries |
| Comparison | Usually based on identity within the business context | Based on all meaningful value components | Depends on purpose; has no business semantics by default |
| Mutation | Can transition state via valid behavior | Create a new value instead of mutating in place | Depends on protocol and purpose |
| Examples | `Order`, `Customer`, `Reservation` | `Money`, `ShippingAddress`, `OrderId`, `BookingWindow` | `PlaceOrderHttpRequest`, `PlaceOrderResponse` |
| Typical location | Domain | Domain | Adapter or application boundary |

**`OrderId` is a Value Object**, even though it holds an identifier: it represents the **value of the code**. An `Order` with that code is an **entity** with identity over time. The two concepts do not contradict each other.

### 2.2. A Value Object Does Not Have to Be a Complex Class

In Java 17+, `record` fits many VOs well because it automatically generates accessors, `equals`, `hashCode`, and `toString` based on its components. A compact constructor can be added to validate data and include business methods.

```java
public record Quantity(int units) {
    public Quantity {
        if (units <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

`record` only provides **shallow immutability**: if it holds a reference to a mutable `List` or array, the internal data can still change. When a VO contains collections, defensive copying such as `List.copyOf` is required, along with ensuring the elements themselves cannot be modified externally.

## 3. Modeling Money: Money Must Include Both Amount and Currency

A bare number like `12500` does not adequately describe money. Even if the application currently only uses VND, a payment partner might send values in **minor units** or a reporting system might use foreign currencies. Lacking a unit contract creates serious bugs that the compiler cannot catch.

### 3.1. Choices to Lock Down Before Writing Code

| Decision | Question | Example |
| --- | --- | --- |
| Currency | Which currency does the value belong to? | `VND`, `USD`, `JPY` |
| Numeric representation | Store major units or minor units? | 10.50 USD = 1,050 cents under the two-decimal-digit rule |
| Precision | Are unrepresentable fractional parts allowed? | Should 10.005 USD be rounded or rejected? |
| Operations | Can different currencies be added? | 1 USD + 1 VND must be rejected unless converted |
| Negative numbers | Does a negative amount have business meaning? | Refund/adjustment entries can be negative; product prices usually cannot |
| Limits | Can numeric overflow occur? | Multiplying price by a very large quantity |
| Conversion | Who owns exchange rates and rate timestamps? | Domain policy/use case, with adapter providing trusted rate data |

**Do not use `double` to accumulate monetary values requiring precision down to each minor unit.** Use integer minor units or `BigDecimal` with clear scale and rounding rules.

### 3.2. Java Example: Immutable Money Using Minor Units

The example below uses `long minorUnits` and `java.util.Currency`. It relies on the currency's default number of fraction digits provided by JDK metadata; integrating systems must still verify **each provider's specific conventions** rather than assuming every API follows this exact rule.

```java
// example/domain/Money.java
package example.domain;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        Objects.requireNonNull(currency, "currency");
        if (currency.getDefaultFractionDigits() < 0) {
            throw new IllegalArgumentException(
                    "Currency does not have a supported minor unit scale");
        }
    }

    public static Money ofMinor(long units, Currency currency) {
        return new Money(units, currency);
    }

    public static Money ofMajor(String amount, Currency currency) {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        long units = new BigDecimal(amount)
                .setScale(scale, RoundingMode.UNNECESSARY)
                .movePointRight(scale)
                .longValueExact();
        return new Money(units, currency);
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(
                Math.addExact(minorUnits, other.minorUnits), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(
                Math.subtractExact(minorUnits, other.minorUnits), currency);
    }

    public Money multiply(long quantity) {
        return new Money(Math.multiplyExact(minorUnits, quantity), currency);
    }

    public boolean isNegative() {
        return minorUnits < 0;
    }

    public String toMajorString() {
        return BigDecimal.valueOf(
                minorUnits, currency.getDefaultFractionDigits())
                .toPlainString();
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Cannot calculate across two different currencies");
        }
    }
}
```

### 3.3. How to Read the Results

```java
import example.domain.Money;
import java.util.Currency;

Currency vnd = Currency.getInstance("VND");
Currency usd = Currency.getInstance("USD");

Money lunch = Money.ofMinor(50_000L, vnd);  // 50,000 VND
Money drink = Money.ofMinor(15_000L, vnd);  // 15,000 VND
Money total = lunch.add(drink);
// total.minorUnits() == 65_000; total.toMajorString() == "65000"

Money price = Money.ofMajor("10.50", usd);
// price.minorUnits() == 1050; price.toMajorString() == "10.50"

// lunch.add(price) -> IllegalArgumentException: different currency.
// Money.ofMajor("10.005", usd) -> ArithmeticException:
// cannot represent 3 decimal digits without a rounding policy.
```

`Money` allows negative values because a ledger adjustment entry can be negative. **Non-negative selling price** is instead an invariant of `ProductPrice`, `OrderLine`, or a specific pricing rule. You should not forbid all negative values on `Money` if the same VO must represent refunds or adjustment entries.

In the example, `Math.addExact`/`subtractExact`/`multiplyExact` detect `long` overflow instead of silently returning wrong results. When values exceed this range or require flexible decimal places, a VO can be designed around `BigDecimal`, but **you must consistently define scale normalization, comparison, and rounding**. For example, `BigDecimal("1.0").equals(BigDecimal("1.00"))` is `false` even though `compareTo` indicates equal numeric value; a `BigDecimal`-based monetary VO must handle this consistency.

### 3.4. Rounding, Taxes, and Exchange Rates Should Not Be Hidden in Getters

If 100 VND is divided among three people, the result is not a whole number of VND. The system needs an **allocation policy**: two people get 33 VND and one gets 34 VND, for example; the rule for choosing who receives the remainder must be stated explicitly and tested.

Similarly, converting USD to VND is not `Money.add`, nor should it be a method that silently calls the internet. You can create an `ExchangeRate` domain value object with an explicit source and validity window, so the use case fetches the rate from a port and invokes a domain conversion policy with a predetermined rounding mode.

**Rule to remember:** `Money` protects arithmetic for a known amount and currency; decisions such as exchange rates, discount percentages, and remainder allocation live in explicitly modeled policies, not scattered across adapters.

## 4. Modeling Addresses: Not Just a String

An address may be a shipping address, a billing address, a business registration address, or an event venue. Each type has a **different scope of use**. Notably, address formats vary across countries: some require postal codes, while others do not; conventions for provinces/cities, administrative divisions, and street numbers also differ.

If defined simply as:

```java
String address = "12 Nguyễn Huệ, TP. Hồ Chí Minh";
```

the application does not know the country code, locality, recipient details, or the validity of each component. Conversely, forcing every address worldwide into the same “house number - district - province - mandatory ZIP” template will reject many valid addresses.

### 4.1. Choosing a Clear Scope for the ShippingAddress Example

Assume the delivery platform requires: **primary address line, locality, and country**; region/province and postal code may be absent. This is **the example product's contract**, not a universal global address rule.

```java
// example/domain/ShippingAddress.java
package example.domain;

import java.util.Locale;
import java.util.Objects;

public record ShippingAddress(
        String line1,
        String locality,
        String region,
        String postalCode,
        String countryCode) {

    public ShippingAddress {
        line1 = required(line1, "Address line");
        locality = required(locality, "Locality");
        region = optional(region);
        postalCode = optional(postalCode);
        countryCode = required(countryCode, "Country code")
                .toUpperCase(Locale.ROOT);
        if (!countryCode.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "Country code must have two letters");
        }
    }

    private static String required(String raw, String label) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(label + " must not be blank");
        }
        return raw.strip();
    }

    private static String optional(String raw) {
        return raw == null ? "" : raw.strip();
    }

    public String summary() {
        return line1 + ", " + locality + ", " + countryCode;
    }
}
```

`ShippingAddress` is a VO because two addresses with equal components are equal according to the record's `equals`. The constructor normalizes leading/trailing whitespace and uppercases the country code, while preventing missing required fields per the product's input policy.

**What to avoid:** the pattern `[A-Z]{2}` only checks **syntax**; it does not prove that the code is an existing ISO 3166-1 alpha-2 code or that the carrier supports it. If country code verification is needed, consult a trusted catalog; if deliverability is needed, the use case/port queries the carrier's delivery capability. Do not let the VO itself call a geographic API.

### 4.2. Distinguishing Structurally Valid Addresses from Deliverable Addresses

| Question | Typically Responsible Layer | Reason |
| --- | --- | --- |
| `line1` non-blank, country code well-formed | VO / domain | Belongs to the product's address value definition |
| Does the address actually exist? | Use case + address/geocoding adapter | Requires external data and may not be 100% exact |
| Does carrier A serve this area? | Use case + shipping gateway port | Depends on provider capability and status |
| Which field must be filled first on a web form? | UI/input adapter | Input workflow of a specific channel |
| Representing the address as JSON, SQL columns, or a printed label | Adapter | Protocol, storage, and presentation details |

**Addresses are personal data** in many cases. When logging, tracing, or emitting events, do not automatically dump the entire `ShippingAddress`; specify which fields actually need to be transmitted and control access permissions. The auto-generated `record.toString()` can contain every field, so avoid logging the raw object; if needed, create a data-minimized representation.

### 4.3. Value Equality Is Not Always Geographic Equality

Two strings “TP. Hồ Chí Minh” and “Ho Chi Minh City” may refer to the same place while **not being equal at the data level**. Conversely, two textually equal addresses are not enough to prove the same household or recipient.

Standardizing addresses against postal data or geocoding is a **separate decision**, which may require versioning, source tracking, and confidence scores. Do not turn `ShippingAddress.equals` into a network call or a comparison based on volatile geographic information.

## 5. Modeling Identifiers: Strong Types Prevent Mixing Up Objects

Consider the following method:

```java
void approveRefund(String orderId, String customerId);
```

The call `approveRefund(customerId, orderId)` still compiles because both are `String`. If the system uses UUIDs for many object types, the values look alike too, making the bug hard to spot in logs.

A VO with a **distinct type for each identifier concept** lets the compiler catch many argument-swapping bugs.

### 5.1. OrderId and CustomerId Are Two Different Types

```java
// example/domain/OrderId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }

    public static OrderId parse(String raw) {
        if (raw == null || !raw.matches(
                "(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}"
              + "-[0-9a-f]{4}-[0-9a-f]{12}")) {
            throw new IllegalArgumentException("Invalid OrderId");
        }
        return new OrderId(UUID.fromString(raw));
    }

    @Override
    public String toString() {
        return value.toString();
    }
}
```

```java
// example/domain/CustomerId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
```

### 5.2. Using Strongly Typed Identifiers

```java
// Application port:
interface OrderReader {
    java.util.Optional<Order> findById(OrderId orderId);
}

OrderId orderId = OrderId.parse(
        "c0d592bb-c842-493d-8684-68df9d60bda1");
CustomerId customerId = new CustomerId(
        java.util.UUID.fromString(
                "c4fb96de-4e23-47c4-954e-43e2a329b491"));

// orders.findById(customerId);  // Compile error: not an OrderId.
```

The example above assumes `Order` belongs to the domain; the `OrderReader` snippet only illustrates a port signature. If a provider assigns order codes like `SO-2026-0001` instead of UUIDs, design the VO around **the real format and who owns the identifier**, rather than forcing every identifier into a UUID.

### 5.3. Important Limitations

- **A well-formed ID does not guarantee existence.** `OrderId.parse` does not guarantee a matching record exists; that is the responsibility of the use case and repository.
- **An ID is not proof of access permission.** Hard-to-guess UUIDs do not replace checking whether the user is authorized to view/edit an order.
- **Domain format should not depend on transport.** HTTP paths or JSON may carry strings; the adapter parses them into `OrderId` before passing into the use case.
- **The entity holds identity; the VO only carries the identifier value.** Two `Order` objects with the same `OrderId` may represent two snapshots of the same entity at different points in time; comparing all fields is not the only way to determine identity.
- **Do not use personal data as an ID unnecessarily.** Email addresses or phone numbers, for instance, can change and contain sensitive data; a stable internal identifier is usually more suitable.

## 6. Modeling Time Intervals: Semantics Matter More Than Two Timestamps

A scheduling system needs to know how long a room is reserved. If `start` and `end` are stored merely as two strings, layers may interpret time zones, endpoints, or overlap conditions differently.

We choose the **half-open interval** convention `[startInclusive, endExclusive)`: inclusive of the start instant, exclusive of the end instant.

```text
Booking A: [09:00, 10:00)
Booking B: [10:00, 11:00)
           ^
           B starts right when A ends.

These two intervals do NOT overlap.
```

The half-open convention makes it easy to compute durations, concatenate adjacent intervals, and avoid double-counting a boundary instant. However, this is a **contract choice**; another business domain might require closed intervals or day-based boundaries.

### 6.1. BookingWindow with Instant

```java
// example/domain/BookingWindow.java
package example.domain;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record BookingWindow(
        Instant startInclusive,
        Instant endExclusive) {

    public BookingWindow {
        Objects.requireNonNull(startInclusive, "start");
        Objects.requireNonNull(endExclusive, "end");
        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException(
                    "End instant must be after start instant");
        }
    }

    public boolean contains(Instant instant) {
        Objects.requireNonNull(instant, "instant");
        return !instant.isBefore(startInclusive)
                && instant.isBefore(endExclusive);
    }

    public boolean overlaps(BookingWindow other) {
        Objects.requireNonNull(other, "other");
        return startInclusive.isBefore(other.endExclusive)
                && other.startInclusive.isBefore(endExclusive);
    }

    public Duration duration() {
        return Duration.between(startInclusive, endExclusive);
    }
}
```

The `overlaps` condition holds when **each interval starts before the other ends**. For `[09:00,10:00)` and `[10:00,11:00)`, the first check is true, but the second is false, so the two intervals do not overlap.

### 6.2. Instant, LocalDate, LocalDateTime, and ZoneId Have Different Roles

| Java Time Type | Represents | When Appropriate | Notes |
| --- | --- | --- | --- |
| `Instant` | A point on the UTC timeline | Session start/end, event timestamp, bookings fixed to an instant | Does not carry a local display time zone |
| `LocalDate` | Calendar date without time zone | Birth date, accounting date, business due date | Should not be arbitrarily converted to UTC midnight |
| `LocalTime` | Wall-clock time without date/time zone | Daily recurring opening hours | Needs a date and zone to derive an actual instant |
| `LocalDateTime` | Local date + time without zone/offset | User-entered wall-clock date/time | May not exist or may be ambiguous during DST transitions |
| `ZoneId` | Regional time zone rules | Converting local schedules to instants | Time zone rules can change by legislation |
| `Duration` | Elapsed time in seconds/nanoseconds | A session running for 90 minutes | Not synonymous with “one calendar day” |
| `Period` | Number of calendar years/months/days | 1-month term, renewal by days | Actual length on the `Instant` timeline is not fixed |

**Do not store “09:00 in Hanoi” as a UTC string and lose the local calendar context.** If a schedule is booked in a location's local time, the source time zone must be identified before converting to `Instant`. For future recurring schedules, it may be necessary to store both the local schedule rule and `ZoneId` to handle future time zone changes.

### 6.3. Safely Converting Local Time to Instant

In regions with Daylight Saving Time (DST), the same `LocalDateTime` can occur **twice** when clocks fall back, or **not occur at all** when clocks spring forward. `LocalDateTime.atZone` has default resolution behavior; in critical business domains, the handling policy should be chosen explicitly.

The factory example below **only accepts local times that have exactly one valid offset**; ambiguous or nonexistent cases are rejected so the caller can decide:

```java
// example/domain/BookingWindows.java
package example.domain;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class BookingWindows {
    private BookingWindows() {}

    public static BookingWindow fromLocal(
            LocalDateTime start, LocalDateTime end, ZoneId zone) {
        Objects.requireNonNull(zone, "zone");
        return new BookingWindow(
                toUnambiguousInstant(start, zone),
                toUnambiguousInstant(end, zone));
    }

    private static Instant toUnambiguousInstant(
            LocalDateTime local, ZoneId zone) {
        Objects.requireNonNull(local, "local");
        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                    "Local time does not exist or is ambiguous");
        }
        return local.toInstant(offsets.get(0));
    }
}
```

For a system that allows users to pick the first or second occurrence of an ambiguous time, the input model needs a `ZoneOffset` or an explicit choice. Rejecting as shown in the example is just **one valid policy in a hypothetical product**, not the sole answer for every calendar system.

### 6.4. A Valid Time Interval Does Not Guarantee Availability

`BookingWindow` guards the `start < end` condition and overlap rules between **two values**. It cannot by itself guarantee that a room is free, because that requires knowing other bookings in the database.

The `ReserveRoom` use case must read already-reserved intervals through a port and apply the overlap policy. To prevent two concurrent requests from both seeing “free” and both writing, the persistence adapter/database needs **transactions, locking, or suitable constraints**. VO unit tests do not replace concurrency testing.

## 7. Using All Four Value Objects in Entities and Use Cases

Suppose a delivery ordering system has a `DeliveryOrder` entity with:

- `OrderId` as the order's identity.
- `Money` representing the total amount in a specific currency.
- `ShippingAddress` representing the destination.
- `BookingWindow` representing the confirmed delivery time window.

### 7.1. The Entity Protects Related Invariants

```java
// example/domain/DeliveryOrder.java
package example.domain;

import java.util.Objects;

public final class DeliveryOrder {
    private final OrderId id;
    private final Money total;
    private final ShippingAddress destination;
    private final BookingWindow deliveryWindow;

    public DeliveryOrder(
            OrderId id,
            Money total,
            ShippingAddress destination,
            BookingWindow deliveryWindow) {
        this.id = Objects.requireNonNull(id, "id");
        this.total = Objects.requireNonNull(total, "total");
        this.destination = Objects.requireNonNull(destination, "destination");
        this.deliveryWindow =
                Objects.requireNonNull(deliveryWindow, "deliveryWindow");
        if (total.isNegative()) {
            throw new IllegalArgumentException(
                    "Order total must not be negative");
        }
    }

    public OrderId id() { return id; }
    public Money total() { return total; }
    public ShippingAddress destination() { return destination; }
    public BookingWindow deliveryWindow() { return deliveryWindow; }
}
```

The `DeliveryOrder` entity does not have to re-check whether `OrderId` has the right format, whether the address has the required line, or whether `BookingWindow` has a positive duration: **the VOs already protected their own invariants upon creation**. The entity only checks order-level invariants, such as a non-negative total and non-null components.

VOs do not eliminate the need for higher-level business rules: delivery fees, order caps, time slot eligibility, and deliverability to the address may still require separate domain policies or use cases.

### 7.2. Application Port and Use Case

```java
// example/application/PlaceDeliveryOrder.java
package example.application;

import example.domain.BookingWindow;
import example.domain.DeliveryOrder;
import example.domain.Money;
import example.domain.OrderId;
import example.domain.ShippingAddress;
import java.util.Objects;

public final class PlaceDeliveryOrder {
    public record Command(
            OrderId id,
            Money total,
            ShippingAddress destination,
            BookingWindow deliveryWindow) {}

    public interface OrderWriter {
        void save(DeliveryOrder order);
    }

    private final OrderWriter writer;

    public PlaceDeliveryOrder(OrderWriter writer) {
        this.writer = Objects.requireNonNull(writer, "writer");
    }

    public OrderId execute(Command command) {
        Objects.requireNonNull(command, "command");
        DeliveryOrder order = new DeliveryOrder(
                command.id(), command.total(),
                command.destination(), command.deliveryWindow());
        writer.save(order);
        return order.id();
    }
}
```

`PlaceDeliveryOrder` orchestrates creation and persistence. The **output port** `OrderWriter` is defined by the application for a persistence adapter to implement; the use case knows nothing about PostgreSQL, MongoDB, HTTP, or frameworks. The example keeps a narrow scope; a real application must also verify customer identity, ordering permissions, delivery capacity, transactions, and persistence failures as required.

### 7.3. Adapters Convert External Data into VOs

An HTTP adapter may receive a payload like this:

```json
{
  "orderId": "c0d592bb-c842-493d-8684-68df9d60bda1",
  "totalMajor": "250000",
  "currency": "VND",
  "shippingAddress": {
    "line1": "12 Nguyễn Huệ",
    "locality": "TP. Hồ Chí Minh",
    "region": "",
    "postalCode": "",
    "countryCode": "VN"
  },
  "deliveryStartUtc": "2026-12-12T02:00:00Z",
  "deliveryEndUtc": "2026-12-12T03:00:00Z"
}
```

The controller in the **web adapter** parses JSON, enforces request limits, and converts:

```java
// Adapter mapping example, using values already extracted from the HTTP request.
OrderId id = OrderId.parse(rawOrderId);
Money total = Money.ofMajor(
        rawTotalMajor, java.util.Currency.getInstance(rawCurrency));
ShippingAddress address = new ShippingAddress(
        rawLine1, rawLocality, rawRegion, rawPostalCode, rawCountryCode);
BookingWindow window = new BookingWindow(
        java.time.Instant.parse(rawStartUtc),
        java.time.Instant.parse(rawEndUtc));

var command = new PlaceDeliveryOrder.Command(
        id, total, address, window);
placeDeliveryOrder.execute(command);
```

This snippet illustrates controller mapping, **not a standalone compilable file**: the `raw...` variables are values read and processed from HTTP by the adapter, and `placeDeliveryOrder` is the use case supplied via the composition root. The controller must translate parse/validation errors into appropriate responses and restrict which data the client is allowed to supply. In a real system, the order ID may need to be server-generated rather than trusting a client-supplied ID.

If another system supplies money in minor units, the adapter must use `Money.ofMinor` after verifying the provider's conventions. If JSON uses local time, the adapter needs time zone information and must apply the ambiguity resolution policy before constructing `BookingWindow`. **Do not change a VO merely because an HTTP or database schema uses different field names.**

### 7.4. Diagram of Value Object Placement in Clean Architecture

```mermaid
flowchart TB
    subgraph Outer["Adapters / Frameworks & Drivers"]
        H["HTTP Adapter: JSON -> Command"]
        P["Persistence Adapter: rows <-> domain"]
        W["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
        UC["PlaceDeliveryOrder"]
        WR["OrderWriter (port)"]
    end
    subgraph Domain["Domain / Entities"]
        E["DeliveryOrder"]
        VO["Money | ShippingAddress | OrderId | BookingWindow"]
    end
    H --> UC
    UC --> E
    E --> VO
    UC --> WR
    P -.->|"implements"| WR
    P --> E
    W --> UC
    W --> P
```

**Source code dependency direction** points from adapters/use cases toward the domain. At runtime, the use case invokes `OrderWriter` and the adapter performs the database write; the domain does not import JDBC/JPA. VOs owned by the domain can still appear in **application contracts** if they genuinely share the same business semantics and do not leak infrastructure types.

## 8. Persisting and Exchanging Value Objects Across Boundaries

Value Objects need to be stored or transmitted over the network, but **the encoding format is not the business definition**.

| VO | Domain Type | Possible Storage/API Representation | What the Adapter Must Clarify |
| --- | --- | --- | --- |
| Money | `Money(minorUnits, currency)` | `amount_minor BIGINT` + `currency CHAR(3)` | Minor unit, currency code, negative values, overflow |
| ShippingAddress | Semantically meaningful components | Multiple columns or JSON object | Product-required fields, country code, personal data |
| OrderId | `OrderId(UUID)` | UUID or canonical string | Parsing/formatting, existence, object authorization |
| BookingWindow | Two `Instant`s, half-open interval | UTC timestamps | Source time zone, precision, and boundary rules |

Example of a persistence adapter reading monetary data:

```java
// JDBC adapter; mapping illustration only, not domain code.
long amountMinor = rows.getLong("amount_minor");
if (rows.wasNull()) {
    throw new IllegalStateException("amount_minor is NULL");
}
String code = rows.getString("currency");
Money amount = Money.ofMinor(
        amountMinor, java.util.Currency.getInstance(code));
```

The adapter must know column names and storage layout, whereas `Money` knows nothing about `ResultSet`. When changing ORM/schema, mapping code needs to change; if the monetary concept remains the same, the business calculation logic can be preserved.

### 8.1. Do Not Expose Internal Values Over APIs Unintentionally

`OrderId` and `BookingWindow` may be domain values, but a public API needs its own contract: which fields are published, UTC or local time formatting, and how versioning works. In particular, **shipping addresses** must be minimized when written to logs, events, or APIs intended for unauthorized viewers.

Do not serialize entire entities/VOs simply because a framework allows it. For a public API, an output adapter can transform `Money` into:

```json
{
  "amountMinor": 250000,
  "currency": "VND"
}
```

For another client, the contract might require a major-unit string `"250000"` to avoid large-number issues in JavaScript. **Choose a representation with clear semantics** and maintain compatibility for API consumers.

### 8.2. Validation Across Layers Is Not an Exact Duplicate

- **Input adapter:** valid JSON, present fields, size limits, parseable timestamps.
- **Value Object:** values and operations preserve the concept's invariants.
- **Entity/domain policy:** combines VOs to determine valid state or business decisions.
- **Use case:** authorization, orchestration, checking data sources, transactions, and port interactions.
- **Persistence/provider adapter:** schema mapping, handling malformed external data, versioning/transactions, provider contracts.

The input adapter can reject early to return user-friendly errors, but **should not be the only place guarding domain invariants** because there are other entry paths.

## 9. Testing Value Objects with JUnit 5

Because VOs do not depend on databases, HTTP, or DI containers, unit tests can run fast and precisely describe semantics.

### 9.1. Testing Money: Currency, Precision, and Overflow

```java
// example/domain/MoneyTest.java
package example.domain;

import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    private final Currency vnd = Currency.getInstance("VND");
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void addsOnlySameCurrency() {
        Money a = Money.ofMinor(20_000L, vnd);
        Money b = Money.ofMinor(30_000L, vnd);
        assertEquals(Money.ofMinor(50_000L, vnd), a.add(b));
        assertThrows(IllegalArgumentException.class,
                () -> a.add(Money.ofMinor(100L, usd)));
    }

    @Test
    void parsesMajorUnitsWithoutImplicitRounding() {
        assertEquals(1050L,
                Money.ofMajor("10.50", usd).minorUnits());
        assertThrows(ArithmeticException.class,
                () -> Money.ofMajor("10.005", usd));
    }

    @Test
    void refusesOverflow() {
        Money huge = Money.ofMinor(Long.MAX_VALUE, vnd);
        assertThrows(ArithmeticException.class,
                () -> huge.add(Money.ofMinor(1L, vnd)));
    }
}
```

Additional tests should cover JPY (0 decimal digits), negative amounts where appropriate, splitting/allocating money if the application has such a policy, and results across currencies supported by the provider. `Currency.getDefaultFractionDigits` does not replace verifying each payment API's currency conventions.

### 9.2. Testing ShippingAddress and OrderId

```java
// example/domain/AddressAndIdTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AddressAndIdTest {
    @Test
    void normalizesBasicAddressFields() {
        var address = new ShippingAddress(
                " 12 Nguyễn Huệ ", "TP. Hồ Chí Minh", null, "", "vn");
        assertEquals("12 Nguyễn Huệ", address.line1());
        assertEquals("VN", address.countryCode());
        assertEquals("", address.postalCode());
    }

    @Test
    void rejectsMissingAddressLine() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingAddress(
                        " ", "Hà Nội", "", "", "VN"));
    }

    @Test
    void comparesIdsByTheirValues() {
        String raw = "c0d592bb-c842-493d-8684-68df9d60bda1";
        assertEquals(OrderId.parse(raw), OrderId.parse(raw));
        assertThrows(IllegalArgumentException.class,
                () -> OrderId.parse("order-1"));
    }
}
```

As a product expands to more countries, tests must cover different address structures and distinguish **product-required fields** from partner-specific address/postal rules.

### 9.3. Testing BookingWindow and Time Boundaries

```java
// example/domain/BookingWindowTest.java
package example.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingWindowTest {
    @Test
    void adjacentWindowsDoNotOverlap() {
        BookingWindow a = new BookingWindow(
                Instant.parse("2026-12-12T09:00:00Z"),
                Instant.parse("2026-12-12T10:00:00Z"));
        BookingWindow b = new BookingWindow(
                Instant.parse("2026-12-12T10:00:00Z"),
                Instant.parse("2026-12-12T11:00:00Z"));
        assertFalse(a.overlaps(b));
        assertFalse(b.overlaps(a));
        assertFalse(a.contains(Instant.parse("2026-12-12T10:00:00Z")));
    }

    @Test
    void overlappingWindowsAreDetected() {
        BookingWindow a = new BookingWindow(
                Instant.parse("2026-12-12T09:00:00Z"),
                Instant.parse("2026-12-12T10:00:00Z"));
        BookingWindow b = new BookingWindow(
                Instant.parse("2026-12-12T09:30:00Z"),
                Instant.parse("2026-12-12T10:30:00Z"));
        assertTrue(a.overlaps(b));
    }

    @Test
    void rejectsEmptyOrReversedWindow() {
        Instant at = Instant.parse("2026-12-12T09:00:00Z");
        assertThrows(IllegalArgumentException.class,
                () -> new BookingWindow(at, at));
    }
}
```

To test applications using time zones, add cases for **nonexistent** and **ambiguous** times under a `ZoneId` with DST, and test conversions from local schedules to UTC instants. If the business schedules by calendar date, test `LocalDate` and date rules instead of forcing everything through `Instant`.

### 9.4. Unit Tests Do Not Replace Adapter and Concurrency Testing

VO tests prove the invariants of **a single value**. They do not prove that:

- The PostgreSQL adapter accurately maps currency codes, timestamp precision, or address fields.
- The controller rejects invalid payloads and does not accidentally expose sensitive data.
- Two requests booking the same slot do not suffer from a race condition.
- External exchange rates have the right units and effective time, or transactions fail safely.

Therefore, **integration tests**, **contract tests**, and appropriate transactional/concurrency mechanisms across boundaries are still needed. Clean Architecture helps choose the right kind of test for each responsibility.

## 10. Common Design Mistakes

### 10.1. Using Primitives Everywhere and Distinguishing by Variable Names

```java
void create(String orderId, String customerId,
            long price, long startEpoch, long endEpoch);
```

Good naming helps readability, yet the compiler still cannot prevent swapping IDs or mistaking `startEpoch` in seconds for milliseconds. Use `OrderId`, `CustomerId`, `Money`, and `BookingWindow` when concepts carry high risk of mix-ups.

### 10.2. Mutable VOs or Public Fields

A `Money` with `setAmount()` can change its value after being placed into an entity, invalidating previously checked invariants. For VOs, use immutable fields/records and return new objects from calculations.

### 10.3. Putting I/O and Frameworks Inside VOs

`ShippingAddress.geocodeViaHttp()` or `Money.convertUsingRemoteRates()` drags APIs/SDKs into the domain. Let the use case fetch data through a port, then pass input values to domain policies.

### 10.4. Over-Normalizing and Losing Semantics

Stripping Vietnamese diacritics from street names, uppercasing entire addresses, or removing characters from product codes can corrupt valid data. Normalization must follow **business domain rules**: trimming whitespace and normalizing country codes may make sense; merging two different addresses into one requires separate evidence and logic.

### 10.5. Confusing “Equal by Value” with “Identical in the Real World”

Two `ShippingAddress` objects with the same fields do not prove two recipients are the same person. Two equal `Money(1000, VND)` values do not mean the same transaction. Two `BookingWindow` objects with the same instants do not mean the same reservation. **Identity and business relationships belong to entities**, not for VOs to guess.

### 10.6. Equating “Money” with an Arbitrary Decimal Number

`BigDecimal` solves decimal representation error, but does not automatically guarantee matching currencies, valid scales, allocation division, or rounding policies. Those constraints require a clearly designed **VO and policy**.

### 10.7. Equating Every Time with a UTC Timestamp

`Instant` fits points on a timeline, whereas a birth date or “opens at 09:00 every Monday in Hanoi” has **local calendar** semantics. Converting everything to UTC without retaining `ZoneId`/calendar rules when needed can lose business meaning.

## 11. When Should You Create a Value Object?

Consider creating a VO when at least one of the following signs appears:

- A primitive is repeated across the codebase with **business semantics that need enforcement**.
- There are invariants, calculations, or comparison rules naturally tied to a value.
- Different ID types are all strings or UUIDs and are easily swapped by mistake.
- Data passes through multiple adapters with different units/formats.
- You find checks like `if (amount < 0)`, `parseDate(...)`, or `normalizeCountry(...)` duplicated across multiple use cases.
- Dedicated tests are needed for operations or boundary cases on a value.

Conversely, you do not need to create a class for every `boolean` or `int`. If a parameter only has local meaning, is simple, and has no special rules, a primitive may suffice. **The goal is to reduce ambiguity and protect business rules**, not maximize the number of files.

### Practical Refactoring Path

1. Pick one error-prone value, such as a price currently using `double` or a time currently using `String`.
2. Explicitly document its unit, validity conditions, operations, and equality semantics.
3. Create an immutable VO and tests for edge cases.
4. Gradually replace domain/use-case signatures using primitives with the VO.
5. Place mappings from HTTP/SQL/SDKs in adapters; keep framework types out of the domain.
6. Fix malformed data at the source and in integration tests instead of trying to “force” all external data into the VO.
7. Verify the Dependency Rule and run business tests to confirm behavior remains intact.

## 12. Self-Assessment Exercises

### Exercise A: Designing Money with Proper Units

Provider A sends `amount = 2500` with `currency = USD` under a cents convention; provider B sends `amount = "25.00"` with `currency = USD` under a dollars convention.

**Requirement:** Write mapping functions in each adapter so both produce the same `Money`. Explain why you cannot simply pass a raw `long` into the domain.

*Hint:* A maps via `Money.ofMinor(2500, USD)`, B via `Money.ofMajor("25.00", USD)`. Before mapping, confirm each provider's documentation regarding units and potential rounding.

### Exercise B: International Shipping Addresses

A form requires a ZIP code for all countries, so customers from regions without postal codes cannot complete checkout.

**Requirement:** Distinguish VO validation, country-specific validation in a policy/use case, and web form validation. Propose which required fields should be reconsidered.

*Hint:* `postalCode` should not be globally mandatory by default. A catalog/rule per country and carrier is needed; the VO keeps a minimal contract or uses a separate policy if the business domain requires it.

### Exercise C: Identifiers with the Same Storage Type

A use case takes `UUID orderId` and `UUID customerId`. A developer accidentally swaps their order when calling the repository, and tests miss it because both IDs are valid UUIDs.

**Requirement:** Change the signature to `OrderId` and `CustomerId`; identify what bugs still must be caught via authorization checks and integration tests.

*Hint:* Strong types prevent swapping ID kinds, but do not guarantee the caller is authorized to access a specific order.

### Exercise D: Adjacent Schedules and DST

Schedule A is `[09:00,10:00)`, schedule B is `[10:00,11:00)`, and schedule C is `[09:59,10:30)` on the same day and in a defined time zone.

**Requirement:** Determine which pairs overlap under the half-open convention. Then explain why entering 01:30 on a DST transition day may require an explicit offset choice.

*Hint:* A and B do not overlap; A and C overlap; B and C overlap. When clocks fall back, 01:30 can occur twice with two different offsets in some time zones.

### Exercise E: Clean Architecture Boundaries

A domain `Money` class imports `javax.persistence.Column` and calls an exchange-rate HTTP API inside `convert()`. The controller directly returns the `DeliveryOrder` entity as JSON.

**Requirement:** Redraw the responsibilities of the domain, application, persistence adapter, HTTP adapter, rate provider adapter, and composition root.

*Hint:* `Money` is a pure value with operations; the application calls `ExchangeRateProvider` via a port; the adapter fetches rates and feeds them to a domain policy; the persistence adapter handles SQL columns; the HTTP adapter outputs an intentional response DTO; the composition root supplies concrete implementations.

## 13. Key Takeaways

**Value Objects turn scattered data into typed, immutable business values with explicit behavior.** `Money` manages amounts along with currencies; `ShippingAddress` protects address structure within product scope; `OrderId` separates identifier types; `BookingWindow` establishes time boundaries and operations.

In Clean Architecture, **entities use VOs to protect business-level invariants**, **use cases orchestrate actions and obtain external data through ports**, and **adapters convert HTTP, persistence, and SDK formats**. Properly designing ownership, units, and semantics for each VO reduces bugs and narrows the scope of change when the UI, database, or framework is replaced.
