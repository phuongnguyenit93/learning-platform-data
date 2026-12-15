# Integer, Long, and Unsigned Number Representation (Java 8+)

Java uses `int` and `long` as **signed integer types**, yet their 32 or 64 bits are also commonly used to carry **unsigned** values specified by network protocols, binary formats, databases, or external systems. **Since Java 8**, `Integer` and `Long` have provided official methods to parse, print, compare, divide, and compute remainders **under unsigned interpretation**, while the primitives themselves remain ordinary `int` or `long`.

Key point: **unsigned is not a new primitive in Java**. A single bit pattern stored in an `int` can display as a negative number when interpreted as signed, yet as a large positive number when interpreted as unsigned. Correct operations must preserve the bit pattern and use APIs that match the data contract: `parseUnsignedInt`, `parseUnsignedLong`, `toUnsignedString`, `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`, and `Integer.toUnsignedLong`; use `BigInteger` when you need an **exact positive value greater than `Long.MAX_VALUE`**.

This lesson uses knowledge that remains supported in modern Java, clearly distinguishing APIs introduced in Java 8 from overloads added later. The standalone Java program below has been compiled with JDK 17 and includes 32/64-bit boundary tests.

## 1. Ranges of `int`, `long`, `Integer`, and `Long`

| Type | Bit width | **Signed** range | **Unsigned** range of the same bits |
| --- | --- | --- | --- |
| `int` | 32 | -2³¹ to 2³¹−1 | 0 to 2³²−1 |
| `long` | 64 | -2⁶³ to 2⁶³−1 | 0 to 2⁶⁴−1 |
| `Integer` | Wrapper for `int` | Same range as `int` | Provides static methods for unsigned interpretation |
| `Long` | Wrapper for `long` | Same range as `long` | Provides static methods for unsigned interpretation |

Values to remember:

| Milestone | Decimal value |
| --- | --- |
| `Integer.MIN_VALUE` | -2147483648 |
| `Integer.MAX_VALUE` | 2147483647 |
| unsigned 32-bit max | 4294967295 |
| `Long.MIN_VALUE` | -9223372036854775808 |
| `Long.MAX_VALUE` | 9223372036854775807 |
| unsigned 64-bit max | 18446744073709551615 |

`Integer.SIZE` = 32, `Long.SIZE` = 64, `Integer.BYTES` = 4, and `Long.BYTES` = 8. `Integer` and `Long` are wrapper objects for signed primitives, **not new unsigned classes**. `Integer.compareTo` and `Long.compareTo` still use **signed** ordering, even though the same classes provide additional unsigned static helpers.

### Two meanings of one bit pattern

~~~text
32 bits:    11111111 11111111 11111111 11111111
Hex:        FFFFFFFF
Signed:     -1
Unsigned:   4294967295

32 bits:    10000000 00000000 00000000 00000000
Hex:        80000000
Signed:     -2147483648
Unsigned:   2147483648
~~~

In two's complement representation, the highest bit carries a negative weight when interpreted as signed. However, bits in memory do not carry a built-in signed or unsigned label. When Java receives the four bytes `FF FF FF FF`, it can store them in an `int` as `-1` without **losing any bit**.

~~~java
int bits = -1;
System.out.println(Integer.toString(bits));         // -1
System.out.println(Integer.toUnsignedString(bits)); // 4294967295
System.out.println(Integer.toHexString(bits));      // ffffffff
~~~

These three lines use **one single bit pattern** and do not modify the `bits` variable.

## 2. Java 8 unsigned methods

| API | Output | Purpose |
| --- | --- | --- |
| `Integer.parseUnsignedInt(String)` | `int` | Parse decimal in 0..2³²−1 into raw 32 bits |
| `Integer.parseUnsignedInt(String,int)` | `int` | Parse with radix |
| `Integer.toUnsignedString(int)` | `String` | Print unsigned32 decimal |
| `Integer.toUnsignedString(int,int)` | `String` | Print unsigned32 with radix |
| `Integer.toUnsignedLong(int)` | `long` | Zero-extend 32→64 bits to obtain a non-negative number |
| `Integer.compareUnsigned(int,int)` | `int` | Unsigned32 comparison |
| `Integer.divideUnsigned(int,int)` | `int` | Unsigned32 integer division quotient |
| `Integer.remainderUnsigned(int,int)` | `int` | Unsigned32 remainder |
| `Long.parseUnsignedLong(String)` | `long` | Parse decimal 0..2⁶⁴−1 into raw 64 bits |
| `Long.parseUnsignedLong(String,int)` | `long` | Parse unsigned64 with radix |
| `Long.toUnsignedString(long)` | `String` | Print unsigned64 decimal |
| `Long.toUnsignedString(long,int)` | `String` | Print unsigned64 with radix |
| `Long.compareUnsigned(long,long)` | `int` | Unsigned64 comparison |
| `Long.divideUnsigned(long,long)` | `long` | Unsigned64 quotient |
| `Long.remainderUnsigned(long,long)` | `long` | Unsigned64 remainder |

These methods have existed since **Java 8** and remain supported. There is no `uint` or `ulong` keyword in Java. **Version note:** the `parseUnsignedInt(CharSequence, beginIndex, endIndex, radix)` overload and the corresponding `Long` overload were added in **Java 9**, so do not call them when the project must stay Java 8 compatible.

Do not confuse "having unsigned helpers" with being able to use `int` to store a positive value of 4294967295 under signed comparison: the raw `int` is still `-1`.

## 3. `Integer.parseUnsignedInt` — reading the full 32-bit range

~~~java
int raw = Integer.parseUnsignedInt("4294967295");
// raw == -1 under signed interpretation.

String decimal = Integer.toUnsignedString(raw);
// "4294967295".
~~~

`parseUnsignedInt` checks that the string falls within the unsigned32 range and **returns the bit pattern in an `int`**, even when the highest bit is 1. Therefore, the result can be negative when printed with `System.out.println(raw)`.

Comparison:

~~~java
// Integer.parseInt("4294967295"): NumberFormatException.
int bits = Integer.parseUnsignedInt("4294967295");
// Succeeds; bits == -1.
~~~

`Integer.parseInt` supports only the **signed int** range. Do not work around this by parsing a huge number and narrowing with a cast **before** checking range: casting drops high bits and can hide errors.

### Hex and radix

~~~java
int high = Integer.parseUnsignedInt("80000000", 16);
System.out.println(high);                          // -2147483648
System.out.println(Integer.toUnsignedString(high)); // 2147483648

int max = Integer.parseUnsignedInt("FFFFFFFF", 16);
System.out.println(Integer.toUnsignedString(max, 16)); // ffffffff
~~~

Valid radices are in the range `2..36`. The `String` argument to `parseUnsignedInt(s,16)` is a **digit sequence** and does not accept a `0x` prefix by default. If a data source requires `0xFFFFFFFF`, the application should validate and strip the prefix according to its schema before calling parse, rather than silently stripping arbitrary characters.

## 4. `Long.parseUnsignedLong` — reading 64-bit unsigned values

The unsigned64 upper limit is 18446744073709551615, which is **greater than** `Long.MAX_VALUE`:

~~~java
long bits = Long.parseUnsignedLong("18446744073709551615");

System.out.println(bits);                       // -1
System.out.println(Long.toUnsignedString(bits)); // 18446744073709551615
~~~

The return type is still `long`. `Long.parseUnsignedLong` **does not** produce an out-of-range signed positive integer; it preserves all 64 bits and leaves unsigned interpretation to the unsigned helpers.

Highest bit of a `long`:

~~~java
long high = Long.parseUnsignedLong("9223372036854775808");

System.out.println(high);                       // -9223372036854775808
System.out.println(Long.toUnsignedString(high)); // 9223372036854775808
~~~

In base 16:

~~~java
long max = Long.parseUnsignedLong("ffffffffffffffff", 16);
String hex = Long.toUnsignedString(max, 16);
// "ffffffffffffffff".
~~~

`Long.parseLong("18446744073709551615")` throws `NumberFormatException` because it only accepts the **signed long** range. Likewise, do not parse `"-1"` with `parseUnsignedLong` expecting Java to treat it as unsigned max: text with a minus sign is **invalid under the unsigned parser contract**.

## 5. Formatting unsigned values with `toUnsignedString`

| Raw bit pattern | Signed decimal | Unsigned decimal | Unsigned hex |
| --- | --- | --- | --- |
| `int -1` | `-1` | `4294967295` | `ffffffff` |
| `int Integer.MIN_VALUE` | `-2147483648` | `2147483648` | `80000000` |
| `long -1L` | `-1` | `18446744073709551615` | `ffffffffffffffff` |
| `long Long.MIN_VALUE` | `-9223372036854775808` | `9223372036854775808` | `8000000000000000` |

~~~java
int raw32 = -1;
String decimal32 = Integer.toUnsignedString(raw32);
String binary32 = Integer.toUnsignedString(raw32, 2);
String hex32 = Integer.toUnsignedString(raw32, 16);

long raw64 = -1L;
String decimal64 = Long.toUnsignedString(raw64);
String hex64 = Long.toUnsignedString(raw64, 16);
~~~

`toUnsignedString(...,radix)` does not automatically prepend `0x`/`0b` and does not pad to the fixed digit width of a binary field. If a protocol requires **8 hex digits for u32** or **16 hex digits for u64**, apply external padding according to the published format. Do not use signed `Integer.toString(raw)` to serialize unsigned32 in an API, because raw values with the sign bit set become negative digits.

### `Long.toHexString` and `Integer.toHexString`

The `toHexString` methods also format the bit pattern as hex without a negative sign prefix. However, in code dealing with an unsigned domain, `toUnsignedString(raw,16)` communicates **unsigned interpretation intent** more clearly to readers. Both remain supported APIs.

## 6. `Integer.toUnsignedLong`: zero-extension vs. signed cast

~~~java
int raw = -1;

long signed = (long) raw;              // -1
long unsigned = Integer.toUnsignedLong(raw); // 4294967295
~~~

The cast `(long)raw` performs **sign-extension**: it repeats the sign bit on the left. `Integer.toUnsignedLong(raw)` performs **zero-extension**: the high bits of the `long` are set to 0, preserving the lower 32 raw bits. Because every unsigned32 value is at most 4294967295, a signed `long` can hold the **entire range as non-negative numbers**.

Bit-level equivalent:

~~~java
long unsigned = raw & 0xFFFF_FFFFL;
// 4294967295.
~~~

While masking is valid, `Integer.toUnsignedLong` makes the semantics clearer and easier to review. Do not convert one operand to `long` as unsigned and then compare it with another raw `int` operand that is still signed: keep conversion conventions consistent.

### When should you widen u32 to `long`?

- Protocol data uses **unsigned 32-bit** and the application needs to perform arithmetic as positive numbers.
- A sequence/counter field in a binary format needs to be displayed in decimal from 0..4294967295.
- A 32-bit checksum is stored via a raw `int` and needs to be exposed in an API as a positive value.
- A DB/API numeric type is wide enough for the unsigned32 range and you want to avoid storing negative raw ints.

Conversely, if you only pass the exact 32 bits through a binary protocol, you can keep the raw `int` and use unsigned helpers when formatting or comparing.

## 7. `Byte` and `Short`: 8/16-bit unsigned widening

`byte` and `short` in Java are also signed. For byte `0xFF`, the `byte` value is -1; casting it directly to `int` preserves -1.

Java 8 provides:

~~~java
byte rawByte = (byte) 0xFF;

int u8 = Byte.toUnsignedInt(rawByte);   // 255.
long u8Long = Byte.toUnsignedLong(rawByte); // 255.

short rawShort = (short) 0xFFFF;
int u16 = Short.toUnsignedInt(rawShort); // 65535.
long u16Long = Short.toUnsignedLong(rawShort); // 65535.
~~~

`Byte.toUnsignedInt` is cleaner to read than `rawByte & 0xFF`; the same applies to `short`. **`Byte.compareUnsigned` and `Short.compareUnsigned` were introduced in Java 9**, so do not use them in projects that only support Java 8; instead, widen to a non-negative `int` and then compare.

These APIs are very useful when working with `byte[]` from files, networks, devices, or binary protocols.

## 8. Unsigned comparison with `compareUnsigned`

~~~java
int x = -1; // unsigned: 4294967295.
int y = 1;

System.out.println(Integer.compare(x, y));         // -1
System.out.println(Integer.compareUnsigned(x, y)); // 1
~~~

Under signed semantics, -1 is less than +1; under unsigned semantics, 4294967295 is greater than 1. `Integer.compareUnsigned(a,b)` and `Long.compareUnsigned(a,b)` provide unsigned ordering, where negative/0/positive represent less-than/equal/greater-than. Do not couple logic to the assumption that **every comparator returns strictly -1/0/1**, even though these concrete examples produce those values.

~~~java
int first = Integer.parseUnsignedInt("4294967295");
int second = 1;

boolean signedLess = first < second; // true.
boolean unsignedGreater =
        Integer.compareUnsigned(first, second) > 0; // true.
~~~

The `<`, `>` operators and the natural ordering of `Integer.compareTo`/`Long.compareTo` use **signed** comparison. If a field represents u32/u64, use an unsigned comparator consistently.

### Sorting in unsigned order

~~~java
List<Integer> values = new ArrayList<>(
        Arrays.asList(-1, 0, 1, Integer.MIN_VALUE));

values.sort(Integer::compareUnsigned);

String ordered = values.stream()
        .map(Integer::toUnsignedString)
        .collect(Collectors.joining(", "));
// 0, 1, 2147483648, 4294967295.
~~~

For `List<Long>`, use `Long::compareUnsigned`. `Collections.sort(list)` or `stream.sorted()` without a comparator uses signed natural order.

### Wrapping sequence counters differ from numeric order

If a 32-bit counter wraps from unsigned 4294967295 to 0, `Integer.compareUnsigned(0,-1) < 0` still holds under **unsigned numerical order**. However, "0 is a **newer** sequence because the counter just wrapped around" is a **protocol-specific rule**. Unsigned comparison alone does not solve wrap ordering; you must implement a window/cycle-based algorithm as specified.

## 9. Division and remainder: `divideUnsigned`/`remainderUnsigned`

The `/` and `%` operators in Java use **signed interpretation**. If a raw `int` is -1 but the source meaning is unsigned max, use:

~~~java
int raw32 = Integer.parseUnsignedInt("4294967295");

int q32 = Integer.divideUnsigned(raw32, 10);      // 429496729.
int r32 = Integer.remainderUnsigned(raw32, 10);  // 5.
~~~

Because 4294967295 = 429496729 × 10 + 5, the unsigned calculation matches the mathematical values.

For 64 bits:

~~~java
long raw64 = Long.parseUnsignedLong("18446744073709551615");

long q64 = Long.divideUnsigned(raw64, 10L);
long r64 = Long.remainderUnsigned(raw64, 10L);

// q64 = 1844674407370955161, r64 = 5.
~~~

**The quotient and remainder are still raw `int`/`long` values.** If an unsigned quotient exceeds signed max, printing it directly can still appear negative. Use `toUnsignedString` for values you want to serialize with unsigned semantics.

Division by 0 still throws `ArithmeticException`:

~~~java
// Integer.divideUnsigned(10, 0) -> ArithmeticException.
// Long.remainderUnsigned(10L, 0L) -> ArithmeticException.
~~~

Do not treat unsigned methods as a mechanism to avoid division by zero.

## 10. Addition, subtraction, multiplication, and overflow

Java 8 does not provide `Integer.addUnsigned` or `Long.multiplyUnsigned` helpers. The reason: at the same bit width, bit-level **addition, subtraction, and multiplication** produce the same bit result **modulo 2³²/2⁶⁴**, whether the bits are interpreted as signed or unsigned. What differs is the expectation on **overflow**.

~~~java
int maxU32 = Integer.parseUnsignedInt("4294967295");
int next = maxU32 + 1;

System.out.println(Integer.toUnsignedString(next)); // 0.
~~~

It wraps modulo 2³². If business logic requires the **exact mathematical sum**, 0 is wrong. Unsigned32 can be widened to `long`:

~~~java
long exactU32Sum = Integer.toUnsignedLong(maxU32) + 1;
// 4294967296.
~~~

For unsigned64 where a sum may exceed 2⁶⁴−1, use `BigInteger`. `Math.addExact` checks for **signed overflow**, not "unsigned exact addition" for arbitrary domains.

### Detecting carry on unsigned32 addition

~~~java
int sum = a + b;
boolean carry = Integer.compareUnsigned(sum, a) < 0;
~~~

This is a snippet inside a method with raw `int a` and `int b`. For **two unsigned32 operands**, modular addition has wrapped if `sum` is unsigned-less than `a`. While carry-bit logic works, converting each u32 to `long` before adding is easier to read when the range permits.

### Signed overflow is a separate concern

~~~java
int signedWrapped = Integer.MAX_VALUE + 1;
// Integer.MIN_VALUE.

int unsignedWrapped = Integer.parseUnsignedInt("4294967295") + 1;
// raw 0; unsigned display "0".
~~~

Both snippets perform operations on the same `int` type, yet carry different domain meanings. When overflow is disallowed, choose a wider type or validate **before writing the result data**.

## 11. `>>`, `>>>`, masking, and bit width

- `>>`: arithmetic right shift, repeating the sign bit on the left.
- `>>>`: logical right shift, filling 0s on the left.
- `<<`: left shift, discarding bits shifted past the width.
- `&`: bitwise AND, useful for masking bits.

~~~java
int raw = -1;

int arithmetic = raw >> 1; // -1.
int logical = raw >>> 1;    // 2147483647.
~~~

With `long raw = -1L`, `raw >>> 1` yields `Long.MAX_VALUE`. However, `>>>` **does not create a new unsigned primitive**, nor does it replace interpreting all 64 bits with `Long.toUnsignedString`.

### Extracting four bytes from a raw `int`

~~~java
int bits = 0xAABBCCDD;

int b0 = (bits >>> 24) & 0xFF; // 170.
int b1 = (bits >>> 16) & 0xFF; // 187.
int b2 = (bits >>>  8) & 0xFF; // 204.
int b3 = bits & 0xFF;          // 221.
~~~

Watch the **shift count**: Java uses only the lowest 5 bits of the shift distance for `int` (modulo 32) and the lowest 6 bits for `long` (modulo 64). Thus `1 << 32` on an `int` actually acts like `1 << 0`, not a shift past 32 bits. Validate shift distances if they come from untrusted input.

Bit shifts do not determine the endianness of a byte array. Endianness is a separate rule of the protocol or binary format.

## 12. Reading unsigned values from `byte[]` with `ByteBuffer`

A 32-bit unsigned big-endian field:

~~~java
byte[] packet = {
        (byte) 0x80, (byte) 0x00, (byte) 0x00, (byte) 0x00
};

int raw = ByteBuffer.wrap(packet)
        .order(ByteOrder.BIG_ENDIAN)
        .getInt();

long positive = Integer.toUnsignedLong(raw);
// 2147483648.
~~~

`ByteBuffer.getInt()` returns a **signed raw int** because Java has no `uint32`. `Integer.toUnsignedLong` then interprets the raw `int` as a non-negative number.

Reading the same bytes with `ByteOrder.LITTLE_ENDIAN` produces a different bit pattern. Do not rely on the machine's native byte order when a protocol specifies endianness. Avoid `(int)byteValue` expecting 255 from byte `0xFF`: casting sign-extends it to -1, whereas `Byte.toUnsignedInt` returns 255.

### `BigInteger` and byte arrays

The `new BigInteger(byte[])` constructor interprets the byte array as **signed two's complement**. When you want an **unsigned big-endian magnitude**:

~~~java
byte[] bytes = {(byte) 0xFF, (byte) 0xFF};

BigInteger positive = new BigInteger(1, bytes);
// 65535.

BigInteger signed = new BigInteger(bytes);
// -1.
~~~

The constructor with `signum=1` is a standard supported API. If the source uses little-endian, reorder the bytes according to the contract **before** constructing the `BigInteger`; do not assume every byte array is big-endian.

## 13. `BigInteger`: exact integers beyond signed `long`

A signed `long` cannot hold the positive value 18446744073709551615. If a problem truly requires **positive numbers and exact arithmetic** across the full unsigned64 range, use `java.math.BigInteger`:

~~~java
long raw = Long.parseUnsignedLong("18446744073709551615");
BigInteger value = new BigInteger(Long.toUnsignedString(raw));

BigInteger plusOne = value.add(BigInteger.ONE);
// 18446744073709551616.
~~~

**Do not use `BigInteger.valueOf(raw)`** when the raw `long` has sign bit 1 and you want unsigned semantics:

~~~java
long raw = -1L;

BigInteger wrong = BigInteger.valueOf(raw); // -1.
BigInteger correct = new BigInteger(Long.toUnsignedString(raw));
// 18446744073709551615.
~~~

A `BigInteger` can even exceed unsigned64; if the schema restricts values to exactly 64 bits, validate explicitly:

~~~java
BigInteger maxU64 = BigInteger.ONE.shiftLeft(64)
        .subtract(BigInteger.ONE);

BigInteger value = new BigInteger("18446744073709551615");
boolean valid = value.signum() >= 0
        && value.compareTo(maxU64) <= 0;
// true.
~~~

`BigInteger.longValue()` is not an "always exact" conversion: when narrowing a large number, high bits are discarded, which can produce a negative `long`. Only convert when the intent is to extract the **raw low 64 bits** or after validating within the signed range.

## 14. `Integer`/`Long` in Collections, Streams, and wrappers

`List<Integer>` or `List<Long>` holds wrappers of **signed primitives**; autoboxing does not make them unsigned. `Collections.sort`, `Integer.compareTo`, `Long.compareTo`, `IntStream.sorted`, and `LongStream.sorted` use signed order unless an explicit comparator or strategy is provided.

~~~java
List<Integer> values =
        Arrays.asList(-1, 0, 1, Integer.MIN_VALUE);

List<Integer> ordered = new ArrayList<>(values);
ordered.sort(Integer::compareUnsigned);

String output = ordered.stream()
        .map(Integer::toUnsignedString)
        .collect(Collectors.joining(", "));
// 0, 1, 2147483648, 4294967295.
~~~

To find the unsigned maximum:

~~~java
Optional<Integer> maximum = values.stream()
        .max(Integer::compareUnsigned);
~~~

`Optional` can be empty if the source is empty. Do not call `max(Comparator.naturalOrder())` and treat it as unsigned. For `TreeSet`/`TreeMap`, you can pass an unsigned comparator at construction time if business logic requires that order.

When using wrappers, remember that `Integer`/`Long` can be `null`. Method-reference comparators do not handle `null` automatically; decide on a null policy upfront. For large datasets, avoid unnecessary boxing, but never replace an unsigned comparator with a signed primitive sort when doing so changes the semantics.

## 15. Parser boundaries and invalid data

~~~java
Integer.parseUnsignedInt("4294967295"); // valid.
Long.parseUnsignedLong("18446744073709551615"); // valid.

// These throw NumberFormatException:
// Integer.parseUnsignedInt("4294967296");
// Long.parseUnsignedLong("18446744073709551616");
// Integer.parseUnsignedInt("-1");
~~~

**Unsigned parsing validates the range** and does not silently wrap modulo to accept arbitrary decimals. Inputs requiring validation include:

- Null, empty, or whitespace-only strings.
- Minus signs, characters outside the radix, or radices outside `2..36`.
- Values exceeding the unsigned maximum by 1 or more.
- ASCII plus signs, leading zeros, and hex casing according to the agreed format rules.
- Overly long inputs that could consume resources; enforce schema length limits before parsing.
- Some parsing methods rely on `Character.digit`; if a protocol permits **ASCII** digits only, validate explicitly rather than assuming parsing automatically proves the input is ASCII-only.

### Hex with `0x` prefix

~~~java
String input = "0xFFFFFFFF";

if (!input.startsWith("0x")) {
    throw new IllegalArgumentException("Expected 0x prefix");
}
int raw = Integer.parseUnsignedInt(input.substring(2), 16);
// raw = -1 signed, unsigned = 4294967295.
~~~

This is an application-level prefix policy; Java does not treat `0x` as digits in `parseUnsignedInt(String,int)`. If you need to support `0X`, spaces, or other prefixes, define and validate them explicitly.

## 16. API/JSON/database data and precision

### Unsigned32 → `long` for JSON numeric values

Every unsigned32 fits in a signed `long`:

~~~java
long positive = Integer.toUnsignedLong(rawUnsigned32);
~~~

If the backend and JSON/DB schema agree on the 0..4294967295 range, this is clean and clear. Do not emit negative raw signed ints when the client expects an unsigned32 decimal.

### Unsigned64 and JavaScript `Number`

The unsigned64 max 18446744073709551615 exceeds the exact integer range commonly safe in **JavaScript `Number`** (up to 2⁵³−1). If IDs must round-trip 100% accurately, use a decimal **string** schema or a big-integer-capable mechanism agreed upon by both client and server:

~~~json
{"unsigned64Id":"18446744073709551615"}
~~~

On the Java side, use `Long.toUnsignedString(raw)` to produce the exact decimal value. A JSON number does not guarantee that every JavaScript client preserves all 64 bits. Do not silently change the type of a published API field without versioning or schema migration.

### Database drivers

Depending on the DBMS, numeric columns may or may not support unsigned types, and JDBC drivers map them differently to `long`, `BigDecimal`, `BigInteger`, or `String`. Do not assume `ResultSet.getLong()` can always hold full **unsigned64 positive values**. Check the schema/driver contract and test boundary values explicitly.

### Do not "fix" negative numbers with unsigned when the domain is truly signed

An account balance of `-1` meaning money owed is not unsigned max. Calling `Long.toUnsignedString(-1)` yields 18446744073709551615, which **hides bugs or inverts business meaning**. Only interpret a field as unsigned when the source field **is specified as unsigned**.

## 17. Applications: checksums, sequences, and binary protocols

- Algorithmically, a CRC32 is an unsigned 32-bit value. `java.util.zip.CRC32.getValue()` returns a non-negative `long` in the range 0..4294967295. If you receive 4 raw bytes into an `int`, `Integer.toUnsignedLong` produces the correct decimal output.
- CRC32 is an accidental-error check code, **not a cryptographic authentication mechanism**. Never use it in place of a cryptographic hash, MAC, or signature.
- For sequences wrapping modulo 2³² or 2⁶⁴, `compareUnsigned` gives numeric order, not which record is "newer" across a wrap boundary; protocol-specific rules are required.
- For bit fields from the network, byte order and masks must follow the protocol. Do not use unsigned values as allocation offsets or lengths before validating bounds and sizes.
- If an ID is purely an **opaque identifier**, you can keep a validated decimal `String` instead of doing unnecessary arithmetic.

## 18. Standalone, verified Java program

Create **`UnsignedIntegerDemo.java`**. The code uses only APIs available since Java 8, fixed data, and has no dependency on system clock or locale. It tests raw bit patterns, unsigned parsing/formatting, zero extension, unsigned sorting, division/remainder, `BigInteger`, byte order, shifts, and overflow.

~~~java
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.*;
import java.util.stream.Collectors;

public final class UnsignedIntegerDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        int u32 = Integer.parseUnsignedInt("4294967295");
        int high32 = Integer.parseUnsignedInt("80000000", 16);
        long u64 = Long.parseUnsignedLong("18446744073709551615");
        long high64 = Long.parseUnsignedLong("9223372036854775808");

        System.out.println("int signed: " + u32);
        System.out.println("int unsigned: " + Integer.toUnsignedString(u32));
        System.out.println("int toUnsignedLong: " + Integer.toUnsignedLong(u32));
        System.out.println("int cast to long: " + (long) u32);
        System.out.println("int unsigned hex: " + Integer.toUnsignedString(u32, 16));
        System.out.println("int high-bit signed: " + high32);
        System.out.println("int high-bit unsigned: " + Integer.toUnsignedString(high32));

        System.out.println("int signed compare(-1,1): " + Integer.compare(-1, 1));
        System.out.println("int unsigned compare(-1,1): " + Integer.compareUnsigned(-1, 1));
        System.out.println("int unsigned /10: " + Integer.divideUnsigned(u32, 10));
        System.out.println("int unsigned %10: " + Integer.remainderUnsigned(u32, 10));

        System.out.println("long signed: " + u64);
        System.out.println("long unsigned: " + Long.toUnsignedString(u64));
        System.out.println("long unsigned hex: " + Long.toUnsignedString(u64, 16));
        System.out.println("long high-bit signed: " + high64);
        System.out.println("long high-bit unsigned: " + Long.toUnsignedString(high64));
        System.out.println("long unsigned compare(-1,1): " + Long.compareUnsigned(-1L, 1L));
        System.out.println("long unsigned /10: " + Long.divideUnsigned(u64, 10L));
        System.out.println("long unsigned %10: " + Long.remainderUnsigned(u64, 10L));

        BigInteger unsigned64 = new BigInteger(Long.toUnsignedString(u64));
        BigInteger unsigned64Bytes = new BigInteger(1,
                new byte[] {-1,-1,-1,-1,-1,-1,-1,-1});
        BigInteger signed64Bytes = new BigInteger(
                new byte[] {-1,-1,-1,-1,-1,-1,-1,-1});
        System.out.println("unsigned long as BigInteger: " + unsigned64);
        System.out.println("unsigned byte array: " + unsigned64Bytes);
        System.out.println("signed byte array: " + signed64Bytes);

        System.out.println("byte unsigned: " + Byte.toUnsignedInt((byte) -1));
        System.out.println("short unsigned: " + Short.toUnsignedInt((short) -1));
        int fromNetwork = ByteBuffer.wrap(
                new byte[] {(byte) 0x80, 0, 0, 0})
                .order(ByteOrder.BIG_ENDIAN).getInt();
        System.out.println("network u32: " + Integer.toUnsignedLong(fromNetwork));

        System.out.println("arithmetic right shift: " + (-1 >> 1));
        System.out.println("logical right shift: " + (-1 >>> 1));

        List<Integer> values = new ArrayList<>(Arrays.asList(
                -1, 0, 1, Integer.MIN_VALUE));
        values.sort(Integer::compareUnsigned);
        String sorted = values.stream()
                .map(Integer::toUnsignedString)
                .collect(Collectors.joining(", "));
        System.out.println("unsigned sorted: [" + sorted + "]");

        int wrappedU32 = u32 + 1;
        BigInteger exactU32PlusOne = BigInteger.valueOf(
                Integer.toUnsignedLong(u32)).add(BigInteger.ONE);
        System.out.println("u32 wrapped +1: " + Integer.toUnsignedString(wrappedU32));
        System.out.println("u32 exact +1: " + exactU32PlusOne);

        boolean rejected32 = false;
        boolean rejected64 = false;
        boolean rejectedNegative = false;
        boolean signedOverflow = false;
        try {
            Integer.parseUnsignedInt("4294967296");
        } catch (NumberFormatException ex) {
            rejected32 = true;
        }
        try {
            Long.parseUnsignedLong("18446744073709551616");
        } catch (NumberFormatException ex) {
            rejected64 = true;
        }
        try {
            Integer.parseUnsignedInt("-1");
        } catch (NumberFormatException ex) {
            rejectedNegative = true;
        }
        try {
            Math.addExact(Integer.MAX_VALUE, 1);
        } catch (ArithmeticException ex) {
            signedOverflow = true;
        }
        System.out.println("out of range u32 rejected: " + rejected32);
        System.out.println("out of range u64 rejected: " + rejected64);
        System.out.println("negative text rejected: " + rejectedNegative);
        System.out.println("signed addExact overflow: " + signedOverflow);

        check(u32 == -1 && high32 == Integer.MIN_VALUE, "u32 bit pattern");
        check(Integer.toUnsignedLong(u32) == 4294967295L, "zero extend");
        check(Integer.compareUnsigned(-1, 1) > 0, "u32 compare");
        check(Integer.divideUnsigned(u32, 10) == 429496729, "u32 quotient");
        check(Integer.remainderUnsigned(u32, 10) == 5, "u32 remainder");
        check(u64 == -1L && high64 == Long.MIN_VALUE, "u64 bit pattern");
        check(Long.compareUnsigned(u64, 1L) > 0, "u64 compare");
        check(Long.divideUnsigned(u64, 10L) == 1844674407370955161L,
                "u64 quotient");
        check(Long.remainderUnsigned(u64, 10L) == 5L, "u64 remainder");
        check(unsigned64.equals(unsigned64Bytes), "big integer magnitude");
        check(signed64Bytes.equals(BigInteger.valueOf(-1L)), "signed bytes");
        check(sorted.equals("0, 1, 2147483648, 4294967295"), "sorting");
        check(fromNetwork == Integer.MIN_VALUE, "network raw value");
        check(wrappedU32 == 0 && exactU32PlusOne.equals(
                new BigInteger("4294967296")), "overflow");
        check(rejected32 && rejected64 && rejectedNegative && signedOverflow,
                "boundary checks");
        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 UnsignedIntegerDemo.java
java UnsignedIntegerDemo
~~~

**Verified full stdout:**

~~~text
int signed: -1
int unsigned: 4294967295
int toUnsignedLong: 4294967295
int cast to long: -1
int unsigned hex: ffffffff
int high-bit signed: -2147483648
int high-bit unsigned: 2147483648
int signed compare(-1,1): -1
int unsigned compare(-1,1): 1
int unsigned /10: 429496729
int unsigned %10: 5
long signed: -1
long unsigned: 18446744073709551615
long unsigned hex: ffffffffffffffff
long high-bit signed: -9223372036854775808
long high-bit unsigned: 9223372036854775808
long unsigned compare(-1,1): 1
long unsigned /10: 1844674407370955161
long unsigned %10: 5
unsigned long as BigInteger: 18446744073709551615
unsigned byte array: 18446744073709551615
signed byte array: -1
byte unsigned: 255
short unsigned: 65535
network u32: 2147483648
arithmetic right shift: -1
logical right shift: 2147483647
unsigned sorted: [0, 1, 2147483648, 4294967295]
u32 wrapped +1: 0
u32 exact +1: 4294967296
out of range u32 rejected: true
out of range u64 rejected: true
negative text rejected: true
signed addExact overflow: true
all checks passed
~~~

### Reading the demo output by group

1. `int signed` and `int unsigned` produce -1 and 4294967295 from the same bit pattern. Casting `(long)raw` preserves -1, while `toUnsignedLong` zero-extends to get the correct positive value.
2. With hex `80000000`, the raw `int` is `Integer.MIN_VALUE`, while unsigned is 2147483648.
3. `compareUnsigned(-1,1)` is positive, whereas signed compare is negative; the quotient and remainder of max32 divided by 10 are 429496729 and 5.
4. Raw `long` -1 corresponds to unsigned64 max; `BigInteger` built from the unsigned decimal string and from unsigned magnitude bytes both yield 18446744073709551615, while the signed `byte[]` constructor returns -1.
5. Byte `0xFF` yields 255 and short `0xFFFF` yields 65535 thanks to zero extension.
6. The four big-endian bytes `80 00 00 00` have a negative raw `int` but unsigned `long` 2147483648.
7. Signed arithmetic right shift and logical right shift differ; sorting with the unsigned comparator places the bit patterns in the correct order 0, 1, 2147483648, 4294967295.
8. Unsigned32 max + 1 wraps to 0 in a raw `int`, while `BigInteger` preserves the exact sum 4294967296.
9. The parsers reject out-of-range and negative inputs, and `Math.addExact` catches signed overflow. `all checks passed` appears only after all **15 checks** succeed.

## 19. Common pitfalls

| Pitfall | Consequence | How to handle |
| --- | --- | --- |
| Assuming Java has `uint`/`ulong` primitives | Does not compile | Raw `int`/`long` + unsigned helpers |
| Using `Integer.toString(-1)` to print u32 | Prints `-1` instead of 4294967295 | `Integer.toUnsignedString` |
| Using `Long.toString(-1L)` to print u64 | Prints `-1` instead of 18446744073709551615 | `Long.toUnsignedString` |
| Using `parseInt` to read unsigned32 max | `NumberFormatException` | `parseUnsignedInt` |
| Using `parseLong` to read unsigned64 max | `NumberFormatException` | `parseUnsignedLong` |
| Thinking `parseUnsignedLong` result is always signed-positive | Raw `long` can be negative | `toUnsignedString`/`BigInteger` |
| Casting raw `int` directly to `long` for unsigned32 | Sign-extension | `Integer.toUnsignedLong` |
| Using `BigInteger.valueOf(rawLong)` for u64 with high bit 1 | Produces a negative number | Build from `Long.toUnsignedString` |
| Using `new BigInteger(bytes)` for unsigned magnitude | Leading bit can be read as negative sign | `new BigInteger(1,bytes)` |
| Comparing with `<` or natural order | Signed comparison | `compareUnsigned` |
| Using default `Collections.sort` for raw u32 | Wrong signed order | Unsigned comparator |
| Dividing `raw / 10` on a negative raw value | Signed division | `divideUnsigned` |
| Taking `raw % 10` for negative unsigned raw | Signed remainder | `remainderUnsigned` |
| Thinking unsigned quotient is always positive when printed directly | Raw quotient can have sign bit set | `toUnsignedString(quotient)` |
| Treating `Math.addExact` as an unsigned overflow checker | Checks signed overflow only | Wider type or carry/`BigInteger` |
| Using `>>>` and treating it as full unsigned representation | Only shifts bits within existing width | `toUnsignedString` when formatting |
| Forgetting shift count modulo width rule | `1 << 32` behaves unexpectedly | Validate shift bit count |
| Ignoring byte order | Binary value misread | `ByteOrder` per protocol |
| Casting byte `0xFF` to `int` expecting 255 | Returns -1 | `Byte.toUnsignedInt` |
| Using `Byte.compareUnsigned` in Java 8 code | Method added in Java 9 | Widen to `int` then compare |
| Parsing `"-1"` with an unsigned parser | `NumberFormatException` | Use unsigned decimal string |
| Parsing out-of-range then narrowing | Drops bits silently without error | Parse and validate at proper width |
| Sending unsigned64 max as a JSON number to JS `Number` | May lose precision | Decimal string schema or big-int-aware format |
| Assuming unsigned comparator handles sequence wrap | Does not determine "newer" across wrap | Wrap-aware logic |
| Using unsigned to mask buggy negative data | Changes domain meaning | Only use unsigned when schema specifies |
| Printing signed debug output and assuming raw bits are wrong | Raw bits may still be correct | Display signed, hex, and unsigned together |

## 20. Exercises with answers

### Exercise 1 — One `int`, two views

What are the signed/unsigned decimal values of `int raw = -1;`?

**Answer:** `-1` and `4294967295`. The bit pattern is `0xFFFFFFFF`.

### Exercise 2 — Parse max u32 and convert to `long`

~~~java
int raw = Integer.parseUnsignedInt("4294967295");
long positive = Integer.toUnsignedLong(raw);
// positive = 4294967295.
~~~

Casting `(long)raw` yields -1 due to sign-extension.

### Exercise 3 — High bit

What raw and unsigned values does `Integer.parseUnsignedInt("80000000",16)` return?

**Answer:** Raw -2147483648; unsigned 2147483648.

### Exercise 4 — Comparing -1 and 1

**Answer:** `Integer.compare(-1,1) < 0`, whereas `Integer.compareUnsigned(-1,1) > 0`.

### Exercise 5 — Dividing unsigned32 max by 10

**Answer:** `Integer.divideUnsigned(raw,10) = 429496729`; `Integer.remainderUnsigned(raw,10) = 5`.

### Exercise 6 — Reading unsigned64 max

**Answer:** `Long.parseUnsignedLong("18446744073709551615")` returns raw -1; `Long.toUnsignedString(raw)` reproduces the exact original decimal string.

### Exercise 7 — Adding 1 without wrapping

~~~java
long raw = Long.parseUnsignedLong("18446744073709551615");
BigInteger value = new BigInteger(Long.toUnsignedString(raw));
BigInteger exact = value.add(BigInteger.ONE);
// 18446744073709551616.
~~~

### Exercise 8 — Byte `0xFF`

**Answer:** `(int)((byte)0xFF)` is -1; `Byte.toUnsignedInt((byte)0xFF)` is 255.

### Exercise 9 — Bit shifting

**Answer:** `-1 >> 1` gives -1; `-1 >>> 1` gives 2147483647.

### Exercise 10 — Sorting u32

The raw list `[-1,0,1,Integer.MIN_VALUE]` sorted unsigned yields the decimal sequence **0, 1, 2147483648, 4294967295**.

~~~java
list.sort(Integer::compareUnsigned);
~~~

### Exercise 11 — u32 overflow

What is `Integer.toUnsignedString(Integer.parseUnsignedInt("4294967295") + 1)`?

**Answer:** `"0"` because it wraps modulo 2³². If exactness is required, widen to `long` before adding.

### Exercise 12 — Reading network bytes

What is the unsigned value of the big-endian sequence `80 00 00 00`?

**Answer:** Raw `Integer.MIN_VALUE`, which after `Integer.toUnsignedLong` equals 2147483648.

### Exercise 13 — JSON and unsigned64 max

**Answer:** If the client uses JavaScript `Number` and requires exact round-tripping, agree on a decimal string in the schema rather than relying on huge JSON numbers.

### Exercise 14 — Range validation

What do `Integer.parseUnsignedInt("4294967296")` and `Long.parseUnsignedLong("18446744073709551616")` return?

**Answer:** Both throw `NumberFormatException` instead of wrapping.

### Exercise 15 — Sequence number wrap

After u32 max, a sequence wraps to 0. Does `compareUnsigned` know that 0 is "newer"?

**Answer:** No. That is a protocol wrap rule, not unsigned numeric comparison.

## 21. Production readiness checklist

- [ ] Does the schema explicitly confirm that the field is u8/u16/u32/u64?
- [ ] Have raw bits, signed view, unsigned view, and exact arithmetic been clearly distinguished?
- [ ] Does parsing use `parseUnsignedInt/Long` with the right width and radix?
- [ ] Have min, max, high bit, all-ones, and out-of-range inputs been tested?
- [ ] Does unsigned decimal output use `toUnsignedString`?
- [ ] Does u32 → `long` conversion use `Integer.toUnsignedLong` instead of a cast?
- [ ] Are raw `byte`/`short` values properly zero-extended?
- [ ] Is `BigInteger` used for large unsigned64 values when exact positive arithmetic is needed?
- [ ] Do unsigned byte arrays use the positive-signum magnitude constructor with the right endianness?
- [ ] Do sort/min/max comparators use unsigned order when required by the domain?
- [ ] Do division/remainder use `divideUnsigned` and `remainderUnsigned`?
- [ ] Are raw quotients formatted as unsigned when displayed?
- [ ] Is unsigned overflow allowed to wrap or required to fail?
- [ ] Is `Math.addExact` properly understood as a signed overflow checker?
- [ ] Have `>>`, `>>>`, and masks been reviewed for bit width and shift distance?
- [ ] Does `ByteBuffer` specify the protocol's byte order?
- [ ] Do APIs, JSON, and DB preserve unsigned64 precision and agree on schema with consumers?
- [ ] If sequences wrap, is wrap-aware ordering logic implemented?
- [ ] Are valid negative signed values or errors prevented from turning into huge unintended unsigned numbers?
- [ ] Are all APIs used available in the Java version the project targets?
- [ ] Have the sample program and stdout been compiled and verified?

**Conclusion:** `Integer` and `Long` do not introduce new unsigned primitives; they let you **interpret the same bit pattern** according to the data's true meaning. `parseUnsigned...` validates text ranges; `toUnsignedString` prints full positive values; `compareUnsigned`, `divideUnsigned`, and `remainderUnsigned` perform unsigned operations. `Integer.toUnsignedLong` cleanly widens u32 to a non-negative `long`; `BigInteger` is required for exact arithmetic over the large unsigned64 range. What matters most is maintaining **one consistent signed/unsigned convention from parser to database and output**.

### Maintained official Oracle documentation

- [`Integer` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Integer.html): `parseUnsignedInt`, `toUnsignedString`, `toUnsignedLong`, `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`.
- [`Long` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Long.html): `parseUnsignedLong`, `toUnsignedString`, `compareUnsigned`, and unsigned division/remainder.
- [`Byte` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Byte.html): `Byte.toUnsignedInt` and `Byte.toUnsignedLong`.
- [`Short` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Short.html): `Short.toUnsignedInt` and `Short.toUnsignedLong`.
- [`BigInteger` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html): arbitrary-precision integers, positive magnitude constructor.
- [`ByteBuffer` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): reading binary data with explicit byte order.
