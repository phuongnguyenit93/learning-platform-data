# Units of Measurement, Value Domains, and Explicit Type Conversions

## 1. Data types need to describe value meaning

A type such as `int`, `long`, or `BigDecimal` tells how a number is represented in a program. Yet knowing a value is numeric is not enough to know what it means.

For example, all of the following values can be represented as numbers:

- 12 meters of length.
- 12 seconds of time.
- 12 kilograms of mass.
- 12 percent.
- 12,000 VND in payment money.

If all of these are `double` or `BigDecimal`, the compiler may allow adding meters to seconds or passing a monetary amount into a distance parameter. The program still compiles, yet the business meaning is wrong.

A good declarative system should describe:

- **Quantity:** length, mass, duration, temperature, currency, or speed.
- **Unit:** meter, kilometer, second, kilogram, degrees Celsius, or VND.
- **Value domain:** positive, non-negative, within a range, maximum digits, or allowed value set.
- **Conversion rules:** unit conversion, representation conversion, rounding, or normalization per published rules.

When this information becomes part of types and schemas, systems can catch more errors earlier, reduce implicit conversions, and clarify contracts between components.

## 2. Distinguishing representation, quantity, unit, and value domain

These concepts complement each other:

| Concept | Question | Example |
| --- | --- | --- |
| Representation type | In what data form is the value stored? | `int`, `long`, `BigDecimal` |
| Quantity | What does the value measure or describe? | Length, time, mass |
| Unit | According to what standard is the quantity expressed? | m, km, s, kg |
| Value domain | Which values are allowed? | Non-negative length, count from 1 to 500 |
| Conversion rules | How are representations or units converted? | km to m, string to decimal |

For example, a distance can be described as:

~~~text
Quantity: length
Representation: decimal
Unit: kilometre
Domain: greater than or equal to zero
Conversion: 1 km = 1000 m
~~~

Merely declaring type `decimal` does not express these constraints. Merely noting the unit in a variable name does not produce compile-time or runtime checks.

## 3. Quantities and dimensions

In metrology, dimension describes the physical nature of a quantity. Common base dimensions:

- Length: L.
- Mass: M.
- Time: T.
- Electric current: I.
- Thermodynamic temperature: Θ.
- Amount of substance: N.
- Luminous intensity: J.

Derived quantities are formed by multiplication or division:

| Quantity | Relationship | Dimension |
| --- | --- | --- |
| Area | Length × length | L² |
| Volume | Length³ | L³ |
| Velocity | Length / time | L/T |
| Acceleration | Velocity / time | L/T² |
| Density | Mass / volume | M/L³ |
| Force | Mass × acceleration | M·L/T² |

Dimensions help verify whether an expression makes physical sense. For example, you cannot add velocity to mass because the two quantities have different dimensions.

## 4. Units differ from dimensions

Two units can measure the same quantity yet have different scales:

- Meters and kilometers both measure length.
- Seconds and hours both measure time.
- Grams and kilograms both measure mass.

Conversely, two units can use the same numeric type yet measure different quantities. 5 meters and 5 seconds share the same numeric value but are not interchangeable.

A valid unit conversion must preserve the quantity while changing its representation:

~~~text
2.5 km = 2500 m
90 min = 5400 s
3 kg = 3000 g
~~~

You cannot convert meters to seconds using a scale factor. Relating two distinct quantities requires another model such as speed: time = distance / speed.

## 5. Why primitive numbers easily cause bugs

An API can accept two parameters of the same type:

~~~java
double calculateTravelCost(double distance, double pricePerHour) {
    return distance * pricePerHour;
}
~~~

This signature allows passing kilometers for `distance` when the function expects meters, or passing a per-kilometer price into `pricePerHour`. The compiler cannot tell them apart.

Another example:

~~~java
double distanceKm = 12.5;
double distanceMeters = 800;

double total = distanceKm + distanceMeters;
~~~

The expression is syntactically valid yet unit-inconsistent. The result `812.5` is meaningless unless both values are first converted to the same unit.

Variable names like `distanceKm` help human readers but do not guarantee every caller obeys the convention. Semantic types or value objects can embed units into function signatures.

## 6. Semantic types and value objects

Instead of passing bare numbers, create dedicated types for each concept:

~~~java
public record Length(BigDecimal metres) {
}

public record DurationValue(BigDecimal seconds) {
}

public record Mass(BigDecimal kilograms) {
}
~~~

A function can then require:

~~~java
Money calculateShippingCost(Length distance, Mass packageMass) {
    // Apply a shipping policy.
}
~~~

A `DurationValue` cannot be accidentally passed into a `Length` position without an explicit conversion or cast.

Value objects should:

- Be immutable after creation.
- Validate nulls and value domains in constructors or factories.
- Use names reflecting the quantity and canonical unit.
- Provide meaningful operations.
- Never expose mutable state.
- Clearly specify equality, comparison, and rounding.

A wrapper does not automatically make all operations safe. If a public constructor allows negative values or a method exposes bare numbers, the contract can still be broken. Encapsulate invariants and expose only valid operations.

## 7. Canonical internal units and boundary units

A common strategy is picking one canonical unit per quantity inside the domain:

| Quantity | Illustrative canonical unit |
| --- | --- |
| Length | Meter |
| Mass | Kilogram |
| Duration | Second or nanosecond depending on precision |
| Absolute temperature | Kelvin |
| Angle | Radian |

When receiving data, adapters convert from external units to the canonical unit. The core stores and computes under uniform rules. When returning data, adapters convert to the unit requested by the API or user.

~~~text
External input
  2.5 km
      |
      v
Explicit conversion
  2500 m
      |
      v
Domain calculation in canonical unit
      |
      v
Explicit output conversion
  8202.10 ft
~~~

Canonical units reduce the number of cases the core must handle. However, there is no universal canonical unit for all quantities; choose based on the domain and precision needs.

## 8. Linear conversions between units

For many measurement units, conversion takes the form of multiplying by a factor:

\[
v_{target} = v_{source} \times factor
\]

For example:

\[
1\ km = 1000\ m
\]

\[
3.2\ km = 3.2 \times 1000 = 3200\ m
\]

Converting back:

\[
v_{km} = \frac{v_m}{1000}
\]

Factors should be stored as typed constants with appropriate precision, not scattered as literals in multiple places.

Example length conversion table:

| Unit | Equivalent meters |
| --- | ---: |
| Millimetre | 0.001 |
| Centimetre | 0.01 |
| Metre | 1 |
| Kilometre | 1000 |
| Inch | 0.0254 |
| Foot | 0.3048 |

Do not use arbitrary rounded factors like `1 foot = 0.3 m` in calculations requiring accuracy. Use exact defined factors and round only at designated points.

## 9. Example value object for length in Java

A `Length` type can store internally in meters:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum LengthUnit {
    METRE("1"),
    KILOMETRE("1000"),
    CENTIMETRE("0.01"),
    MILLIMETRE("0.001"),
    FOOT("0.3048");

    private final BigDecimal metresPerUnit;

    LengthUnit(String metresPerUnit) {
        this.metresPerUnit = new BigDecimal(metresPerUnit);
    }

    BigDecimal metresPerUnit() {
        return metresPerUnit;
    }
}

public record Length(BigDecimal metres) {
    public Length {
        Objects.requireNonNull(metres, "metres");
        if (metres.signum() < 0) {
            throw new IllegalArgumentException("Length cannot be negative");
        }
        metres = metres.stripTrailingZeros();
    }

    public static Length of(BigDecimal value, LengthUnit unit) {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(unit, "unit");
        return new Length(value.multiply(unit.metresPerUnit()));
    }

    public BigDecimal in(
            LengthUnit unit,
            int scale,
            RoundingMode roundingMode) {
        return metres.divide(
            unit.metresPerUnit(),
            scale,
            roundingMode
        );
    }
}
~~~

Usage:

~~~java
Length route = Length.of(new BigDecimal("2.5"), LengthUnit.KILOMETRE);

BigDecimal metres = route.in(LengthUnit.METRE, 2, RoundingMode.UNNECESSARY);
BigDecimal feet = route.in(LengthUnit.FOOT, 3, RoundingMode.HALF_EVEN);
~~~

The internal value of `route` is `2500` meters. Converting to meters requires no rounding. Converting to feet may produce a non-terminating decimal or exceed desired precision, so the caller must specify scale and rounding mode.

This example chooses a non-negative length domain. Some domains allow signed offsets; in that case use a distinct type such as `SignedDistance` or `Displacement` rather than weakening `Length`'s invariant.

## 10. Not all unit conversions are pure multiplication

Some conversions are affine—combining multiplication with adding or subtracting an offset. Temperature is a key example.

Absolute temperature conversions:

\[
K = {}^\circ C + 273.15
\]

\[
{}^\circ F = {}^\circ C \times \frac{9}{5} + 32
\]

Therefore, Celsius and Fahrenheit cannot be handled solely by scaling factors.

For example:

- `0 °C` corresponds to `273.15 K` and `32 °F`.
- `100 °C` corresponds to `373.15 K` and `212 °F`.

In particular, distinguish absolute temperature from temperature difference:

- A difference of `1 °C` equals a difference of `1 K`.
- A difference of `1 °F` equals a difference of `5/9 K`.
- When converting absolute temperatures, include the offset.

Do not add two absolute temperatures as if they were two intervals. Define operations according to physical semantics.

## 11. Separate types for absolute temperature and temperature delta

The two concepts can be represented with two types:

~~~java
public record Temperature(BigDecimal kelvin) {
    public Temperature {
        Objects.requireNonNull(kelvin);
        if (kelvin.signum() < 0) {
            throw new IllegalArgumentException(
                "Absolute temperature cannot be below zero kelvin"
            );
        }
    }
}

public record TemperatureDelta(BigDecimal kelvinDifference) {
    public TemperatureDelta {
        Objects.requireNonNull(kelvinDifference);
    }
}
~~~

Meaningful operations:

- `Temperature + TemperatureDelta -> Temperature`.
- `Temperature - Temperature -> TemperatureDelta`.
- `TemperatureDelta + TemperatureDelta -> TemperatureDelta`.
- `Temperature + Temperature` is not a valid ordinary addition.

Type design catches nonsensical expressions right at compile time. Absolute value domains are also checked on instantiation.

## 12. Derived units and dimensional operations

When multiplying or dividing quantities, units must also be combined:

\[
speed = \frac{length}{duration}
\]

\[
area = length \times length
\]

\[
density = \frac{mass}{volume}
\]

For example:

~~~text
100 km / 2 h = 50 km/h
~~~

If converting units:

~~~text
50 km/h
= 50 × 1000 m / 3600 s
≈ 13.8889 m/s
~~~

A general measurement API can model `Unit`, `Quantity`, and dimensional arithmetic. In small business applications, dedicated value objects for `Length`, `DurationValue`, and `Speed` are usually clear enough. In scientific or engineering systems with many derived units, a specialized measurement library avoids rolling your own unit algebra.

## 13. Measurement libraries and JSR 385

The Java ecosystem has libraries for Units of Measurement. JSR 385 defines the Units of Measurement API; implementations such as Indriya provide unit representations, quantities, and conversions.

These libraries are useful when applications must handle:

- Multiple unit systems.
- Derived units and dimensional arithmetic.
- Complex conversions.
- Unit compatibility checking.
- Formatting and parsing quantities.

Do not build a general unit engine if the domain only has a few simple quantities. Conversely, do not maintain hundreds of scattered factors and conversions if the application handles many scientific quantities. Choose the abstraction level matching actual complexity.

## 14. Value domains are part of the type

Units tell what a value measures; value domains tell which values are valid.

Examples:

| Domain type | Value domain |
| --- | --- |
| `PositiveQuantity` | Greater than 0 |
| `NonNegativeLength` | Greater than or equal to 0 |
| `Percentage` | From 0 to 100 |
| `Probability` | From 0 to 1 |
| `Age` | From 0 to business limit |
| `PortNumber` | From 1 to 65535 |
| `PageSize` | From 1 to maximum supported |
| `TemperatureKelvin` | Non-negative |

If all of these are `int` or `BigDecimal`, every caller must remember to re-check. Value objects encapsulate the condition so every place shares the same rule.

## 15. Creating value-domain types in Java

Example positive quantity:

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than zero"
            );
        }
    }
}
~~~

Example percentage from 0 to 100:

~~~java
public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value);
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException(
                "Percentage must be between 0 and 100"
            );
        }
    }

    public static Percentage ofPercent(BigDecimal value) {
        return new Percentage(value);
    }
}
~~~

This `Percentage` type stores on a 0-to-100 scale. If an API or algorithm uses a ratio from 0 to 1, create a separate type such as `Fraction` or `Probability`. Never reuse the same `BigDecimal` for two conventions and rely on variable names.

## 16. Percentage and fraction do not share the same scale

Two values:

- 25%.
- 0.25 as a fraction.

may represent the same ratio yet do not have the same numeric value.

Conversion:

\[
fraction = \frac{percentage}{100}
\]

\[
percentage = fraction \times 100
\]

A common bug is taking 25 and multiplying directly by 100 when computing a percentage, even though 25 is already on the percentage scale. Type names and factory methods should make the scale explicit:

~~~java
public record Fraction(BigDecimal value) {
    public Fraction {
        Objects.requireNonNull(value);
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                "Fraction must be between zero and one"
            );
        }
    }

    public static Fraction ofDecimal(BigDecimal value) {
        return new Fraction(value);
    }
}

Percentage percent = Percentage.ofPercent(new BigDecimal("25"));
Fraction fraction = Fraction.ofDecimal(new BigDecimal("0.25"));
~~~

Avoid exposing public constructors that obscure the input unit. Use factory methods whose names clearly state how the input is interpreted.

## 17. Distinguishing type conversion from value-domain checking

Type conversion changes the representation or static type of data. Validation checks whether data is allowed in the domain.

For example:

- String `"42"` can be parsed into integer `42`.
- Integer `42` can be converted to `long`.
- Value `42` may be invalid if the domain only allows 1 to 10.

These three operations are distinct:

~~~text
"42" --parse--> 42L --domain validation--> Accepted

"500" --parse--> 500L --domain validation--> Rejected
~~~

Successful parsing does not prove a value is valid. A syntactically valid cast also does not prove no data was lost.

## 18. Numeric conversions in Java: widening and narrowing

Java allows certain widening primitive conversions:

~~~java
int count = 10;
long larger = count;
double approximate = larger;
~~~

Converting `int` to `long` loses no precision. Converting `long` to `double` can lose precision for very large integers because `double` represents all integers exactly only within a finite range.

Narrowing conversions can lose data:

~~~java
long value = 130;
byte narrowed = (byte) value;
~~~

The cast can produce a value other than 130 due to `byte` range overflow. Do not use casting as validation.

With `BigDecimal`:

~~~java
BigDecimal amount = new BigDecimal("12.75");
int exact = amount.intValueExact();
~~~

`intValueExact` throws `ArithmeticException` if there is a non-zero fractional part or the value cannot be represented as an `int`. This is the right choice when data loss is unacceptable.

## 19. Parsing external data must be explicit

Data from JSON, CSV, forms, or messages often arrives as strings or JSON primitives. Adapters should parse according to a defined contract:

~~~java
BigDecimal parseDecimal(String raw) {
    return new BigDecimal(raw);
}
~~~

Do not rely on the machine's default `NumberFormat` if formatting can vary by locale. For example:

- `1,234` can mean one thousand two hundred thirty-four.
- `1,234` can also mean one point two three four.

Machine-to-machine APIs should generally use locale-independent numeric rules, such as `.` as decimal separator and no grouping separators. UIs may format by locale for display, yet must conform to the API schema when sending data.

Parsing should report clear errors if a string is invalid, uses an unsupported unit, or contains extra characters.

## 20. Rounding is a business decision

A conversion can produce a non-terminating decimal or exceed stored precision:

\[
1 / 3 = 0.333333\ldots
\]

If the system truncates or rounds without a rule, different components can yield inconsistent results.

Common policies:

- `HALF_UP`: round toward nearest neighbor; ties round away from zero.
- `HALF_EVEN`: ties round toward the nearest even digit.
- `DOWN`: discard remainder toward zero.
- `FLOOR`: round toward negative infinity.
- `CEILING`: round toward positive infinity.
- `UNNECESSARY`: require exact arithmetic; throw if rounding is needed.

The chosen policy depends on the domain and business regulations. Do not pick `HALF_UP` or `HALF_EVEN` merely out of habit.

## 21. BigDecimal and scale

`BigDecimal` represents exact decimals with value and scale, yet equality has a subtle detail:

~~~java
new BigDecimal("1.0").equals(new BigDecimal("1.00")) // false
new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0 // true
~~~

`equals` compares both value and scale; `compareTo` compares numeric value. Value objects must define equality according to domain semantics.

Do not construct `BigDecimal` from `double` when preserving user-entered decimal values:

~~~java
new BigDecimal(0.1)
~~~

may contain the binary floating-point approximation. Use:

~~~java
new BigDecimal("0.1")
~~~

or `BigDecimal.valueOf(double)` when a `double` value has already been accepted under an appropriate contract.

## 22. Money is a special value domain

`Money` is not just a number. It includes at least:

- Amount.
- Currency code.
- Precision or minor unit rules.
- Rounding policy.

For example, `100 USD` and `100 VND` cannot be added directly without a conversion rule. Each currency has its own decimal digit and business rules.

A minimal type:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
~~~

Addition should require matching currencies:

~~~java
public Money add(Money other) {
    if (!currency.equals(other.currency)) {
        throw new IllegalArgumentException("Currency mismatch");
    }
    return new Money(amount.add(other.amount), currency);
}
~~~

Never auto-convert currencies inside addition. Foreign exchange conversion requires an exchange rate, rate source, effective timestamp, conversion direction, and rounding policy.

## 23. Currency conversion is not like physical unit conversion

1 km is always equal to 1000 m by definition. However, how many VND equal 1 USD depends on the market, rate provider, and timestamp.

A currency conversion result needs to retain provenance:

~~~java
public record ExchangeRate(
    Currency base,
    Currency quote,
    BigDecimal rate,
    Instant observedAt,
    String provider) {
}
~~~

Conversion must specify:

- Base currency and quote currency.
- Whether to multiply or divide.
- Timestamp when the rate applies.
- Bid, ask, or reference rate.
- Whether fees or spread apply.
- Result scale and rounding.

Because exchange rates are time-varying external data, fetching rates belongs in the application shell. The core can compute pure results given an explicit rate snapshot as input.

## 24. Points in time and durations are different types

A point in time and a duration are not interchangeable:

- `Instant` represents a point on the timeline.
- `Duration` represents an elapsed span of time between two points.
- `LocalDate` represents a calendar date without timezone.
- `LocalDateTime` represents local date and time without uniquely identifying an instant absent a zone/offset.
- `ZonedDateTime` carries timezone information.

For example:

~~~java
Instant startedAt = Instant.parse("2026-03-01T10:00:00Z");
Instant finishedAt = Instant.parse("2026-03-01T10:05:30Z");
Duration elapsed = Duration.between(startedAt, finishedAt);
~~~

`elapsed` is 5 minutes and 30 seconds. Never add a `Duration` to an integer assuming it is a timestamp without specifying units.

## 25. A calendar day is not always 24 hours

A calendar day in a timezone can have 23 or 25 hours during daylight saving time transitions. Therefore:

- "Add 24 hours" is duration arithmetic.
- "Tomorrow at the same local time" is timezone calendar arithmetic.

These two intents differ.

If a contract specifies a 48-hour deadline, use `Duration`. If it specifies expiring at 9:00 AM the next day in Vietnam time, use `LocalDate`/`LocalTime` with the appropriate `ZoneId`.

Never store `LocalDateTime` and implicitly treat it as UTC or an instant without a rule. Require an offset or timezone at the data boundary when the meaning is a global instant.

## 26. Data units: bits, bytes, and SI/IEC prefixes

In software systems, storage and throughput units are also easily confused:

- bit (`b`) differs from byte (`B`); 1 byte = 8 bits.
- `kB` in SI is 1000 bytes.
- `KiB` in IEC is 1024 bytes.
- `MB` and `MiB` also differ.
- `Mb/s` is megabits per second; `MB/s` is megabytes per second.

For example:

~~~text
100 Mb/s = 12.5 MB/s
1 MiB = 1,048,576 bytes
1 MB = 1,000,000 bytes
~~~

If an API accepts network speed named `bandwidthMbps` while the caller passes `MB/s`, calculations will be significantly wrong. Type names and units must be stated clearly.

## 27. Angles: units matter even with a special mathematical dimension

In mathematics, radians may be treated as dimensionless because they are a ratio of arc length to radius. Yet in applications, degrees and radians still carry different meanings:

\[
180^\circ = \pi\ rad
\]

If an API accepts `double angle`, a caller might pass degrees into a function expecting radians. An `Angle` type or explicit method names prevent mistakes:

~~~java
Angle angle = Angle.ofDegrees(new BigDecimal("90"));
double radians = angle.toRadians();
~~~

Do not base the need for a semantic type on whether a unit has a physical dimension.

## 28. Compound units and rate types

A rate expresses one quantity per unit of another:

- Price per kilometer.
- Requests per second.
- Bytes per second.
- Fuel consumption per 100 kilometers.

For example, `8 litres/100 km` is fuel consumption. Storing bare `8` in a generic decimal risks confusing it with `8 litres/hour`.

Dedicated value objects can be created:

~~~java
public record FuelConsumption(BigDecimal litresPer100Km) {
}

public record DataRate(BigDecimal bytesPerSecond) {
}
~~~

In domains with extensive rate math, numerators and denominators can be modeled via general quantity types. In smaller apps, specialized types are usually easier to understand than a custom generic unit engine.

## 29. SQL: column types and constraints alone do not carry full unit semantics

A database may declare:

~~~sql
CREATE TABLE shipment (
    id BIGINT PRIMARY KEY,
    distance_km DECIMAL(12, 3) NOT NULL,
    weight_kg DECIMAL(12, 3) NOT NULL,
    CHECK (distance_km >= 0),
    CHECK (weight_kg >= 0)
);
~~~

`DECIMAL` and `CHECK` constraints protect numeric representation and value domains. Yet the database still does not know `distance_km` is length and `weight_kg` is mass in a unit system unless the schema models that convention.

Unit suffixes on column names improve readability. You can supplement with comments, domain types, unit enums, or metadata tables when multiple units are needed.

If users can choose units, store both value and unit:

~~~sql
CREATE TABLE measurements (
    id BIGINT PRIMARY KEY,
    quantity_type VARCHAR(40) NOT NULL,
    numeric_value DECIMAL(24, 9) NOT NULL,
    unit_code VARCHAR(16) NOT NULL
);
~~~

The application must validate that `unit_code` is compatible with `quantity_type`. Never allow storing `"5 kg"` under `quantity_type = LENGTH`.

## 30. How should JSON and API schemas transmit units?

A payload containing only a number:

~~~json
{
  "distance": 12.5
}
~~~

does not say whether `12.5` is meters, kilometers, or miles.

Explicit contract:

~~~json
{
  "distance": {
    "value": "12.5",
    "unit": "km"
  }
}
~~~

Or if the API fixes one unit:

~~~json
{
  "distanceMeters": 12500
}
~~~

Both approaches can be valid. The first is more flexible but requires unit validation. The second is simpler for consumers, provided the unit remains fixed and documented.

For decimals requiring exact precision, decimal string representation in JSON prevents clients from altering values via binary floating point. The contract must define formatting, decimal point, and digit bounds.

## 31. Schemas can describe value domains

A request schema can describe:

- Numeric types.
- Minimum/maximum values.
- String lengths.
- Patterns.
- Enums.
- Required fields.
- Nested structures.

JSON Schema example:

~~~json
{
  "type": "object",
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 500
    },
    "distance": {
      "type": "object",
      "properties": {
        "value": {
          "type": "number",
          "minimum": 0
        },
        "unit": {
          "type": "string",
          "enum": ["m", "km", "mi"]
        }
      },
      "required": ["value", "unit"],
      "additionalProperties": false
    }
  },
  "required": ["quantity", "distance"]
}
~~~

The schema checks structure and basic value domains. Compatibility rules between quantity type and unit may require additional business validation. Do not assume declaring a unit enum alone guarantees every quantity/unit combination is valid.

## 32. Conversions at system boundaries

An architecture can separate responsibilities:

~~~text
JSON / CSV / SQL / Message
          |
          v
Parsing and structural validation
          |
          v
Explicit unit/type conversion
          |
          v
Domain value objects
          |
          v
Business rules
          |
          v
Output mapping and serialization
~~~

Adapters are responsible for converting external types into domain types. The domain should not receive `"12.5 km"` strings and parse them everywhere.

Similarly, when returning API responses, adapters convert domain values back to the published schema. If the API fixes meters, adapters always output meters; if the API supports multiple units, adapters output both `value` and `unit`.

## 33. Do not use variable names as a substitute for type contracts

Names like `amountInCents`, `distanceKm`, or `timeoutMs` help, yet are insufficient when multiple modules exchange data.

A dedicated type makes it explicit:

~~~java
public record Timeout(Duration value) {
    public Timeout {
        Objects.requireNonNull(value);
        if (value.isNegative() || value.isZero()) {
            throw new IllegalArgumentException(
                "Timeout must be positive"
            );
        }
    }
}
~~~

Function:

~~~java
Response callService(Endpoint endpoint, Timeout timeout) {
    // Execute request with an explicit duration.
}
~~~

Callers cannot pass an integer with unclear units into `timeout`. Factory methods can assist:

~~~java
Timeout timeout = new Timeout(Duration.ofMillis(500));
~~~

This represents units at the domain level instead of relying on implicit variable-name conventions.

## 34. Null, Optional, and value domains

`null` is often confused with zero or default values:

- No measurement taken.
- Measured and result is 0.
- Not applicable.
- Unknown.

These are distinct states. Do not replace every `null` with `0` if `0` has business meaning.

Use `Optional` in appropriate Java APIs, or an even clearer state type:

~~~java
public sealed interface MeasurementResult
        permits Measured, NotMeasured, NotApplicable {
}

public record Measured(Length value)
        implements MeasurementResult {
}

public record NotMeasured(String reason)
        implements MeasurementResult {
}

public record NotApplicable()
        implements MeasurementResult {
}
~~~

Such a type helps consumers handle all states thoroughly instead of guessing what `null` means.

## 35. Conversions must preserve invariants

After conversion, values must remain within valid domains:

- Non-negative lengths remain non-negative after conversion.
- Integer counts must not turn into fractions.
- Money must not exceed allowed precision.
- Absolute temperatures must not drop below the domain's physical bound.
- Speed calculations must not divide by a zero duration.

A conversion may produce an out-of-domain value due to rounding or bad inputs. Re-validate after conversion whenever invariants could be affected.

Do not silently clamp values:

~~~java
int safe = Math.max(0, input);
~~~

when business rules require rejecting negative inputs. Clamping is appropriate only when it is an explicitly published rule, such as UI volume sliders.

## 36. Schema evolution when changing units

Changing a field's unit is a contract change, even if the data type remains `number`.

For example, v1 returns:

~~~json
{
  "distance": 12.5
}
~~~

Consumers interpret it as kilometers. If the server switches to meters while keeping the same name and type, consumers will misinterpret the value without any parse error.

Ways to manage this:

- Name fields with units, such as `distanceMeters`.
- Send explicit `value` and `unit`.
- Version the schema when changing conventions.
- Maintain compatibility adapters for older consumers.
- Never change default units without announcement.

Similarly, changing currency scale, rounding rules, or percentage scales can be breaking changes even though JSON remains valid.

## 37. Testing unit conversions

Tests should cover:

1. Forward and reverse conversions between compatible units.
2. Zero and boundary values.
3. Multi-digit decimals.
4. Rounding rules at tie cases.
5. Absolute temperature vs. delta conversions.
6. Incompatible units must be rejected.
7. Unknown or malformed unit codes must be rejected.
8. Overflow or narrowing conversions must be detected.
9. Locale-aware vs. API-format parsing.
10. Serialization preserves units and scale per contract.

### Round-trip property

For a quantity and two compatible units:

\[
convert(convert(x, A, B), B, A) \approx x
\]

Results may only be approximate if conversions round. Tests must define tolerance or rounding policy; do not assert exact equality when the domain does not guarantee it.

### Dimensional checks

With unit-aware libraries, test that adding two quantities of different dimensions fails. With custom value objects, design APIs so no method accepts the wrong quantity type.

## 38. Complete example: receiving distance from API and computing shipping cost

Payload:

~~~json
{
  "distance": {
    "value": "2.5",
    "unit": "km"
  },
  "packageMass": {
    "value": "1.2",
    "unit": "kg"
  }
}
~~~

Boundary DTOs:

~~~java
public record QuantityRequest(String value, String unit) {
}

public record ShippingRequest(
        QuantityRequest distance,
        QuantityRequest packageMass) {
}
~~~

Adapter parsing and conversion:

~~~java
Length parseLength(QuantityRequest request) {
    BigDecimal value = new BigDecimal(request.value());
    LengthUnit unit = switch (request.unit()) {
        case "m" -> LengthUnit.METRE;
        case "km" -> LengthUnit.KILOMETRE;
        case "cm" -> LengthUnit.CENTIMETRE;
        default -> throw new IllegalArgumentException(
            "Unsupported length unit"
        );
    };
    return Length.of(value, unit);
}
~~~

Domain policy:

~~~java
public Money calculateShipping(
        Length distance,
        Mass packageMass,
        ShippingPolicy policy) {
    return policy.priceFor(distance, packageMass);
}
~~~

In this example, the parser does not accept arbitrary units; it maps only supported codes to unit types. The domain policy receives normalized `Length` and `Mass`. To add miles or pounds later, only the adapter and controlled conversion table change; pricing rules continue working with domain types.

## 39. Common anti-patterns

| Anti-pattern | Risk | Alternative |
| --- | --- | --- |
| Using `double` for all quantities | Mixing units and losing precision | Semantic types/value objects |
| Relying on variable names with unit suffixes | Callers can still pass wrong values | Dedicated types or quantity types |
| Adding values with different units | Meaningless results | Normalize to same unit first |
| Treating currency like a fixed physical unit | Ignores exchange rates and timestamps | `Money` + `ExchangeRate` snapshot |
| Using casts for range checking | Overflow or silent data loss | Exact conversions and validation |
| Rounding at multiple layers | Accumulated drift | Single clear rounding policy |
| Using `LocalDateTime` as an instant | Wrong without zone/offset | `Instant` or `ZonedDateTime` |
| Confusing `MB` with `MiB` | Wrong capacity/throughput | Explicit unit codes |
| Changing default units without versioning | Consumers misinterpret values | Version schema or unit field |
| Using `null` for multiple states | Ambiguous zero/unknown/not-applicable | Explicit result type |
| Building a generic unit library for a small domain | Unnecessary complexity | Specialized value objects |

## 40. Checklist for designing unit-aware types and schemas

When adding a quantity to a system, determine:

- What kind of quantity is it?
- Which units are accepted and returned?
- Does the domain have a canonical unit?
- Can values be negative, zero, or `null`?
- What are the min/max bounds and precision?
- Which operations are valid between quantities?
- Are conversions linear or offset-based?
- Is rounding needed, and at which layer is it applied?
- Do values depend on locale, timezone, or exchange rates?
- Do API/DB/schemas express units explicitly or fix them?
- At which boundary do parsing and validation occur?
- Does changing a unit require schema versioning?
- Are there tests for round-trips, dimension compatibility, and edge cases?

## Conclusion

Units of measurement, dimensions, and value domains are part of data meaning. With only primitive numbers, programs struggle to distinguish meters from seconds, percentages from fractions, money from counts, or instants from durations. Semantic types and value objects bring those distinctions into program contracts; schemas and database constraints add checks at storage and interchange boundaries.

Conversions should be explicit, preserve invariants, and follow clear precision policies. Physical unit conversions use defined factors; temperature requires offsets; currency requires timestamped exchange rates; time distinguishes instants from durations and calendar dates. When domain types, schemas, parsers, and adapters align on conventions, engines and compilers help catch errors before they become business discrepancies.
