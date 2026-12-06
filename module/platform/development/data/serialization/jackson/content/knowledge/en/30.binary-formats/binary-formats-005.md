# Checking Numeric Type Support and Format-Specific Characteristics

Binary formats do not share a single numeric model. Some formats represent integers with fixed widths, some use machine-standard integer and floating-point types, some support arbitrary-precision integers or decimals, and some require a schema describing types before data can be read.

Therefore, you cannot conclude that a binary format always preserves numbers more accurately than JSON or that every format supports Java `BigInteger` and `BigDecimal` equally. You must evaluate three layers simultaneously:

1. **Format specification:** what numeric types exist on the wire, their width limits, and how they are encoded.
2. **Jackson module:** which Java types the specific module can write, read, and map; whether logical types, tags, or extensions are supported.
3. **Java types and application configuration:** whether data is read into `int`, `long`, `BigInteger`, `float`, `double`, or `BigDecimal`; how coercion, overflow, and precision are handled.

This article focuses on evaluating the numeric capabilities of common binary formats in the Jackson ecosystem such as Smile, CBOR, BSON, Avro, Protobuf, and Ion. Some modules may change APIs or support levels across versions; verify against the exact dependencies used by your project.

## 1. Why Check Numeric Types Before Choosing a Format?

A system can transmit data without syntax errors and still corrupt numeric values. For example:

- A 64-bit integer is read into a 32-bit `int`.
- An integer larger than `Long.MAX_VALUE` is coerced into `long`.
- A `BigDecimal` is passed through `double` and loses decimal precision.
- A monetary amount with scale 4 is stored in `Decimal128` with precision limits.
- An unsigned 64-bit value is interpreted as a negative signed `long`.
- `NaN` or `Infinity` is written as a value that another consumer rejects.

Example of two values:

~~~text
9007199254740992
9007199254740993
~~~

These two numbers differ by one unit. If converted through IEEE 754 binary64 `double`, they can become indistinguishable because binary64 only represents every integer exactly up to a limit around 2^53.

Similarly, decimal `0.1` has no finite binary representation in base 2. Converting `BigDecimal` to `double` and back to `BigDecimal` can introduce binary rounding error.

Format selection must start from data requirements: whether integers larger than 64-bit are needed, whether exact decimals are needed, whether unsigned integers are needed, whether a schema is needed, and whether consumers follow the same rules.

## 2. Distinguishing Java Types from Wire Numeric Types

Common Java types:

| Java type | Characteristics |
|---|---|
| byte | 8-bit signed integer |
| short | 16-bit signed integer |
| int | 32-bit signed integer |
| long | 64-bit signed integer |
| BigInteger | Arbitrary-precision integer, practically bounded by memory |
| float | IEEE 754 binary32 |
| double | IEEE 754 binary64 |
| BigDecimal | Decimal number with arbitrary precision and scale |

Not every format has a distinct wire type for every Java type. For example, BSON has no standalone `int8` or `int16` type; Java `byte` and `short` values typically need to be widened into a suitable BSON integer type. Avro has `int` and `long`, but no primitive unsigned or `BigInteger`. Protobuf has multiple integer and fixed-width variants, but no built-in arbitrary decimal type.

When reading data, Jackson may map a wider wire type into a narrower Java type. The conversion may succeed, be rejected, or depend on coercion/configuration. Do not assume modules always report overflow in the same way.

## 3. Questions to Answer for Each Format

When evaluating a binary format, check:

1. What is the maximum bit width for signed integers?
2. Are unsigned integers supported?
3. Are `BigInteger` or integers larger than 64-bit supported?
4. Does floating-point use binary16, binary32, or binary64?
5. Are `NaN`, positive/negative `Infinity`, and negative zero supported?
6. Is there an exact decimal type?
7. Does decimal preserve scale/trailing zeros?
8. Are there precision or exponent limits?
9. Is a schema required to know the numeric type?
10. Which Java types does the Jackson module map directly?
11. When reading into `Object` or `Map`, which `Number` subtype does the module return?
12. Are custom serializers, logical types, or wrapper classes needed?

In particular, distinguish between **what the format can represent** and **what the Jackson module directly supports**. A specification may define a decimal tag, yet the module version in use might not map it into `BigDecimal` the way your application expects.

## 4. Overview of Numeric Models

The following table summarizes numeric models at the format level. These are wire format characteristics; actual support in Jackson must be checked per module and version:

| Format | Integers | Floating-point | Exact decimal |
|---|---|---|---|
| Smile | Has integer/long and large number representations per module capabilities | Has float/double | Supports large numbers/decimals in the Smile ecosystem; check module |
| CBOR | Unsigned/negative integers up to 64-bit and bignums via tags | Half, single, double | Decimal fraction via tag |
| BSON | int32 and int64 | double | Decimal128 |
| Avro | int32 and int64 per schema | float32 and float64 | Logical type decimal on bytes/fixed |
| Protobuf | int32/int64, unsigned, ZigZag, and fixed-width | float32 and float64 | No standard primitive decimal |
| Ion | Arbitrary-precision integer | Float binary64 | Decimal with separate precision/exponent |

Do not use this table to infer that every Jackson module supports every numeric form. For example, standard BSON has `Decimal128`, but a specific Jackson BSON module may require a dedicated BSON `Decimal128` type or custom conversion instead of automatically converting `BigDecimal`.

## 5. Smile: A Binary Format Designed for JSON-Like Data

Smile is Jackson's binary format, designed to represent JSON-style data more efficiently in many cases. It retains object, array, and scalar structures familiar to Databind while encoding them into binary tokens.

Smile has dedicated numeric tokens rather than storing every value as decimal character strings. This lets the parser know whether a value is an integer, long, float, double, or large number without parsing JSON text strings.

In Jackson applications, mappers are typically created using `SmileFactory`:

~~~java
ObjectMapper smileMapper =
    new ObjectMapper(new SmileFactory());
~~~

Writing data:

~~~java
byte[] bytes = smileMapper.writeValueAsBytes(value);
~~~

Reading data:

~~~java
Measurement restored =
    smileMapper.readValue(bytes, Measurement.class);
~~~

Smile fits when you want a binary format with usage close to JSON and want to keep using Jackson POJOs, `Map`, `List`, and serializers/deserializers.

## 6. Numeric Characteristics of Smile

Smile has dedicated tokens for common numeric groups. `int` and `long` are encoded in variable-length binary form; `float` and `double` keep their corresponding floating-point types. Large numbers such as `BigInteger` and `BigDecimal` can be handled through Smile/Jackson module large-number capabilities.

Points to check:

- Do `int` and `long` round-trip accurately at both negative and positive boundaries?
- Does the module version in use directly read/write `BigInteger`?
- Does `BigDecimal` preserve value and scale as required?
- Do `Float` and `Double` preserve special values such as `NaN` or `Infinity` as configured?
- When reading into `Object`, which `Number` type does the parser return?

Do not test only small values like `10` or `1.5`. Test values at Java type boundaries and values with high precision.

## 7. Smile and BigInteger

`BigInteger` is used when integers exceed the `long` range:

~~~java
BigInteger huge = new BigInteger(
    "1234567890123456789012345678901234567890"
);
~~~

A round-trip test can verify:

~~~java
byte[] bytes = smileMapper.writeValueAsBytes(huge);
BigInteger restored =
    smileMapper.readValue(bytes, BigInteger.class);

assertEquals(huge, restored);
~~~

If the module version does not support `BigInteger` as expected, or data is read into `Object` instead of `BigInteger`, inspect the serializer/parser and returned `Number` type. Do not assume Smile consumers in other languages handle large numbers identically to Jackson.

## 8. Smile and BigDecimal

`BigDecimal` has two important components:

- Unscaled value: the integer before applying scale.
- Scale: the number of decimal digits determined by a power of 10.

Example:

~~~java
BigDecimal amount = new BigDecimal("123.4500");
~~~

This value has unscaled value `1234500` and scale `4`. Numerically, `123.4500` equals `123.45`, but `BigDecimal.equals()` treats scale as part of state, so those two objects are not equal under `equals`.

When testing Smile, decide whether the requirement is:

- Preserving numeric value.
- Preserving scale.
- Preserving representation with trailing zeros.

If only numeric comparison is needed, use `compareTo`. If preserving scale is required for currency or measurement data, check `equals` and `scale` after round-trip.

## 9. CBOR: Numeric Model Under Concise Binary Object Representation

CBOR is a standardized binary format with a general data structure designed for compact encoding. CBOR has major types for unsigned integer, negative integer, byte string, text string, array, map, tag, and simple value.

In Jackson, you can create a mapper with `CBORFactory`:

~~~java
ObjectMapper cborMapper =
    new ObjectMapper(new CBORFactory());
~~~

CBOR does not require a schema for basic structures. Parsers can identify token types directly from the binary data. However, certain tags and application conventions still need to be understood identically by both sides.

## 10. CBOR Integers: Unsigned and Negative

CBOR major type 0 represents non-negative integers. Major type 1 represents negative integers according to the rule where negative values are encoded via a transformation based on `-1 - n`.

CBOR's additional information can encode values up to 64-bit. This creates an important difference from Java signed `long`:

- Java `long` has a range from `-2^63` to `2^63 - 1`.
- CBOR 64-bit unsigned can represent up to `2^64 - 1`.

A CBOR unsigned number greater than `Long.MAX_VALUE` cannot be directly represented by a signed Java `long` while keeping the same numeric value. Applications need `BigInteger` or a dedicated unsigned convention.

Do not read a large CBOR unsigned value into a `long` and treat a negative result as the true value. Check token types and how the module represents numbers outside the signed range.

## 11. CBOR Bignums and BigInteger

CBOR defines tag 2 and tag 3 for positive bignum and negative bignum. These tags allow representing integers beyond the basic 64-bit integer range.

In principle:

- Tag 2 represents a large positive integer as a byte string.
- Tag 3 represents a large negative integer according to CBOR bignum rules.

Jackson CBOR can support `BigInteger` via the module's bignum rules, but verify the version and parser/generator configuration. Do not rely solely on the fact that the CBOR standard defines bignum tags to conclude the module in use definitely supports all cases.

Test:

~~~java
BigInteger value = new BigInteger(
    "184467440737095516160000000000000000001"
);

byte[] encoded = cborMapper.writeValueAsBytes(value);
BigInteger decoded =
    cborMapper.readValue(encoded, BigInteger.class);

assertEquals(value, decoded);
~~~

Test both large positive numbers and negative numbers whose magnitude exceeds 64-bit.

## 12. CBOR Floating-Point

CBOR supports floating-point forms:

- Half precision, binary16.
- Single precision, binary32.
- Double precision, binary64.

Binary16 has smaller precision and range than binary32/binary64. When writing a Java `float` or `double` to a format that may choose a narrower width, verify whether the module reduces precision.

CBOR can also represent special floating-point values such as `NaN` and positive/negative `Infinity` per IEEE 754 rules supported by the format.

For scientific data, test:

- Minimum/maximum values.
- Subnormal values.
- Negative zero.
- `NaN`.
- Positive and negative `Infinity`.
- Error after width conversion.

If the contract requires binary64, do not let a size optimization silently write binary16 or binary32 without tests.

## 13. CBOR Decimal Fraction

CBOR defines tag 4 for decimal fractions. Data can be represented as a pair consisting of exponent and mantissa:

~~~text
tag(4) [exponent, mantissa]
~~~

The numeric value is interpreted as `mantissa` multiplied by `10` to the power of `exponent`. This is an integer-based decimal representation, not binary floating-point.

For example, a value can be represented with mantissa `12345` and exponent `-2` to yield `123.45`.

CBOR also has a tag related to bigfloats. However, the level of tag support and direct mapping to `BigDecimal`/`BigInteger` in Jackson depends on module and version.

When exchanging decimals over CBOR, check:

- Does the module write the decimal fraction tag?
- Does the parser return `BigDecimal` or another tagged value structure?
- Is scale preserved?
- Do non-Jackson consumers understand tag 4?

## 14. BSON: Document-Oriented Numeric Types

BSON is a binary document representation commonly used in the MongoDB ecosystem. BSON has specific numeric types tagged inside documents.

Key numeric types:

- Double.
- 32-bit integer.
- 64-bit integer.
- Decimal128.

BSON has no standalone 8-bit or 16-bit integer types like Java `byte` and `short`. These types are usually mapped to a wider integer.

When using a Jackson BSON module or combining Jackson with a BSON driver, identify clearly which layer owns the codec. A BSON driver may support `Decimal128` better than a specific Jackson module; do not conflate the two capabilities.

## 15. BSON int32

BSON has the `int32` type for 32-bit signed integers:

~~~text
-2,147,483,648 to 2,147,483,647
~~~

Java `int` maps naturally to this type. `byte` and `short` may be widened to `int32` during serialization, though reading back requires knowing the target Java type to narrow back to `byte`/`short`.

Boundary test:

~~~java
int[] values = {
    Integer.MIN_VALUE,
    -1,
    0,
    1,
    Integer.MAX_VALUE
};
~~~

If a number exceeds the `int32` range, the writer or driver must use `int64` or report an error depending on data type and API. Do not assume every BSON writer automatically chooses `int64` for every Java `Number` type.

## 16. BSON int64

BSON `int64` is a signed 64-bit integer, corresponding naturally to Java `long`:

~~~text
-9,223,372,036,854,775,808
to
 9,223,372,036,854,775,807
~~~

Values outside this range cannot be stored in BSON `int64`. If larger integers are needed, you must use another representation such as `Decimal128` if the range fits, a decimal string, or a custom application schema.

`Decimal128` is not a drop-in replacement for `BigInteger` because it is decimal floating-point with finite precision.

## 17. BSON double

BSON `double` is IEEE 754 binary64. It matches Java `double` and is typically used for approximate real numbers.

Points to remember:

- `0.1` has no exact finite binary64 representation.
- Integers larger than 2^53 can lose unit-level distinguishability if stored as `double`.
- `NaN` and `Infinity` can exist within IEEE 754 range.
- Negative zero can differ from positive zero in certain bit-level operations.

Do not use BSON `double` for monetary values or exact decimals just because Java `double` is convenient. If exact decimal is required, evaluate `Decimal128` or another decimal representation.

## 18. BSON Decimal128

`Decimal128` is a decimal floating-point type with a maximum precision of 34 significant digits per IEEE 754 decimal128. It has a finite exponent range and is not an arbitrary-precision decimal.

Compared with `double`:

- `Decimal128` uses base 10 for decimal representation.
- Many decimal values such as `0.1` can be represented exactly if within precision/exponent limits.
- Precision is capped at 34 significant digits.
- A `BigDecimal` with precision or scale outside `Decimal128` range may require rounding or be rejected.

Example value:

~~~text
1234567890123456789012345678901234.56
~~~

has more than 34 significant digits and cannot be preserved completely in `Decimal128`.

When converting `BigDecimal` to `Decimal128`, define rounding and overflow policies. Do not silently round monetary data without business rules.

## 19. BSON and BigDecimal Are Not Synonymous

Java `BigDecimal` has arbitrary precision and scale. BSON `Decimal128` has concrete limits. Thus, mapping `BigDecimal` to `Decimal128` is a bounded conversion.

Some Jackson BSON modules may:

- Map `BigDecimal` to BSON `Decimal128`.
- Use strings or another representation.
- Require a custom serializer/deserializer.
- Not support `BigDecimal` directly in the version in use.

Check the actual API of your module/driver. With the MongoDB Java driver, `Decimal128` is typically a dedicated type; converting `BigDecimal` uses the driver's conversion API and can throw an error if the value is out of range.

If `BigDecimal` of arbitrary precision must be kept, you can store the unscaled integer and scale as two fields, or store a decimal string under an explicit schema. Both approaches require consumer compliance.

## 20. Avro: Schema-Based Binary Format

Avro is a schema-based binary data format. The schema describes records, fields, and data types; binary payloads typically do not repeat all field names and types like a self-describing format.

Avro numeric primitives:

- `int`: 32-bit signed integer.
- `long`: 64-bit signed integer.
- `float`: IEEE 754 binary32.
- `double`: IEEE 754 binary64.

Avro has no standalone primitive unsigned integer, `BigInteger`, or `BigDecimal`. Decimals are described using a logical type over underlying `bytes` or `fixed`.

This makes the schema essential for reading data. Readers need the writer schema or corresponding schema resolution mechanism to interpret binary payloads.

## 21. Avro int and long

Avro `int` is signed 32-bit; Avro `long` is signed 64-bit. Java mappings:

| Avro type | Common Java type |
|---|---|
| int | int / Integer |
| long | long / Long |

`byte` and `short` can be passed into Avro `int` if values are within range. However, Avro schemas do not record that the field was originally `byte` or `short`.

When reading into a narrower type, check for overflow. If the schema is `long` while the Java DTO uses `int`, a value larger than `Integer.MAX_VALUE` cannot be represented accurately.

Do not use Avro `int` for a counter that may grow beyond `2^31-1` just because current values are small. Choose `long` from the start if the business domain calls for it.

## 22. Avro float and double

Avro `float` is binary32 and `double` is binary64. These are binary floating-point, not exact decimals.

If the schema uses `float` while the Java model holds `double`, values can lose precision on encoding. When the schema uses `double` and Java reads into `float`, values can be rounded or unrepresentable.

For scientific measurements, coordinates, or figures tolerant of error, `float`/`double` may fit. For currency, taxes, or rates requiring exact decimals, use logical decimal instead of `float`/`double`.

## 23. Avro Decimal Logical Type

Avro defines the `decimal` logical type over underlying `bytes` or `fixed`. Values are represented by a two's-complement big-endian unscaled integer, along with `precision` and `scale` in the schema.

Example schema:

~~~json
{
  "type": "bytes",
  "logicalType": "decimal",
  "precision": 18,
  "scale": 2
}
~~~

With `precision` 18 and `scale` 2, the schema describes a decimal with at most 18 significant digits under Avro decimal rules. `scale` 2 means the value is interpreted with two decimal places.

For example, unscaled value `12345` with scale `2` represents `123.45`.

Decimal schemas must be agreed upon between writer and reader. Two schemas with different precision/scale cannot be treated as equivalent just because both use `bytes`.

## 24. Avro Decimal and BigDecimal

In the Avro Java ecosystem, logical decimals are typically converted via a `Conversion` between Avro decimal and Java `BigDecimal`. The Jackson Avro module can participate in mapping, but requires appropriate schema and conversion support.

Verify:

- Is the `decimal` logical type recognized?
- Do schema precision/scale fit the data?
- How is the Avro conversion registered or enabled in the version in use?
- Does `BigDecimal` preserve the desired scale across serialization and deserialization?
- Do consumers using Avro `GenericRecord`, `SpecificRecord`, or Jackson perform the same conversion?

Do not look at an underlying `bytes` schema and assume `BigDecimal` will automatically be handled properly. If the logical type is ignored, the application may receive `ByteBuffer`/`byte[]` or another representation instead of `BigDecimal`.

## 25. Avro Schema Evolution and Numeric Types

Avro has schema resolution rules. Changing numeric types must be evaluated according to standard-supported promotions and schema compatibility policies.

Some promotions such as `int` to `long` or `float` to `double` are defined by Avro during resolution. However, not every conversion is valid or lossless.

For example:

- `int` to `long` can widen the integer range.
- `float` to `double` can preserve the original `float` value accurately within `double` range.
- `long` to `int` can lose data and is not a safe promotion.
- `double` to `float` can lose precision.
- Changing decimal precision/scale requires checking logical type rules and value ranges.

Do not rely on Jackson coercion to replace Avro schema resolution. The schema is the wire format contract.

## 26. Protobuf: Numeric Types Declared in .proto

Protocol Buffers (Protobuf) is a binary format based on message schemas. Fields have field numbers and types defined in `.proto` files.

Protobuf has several numeric types:

| Group | Types |
|---|---|
| Signed integer varint | int32, int64 |
| Signed integer ZigZag | sint32, sint64 |
| Unsigned integer varint | uint32, uint64 |
| Fixed-width unsigned | fixed32, fixed64 |
| Fixed-width signed | sfixed32, sfixed64 |
| Floating-point | float, double |

Protobuf has no standard `BigInteger` or `BigDecimal` type. If exact decimals are needed, you must use a dedicated message, string, or convention such as unscaled integer plus scale.

## 27. Protobuf int32 and int64

`int32` and `int64` are signed integers. Varint wire encoding is efficient for small non-negative values, but negative `int32`/`int64` values can require more bytes due to encoding rules.

Common Java mapping:

| Protobuf | Java |
|---|---|
| int32 | int |
| int64 | long |

Protobuf `int32` has an important detail when values are negative: varint encoding of negative `int32` typically takes 10 bytes. If the data domain frequently contains negative numbers and size matters, `sint32` or `sfixed32` may be more suitable depending on value distribution.

## 28. Protobuf sint32 and sint64 Using ZigZag

ZigZag maps signed integers to non-negative integers so small negative values also have short varints:

- 0 → 0
- -1 → 1
- 1 → 2
- -2 → 3
- 2 → 4

Thus, `sint32`/`sint64` are generally more compact than `int32`/`int64` when small negative values occur frequently.

This is a difference in wire encoding size, not a difference in value range. Both types still represent signed integers of their respective widths.

Do not arbitrarily change a field type from `int32` to `sint32` after a schema has been published. They share a similar wire type, yet payload interpretation differs; changing it can cause readers to misinterpret data.

## 29. Protobuf uint32 and uint64

Protobuf provides unsigned integers:

- `uint32`: `0` to `2^32 - 1`.
- `uint64`: `0` to `2^64 - 1`.

Java has no corresponding unsigned 32-bit/64-bit primitives. Generated Java code typically uses `int` and `long` to hold the bit pattern.

For `uint32`, if a value exceeds `Integer.MAX_VALUE`, the `int` variable will display as negative if printed directly. Use `Integer.toUnsignedLong` to obtain the unsigned numeric value.

For `uint64`, values greater than `Long.MAX_VALUE` cannot be represented as a signed Java `long` numerically. Application-level unsigned logic or `BigInteger` may be required.

Do not use ordinary signed comparisons for `uint64` if values can exceed `Long.MAX_VALUE`. Use unsigned helpers or an explicitly designed wrapper type.

## 30. Protobuf fixed32, fixed64, sfixed32, and sfixed64

Fixed-width types always use a fixed number of bytes:

- `fixed32`: 32-bit unsigned.
- `sfixed32`: 32-bit signed.
- `fixed64`: 64-bit unsigned.
- `sfixed64`: 64-bit signed.

Unlike varints, size does not depend on value. For consistently large numbers or fast reads, fixed-width may fit; for small numbers, varint is usually more compact.

Choose types based on value range and data distribution, not solely on Java type names. Published field numbers and wire types must remain stable as schemas evolve.

## 31. Protobuf float and double

Protobuf `float` is IEEE 754 binary32; `double` is binary64. They store approximate numbers, not exact decimals.

When needed:

- Measurements with tolerable error: `float`/`double` may fit.
- Money: avoid `float`/`double`; use a decimal message or unscaled integer.
- Large integers: use `int64`/`uint64` or a `BigInteger` representation.

Protobuf `float`/`double` can represent IEEE 754 special values such as `NaN` and `Infinity`. Consumers must have a policy for handling these values, especially when data is later converted to JSON, databases, or languages that do not support them identically.

## 32. Protobuf Has No Decimal Primitive

A message can represent decimals as a pair of unscaled value and scale:

~~~proto
message DecimalValue {
  bytes unscaled_value = 1;
  int32 scale = 2;
}
~~~

Or for smaller ranges, an `int64` unscaled value and scale can be used:

~~~proto
message Money {
  int64 units = 1;
  int32 nanos_or_scale = 2;
}
~~~

The specific design must define:

- Sign convention and byte order.
- Whether negative/positive scales are allowed.
- Maximum precision.
- How overflow is handled.
- Whether trailing zeros are normalized or scale is preserved.

Another option is storing decimals as strings. Strings are readable and preserve digits, but require parsing/validation on both sides as well as a defined canonical representation.

## 33. Protobuf JSON Mapping Is Not the Binary Wire Format

Protobuf has a dedicated JSON mapping. For instance, `int64` and `uint64` are typically represented as JSON strings in the standard mapping to avoid precision loss in JavaScript environments using `Number`.

That does not mean binary Protobuf stores `int64` as strings. The binary wire format still uses varint or fixed-width according to the field type.

Distinguish:

- Binary Protobuf: binary data following wire types.
- Protobuf JSON: rules converting messages to JSON text.
- Jackson JSON: how `ObjectMapper` serializes POJOs or generated classes.

Do not use Protobuf JSON behavior to infer numeric types on the binary wire format.

## 34. Ion: Data Format with a Rich Numeric Model

Amazon Ion is a self-describing data format with both text and binary representations. Ion has integer, float, and decimal types. Ion integers support arbitrary precision, while decimals have a base-10 model with separate exponent/scale.

Ion suits systems requiring richly typed data and exact numeric representation. The Jackson Ion module can provide a mapper integrated with Databind, though exact mappings depend on the module version and Ion Java library.

When evaluating Ion, check:

- Does `BigInteger` round-trip properly?
- Does `BigDecimal` preserve precision/scale?
- Does `Float` use binary floating-point as expected?
- Do timestamps and other typed values affect the schema?
- Do non-Jackson consumers read binary Ion accurately?

## 35. Ion Integer and BigInteger

Ion integers can represent integers of arbitrary magnitude, unlike formats limited to basic 32/64-bit integers.

Example:

~~~java
BigInteger value = new BigInteger(
    "999999999999999999999999999999999999999999999999"
);
~~~

With Ion, the format's expressive capability matches `BigInteger`. However, check whether the Jackson Ion module maps that value directly back to `BigInteger` in the version you use.

Format support does not mean every language library offers equally convenient APIs. If data is exchanged across languages, test with the consumer's Ion implementation.

## 36. Ion Decimal

Ion decimal is an arbitrary-precision decimal type under Ion's model, distinct from binary floating-point. It suits monetary amounts and data requiring exact decimal digits.

Ion decimal can store values such as:

~~~text
123.4500
~~~

and preserve decimal information per the format's model. Still, applications must decide whether preserving exponent/scale is required or only numeric value.

When mapping to Java `BigDecimal`, test:

- High precision.
- Positive and negative scales.
- Trailing zeros.
- Very small and very large numbers.
- Negative values.
- Round-trips through binary Ion.

## 37. Comparing Decimals Across BSON, CBOR, Avro, Protobuf, and Ion

| Format | Decimal representation | Key limits/conditions |
|---|---|---|
| BSON | Decimal128 | Finite precision of 34 significant digits; finite exponent |
| CBOR | Decimal fraction tag, mantissa/exponent | Consumer must understand tags and module must support them |
| Avro | Logical decimal on bytes/fixed | Precision and scale live in schema |
| Protobuf | No standard primitive decimal | Requires custom message, integer+scale, or string |
| Ion | Native decimal | Large precision; check Java/module mapping |
| Smile | Supports large numbers per Smile/Jackson capabilities | Check module, scale, and consumers |

If monetary values require fixed scale and centralized schema governance, Avro decimal or a Protobuf `Decimal` message may fit. If high-precision decimals are needed without defining a schema for every field, Ion or CBOR decimal tags may be worth considering. When working with MongoDB, `Decimal128` is native, provided its precision limits are acceptable.

No single format wins in every scenario. Choose based on precision, interoperability, schema governance, and library support.

## 38. Binary Floating-Point Precision

`float` and `double` store values in base 2. Many decimal numbers have no finite binary representation:

~~~java
double value = 0.1;
System.out.println(value);
~~~

The value stored in binary64 is close to `0.1` but not exact. This is not a bug in Smile, CBOR, BSON, Avro, or Protobuf; it is a property of IEEE 754 binary floating-point.

If a `double` is serialized to another format and read back into `double`, the value can usually round-trip at the bit pattern level depending on format and module. However, if a `BigDecimal` is converted to `double` before serialization, decimal precision is already lost beforehand.

To preserve exact decimals, use decimal representations or integer minor units with explicit scale rules.

## 39. BigDecimal.equals and compareTo in Testing

`BigDecimal`:

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");
~~~

Both values have the same numeric value:

~~~java
a.compareTo(b) == 0
~~~

but:

~~~java
a.equals(b) == false
~~~

because their scales differ. When testing round-trips:

- Use `compareTo` if only numeric value matters.
- Use `equals` if scale is part of the contract.
- Assert `scale` explicitly if decimal formatting must be preserved.

A test using only `compareTo` can miss silent changes to scale.

## 40. BigInteger and Overflow

`BigInteger` is not limited to 64-bit, whereas wire formats may have limits. Before converting:

~~~java
BigInteger value = new BigInteger("999999999999999999999");
long narrowed = value.longValue();
~~~

`longValue()` can drop high-order bits without reporting overflow. To convert safely:

~~~java
long exact = value.longValueExact();
~~~

The `exact` method throws `ArithmeticException` if the value does not fit in a `long`.

Similarly, when reading wire values into `int`/`long`, verify whether the module rejects out-of-range values or coerces them. Never perform a narrowing cast and assume data is preserved.

## 41. Unsigned Integers in Java

Java primitive `int` and `long` are signed. A format supporting 64-bit unsigned integers can carry values greater than `Long.MAX_VALUE`.

For `uint32`:

~~~java
int raw = -1;
long unsigned = Integer.toUnsignedLong(raw);
~~~

`unsigned` has the value `4294967295`.

For `uint64`, Java provides helpers such as `Long.toUnsignedString` and `Long.compareUnsigned`. For general arithmetic or decimal conversion, a `BigInteger` constructed from the unsigned representation may be needed.

Avoid:

- Comparing `uint64` with ordinary signed operators.
- Writing unsigned values as decimal strings without defining the convention.
- Casting `uint64` into `BigInteger` while forgetting to handle the sign bit.

In polyglot systems, clearly specify how unsigned values are represented at the API/application layer.

## 42. NaN, Infinity, and Negative Zero

`float`/`double` types have special values:

- `NaN`: Not a Number.
- Positive `Infinity`.
- Negative `Infinity`.
- Positive zero.
- Negative zero.

Some binary formats can represent `NaN` and `Infinity` directly per IEEE 754. However, intermediate formats or consumers might not accept them. Standard JSON has no `NaN`/`Infinity` literals.

When converting binary data to JSON, applications can:

- Reject special values.
- Convert them to strings by convention.
- Convert them to `null`.
- Use a tagged object structure.

Do not let this decision happen implicitly. Define the policy before data passes through multiple formats.

Negative zero compares equal to positive zero in Java, yet has a different bit pattern. If bit-level fidelity matters, test using raw bits:

~~~java
long bits = Double.doubleToRawLongBits(value);
~~~

## 43. Numeric Types When Deserializing into Object or Map

When reading into a strongly typed DTO:

~~~java
public class Measurement {
    private long count;
    private BigDecimal amount;
}
~~~

Jackson knows the target type for each property. When reading into `Object`, `Map`, or `List` without concrete generic types, the parser must pick a `Number` subtype based on tokens and configuration.

Example:

~~~java
Map<String, Object> values =
    mapper.readValue(bytes, new TypeReference<Map<String, Object>>() {});
~~~

An integer may become `Integer` or `Long`; large integers may become `BigInteger` if supported by the module/configuration; real numbers may become `Double` unless `BigDecimal` is requested.

For untyped data, consider:

~~~java
ObjectMapper mapper = new ObjectMapper(factory);
mapper.enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
~~~

These features require the parser to supply appropriate numeric tokens and the module to support conversion. Test with each format rather than assuming every binary parser behaves identically.

## 44. Typed DTOs Are Usually Safer Than Untyped Maps for Numeric Contracts

When the schema is known, use a strongly typed DTO:

~~~java
public class Invoice {
    private BigInteger invoiceNumber;
    private BigDecimal total;
    private long itemCount;
}
~~~

This tells Jackson the exact target types and makes precision requirements explicit in business code.

`Map<String, Object>` is flexible, but `Number` subtypes can vary by module, configuration, or value magnitude. If using `Map` as a boundary across multiple formats, normalize `Number` subtypes after deserialization.

## 45. Configuring Coercion and Rounding

Jackson has coercion mechanisms between scalar types. Depending on module and configuration, a numeric value may be converted to a different Java type. For instance, `double` to `int` may be rejected or converted according to policy.

Do not rely on default coercion for financial data or data with critical value ranges.

Decide:

- Are numeric strings like `"123"` allowed?
- Are decimals allowed into integers?
- If a fractional part exists, reject or round?
- Are values outside the target range allowed?
- Are `NaN`/`Infinity` accepted?

Coercion is an application rule, not a universal guarantee across all binary formats.

## 46. Schema-Based Formats vs. Self-Describing Formats

Smile and CBOR have token structures indicating the data type inside the payload. BSON also attaches type markers to each value. Ion has a self-describing type system.

Avro and Protobuf depend on schemas to know which fields exist and which numeric types are encoded. Binary payloads do not carry full field names and schemas in the same way a self-describing document does.

This affects numeric type verification:

| Aspect | Self-describing or token-based | Schema-based |
|---|---|---|
| Numeric type per value | Inferable from token/type marker | Read per schema |
| Field names | Usually in payload or tokens | Usually provided by schema |
| Reading payload without schema | Can read basic structure | Usually requires writer schema/descriptor |
| Changing field type | Reader can see new wire type | Requires schema evolution rules |
| Checking precision | Based on token and target type | Based on schema and logical type |

Do not judge format efficiency solely on byte size. Schema-based formats can be smaller by omitting repeated field names, yet require strict schema governance.

## 47. Comparing Overall Characteristics of the Formats

| Format | Schema | Numeric strengths | Limitations to watch |
|---|---|---|---|
| Smile | No external schema required beyond model/contract | Rich numeric tokens, natural Jackson integration | Interoperability depends on Smile implementations |
| CBOR | Not required for basic structures | 64-bit integers, bignum tags, float16/32/64, decimal fraction tags | Tags require consumer understanding; module version matters |
| BSON | Documents with type markers | int32/int64/double/Decimal128 | No native `BigInteger`; `Decimal128` has finite precision |
| Avro | Has schema | int/long/float/double and logical decimal | Schema resolution; fixed decimal precision/scale |
| Protobuf | Has `.proto` descriptor | Signed/unsigned, ZigZag, fixed-width, float/double | No decimal primitive; Java unsigned requires handling |
| Ion | Self-describing type system | Native `BigInteger` and decimal | Verify module support and consumer ecosystem |

## 48. MessagePack in the Extended Ecosystem

MessagePack is a JSON-like binary format with signed/unsigned integer and float32/float64 forms. Some community Jackson modules support MessagePack, though you should not assume it is an official module or has the same support level as Smile/CBOR.

MessagePack can represent integers up to 64-bit per the spec. It has no universal native `BigDecimal` equivalent to BSON `Decimal128` or Avro logical decimal. Values exceeding 64-bit typically require extension types or application conventions.

If a project uses MessagePack:

- Identify the specific module and version.
- Check whether `BigInteger`/`BigDecimal` use extension types or strings.
- Check whether non-Java consumers share the same extension convention.
- Test unsigned integers and floating-point boundaries.

## 49. Do Not Confuse Format Numeric Types with Database Numeric Types

An application might read BSON `Decimal128` and write to a different database decimal type, or read Avro decimal and convert it to SQL `DECIMAL`.

Each system has its own precision/scale:

- BSON `Decimal128` has a maximum precision of 34 significant digits.
- Avro decimal defines precision/scale in the schema.
- SQL `DECIMAL` usually has precision/scale defined by column schema.
- Java `BigDecimal` has no fixed type-level precision limit.

A round-trip across multiple systems is only safe if the intersection of their value ranges covers the data being stored.

For example, a `BigDecimal` of precision 40 can exist in Java but will not fit into `Decimal128` or a SQL `DECIMAL(34, 10)`. Validate before writing instead of waiting for the database to round silently.

## 50. Designing Decimals with Integer Minor Units

For currencies with fixed scale, the smallest unit can be stored as an integer:

~~~java
long amountInCents = 12345;
~~~

The corresponding value is `123.45` when scale is `2`.

Advantages:

- Integer encoding is usually simple and exact.
- Avoids binary floating-point error.
- Can use Avro `long` or Protobuf `int64`.

Limitations:

- Every consumer must know the scale/currency.
- Some currencies have different numbers of decimal places.
- `long` range is bounded.
- Changing scale requires explicit migration.

Do not send integer `12345` without specifying which currency's minor units it represents or what scale applies.

## 51. Designing Decimals with Unscaled Value and Scale

A more general representation:

~~~json
{
  "unscaledValue": "1234500",
  "scale": 4
}
~~~

The value is `unscaledValue × 10^-scale`. In Java:

~~~java
BigDecimal value = new BigDecimal(
    new BigInteger(unscaledValue),
    scale
);
~~~

In a binary schema, `unscaledValue` can be bytes or a `BigInteger` representation; `scale` is an integer. Define:

- Byte order.
- Signed integer encoding.
- Scale range.
- Precision limit.
- Canonicalization.

This representation is flexible but requires an explicit contract and conversion code in every language.

## 52. Designing Decimals as Strings

A simple option is serializing `BigDecimal` as a decimal string:

~~~json
{
  "amount": "12345678901234567890.123400"
}
~~~

Advantages:

- Preserves decimal digits.
- Independent of floating-point.
- Readable and supported in many languages.

Disadvantages:

- Consumers must parse strings.
- Format/canonical form must be defined.
- No longer a numeric type at the wire layer.
- Can complicate validation and querying.

In some binary formats, strings are still encoded as text bytes. That does not make them native decimals.

## 53. Testing Integer Width with Boundary Values

Create a representative set of values:

~~~java
List<BigInteger> integerCases = List.of(
    BigInteger.valueOf(Integer.MIN_VALUE),
    BigInteger.valueOf(Integer.MAX_VALUE),
    BigInteger.valueOf(Long.MIN_VALUE),
    BigInteger.valueOf(Long.MAX_VALUE),
    BigInteger.ONE.shiftLeft(63),
    BigInteger.ONE.shiftLeft(64).subtract(BigInteger.ONE),
    BigInteger.ONE.shiftLeft(100)
);
~~~

For each format, determine:

- Which values are written directly.
- Which values need bignums/tags/logical types.
- Which values are rejected.
- Which values need custom representations.
- Which Java type the reader returns.

Do not only test round-trips with the same mapper. If data is exchanged across languages, test using actual consumer implementations.

## 54. Testing Decimals with a Representative Dataset

A useful test set:

~~~java
List<BigDecimal> decimalCases = List.of(
    new BigDecimal("0.1"),
    new BigDecimal("1.00"),
    new BigDecimal("123.4500"),
    new BigDecimal("-999999999999999999.9999"),
    new BigDecimal("1E+20"),
    new BigDecimal("1E-20"),
    new BigDecimal("12345678901234567890123456789012345.6")
);
~~~

These values verify:

- Common decimals.
- Scale and trailing zeros.
- Negative values.
- Positive exponents.
- Negative exponents.
- Very large precision.

With BSON `Decimal128`, some values may exceed precision/range. Tests must verify rejection or rounding per policy rather than removing failing cases.

## 55. Testing float and double

A test set can include:

~~~java
double[] values = {
    0.1d,
    -0.0d,
    Double.MIN_VALUE,
    Double.MIN_NORMAL,
    Double.MAX_VALUE,
    Double.NaN,
    Double.POSITIVE_INFINITY,
    Double.NEGATIVE_INFINITY
};
~~~

Not every format or module handles these values identically. If a format does not support a value or a module rejects it, treat that as an important test finding.

For bit-level round-trip:

~~~java
long before = Double.doubleToRawLongBits(value);
long after = Double.doubleToRawLongBits(restored);
assertEquals(before, after);
~~~

Use bit-level equality only when the contract requires preserving IEEE representation. For ordinary computations, delta/tolerance can be used, provided tolerance fits the business domain.

## 56. Example Round-Trip Test for Smile and CBOR

A test can run the same data structure against both factories:

~~~java
static void assertNumericRoundTrip(JsonFactory factory)
        throws Exception {

    ObjectMapper mapper = new ObjectMapper(factory);

    Map<String, Object> source = new LinkedHashMap<>();
    source.put("count", new BigInteger("123456789012345678901234"));
    source.put("amount", new BigDecimal("123.4500"));
    source.put("ratio", 0.1d);

    byte[] bytes = mapper.writeValueAsBytes(source);

    ObjectReader reader = mapper.readerFor(
        new TypeReference<Map<String, Object>>() {}
    ).with(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
     .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

    Map<String, Object> restored = reader.readValue(bytes);

    assertEquals(
        source.get("count"),
        restored.get("count")
    );
    assertEquals(
        0,
        ((BigDecimal) source.get("amount"))
            .compareTo((BigDecimal) restored.get("amount"))
    );
}
~~~

Invoke with `SmileFactory` and `CBORFactory` if the module/version in use supports these types:

~~~java
assertNumericRoundTrip(new SmileFactory());
assertNumericRoundTrip(new CBORFactory());
~~~

This is a test skeleton; if a module represents `BigDecimal` or `BigInteger` under a different convention, use the appropriate reader/serializer and verify the actual representation. Do not force every format into one expectation when their standards differ.

## 57. Example Test for a Typed BigDecimal Property

When a DTO declares `BigDecimal`:

~~~java
public class MoneyRecord {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
~~~

Test:

~~~java
MoneyRecord original = new MoneyRecord();
original.setAmount(new BigDecimal("123.4500"));

byte[] bytes = mapper.writeValueAsBytes(original);
MoneyRecord restored =
    mapper.readValue(bytes, MoneyRecord.class);

assertEquals(
    original.getAmount().scale(),
    restored.getAmount().scale()
);
assertEquals(
    0,
    original.getAmount().compareTo(restored.getAmount())
);
~~~

A typed property prevents the parser from choosing `Double` for a decimal when reading into `Object`. Still, the format and module must have a suitable representation to preserve `BigDecimal`.

## 58. Testing Avro Decimal Schemas

With Avro, tests must use a writer schema containing logical decimal:

~~~json
{
  "type": "record",
  "name": "Payment",
  "fields": [
    {
      "name": "amount",
      "type": {
        "type": "bytes",
        "logicalType": "decimal",
        "precision": 18,
        "scale": 4
      }
    }
  ]
}
~~~

Verify:

- `BigDecimal` precision does not exceed the schema.
- Scale matches or is converted per supported rules.
- Writer and reader both understand the logical type.
- Schema resolution when changing precision/scale.
- Whether `GenericRecord`/`SpecificRecord` or Jackson consumers read the same value.

Do not only test the Jackson Avro module while skipping Avro schema resolution, because the schema is part of the wire contract.

## 59. Testing Protobuf Unsigned and Decimal Messages

With Protobuf, create fixtures containing:

- Positive and negative `int32` and `int64`.
- Small negative `sint32`/`sint64`.
- `uint32` near the `2^32-1` boundary.
- `uint64` with the highest bit set.
- `fixed32`/`fixed64` and `sfixed32`/`sfixed64`.
- `float`/`double` with special values if permitted by the application.

If using a `DecimalValue` message, test:

- Negative and positive unscaled integers.
- Scale 0, positive, and negative if allowed by the schema.
- Maximum precision.
- Byte order and signed encoding.
- Invalid values or out-of-range scales.

Generated Protobuf Java classes have fixed numeric types; you cannot simply change a Java field to `BigInteger` and expect the wire schema to change automatically.

## 60. Testing BSON Decimal128

With BSON, tests must verify the exact BSON type produced:

- Does Java `int` become BSON `int32`?
- Does Java `long` become BSON `int64`?
- Does Java `double` become BSON `double`?
- Does `BigDecimal` become `Decimal128` or another type?

If using the BSON driver, inspect the BSON type of the field in the document after encoding. Do not simply deserialize back using the same codec because encode and decode could both apply an unintended conversion.

For `Decimal128`:

- Test maximum precision of 34 significant digits.
- Test exponent/range.
- Test negative numbers, zero, and trailing zeros.
- Test `NaN`/`Infinity` if the data domain uses `Decimal128` special values.
- Test out-of-range `BigDecimal` and verify reject/rounding policy.

## 61. Testing Ion Integers and Decimals

With Ion, specifically test:

- `BigInteger` beyond 64-bit.
- High-precision `BigDecimal`.
- Decimals with different scales but equal numeric values.
- Positive/negative exponents.
- Binary64 floats.
- Typed nulls if the contract uses typed nulls.

If the Jackson Ion module returns an Ion-specific type instead of `BigInteger`/`BigDecimal`, add boundary conversions. Verify both the Ion Java API and Jackson Databind mapping.

## 62. Do Not Test Only with the Same Serializer and Parser

Round-tripping through the same mapper can mask a compatibility bug. For example, a writer emits a custom extension tag and the same module's reader understands it, whereas other consumers do not.

Have three layers of testing:

1. **Internal round-trip:** the same module writes and reads.
2. **Interoperability:** an independent implementation reads data produced by Jackson and vice versa.
3. **Wire inspection:** inspect type markers, schemas, BSON types, CBOR tags, or Avro/Protobuf field types.

If a system communicates only between Java services on the same version, round-trip testing is still useful, yet insufficient for library upgrades or adding non-Java consumers.

## 63. Size and Performance Characteristics

Numeric capability is only one criterion. Formats also differ in:

- Payload size.
- Encode/decode cost.
- Self-describing vs. schema-required.
- Streamability.
- Language support.
- Long-term compatibility.
- Inspection/debugging tooling.

Small integers can be encoded very compactly using varint or variable-length integers. Fixed-width has predictable size. Decimal tags add overhead but preserve semantics better than `double`.

Do not conclude which format is always smallest. Size depends on field names, values, schema, token distribution, compression, and how modules write data.

## 64. Choosing a Format Based on Numeric Needs

| Need | Option worth considering | Reason |
|---|---|---|
| JSON-style POJOs, simple Jackson integration | Smile | Structure close to JSON and binary tokens |
| Interoperability under a general binary standard, needing bignum/tags | CBOR | Has integers, bignum tags, and decimal fractions |
| MongoDB documents, needing `Decimal128` | BSON | Numeric types fit the MongoDB ecosystem |
| Schema-managed events, explicit decimal precision/scale | Avro | Schema and logical decimal |
| Schema-backed RPC/messages, needing unsigned and optimal wire size | Protobuf | Multiple integer types, ZigZag, fixed-width |
| Large integer/decimal precision in a self-describing data model | Ion | Rich numeric model |

This is initial guidance. Choose after verifying libraries in both producers and consumers, schema governance capability, and real data limits.

## 65. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Thinking binary is always more accurate than JSON | Precision can still be lost via float/double | Choose appropriate numeric representations |
| Storing money as `double` | Decimal rounding errors | Use decimal or integer minor units |
| Casting `BigInteger` to `long` | Overflow or dropped bits | Check range, use exact conversion |
| Treating `uint64` as signed `long` | Large values display as negative | Use unsigned helpers or `BigInteger` |
| Thinking BSON `Decimal128` holds any `BigDecimal` | Precision/range are bounded | Check 34-digit precision and exponent limits |
| Thinking Avro `bytes` automatically means `BigDecimal` | Logical type may be ignored | Use decimal schema and conversion |
| Thinking Protobuf has a decimal primitive | No standard decimal type | Design a message or string representation |
| Reading `float` into `BigDecimal` and assuming exactness | Binary error already existed beforehand | Record decimals from an exact source |
| Testing only small numbers | Misses overflow/precision boundaries | Test min/max and out-of-range values |
| Round-tripping only within the same module | Fails to catch interoperability bugs | Test with independent implementations |
| Not distinguishing schema from wire bytes | Readers cannot decode accurately | Manage writer/reader schemas |

## 66. Checklist for Evaluating a Binary Format Module

Before using in production:

- Identify the exact module and version.
- Check which numeric types the format standard supports.
- Check how the module maps Java `byte`/`short`/`int`/`long`.
- Test `BigInteger` and `BigDecimal` directly.
- Test unsigned integers if the format supports them.
- Test `float`/`double`, `NaN`, `Infinity`, and negative zero.
- Test decimal precision, scale, and exponents.
- Test overflow and coercion.
- Check untyped `Map`/`Object` `Number` subtypes.
- Check schemas/logical types/tags if the format relies on them.
- Test interoperability with consumers using different libraries/languages.
- Check whether module upgrades alter wire encoding.
- Store binary fixtures or versioned schemas for regression testing.

## 67. Practical Evaluation Workflow

An evaluation workflow can proceed as follows:

1. List the actual Java types of each numeric field.
2. Document minimum/maximum business value ranges.
3. Document precision/scale required for decimals.
4. Select the candidate format and Jackson module.
5. Record boundary data into fixtures.
6. Serialize and inspect wire types/markers where possible.
7. Deserialize into the exact Java types.
8. Compare values, scales, or bit patterns as required.
9. Read the data using an independent consumer.
10. Test schema evolution and backward compatibility.
11. Measure size and performance on representative data.
12. Document unsupported values and rejection/conversion policies.

Diagram:

~~~text
Business requirements for numbers
          |
          v
Choose Java numeric types
          |
          v
Choose binary format + schema/tags
          |
          v
Verify Jackson module capabilities
          |
          v
Round-trip + boundary tests
          |
          v
Interoperability tests
          |
          v
Accept or choose another representation
~~~

## 68. Practical Principles

- Evaluate the wire format standard and the Jackson module as two separate layers.
- Use `int`/`long` when value ranges fit within their bounds.
- Use `BigInteger` when integers exceed 64-bit and the format/module supports it or has an explicit representation.
- Do not use `float`/`double` for money requiring exact decimals.
- Use `BigDecimal`, decimal logical types, `Decimal128`, or unscaled integers according to format limits.
- Remember BSON `Decimal128` only has finite precision of 34 significant digits.
- Remember Avro decimal requires schema precision/scale.
- Remember Protobuf has no decimal primitive and Java unsigned requires handling.
- Remember CBOR bignums/decimal fractions are tags that consumers must understand.
- Remember Ion has rich integer/decimal types, though mapping must still be verified.
- Test Smile/CBOR/format-specific modules on the exact version in use.
- Distinguish numeric value from `BigDecimal` scale.
- Verify overflow, coercion, and unsigned semantics.
- Verify `NaN`, `Infinity`, and negative zero when permitted by the data domain.
- Test typed DTOs and untyped `Map`/`Object` separately.
- Do not rely solely on round-trips with the same mapper; inspect wire data and independent consumers.
- Choose formats based on data, schema, interoperability, and operational needs.

The numeric expressive power of a binary format is not determined merely by having integer or float tokens. You must know bit widths, signedness, decimal precision, scale, schema, and how the Jackson module maps those values into Java. Only by testing the format standard, module version, data boundaries, and independent consumers can an application select a representation that preserves values rather than merely producing a payload readable in a single internal round-trip.
