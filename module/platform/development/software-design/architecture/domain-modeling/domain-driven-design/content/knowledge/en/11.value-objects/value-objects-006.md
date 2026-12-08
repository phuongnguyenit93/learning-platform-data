# Money, Quantity, Address, and Range in Domain Modeling

## Why Model Meaningful Values?

In a business system, many pieces of information look like simple data types yet actually carry critical rules. A monetary amount is always bound to a currency; a quantity must have a unit of measure; an address follows the representation of a country and its intended purpose; a range must explicitly state whether its bounds are inclusive or exclusive. If only `double`, `int`, or `String` are used, these rules are easily overlooked and different places may handle them inconsistently.

Domain-Driven Design (DDD) uses **Value Objects** to represent concepts defined by their constituent values and rules. Value Objects bring business meaning into the model: which currencies may be added together, which quantities are valid, which address contains enough information for a service, or whether a price falls within an applicable bracket.

This lesson focuses on four common value categories: **Money, Quantity, Address, and Range**. These are concrete examples for practicing how to design value objects with clear meaning, validity, and behavior before deciding how to persist them.

After this lesson, learners will be able to:

- Explain why a business value should be represented by a Value Object instead of a primitive type.
- Design `Money` with currency, safe arithmetic, and an explicit rounding policy.
- Design `Quantity` tied to a unit of measure and prevent operations between incompatible magnitudes.
- Model `Address` suited to country, intended purpose, and business context.
- Model numeric or date ranges with inclusive and exclusive boundary rules.
- Verify immutability, equality, validation, and how value objects map to persistence.

## Common Characteristics of Value Objects

Value Objects have no independent identity in the model. Two values are considered equivalent when the components meaningful to the business are equivalent. For instance, `Money(100, VND)` differs from `Money(100, USD)` because currency is an essential part of the value. Two addresses with the same components under the domain's comparison rules can be considered the same value, even if created at different times.

A well-designed value object typically has the following characteristics:

1. **Clear meaning:** the type name tells you what the value represents, such as `Money`, `Weight`, `PostalAddress`, or `DateRange`.
2. **Protected validity:** constructors or factories reject values that violate domain rules.
3. **Immutable:** after creation, the value is not modified in place; changes produce a new value object.
4. **Value-based comparison:** `equals` and `hashCode` reflect the components that define the value's meaning.
5. **Behavior close to data:** calculations and checks meaningful to the value live in the value object itself when appropriate.
6. **Storage-independent:** value objects can be embedded, stored across multiple columns, serialized, or computed; storage format does not determine domain nature.

Simply grouping a few fields into a class does not make a value object. The team must define meaning, validity conditions, and comparison rules. A `String` may suffice for free-form notes; however, if a postal code, email address, or account number has specific formatting rules and behavior, a dedicated domain type may be a better fit.

## Money: Amounts Always Travel with Currency

### Why Not Use Floating-Point Numbers for Money?

Money is a quantity with a unit. `100` lacks sufficient meaning without knowing whether it is 100 VND, 100 USD, or 100 EUR. Therefore, `Money` requires at least two components: an amount and a currency.

You should not use `float` or `double` to represent monetary amounts requiring exact calculations. These are binary floating-point types; many decimal numbers cannot be represented accurately in binary form. Small errors can accumulate through addition, multiplication, division, or rounding. In Java, `BigDecimal` is usually more suitable for monetary calculations, paired with a clearly defined scale and rounding policy.

### Business Rules for Money

Before writing a `Money` class, confirm:

- By which code is the currency identified, and is it on the supported list?
- Are negative amounts allowed? Adjustments, journal entries, or refunds may need negative numbers; incoming payment amounts may need to be positive.
- Do addition and comparison require the same currency?
- When multiplying by a rate or dividing, at which step do we round and by which rule?
- Should decimal places be stored per currency, per product, or per business regulation?
- When converting currencies, which exchange rate is used, at what effective timestamp, and from which rate source?

There is no single rounding rule that fits every business. One system may round per line item, another only on the invoice total; a financial domain may require distinct rules per transaction type. Policies must be confirmed with domain experts and applicable regulations.

### Money Example in Java

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency)
        implements Comparable<Money> {

    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        // Normalize scale so 10.0 and 10.00 have the same value representation.
        amount = amount.stripTrailingZeros();
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    public Money multiply(
            BigDecimal factor,
            int scale,
            RoundingMode roundingMode
    ) {
        Objects.requireNonNull(factor, "factor");
        Objects.requireNonNull(roundingMode, "roundingMode");
        BigDecimal result = amount.multiply(factor)
                .setScale(scale, roundingMode);
        return new Money(result, currency);
    }

    public boolean isNegative() {
        return amount.signum() < 0;
    }

    @Override
    public int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Money values must use the same currency");
        }
    }
}
```

This is a minimal value object example. A `record` generates `equals` and `hashCode` based on its components; normalizing `BigDecimal` in the constructor avoids unintended scale differences when comparing with `equals`. `compareTo` checks the currency first, because comparing 100 USD with 100 VND is meaningless without conversion.

The `multiply` method requires the caller to pass `scale` and `RoundingMode` so the rounding policy is never hidden. In real systems, teams typically encapsulate this policy into a service or specialized value object such as `TaxAmount`, `UnitPrice`, or `SettlementAmount`, depending on domain rules. Do not arbitrarily treat `Currency.getDefaultFractionDigits()` as the sole policy if the business has custom rounding rules.

### Currency Conversion Is Different from Adding Money

You cannot directly add `Money(100, USD)` and `Money(100, EUR)`. To convert, you need an exchange rate with a clear source, effective time, and conversion direction. An exchange rate can be modeled as a value object:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record ExchangeRate(
        Currency baseCurrency,
        Currency counterCurrency,
        BigDecimal rate
) {
    public ExchangeRate {
        Objects.requireNonNull(baseCurrency, "baseCurrency");
        Objects.requireNonNull(counterCurrency, "counterCurrency");
        Objects.requireNonNull(rate, "rate");
        if (baseCurrency.equals(counterCurrency)) {
            throw new IllegalArgumentException("Currencies must differ");
        }
        if (rate.signum() <= 0) {
            throw new IllegalArgumentException("Rate must be positive");
        }
    }
}
```

This example shows only the currency pair and rate. A real transaction model usually also needs the effective timestamp, rate source, rate type, and rounding policy. You should not fetch the latest exchange rate when re-reading past transactions if the business requires preserving the rate at the time the transaction occurred.

### Common Mistakes with Money

| Mistake | Consequence | Fix |
|---|---|---|
| Storing monetary amounts as `double` | Decimal precision errors and missing currency unit | Use `BigDecimal` paired with currency |
| Adding two amounts of different currencies | Meaningless result | Enforce same currency or perform explicit conversion with a defined rate |
| Rounding at every step without policy | Total discrepancies and hard reconciliation | Define rounding point and mode per business rules |
| Treating all money as non-negative | Unable to represent adjustments or negative entries | Place rules on specific domain types like `PaymentAmount` or `RefundAmount` |
| Using current prices to reconstruct past transactions | Loses committed value at transaction time | Store price and currency snapshots per policy |

## Quantity: Quantities Must Have a Unit of Measure

### A Number Alone Cannot Describe a Quantity

`5` could mean 5 pieces, 5 kilograms, 5 liters, or 5 hours. If only a number is stored, the system may add or compare quantities of incompatible natures. A `Quantity` must pair the numeric value with a unit of measure and appropriate conversion rules.

Units typically belong to a **dimension** such as count, mass, volume, length, or time. Only units of the same dimension can be converted or added together. 500 grams can be converted to 0.5 kilograms; 500 grams cannot be added to 0.5 liters.

### Business Questions to Confirm

- Can a quantity be zero or negative? Order quantities usually must be greater than 0, whereas inventory or stock count discrepancies may be 0 or negative depending on the model.
- Are fractional parts allowed? Items sold by the piece may require integers; weighed goods may allow decimals.
- Which units are accepted for each product or service?
- Are unit conversions exact or do they require precision and rounding?
- Is the base unit chosen by business rule, warehouse, or supplier?
- Does a packaging unit like a box contain a fixed number of pieces or depend on the batch?

Do not build one shared `Quantity` type with identical rules if different concepts have different policies. `OrderQuantity`, `StockQuantity`, `Duration`, or `Weight` can be separate value objects, even though each contains a number and a unit.

### Quantity Example with Dimensions and Conversion

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.Objects;

enum Unit {
    PIECE("COUNT", "1"),
    GRAM("MASS", "0.001"),
    KILOGRAM("MASS", "1"),
    MILLILITER("VOLUME", "0.001"),
    LITER("VOLUME", "1");

    private final String dimension;
    private final BigDecimal factorToBase;

    Unit(String dimension, String factorToBase) {
        this.dimension = dimension;
        this.factorToBase = new BigDecimal(factorToBase);
    }

    String dimension() {
        return dimension;
    }

    BigDecimal factorToBase() {
        return factorToBase;
    }
}

public record Quantity(BigDecimal amount, Unit unit) {
    public Quantity {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(unit, "unit");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
    }

    public Quantity convertTo(Unit target) {
        Objects.requireNonNull(target, "target");
        if (!unit.dimension().equals(target.dimension())) {
            throw new IllegalArgumentException("Incompatible dimensions");
        }

        BigDecimal baseAmount = amount.multiply(unit.factorToBase());
        BigDecimal converted = baseAmount.divide(
                target.factorToBase(), MathContext.DECIMAL128);
        return new Quantity(converted, target);
    }

    public Quantity add(Quantity other) {
        Quantity converted = other.convertTo(unit);
        return new Quantity(amount.add(converted.amount), unit);
    }
}
```

In this example, `GRAM` and `KILOGRAM` share the mass dimension; `MILLILITER` and `LITER` share the volume dimension. `convertTo` converts through the dimension's base unit, then into the target unit. `MathContext.DECIMAL128` is an illustrative precision choice; the application must determine precision, scale, and rounding at the appropriate business boundary.

The constructor allows a quantity of 0 and rejects negative numbers. If an order quantity must be strictly greater than 0, create a separate `OrderQuantity` type to enforce that rule. If the system needs to represent negative inventory adjustments, use a concept like `StockDelta` rather than relaxing rules for every quantity type.

The enum example has only a small set of units. Real systems may require packaging units, different measurement systems, product-specific conversion factors, or variable conversions. For instance, a box may hold 12 or 24 items depending on packaging specs; that factor belongs to packaging specifications, not to a global conversion factor on `Unit`.

### Common Mistakes with Quantity

| Mistake | Consequence | Fix |
|---|---|---|
| Storing quantity without unit | Unknown what magnitude is being measured | Pair quantity with unit and dimension |
| Adding mass and volume | Meaningless result | Permit operations only across compatible dimensions |
| Assuming all quantities are integers | Cannot represent fractional weights or volumes | Determine precision by item type and workflow |
| Using one quantity type for all use cases | Negative, zero, and rounding rules get mixed | Create dedicated domain types when policies differ |
| Converting packaging units via global fixed factors | Wrong when pack size depends on product or batch | Place pack specification on the model that owns it |

## Address: Addresses Depend on Country and Purpose

### No Single Address Structure Fits Everywhere

Addresses are often represented with multiple components such as address lines, ward/commune, district, province/city, postal code, and country. Yet order, naming, and required fields vary by country. Some places rely on postal codes for primary routing; others may not use postal codes. Some addresses need building names, floors, apartment numbers, or delivery instructions.

Therefore, `Address` should reflect the purpose of its bounded context. A shipping address on an order can be a snapshot at the time of placement. A customer's contact address may be updated and verified in CRM. A pickup/drop-off location may have an identity, coordinates, operating hours, and its own lifecycle; in that case it may be an entity rather than a value object.

### Decisions to Clarify

- Is the address used for shipping, invoicing, contact, verification, or routing?
- Which countries are supported and which fields are required in each country?
- Are multiple address lines allowed?
- Does the raw user input need to be stored verbatim for reconciliation?
- Should whitespace, letter casing, punctuation, or abbreviations be normalized?
- Could normalization alter official spellings or deliverability?
- Does the address need verification by an external service? Is the verification result a separate value?

You should not automatically strip accents, expand abbreviations, or normalize place names if doing so could distort the real address. Normalization should follow explicit rules and retain raw data when needed.

### PostalAddress Example

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public record PostalAddress(
        List<String> lines,
        String locality,
        String region,
        String postalCode,
        String countryCode
) {
    public PostalAddress {
        Objects.requireNonNull(lines, "lines");
        lines = lines.stream()
                .map(PostalAddress::requireText)
                .toList();
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("At least one address line is required");
        }
        locality = optionalText(locality);
        region = optionalText(region);
        postalCode = optionalText(postalCode);
        countryCode = requireCountryCode(countryCode);
    }

    private static String requireText(String value) {
        Objects.requireNonNull(value, "address line");
        String normalized = value.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Address line cannot be blank");
        }
        return normalized;
    }

    private static String optionalText(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        return value.trim();
    }

    private static String requireCountryCode(String value) {
        Objects.requireNonNull(value, "countryCode");
        String code = value.trim().toUpperCase(Locale.ROOT);
        if (!code.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("Expected a two-letter country code");
        }
        return code;
    }
}
```

This is a simple example using a two-letter country code. It avoids forcing `locality`, `region`, or `postalCode` to be mandatory, as these fields can be optional depending on the country. In a production system, validate according to country and intended purpose rather than treating this constructor as a global rule set.

`List.copyOf` or `Stream.toList()` prevents the address line list from being mutated via external references; in this example `toList()` returns an unmodifiable list. Trimming leading/trailing whitespace is light normalization. The record's equality relies on those normalized fields; if the business wants to treat two different spellings as the same address, define an explicit canonicalization algorithm or verification workflow rather than inferring sameness solely from similar strings.

### Is Address Always a Value Object?

No. On an order, the shipping address is typically a captured value preserving proof of where the customer requested delivery at placement time. Changing the address creates a new value on the order according to policy. In a location management system, a location may have a `LocationId`, verification status, change history, and be referenced by many workflows; that concept may be an entity. Decide based on context and lifecycle.

## Range: Ranges Must Specify Boundary Rules

### A Range Is Not Just Two Numbers

A range must specify at least a lower bound, an upper bound, and whether each bound is included. The interval from 10 to 20 could mean `[10, 20]`, `[10, 20)`, `(10, 20]`, or `(10, 20)`. These notations indicate whether the lower and upper bounds are inclusive (`[`, `]`) or exclusive (`(`, `)`).

Boundary rules can change business outcomes. If two pricing tiers are split into `0 up to under 100` and `100 up to under 500`, the exact value 100 belongs only to the second tier. If both ranges included 100, a single value would match two tiers simultaneously.

### Generic Range Example

```java
import java.util.Objects;

public record Range<T extends Comparable<? super T>>(
        T lower,
        boolean lowerInclusive,
        T upper,
        boolean upperInclusive
) {
    public Range {
        Objects.requireNonNull(lower, "lower");
        Objects.requireNonNull(upper, "upper");

        int order = lower.compareTo(upper);
        if (order > 0 || (order == 0 && !(lowerInclusive && upperInclusive))) {
            throw new IllegalArgumentException("Invalid range boundaries");
        }
    }

    public boolean contains(T value) {
        Objects.requireNonNull(value, "value");
        int lowerComparison = value.compareTo(lower);
        int upperComparison = value.compareTo(upper);

        boolean aboveLower = lowerInclusive
                ? lowerComparison >= 0
                : lowerComparison > 0;
        boolean belowUpper = upperInclusive
                ? upperComparison <= 0
                : upperComparison < 0;

        return aboveLower && belowUpper;
    }
}
```

`Range` requires type `T` to be comparable and disallows null bounds. A range with equal bounds is valid only when both bounds are inclusive; in that case the range contains exactly one value. If the business needs unbounded open ranges or empty ranges, extend the model with explicit rules rather than using `null` with implicit meaning.

Usage example:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

Range<BigDecimal> discountBand = new Range<>(
        new BigDecimal("100"), true,
        new BigDecimal("500"), false
);

boolean appliesAt100 = discountBand.contains(new BigDecimal("100")); // true
boolean appliesAt500 = discountBand.contains(new BigDecimal("500")); // false

Range<LocalDate> bookingWindow = new Range<>(
        LocalDate.of(2026, 1, 1), true,
        LocalDate.of(2026, 2, 1), false
);
```

For monetary values, you can use `Range<Money>` because `Money` implements `Comparable` and checks currency during comparison. Both bounds and the queried value must share the same currency; otherwise comparison is rejected. If the domain requires price ranges to always share a single currency, a dedicated `MoneyRange` can enforce that condition upon creation.

### Date and Time Ranges

For booking schedules, half-open intervals `[start, end)` are often useful: the start date is included, and the end date is excluded. Two bookings `09:00–10:00` and `10:00–11:00` can sit back-to-back without overlapping. However, an equipment rental policy might charge for the return day too; a contract may have an inclusive end date. Always confirm the rule with the business.

Distinguish `LocalDate`, `LocalDateTime`, and `Instant` by meaning:

- `LocalDate` represents a calendar date without time or time zone.
- `LocalDateTime` represents a local date and time without identifying a unique point on the global timeline.
- `Instant` represents a specific point on the global timeline.

If a time range involves scheduling at a physical location, time zones and daylight saving time rules can affect interpretation. Do not choose a temporal type based merely on display format.

### Ranges in Policies

`Range` can be used to model:

- Discount thresholds based on order total.
- Eligible age brackets for a program.
- Effective date ranges for a contract or policy.
- Weight or package dimension limits.
- Inventory alert thresholds.

A set of ranges in a policy often needs additional rules for non-overlapping intervals, no gaps, priority ordering, or unbounded intervals. `Range.contains()` only answers whether a value lies in a single range; it does not guarantee that an entire set of ranges is consistent. Validating a collection of ranges belongs to the value object or aggregate managing that policy.

## Combining Value Objects in a Domain Model

Value objects often work together to represent a complete rule. For example, a line item has a quantity, unit price, and line total. If quantity has a unit of measure and unit price is money per unit, multiplication must ensure unit compatibility and proper rounding policy.

```java
public record OrderLineValue(
        Quantity quantity,
        Money unitPrice,
        Money lineTotal
) {
    public OrderLineValue(Quantity quantity, Money unitPrice, int scale) {
        this(
                quantity,
                unitPrice,
                unitPrice.multiply(quantity.amount(), scale,
                        java.math.RoundingMode.HALF_UP)
        );
    }

    public OrderLineValue(Quantity quantity, Money unitPrice, Money lineTotal) {
        this.quantity = java.util.Objects.requireNonNull(quantity);
        this.unitPrice = java.util.Objects.requireNonNull(unitPrice);
        this.lineTotal = java.util.Objects.requireNonNull(lineTotal);
        if (lineTotal.isNegative()) {
            throw new IllegalArgumentException("Line total cannot be negative");
        }
    }
}
```

This snippet only illustrates combining value objects; it assumes `quantity.amount()` can be multiplied directly by the unit price and ignores unit conversion. A real model needs to specify which unit the unit price applies to, such as VND/kg or USD/piece, and define the rounding policy for the line item. Not every `Quantity` can be validly multiplied by every `Money`.

A clearer expression in the domain could be a `UnitPrice` carrying money per specific unit of measure, or a behavior on `OrderLine` that computes the total according to policy. Domain type names should clarify units and meaning rather than leaving readers to guess from multiplying two numbers.

## Choosing Where to Place Rules and Where to Persist

### Rules Belonging to the Value Object

Put rules that directly define the validity or operations of the value itself inside the value object:

- `Money` checks currency, same-currency addition, and comparisons.
- `Quantity` checks unit compatibility and conversion within the same dimension.
- `PostalAddress` checks minimal structure and safe policy-based normalization.
- `Range` checks boundary ordering and determines whether a value falls within the range.

### Rules Belonging to the Entity or Aggregate

Rules that depend on the state and relationships of multiple concepts should live in the responsible entity or aggregate:

- Whether an order can be confirmed depends on order status and its line items.
- Which discount tier applies may depend on customer tier, timing, products, and promotion policies.
- Whether an address can be used for delivery may depend on service zones and shipping carriers.
- Whether a price tier can be added to a price list may depend on existing brackets and non-overlap rules.

Do not put every policy into a value object's constructor. A value object should protect its own intrinsic validity; decisions depending on external data or state should be handled by the component that owns that rule.

### Mapping Value Objects to Persistence

Value Objects do not have to correspond to separate tables. Depending on the database and query needs, you can:

- Store `Money` as two columns for amount and currency code in the owning entity's table.
- Store `Address` as embedded columns or a JSON structure if suited to query needs and schema control.
- Store `Quantity` as amount and unit code; ensure unit codes and conversion rules are managed consistently.
- Store `Range` as boundary columns and inclusive/exclusive flags, or represent it with a structure suited to the data store.

When storing snapshots, determine what data must be retained to reconstruct the decision at transaction time. For instance, an order may need to keep the locked-in shipping address and unit price even if the customer profile or catalog changes later.

Do not let ORM annotations, table layouts, or JSON dictate the meaning of a value object in reverse. The domain model should express the rules; the persistence mapper translates to the storage structure.

## Common Mistakes When Designing Value Objects

| Mistake | Consequence | Remedy |
|---|---|---|
| Using primitives for every value | Loses units, semantics, and rules | Create value objects with clear domain names |
| Using `double` for money | Representation errors and hard-to-control rounding | Use `BigDecimal` with an explicit policy |
| Allowing addition of different currencies | Meaningless result | Require same currency or convert with an explicit exchange rate |
| Using a `Quantity` without a dimension | Can add incompatible magnitudes | Attach unit and dimension |
| Assuming addresses share one structure across all countries | Rejects valid addresses or loses data | Validate by country and intended purpose |
| Over-normalizing addresses | May alter official names or corrupt delivery instructions | Normalize only per confirmed policy and keep raw input when needed |
| Failing to specify `Range` boundaries | Boundary values get applied twice or skipped | Choose inclusive/exclusive and validate the entire set of ranges |
| Making value objects depend on a database | Hard to reuse and test domain rules | Keep the domain model independent of persistence |
| Putting system-wide policies into a value object | Value becomes coupled to external state | Place rules in the appropriate aggregate or domain service |

## Value Object Review Checklist

Before using a value object in the model, check:

- [ ] The type name clearly expresses business meaning.
- [ ] All components constituting the value are fully identified.
- [ ] Constructors or factories reject invalid states.
- [ ] Equality and hash code are based on meaningful values.
- [ ] The object is immutable or has clear mutation safeguards.
- [ ] Operations validate units, currencies, and compatibility conditions.
- [ ] Rounding and precision policies are defined at the right boundaries.
- [ ] Range boundaries are explicitly described as inclusive or exclusive.
- [ ] Rules depending on external state live in the appropriate entity, aggregate, or domain service.
- [ ] The model is not driven by how an ORM or database stores data.
- [ ] Examples and edge cases exist to verify with domain experts.

## Conclusion

Money, Quantity, Address, and Range demonstrate that Value Objects can protect highly specific domain rules. Money needs currency and calculation policies; quantities need units and dimensions; addresses need structures suited to country and purpose; ranges need explicit boundary rules. When these rules live inside immutable domain types with proper equality and behavior, the model becomes easier to understand and far more reliable. Afterward, the team can map values to databases as needed without losing business meaning.
