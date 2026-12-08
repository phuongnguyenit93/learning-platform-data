# Units of Measure

## Units of Measure in a DSL Type System

A domain-specific language (DSL) often works with quantities that carry units such as length, mass, time, temperature, velocity, area, volume, energy, or currency. If the system represents every value solely as an integer or floating-point number, many operations still execute even when they make no sense in the domain.

For example, a shipping fee calculation system might store mass in kilograms, distance in kilometers, and time in minutes. If an expression adds mass to distance, arithmetic addition can still run when both are floating-point numbers. Yet the result is not a meaningful quantity. A type system supporting units of measure can catch that error before the program is executed.

A **unit of measure** is a standard used to express the magnitude of a quantity. A **quantity** is a value accompanied by a unit, such as 5 meters, 12 seconds, or 3 kilograms. In a DSL, units can participate in the type system to distinguish quantities, restrict valid operations, support conversions, and make expressions closer to how domain experts think.

A DSL can support units of measure at several levels:

- Allowing units in literals and converting them to a canonical unit during analysis.
- Attaching units to data types to check compatibility at compile time.
- Representing quantities with both numeric values and units at runtime.
- Supporting conversions, dimensional checking, and rounding rules.
- Integrating units into the domain model, APIs, persisted data, and display interfaces.

The goal is not merely to allow writing `5 km` instead of `5000 m`. A good design prevents confusion between quantities, clarifies calculation rules, and preserves data meaning from when the DSL is written through execution.

## Distinguishing Quantity, Value, Unit, and Dimension

These four concepts are closely related but not identical.

| Concept | Meaning | Example |
|---|---|---|
| Quantity | A measurable property of an object or phenomenon | Length, mass, time |
| Numeric value | The number used to express magnitude | 5, 12.5, 300 |
| Unit | The standard used to express a quantity | m, km, s, kg |
| Dimension | The nature of the quantity, independent of a specific unit | Length, time, mass |

For example, 5 kilometers and 5000 meters have different numeric values and units, yet express the same length. Both have the dimension of length. Conversely, 5 kilograms and 5 kilometers have the same numeric value but different dimensions, so they cannot substitute for one another.

A quantity is typically a numeric value combined with a unit and sometimes precision or measurement uncertainty. In a DSL, the quantity type can store or infer this information.

### Units and Dimensions

A unit is how a quantity is quantified; a dimension describes the kind of quantity. One dimension can have multiple equivalent units under a conversion system.

- The length dimension can use meters, kilometers, centimeters, or inches.
- The time dimension can use seconds, minutes, hours, or days.
- The mass dimension can use kilograms, grams, or pounds.
- The velocity dimension can use meters per second or kilometers per hour.

Two units of the same dimension can convert into each other if a conversion relationship is defined. Two units of different dimensions generally cannot be converted directly.

Avoid using "unit" and "dimension" interchangeably. A type system that only checks unit names may miss cases where two different units share the same dimension, or fail to notice two numbers of the same type representing incompatible quantities.

### Dimensionless Quantities

Some quantities have no dimension, such as ratios, factors, or iteration counts. However, "dimensionless" does not mean every dimensionless value has the same meaning.

Discount rates, friction coefficients, and angles measured in radians may all be considered dimensionless in dimensional analysis, yet they should not automatically substitute for one another. A DSL can use dedicated domain types such as Percentage, Ratio, Count, or Angle to preserve semantic meaning.

## Unit Systems and Base Units

To check and convert quantities, a DSL needs a unit reference system. A common choice is based on the International System of Units (SI), though a DSL can add domain units or adopt another system when needed.

SI base units include:

| Base Quantity | SI Unit | Symbol |
|---|---|---|
| Length | meter | m |
| Mass | kilogram | kg |
| Time | second | s |
| Electric current | ampere | A |
| Thermodynamic temperature | kelvin | K |
| Amount of substance | mole | mol |
| Luminous intensity | candela | cd |

From base units, derived units can be formed:

| Quantity | Unit | Expression in Base Units |
|---|---|---|
| Area | square meter (m²) | m × m |
| Volume | cubic meter (m³) | m × m × m |
| Velocity | meter per second (m/s) | m / s |
| Acceleration | meter per second squared (m/s²) | m / s² |
| Force | newton (N) | kg × m / s² |
| Energy | joule (J) | kg × m² / s² |
| Power | watt (W) | kg × m² / s³ |
| Pressure | pascal (Pa) | kg / (m × s²) |

A type system can describe dimensions using exponents of base dimensions. For example, velocity has dimension vector `Length^1 × Time^-1`; acceleration has `Length^1 × Time^-2`; force has `Mass^1 × Length^1 × Time^-2`.

### Base Units and Internal Canonical Units

A DSL can choose an internal canonical unit for each dimension. For example, all lengths are normalized to meters, time to seconds, and mass to kilograms. When reading literals, the frontend converts values to the canonical unit or stores conversion factors for runtime handling.

The internal canonical unit does not have to be an SI unit in every domain. A trading system may use a standard currency unit per transaction; a CAD drawing DSL may store lengths in millimeters; a mapping system may store coordinates by its own convention. What matters is that canonical units and conversion rules are published, consistent, and do not lose required precision.

## Representing Units in DSL Syntax

A DSL can allow units to appear directly in literals to keep expressions readable.

    distance = 12 km
    duration = 30 min
    mass = 4.5 kg
    speed = 80 km/h
    temperature = 25 degC

This is illustrative syntax. The language must specify whether units are written adjacent to numbers or separated by whitespace, whether unit names are case-sensitive, and which symbols are accepted.

### Literals with Units

A unit literal consists of a numeric part and a unit part. The lexer can recognize it as a single quantity literal token, or tokenize the number and unit separately for the parser to combine.

Simplified grammar:

    quantityLiteral = number, unit ;
    unit = unitName | compoundUnit ;
    compoundUnit = unitName, "/", unitName ;

If complex unit expressions are permitted, the grammar can support multiplication, division, and exponentiation:

    unitExpression = unitFactor, { ( "*" | "/" ), unitFactor } ;
    unitFactor = unitName, [ "^", integer ] ;

This is only a syntax sketch. Precedence, parentheses, negative exponents, and how division in units is distinguished from division in expressions must be defined.

### Whitespace and Unit Notation

Several conventions can be chosen:

- `12 km`: number and unit symbol separated by whitespace.
- `12km`: number and unit written adjacent.
- `12 kilometer`: using the full unit name.
- `12 kilometers`: allowing plural forms for natural language readability.

In technical DSLs, standard symbols usually keep the parser simple and reduce ambiguity. Full unit names can be supported as aliases if user-friendliness is needed.

Distinguish the literal `12 m` from the expression `12 * m`. If `m` is a variable or constant name in the DSL, the two forms can mean different things. The grammar must define whether a unit is recognized as a literal suffix or as a separate expression.

### Case Sensitivity

Unit symbols can be case-sensitive. For example, `m` usually represents meters, while `M` may be used for prefixes or other units depending on conventions. `s` is seconds; `S` can represent siemens. Therefore, a DSL must decide whether matching unit symbols is case-sensitive.

If a DSL is generally case-insensitive for domain names, units can be an explicitly specified exception. Unit symbols should not be automatically lowercased because doing so can change their meaning.

### Aliases and Display Names

One unit can have multiple spellings: `m` and `meter`, `kg` and `kilogram`, `min` and `minute`. A DSL can allow aliases while normalizing them to a canonical identifier in the model.

Example hypothetical syntax:

    unit meter = "m"
    alias "metre" -> meter
    alias "meters" -> meter

If user-declared aliases are allowed, avoid name collisions, alias cycles, and one alias pointing to multiple different units.

## Quantity Types and Unit-Aware Type Systems

A regular numeric type like Integer or Decimal describes only storage representation, not the quantity that the number represents. A unit-aware type system must express both the numeric type and the unit or dimension.

A quantity type can be envisioned as:

    Quantity<NumericType, Unit>

Examples:

    Quantity<Decimal, Meter>
    Quantity<Decimal, Second>
    Quantity<Decimal, Kilogram>
    Quantity<Decimal, MeterPerSecond>

`Quantity<Decimal, Meter>` and `Quantity<Decimal, Second>` are incompatible even though both use Decimal internally.

### Unit-Based Compatibility Checking

A DSL can apply the following rules:

- Two quantities of the same dimension can be compared after converting to the same unit.
- Two quantities of different dimensions cannot be compared directly.
- Addition and subtraction require both quantities to have the same dimension.
- Multiplication combines the dimensions of both operands.
- Division subtracts the denominator's dimension exponents from the numerator's.
- Exponentiation to an integer power multiplies dimension exponents by that power.
- Certain mathematical functions accept only dimensionless quantities or a specific domain type.

Examples:

    3 m + 20 cm       // valid, result has length dimension
    5 kg + 2 kg       // valid, result has mass dimension
    3 m + 2 s         // error: different dimensions
    10 m / 2 s        // valid, result has velocity dimension
    4 m * 3 m         // valid, result has area dimension

Which unit represents the concrete result depends on DSL rules: keeping the left operand's unit, choosing a canonical unit, or using a normalized unit form.

### Static Type Checking

If units are known from literals and declarations, the compiler or semantic analyzer can check operations before running.

    let distance: Length = 12 km
    let duration: Time = 30 min
    let speed: Velocity = distance / duration

    let invalid = distance + duration

The `invalid` expression must be rejected because Length and Time have different dimensions. The system can report the error right at the addition operator, along with information on the two types being combined.

Static type checking is advantageous when DSL rules are stable and variable units can be inferred. If units are known only from external data or runtime configuration, the system may need runtime checking.

### Type Inference

Users do not necessarily have to declare units on every variable if the system can infer them from expressions.

    let distance = 12 km
    let time = 30 min
    let speed = distance / time

The system can infer distance is Length, time is Time, and speed is Velocity. Type inference keeps syntax concise, but diagnostics need to state the inferred types and reason when operations are incompatible. For complex APIs, explicit type declarations should be allowed when needed.

### Static Checking and Runtime Checking

Static checking catches errors before a program is executed or deployed. Runtime checking validates conditions based on actual data. Both can be necessary.

For example, a DSL can statically verify that `order.total` has type Money and `shipment.fee` accepts Money. However, whether a customer actually holds VIP tier depends on data at runtime. Good design separates structural or type errors detectable early from business conditions known only with live data.

## Mathematical Rules for Units

Units are not merely labels attached after a number. When performing operations, the system must compute dimensions according to consistent rules.

### Addition and Subtraction

Addition or subtraction requires quantities of the same dimension. Units may differ if convertible.

    2 m + 30 cm = 2.3 m

Both operands are lengths. The DSL can convert 30 cm to 0.3 m before adding, or express the result in a chosen unit.

Conversely:

    2 m + 3 kg

is invalid because length and mass have different dimensions.

### Multiplication

Multiplication combines dimensions:

    3 m * 4 m = 12 m^2
    5 kg * 2 m/s = 10 kg*m/s

The result can be area or another derived quantity. The system can normalize unit expressions to compare equivalent representations.

### Division

Division takes the difference of dimension exponents:

    100 m / 20 s = 5 m/s

When dividing two quantities of the same dimension, the result is dimensionless:

    10 m / 2 m = 5

However, a dimensionless result may need to retain a domain type, such as Ratio or ScaleFactor, rather than simply becoming an ordinary Decimal.

### Powers and Roots

If a quantity is raised to an integer power, each dimension exponent is multiplied by that exponent:

    (3 m)^2 = 9 m^2

Square roots can produce fractional exponents. A DSL may support roots only when the result has a valid dimension under its policy. If only integer powers are supported, the grammar and type checker must state that limit clearly.

### Mathematical Functions

Functions such as sin, cos, exp, and log typically require dimensionless arguments by mathematical convention. Square root, absolute value, or rounding functions have their own typing rules.

Angles require special attention. Radians may be treated as dimensionless in SI, yet a technical DSL should usually distinguish Angle from Ratio to prevent passing a ratio into `sin` when the user intended an angle. If both degrees and radians are supported, convert before computing.

## Unit Conversion

Unit conversion expresses the same quantity in another unit. For units with a linear proportional relationship, the formula typically has the form:

    valueInTarget = valueInSource * conversionFactor

Examples:

    1 km = 1000 m
    1 h = 3600 s
    1 kg = 1000 g

Therefore:

    2.5 km = 2500 m
    3 h = 10800 s

### Automatic Conversion and Explicit Conversion

A DSL can automatically convert when two operands share the same dimension:

    distance = 2 km + 300 m

Or require users to convert explicitly:

    distance = 2 km + convert(300 m, km)

Automatic conversion makes expressions shorter, but can hide precision changes or make it hard for users to know the result unit. Explicit conversion makes intent clear, though it makes syntax longer.

A balanced option is allowing automatic conversion in addition, subtraction, and comparison of the same dimension, while requiring explicit conversion when assigning to a type with a specific unit or when conversion could lose information.

### Canonical Units and Normalization

One implementation approach is normalizing all quantities to an internal unit before computation. For instance, all lengths convert to meters and all times to seconds. For display, the system can format back into the unit chosen by the user.

Benefits:

- Comparisons and calculations are easy to implement.
- Reduces the number of cases handled in the backend.
- Data can be stored under a uniform convention.
- Easy to check dimensional compatibility.

Drawbacks:

- Floating-point conversion errors can arise.
- The canonical unit is not always convenient for users.
- Some conversions are not purely linear.
- Source unit or precision may need to be saved if displaying exact input values is required.

### Exact Conversion and Arithmetic Error

Not every conversion factor has a finite representation in base 10 or binary. For instance, the fraction 1/3 cannot be represented exactly with finitely many decimal digits. Converting between some units can introduce rounding errors.

For financial or high-precision measurement systems, choose suitable numeric types:

- Integers in the smallest unit, such as milliseconds or millimeters.
- Decimal with defined precision and scale.
- Rational (fractions) when exact conversion factors must be preserved.
- Floating-point when error within application tolerances is acceptable.

Do not default to floating-point for every quantity. Consider precision requirements, value ranges, and performance.

## Units with Offsets: Temperature

Not every unit conversion is simply multiplying by a factor. Temperature is a classic example of an affine unit (a unit with an offset).

Formula to convert Celsius to Fahrenheit:

    F = C * 9/5 + 32

Formula to convert Celsius to Kelvin:

    K = C + 273.15

Because of the additive term, degrees Celsius cannot be treated like meters or seconds in every operation.

### Temperature Points and Temperature Intervals

Temperature at a point must be distinguished from a temperature difference:

- `20 degC` is a temperature point.
- `5 delta_degC` is a temperature difference interval.

Adding two temperature points usually has no physical meaning like adding two lengths. However, two temperature points can be subtracted to produce a temperature interval, and a temperature interval can be added to a point to produce a new point.

    25 degC - 20 degC = 5 delta_degC
    20 degC + 5 delta_degC = 25 degC

A DSL supporting temperature should model two distinct types: TemperaturePoint and TemperatureInterval, or use an affine type with corresponding operator rules. Treating every temperature as an ordinary linear quantity can allow meaningless operations.

### Other Affine Units

Some domains have scales or coordinate systems with offsets. For instance, a timestamp is a point on a timeline, whereas a duration is a time interval. Adding two timestamps is not like adding two durations; subtracting two timestamps yields a duration.

A DSL handling time should distinguish Instant/DateTime from Duration/Period, and specify timezones and calendars if relevant. Calendar dates and counts of seconds should not be treated as the same type merely because conversion is possible in some contexts.

## Compound Units and Derived Units

A compound unit is formed by multiplying or dividing other units. Examples:

- `m/s`: velocity.
- `m/s²`: acceleration.
- `kg/m³`: density.
- `N/m²`: pressure.
- `kWh`: energy.
- `L/min`: volumetric flow rate.

A DSL can allow writing compound units directly or provide registered unit names. For example, Pa is equivalent to N/m² under SI; km/h can convert to m/s via the appropriate factor.

### Normalizing Unit Expressions

The system can convert a compound unit into canonical form based on base units and exponents.

    km/h = (1000 m) / (3600 s)
         = (5/18) m/s

A normalized unit expression can store a dimension vector and a scale factor. Two expressions are compatible if their dimension vectors match; values can convert by the ratio of scale factors.

Distinguish dimensional compatibility from unit equivalence. `m/s` and `km/h` share the velocity dimension but have different scale factors. `kg/m³` and `g/cm³` also share the density dimension but have different factors.

### Named Derived Units

Designers can register named derived units such as newton, joule, or watt to keep expressions readable:

    force = 20 N
    energy = 100 J
    power = 50 W

The system must know the dimension definition and scale factor of each unit. Unit names should not be merely text aliases if checking and conversion are required.

## Unit Prefixes

SI has prefixes representing multiples or submultiples of units, such as kilo (k), centi (c), milli (m), micro (µ), and mega (M).

| Prefix | Symbol | Factor |
|---|---|---:|
| kilo | k | 10^3 |
| hecto | h | 10^2 |
| deca | da | 10^1 |
| deci | d | 10^-1 |
| centi | c | 10^-2 |
| milli | m | 10^-3 |
| micro | µ | 10^-6 |
| nano | n | 10^-9 |
| mega | M | 10^6 |
| giga | G | 10^9 |

A DSL can support prefixes as part of the lexer or register each complete unit symbol. If the lexer combines prefixes with unit names automatically, exceptions and normalization rules must be handled. Not every unit is allowed to combine with every prefix.

Pay attention to case: `m` and `M` are not equivalent. The symbol `µ` may be entered in Unicode or substituted with an ASCII alias like `u` according to DSL conventions.

## Design Strategies for Unit Types

There are several ways to incorporate units into a type system. Each yields different guarantees and implementation costs.

### Separate Type per Unit

A simple approach is creating separate types such as Meter, Kilometer, Second, Minute, and Kilogram.

Advantages:

- Easy to understand and check at small scale.
- Prevents directly adding different types.
- Each type can define explicit conversions.

Drawbacks:

- Number of types grows rapidly as units increase.
- Must define how to add two types of the same dimension but different units.
- Compound units complicate the type model.
- Hard to represent user-extensible units.

This approach fits domains with only a small fixed set of units.

### Quantity Types Parameterized by Unit

A general type can take a unit parameter:

    Quantity<Decimal, Meter>
    Quantity<Decimal, Second>
    Quantity<Decimal, MeterPerSecond>

This reduces class proliferation and lets libraries define generic operators. The type system can distinguish `Quantity<Decimal, Meter>` from `Quantity<Decimal, Second>`.

Representation of equivalent units must be considered. If Meter and Kilometer are two different type parameters, the system must have rules to add or compare them after conversion. A common dimension-based quantity type or a type-level conversion mechanism can be used.

### Quantity Types by Dimension

A more general approach is typing by dimension vector:

    Quantity<Decimal, Dimension<Length=1, Time=-1>>

Then MeterPerSecond and KilometerPerHour share the same Velocity dimension type, even though their display units differ. Values are stored alongside a scale factor or concrete unit.

This approach is powerful for technical systems with many compound units, though the type system and normalization algorithms are more complex. Ensure type inference and error messages remain understandable.

### Runtime Unit Checking

If units come from configuration files, databases, or user input, the compiler cannot always know units at compile time. In that case, the DSL can use a quantity object storing value and unit metadata, then check compatibility at runtime.

    let measurement = parseQuantity(inputText)
    let target = convert(measurement, meter)

If input is `10 kg` while Length is expected, parse or convert must return a structured error. Runtime checking is more flexible, though errors surface later and invalid unit states must be managed.

### Combining Static and Dynamic Checking

A practical design often combines:

- Static types for units and dimensions known in the program.
- Runtime checks for external data or user-supplied units.
- Validation at system boundaries so unverified quantities do not enter domain logic.
- Dedicated domain types for concepts sharing a dimension yet having different business meanings.

## Scalars, Ratios, and Percentages

Some unit-related operations must distinguish quantities from scalars (dimensionless values).

A scalar is a number not attached to a physical dimension. When multiplying a quantity by a scalar, the quantity's dimension is preserved:

    5 m * 2 = 10 m

When dividing a quantity by a non-zero scalar, the dimension is also preserved:

    10 s / 2 = 5 s

When dividing two quantities of the same dimension, the result is a scalar or a ratio type:

    10 m / 2 m = 5

Percentages are a frequent source of confusion. `10%` usually equals `0.1` as a ratio, yet a Percentage type can be useful to distinguish it from an arbitrary dimensionless number. For example, multiplying `10%` by `200000 VND` produces `20000 VND`; adding `10%` directly to `200000 VND` is usually invalid.

The DSL must clearly define:

- Whether the literal `10%` is stored as `10` or `0.1`.
- Multiplication and division with Percentage.
- Whether adding two Percentages is allowed.
- Conversion between Percentage and Ratio.
- Rounding rules when calculating money after applying a percentage.

## Angles and Angle Units

Angles are typically expressed in radians or degrees. Radians can be treated as dimensionless in physical dimensions, yet the domain meaning of Angle differs from an ordinary ratio.

A DSL might support:

    angleA = 90 deg
    angleB = 1.57079632679 rad
    result = sin(angleA)

The system must convert degrees to radians before calling math functions if the runtime function requires radians. Functions `sin`, `cos`, and `tan` should accept Angle rather than any dimensionless type.

Angles can also have domain normalization rules, such as the range 0 to 360 degrees or -180 to 180 degrees. This is a value constraint rather than just a dimension, and may require its own domain type or validation.

## Time Units and Calendar Dates

Time has several distinct representations:

- Duration: a time interval such as 30 seconds or 2 hours.
- Instant: an absolute point on the timeline.
- LocalDateTime: local date and time without a timezone attached.
- Period: a calendar interval such as 1 month or 1 year.
- Date: a calendar date, without necessarily having a time of day.

Not every time value should be treated as a quantity with unit seconds. A calendar month has no fixed number of seconds; calendar days can vary in length across daylight saving time transitions in some regions; timestamps require timezone rules.

Example:

    timeout = 30 s
    start = 2026-11-15T09:00:00Z
    finish = start + timeout

A Duration can be added to an Instant to create a new Instant. Subtracting two Instants yields a Duration. However, adding two Instants has no normal meaning. Adding a one-month Period to a calendar date requires specific calendar rules.

A DSL for calendars or scheduling must distinguish types and operations while specifying timezones, calendars, and policies when local date-times do not exist or occur twice due to timezone shifts.

## Currency: Units with Dedicated Business Rules

Currency is often represented as a quantity with a unit, yet should not be equated completely with physical units. VND, USD, and EUR are currency units whose exchange rates change by time and data source.

Example:

    price = 100 USD
    tax = 10 USD
    total = price + tax

Adding two monetary amounts of the same currency is usually valid. Adding USD and VND requires converting according to a specific exchange rate and timestamp:

    totalVnd = convert(100 USD, VND, rateAt(transactionTime))

Currency should not be automatically converted based solely on a fixed factor. Exchange rate information, source, effective time, conversion direction, fees, and rounding rules are required.

Rules that must be defined:

- Each currency has its own number of decimal digits and rounding rules.
- Some currency units do not use two decimal places.
- Monetary amounts can use Decimal or integers in the smallest currency unit.
- Addition and subtraction require the same currency or an explicit conversion step.
- Multiplying money by a rate requires rounding rules.
- Dividing money can leave remainders requiring allocation.

This can be modeled as `Money<Currency>` or Money with runtime currency. Parameterizing by currency supports static checking when currencies are known; runtime currency is more flexible when processing multiple currencies in the same dataset.

## User-Defined Units

Some domains need custom units, such as credit points, product units, pallets, boxes, processing runs, tokens, or capacity units. Not all are physical units, yet they can still be managed as quantity types to avoid confusion.

A DSL might allow declaring units:

    unit pallet = 48 item
    unit box = 12 item
    unit case = 24 item

If such declarations are allowed, the system must determine:

- Which base unit the new unit shares a dimension with?
- Is the conversion factor fixed?
- Are units without conversion relationships permitted?
- Is unit scope module-level or program-wide?
- Are names and aliases unique?
- Can new units combine into compound units?
- Can definitions of units already used in persisted data be changed?

User-defined units make a DSL more flexible, but changing conversion factors can affect historical data. Version unit definitions and never silently alter the meaning of stored quantities.

## Storing and Exchanging Unit Data

When quantities are persisted or exchanged between systems, both the value and unit meaning must be preserved.

A simple JSON representation:

    {
      "value": 12.5,
      "unit": "km"
    }

Another form may store the canonical unit and dimension:

    {
      "value": 12500,
      "unit": "m",
      "dimension": "Length"
    }

Do not store only the number `12.5` and rely on the field name `distance` to infer the unit. Field names may be unclear or data may be produced by multiple systems with differing conventions.

When exchanging data, specify:

- Is the unit mandatory?
- Which standard do unit names follow?
- Are aliases permitted?
- Are values stored in original units or canonical units?
- What are significant digits and rounding rules?
- Is dimension declared or inferred from schema?
- How does the receiving system handle unrecognized units?
- Which unit catalog version applies?

For large datasets, a schema can specify the unit at the field level rather than repeating it on every record. However, if the same field can hold multiple units, each value must carry its own metadata.

## Units of Measure in Data Models and APIs

Units must be represented consistently across layers:

    DSL source
       |
       v
    Parser / AST
       |
       v
    Typed quantity model
       |
       v
    Domain service
       |
       v
    Storage / API / UI

If the frontend understands `10 km` while the backend receives the number `10` and treats it as meters, the program can fail silently with no syntax error. Therefore, units must be preserved when lowering AST to IR, from IR to domain objects, during serialization, and in API calls.

A good API should express units in type names or data contracts rather than relying on undocumented conventions. For example, a method accepting `Length` is clearer than one accepting `double` when a value requires a unit.

At boundaries with external systems, an adapter can convert to the canonical unit required by the API contract. Conversion should happen in one well-defined, validated, and tested place rather than scattered across business functions.

## Formatting and Displaying Quantities

Internal units used for computation may differ from display units. A system storing distances in meters might display kilometers when values are large, or centimeters when values are small.

Examples:

- `1500 m` can display as `1.5 km`.
- `0.002 m` can display as `2 mm`.
- `3600 s` can display as `1 h`.

Automatically choosing display units can be convenient, but needs stable rules so users can compare data. For reports, contracts, or control systems, fixed display units may be required.

Formatting must also specify:

- Number of decimal digits.
- Rounding mode: half-up, half-even, or another rule.
- Decimal separator and grouping separator by locale.
- Whitespace between value and unit symbol.
- Singular/plural forms if full names are displayed.
- How very large or very small values are represented.
- How unknown or missing values are displayed.

Locale can affect how numbers are displayed, but must not alter the meaning of stored data. For example, a comma can be a decimal separator in one locale and a thousands separator in another. A DSL should pick a stable numeric syntax, while the UI can format per locale.

## Precision, Rounding, and Measurement Error

A quantity can have arithmetic precision and measurement uncertainty. These two concepts differ:

- **Arithmetic precision** relates to how numbers are stored and computed, such as Decimal scale or floating-point precision.
- **Measurement uncertainty** describes the range of variation or error of an actual physical measurement.

For example, a sensor reporting `20.1 °C` does not mean the true temperature is exact to 0.1 degrees. The device may have an error of `±0.5 °C`. Scientific or engineering DSLs may need a dedicated uncertainty model.

An extended quantity might contain:

    Measurement
      value: Decimal
      unit: Celsius
      uncertainty: 0.5
      confidence: ...

Not every DSL needs to store uncertainty. For shipping business logic, precision can be specified by weight increments and rounding rules; for simulation or science, measurement error can be an important part of the model.

It must be defined how uncertainty transforms when converting units. For linear factor conversions, absolute uncertainty is multiplied by the absolute value of the factor. For affine conversions, the offset affects point values without affecting interval error bounds in the same way.

## Units of Measure and Missing or Invalid Data

A quantity value can be missing, unknown, or invalid. The type system should distinguish these cases:

- No value (None/Null).
- Value present but missing unit.
- Unrecognized unit.
- Unit incompatible with expected type.
- Value outside valid domain range.
- Non-finite numeric value or range overflow.
- Valid unit but no conversion to target unit.

For example, a sensor returns `12` without a unit. If the system expects degrees Celsius, it should not guess `12 °C` unless the data contract explicitly defines that. A value `12 m` has a valid unit yet may still exceed the domain's maximum length limit.

Diagnostics should indicate which layer failed: literal parsing, unit resolution, dimensional checking, domain validation, or runtime conversion.

## Safety and Limits When Loading Units from External Sources

If a DSL lets plugins or users declare units, the unit catalog becomes data that must be controlled. One erroneous definition can corrupt all downstream calculations.

Considerations:

- Do not let aliases override standard units without an explicit governance mechanism.
- Detect cycles in unit definitions.
- Verify conversion factors are finite and non-zero where required.
- Limit unit expression length and exponent sizes.
- Validate external units before inserting them into the type environment.
- Pin the catalog version to compiled programs or persisted data.
- Never execute arbitrary code merely to compute a conversion factor.
- Check permissions when users are allowed to modify unit definitions.

A standardized, immutable catalog enables reproducible results. If custom units vary by tenant or environment, include that context in type checking and runtime.

## Testing a Unit-Aware Type System

A unit-aware type system needs testing for valid operations, dimensional errors, conversions, and special cases.

Test groups can include:

- Adding two quantities of the same dimension but different units.
- Rejecting addition of quantities of different dimensions.
- Comparing after unit conversion.
- Multiplying and dividing to produce derived dimensions.
- Powers and roots under supported rules.
- Celsius/Fahrenheit/Kelvin conversions.
- Distinguishing temperature points from temperature intervals.
- Handling degrees and radians.
- Currency conversions by exchange rate and timestamp.
- Rounding and overflow.
- Nonexistent units, duplicate aliases, or malformed catalogs.
- Literals missing units where a quantity is expected.
- Runtime data with incompatible units.
- Serializing and deserializing quantities while preserving meaning.

Examples:

    2 m + 30 cm        -> accepted, Length
    2 m + 3 s          -> rejected, incompatible dimensions
    10 m / 2 s         -> accepted, Velocity
    20 degC - 10 degC  -> accepted, TemperatureInterval
    20 degC + 10 degC  -> rejected or domain-defined
    100 USD + 50 VND   -> rejected without exchange conversion

Final outcomes depend on DSL policy. In particular, operations with temperature and currency need dedicated semantics and should not be inferred solely from basic dimensional rules.

## Common Design Mistakes

### Storing numbers without storing units

Storing only `1000` without knowing whether it is meters, grams, or milliseconds leaves insufficient information for safe use. Units should be stored in types, schemas, or metadata with clear contracts.

### Using one numeric type for all quantities

Using Decimal for money, distance, temperature, and time prevents the compiler from detecting mix-ups. Quantity types or domain types keep quantities distinct.

### Matching only unit names

Two differently named units with the same dimension can convert; two types that are both numbers with different dimensions cannot be added. Model dimensions and conversions, not just unit string equality.

### Uncontrolled implicit conversions

Automatically converting everywhere can hide precision loss or change result units. Specify where implicit conversion is permitted and where explicit conversion is required.

### Treating temperature like a linear quantity

Celsius and Fahrenheit have offsets. Distinguish temperature points from temperature intervals to avoid meaningless addition and subtraction.

### Treating all dimensionless values as equivalent

Percentage, Ratio, Angle, and Count may all lack physical dimensions yet differ in domain meaning. Separate types may be needed to prevent arbitrary substitution.

### Using floating-point for every case

Binary rounding error can make comparisons or monetary calculations inaccurate. Choose representations per requirements and establish a rounding policy.

### Failing to preserve units across APIs

A frontend understanding quantities while the backend receives bare numbers can lose meaning. Preserve units across models, serialization, APIs, and storage, or normalize at clearly defined boundaries.

## Process for Introducing Units of Measure into a DSL

When designing a unit-aware type system, proceed step by step:

1. **Survey domain quantities:** list actual quantities, units in use, precision, and business rules.
2. **Classify dimensions:** identify base, derived, and dimensionless quantities; distinguish domain types with separate meanings.
3. **Select a unit catalog:** define canonical units, aliases, prefixes, and definition sources.
4. **Design literal syntax:** specify how numbers, unit symbols, compound units, and explicit conversions are written.
5. **Design quantity types:** choose unit-based, dimension-based, or runtime types; define type inference.
6. **Define operations:** state allowed addition, subtraction, multiplication, division, comparison, powers, and math functions.
7. **Specify conversions:** distinguish linear conversions, affine conversions, and conversions needing exchange rates or calendars.
8. **Choose numeric representation:** integer, decimal, rational, or floating-point; specify precision and rounding.
9. **Integrate data layers:** preserve units in AST/IR, domain models, APIs, and storage.
10. **Build diagnostics and tests:** report dimensional errors clearly and test conversions and edge cases.
11. **Manage versioning:** control changes to catalogs, aliases, factors, and unit semantics so historical data is not reinterpreted unexpectedly.

It is unnecessary to implement every feature from the start. A small DSL can begin with a few common dimensions and static conversions. As the domain grows, the system can add compound units, affine units, custom units, and uncertainty according to identified needs.

## Conclusion

Units of measure are an important part of a DSL type system when the language handles physical quantities, time, currency, or domain-specific quantities. Attaching units to types distinguishes quantities, validates operations dimensionally, supports conversions, and prevents many errors that ordinary numeric types cannot catch.

A solid design distinguishes values, units, and dimensions; defines catalogs and canonical units; specifies literal syntax; supports appropriate operations and conversions; handles special cases like temperature, time, and currency; and preserves information across frontend, runtime, APIs, and storage.

Complexity should match the domain. Whether a DSL supports just a few fixed units or an extensible unit system, rules must be clear and consistent so every quantity retains its exact meaning from the moment it is written until it is used.
