# Java 8: `parseUnsignedInt`, `parseUnsignedLong`, and `toUnsignedString`

## 1. Goal and problem to solve

Java has **signed** primitive types `byte`, `short`, `int`, and `long`; Java 8 does not provide standalone `uint`/`ulong` primitives. Yet many file formats, network protocols, counters, identifiers, or bit-level values require interpreting **the same bit pattern** as **unsigned**. Since Java 8, `Integer` and `Long` provide a set of methods to handle this unsigned interpretation.

The three names in this topic:

- **`Integer.parseUnsignedInt(String)`** and its `radix` overload: parses an unsigned number string in the range **0 to 2³² − 1**, returning a **32-bit `int`** holding the corresponding bits.
- **`Long.parseUnsignedLong(String)`** and its `radix` overload: parses an unsigned number string in the range **0 to 2⁶⁴ − 1**, returning a **64-bit `long`** holding the corresponding bits.
- **`Integer.toUnsignedString(int)` / `Long.toUnsignedString(long)`**, plus their `radix` overloads: interprets the bits of `int`/`long` as unsigned and outputs the corresponding string representation.

Crucial point: **`parseUnsigned` does not create a new unsigned data type**. It stores the unsigned number's bit pattern inside a signed `int`/`long` variable. If the highest bit is 1, printing it directly with `System.out.println(value)` can look **negative**. `toUnsignedString` reinterprets those exact bits and outputs the expected unsigned value.

Quick example:

```java
int bits32 = Integer.parseUnsignedInt("4294967295");
System.out.println(bits32);                         // -1
System.out.println(Integer.toUnsignedString(bits32)); // 4294967295

long bits64 = Long.parseUnsignedLong("18446744073709551615");
System.out.println(bits64);                       // -1
System.out.println(Long.toUnsignedString(bits64)); // 18446744073709551615
```

This is a snippet inside a method using `java.lang` APIs (no separate import needed). Both variables hold **32 all-ones bits** and **64 all-ones bits**; the negative sign is merely how ordinary `int`/`long` interprets the highest bit.

**Practical applications:** reading unsigned fields from binary protocols, generating/reading 32/64-bit IDs, displaying checksums or bitmasks, converting hex/decimal strings, and interoperating with systems that have `uint32`/`uint64` types. These APIs have existed since Java 8 and remain supported on modern JDKs—fitting the goal of avoiding outdated legacy knowledge.

## 2. Two interpretations of the same bit pattern

Example of 32 bits all set to 1:

```text
Bit pattern: 11111111111111111111111111111111
            |                              |
            highest bit = 1                lowest bit = 1

Signed int interpretation (two's complement): -1
Unsigned uint32 interpretation:               4,294,967,295 = 2^32 - 1
```

For 64 bits, the same holds: 64 all-ones bits are interpreted by signed `long` as `-1L`, and when interpreted as unsigned as `18,446,744,073,709,551,615 = 2⁶⁴ − 1`.

| Width | Java bit-storage type | Signed range of type | Unsigned range to represent |
| --- | --- | --- | --- |
| 32 bits | `int` | `-2,147,483,648` to `2,147,483,647` | `0` to `4,294,967,295` |
| 64 bits | `long` | `-9,223,372,036,854,775,808` to `9,223,372,036,854,775,807` | `0` to `18,446,744,073,709,551,615` |

For `int`, an unsigned value from `0` to `2³¹ − 1` remains a non-negative number when read as signed. From `2³¹` upward, the same bit pattern is displayed by Java as a negative number. Likewise for `long` from `2⁶³` upward.

Example of the first two thresholds where the sign bit is 1:

```java
int i = Integer.parseUnsignedInt("2147483648");
long l = Long.parseUnsignedLong("9223372036854775808");

System.out.println(i);                      // -2147483648
System.out.println(l);                      // -9223372036854775808
System.out.println(Integer.toUnsignedString(i)); // 2147483648
System.out.println(Long.toUnsignedString(l));    // 9223372036854775808
```

**Do not** treat `i < 0` or `l < 0` as proof that the input was negative and violated the contract. It can be a completely valid unsigned value in the upper half of the range. To view it as unsigned, call the appropriate API.

### 2.1. Formatting does not make operations unsigned

Calling `Integer.toUnsignedString(bits)` only **formats**; it does not change the variable's type. After parsing, ordinary operators `<`, `>`, `/`, `%` still follow the **signed** semantics of `int`/`long`. If you need unsigned **comparison**, **division**, or **remainder**, use the dedicated APIs such as `compareUnsigned`, `divideUnsigned`, and `remainderUnsigned`.

## 3. `Integer.parseUnsignedInt`: reading `uint32` from a string

Signatures in Java 8:

```java
public static int parseUnsignedInt(String s)
    throws NumberFormatException;

public static int parseUnsignedInt(String s, int radix)
    throws NumberFormatException;
```

The first signature treats `s` as **decimal**; the second uses the `radix` specified by the caller. Valid radices are **2 through 36** (`Character.MIN_RADIX` to `Character.MAX_RADIX`).

```java
int small = Integer.parseUnsignedInt("255");          // 255
int max = Integer.parseUnsignedInt("4294967295");     // bit-pattern -1
int maxHex = Integer.parseUnsignedInt("ffffffff", 16); // bit-pattern -1
int binary = Integer.parseUnsignedInt("11111111", 2); // 255
int octal = Integer.parseUnsignedInt("377", 8);       // 255

boolean sameBits = (max == maxHex);                   // true
```

`parseUnsignedInt` checks the **unsigned range**, not the signed range. Therefore `"2147483648"` and `"4294967295"` are **valid**, even though ordinary `Integer.parseInt` rejects them in base 10. The exact maximum valid value is `2³² − 1`; `"4294967296"` is rejected.

### 3.1. Return type is still `int`

```java
int maxUnsigned = Integer.parseUnsignedInt("4294967295");
System.out.println(maxUnsigned);  // -1
```

This result is **correct**, not a failed parse or a loss of 32 bits. `-1` has the bit pattern `0xffffffff`; to print `4294967295` back out, use:

```java
System.out.println(Integer.toUnsignedString(maxUnsigned));
// 4294967295
```

If business logic needs a **positive unsigned numeric value for arithmetic** without signed reinterpretation, you can **widen `uint32` to `long`** via `Integer.toUnsignedLong` (see Section 8). For `uint64`, Java 8 has no primitive wider than 64 bits; use `BigInteger` when you need ordinary unsigned arithmetic exceeding `Long.MAX_VALUE`.

### 3.2. `+` sign is accepted, `-` sign is rejected

By contract, digits are evaluated using `Character.digit(char, radix)`; a leading **ASCII `+`** may appear if followed by at least one digit. **ASCII `-` is invalid**, even for `"-0"` or `"-1"`.

```java
Integer.parseUnsignedInt("+42");  // 42
// Integer.parseUnsignedInt("-1"); // NumberFormatException
// Integer.parseUnsignedInt("+");  // NumberFormatException
```

This does not contradict `Integer.toUnsignedString(-1)`: the formatter accepts `-1` as a **32-bit pattern**, whereas the parser accepts only **strings representing a non-negative number** within the `uint32` range.

### 3.3. Rejected on range overflow

```java
try {
    Integer.parseUnsignedInt("4294967296"); // 2^32
} catch (NumberFormatException expected) {
    // 2^32 is outside [0, 2^32 - 1].
}
```

There is no silent wrap-around in `parseUnsignedInt` when decimal input exceeds the range. If you want to truncate to 32 bits under an intentional protocol rule, that is a **different conversion rule**; do not rely on parsing to discard high bits.

## 4. `Long.parseUnsignedLong`: reading `uint64`

Similarly, Java 8 provides:

```java
public static long parseUnsignedLong(String s)
    throws NumberFormatException;

public static long parseUnsignedLong(String s, int radix)
    throws NumberFormatException;
```

Unlike `Long.parseLong`, which supports signed numbers only up to `9,223,372,036,854,775,807`, the unsigned variant accepts up to `18,446,744,073,709,551,615`. The result is returned in a **64-bit `long`**, with no `ulong` primitive type.

```java
long max = Long.parseUnsignedLong("18446744073709551615");
long maxHex = Long.parseUnsignedLong("ffffffffffffffff", 16);
long boundary = Long.parseUnsignedLong("9223372036854775808");

System.out.println(max);                        // -1
System.out.println(max == maxHex);              // true
System.out.println(boundary);                   // -9223372036854775808
System.out.println(Long.toUnsignedString(max)); // 18446744073709551615
```

One unit higher:

```java
// Long.parseUnsignedLong("18446744073709551616");
// NumberFormatException: exceeds the 2^64 - 1 limit.
```

This is critical for 64-bit identifiers from external systems: reading one with `Long.parseLong` can fail even when it is a **valid `uint64`**; reading with `Long.parseUnsignedLong` and printing directly as signed can look negative. Define the **representation contract** before passing it to UI, JSON, a database, or another system.

### 4.1. Unsigned does not mean every value fits positively in `long`

```java
long bits = Long.parseUnsignedLong("18446744073709551615");
boolean signedNegative = bits < 0; // true

String safeDecimal = Long.toUnsignedString(bits);
// "18446744073709551615"
```

If you need to keep this value with **positive mathematical integer semantics**, `BigInteger` is more appropriate:

```java
BigInteger mathematicalValue =
    new BigInteger(Long.toUnsignedString(bits));
// 18446744073709551615
```

This snippet requires `import java.math.BigInteger;`. Do not use `BigInteger.valueOf(bits)` when `bits == -1L` if you want `uint64`: the result will be **`BigInteger` -1** as a signed `long`, not `2⁶⁴ − 1`.

## 5. `toUnsignedString`: formatting a bit pattern as an unsigned string

The four core signatures (Java 8):

```java
public static String Integer.toUnsignedString(int i);
public static String Integer.toUnsignedString(int i, int radix);

public static String Long.toUnsignedString(long i);
public static String Long.toUnsignedString(long i, int radix);
```

The lines above show **static API notation prefixed by class name**, not literal method declarations to paste inside your own Java class. All four take the bits of an `int`/`long` and return an **unsigned** string representation in the requested radix, with no leading minus sign.

```java
System.out.println(Integer.toUnsignedString(-1));       // 4294967295
System.out.println(Integer.toUnsignedString(-1, 16));   // ffffffff
System.out.println(Long.toUnsignedString(-1L));         // 18446744073709551615
System.out.println(Long.toUnsignedString(-1L, 16));     // ffffffffffffffff
```

This differs from `Integer.toString(-1)` and `Long.toString(-1L)`, which return `"-1"` under signed semantics.

### 5.1. If no radix is specified, base 10 is used

`Integer.toUnsignedString(i)` and `Long.toUnsignedString(l)` return decimal strings. When `radix` is passed, the corresponding base is used:

```java
int value = 255;

Integer.toUnsignedString(value);     // "255"
Integer.toUnsignedString(value, 2);  // "11111111"
Integer.toUnsignedString(value, 8);  // "377"
Integer.toUnsignedString(value, 16); // "ff"
```

With `radix = 16`, letters are lowercase `a`–`f`. Do not assume uppercase output; if a protocol requires uppercase, normalize explicitly with `toUpperCase(Locale.ROOT)` or a tested formatter.

### 5.2. The formatter does not add leading zeros automatically

`toUnsignedString` produces a **compact** representation: it does not pad to 8 hex characters for `uint32` or 16 hex characters for `uint64`.

```java
Integer.toUnsignedString(15, 16); // "f", not "0000000f"
Long.toUnsignedString(15L, 2);    // "1111", not a 64-bit string
Integer.toUnsignedString(0, 2);   // "0"
```

If a binary protocol or report requires full **32/64-bit** width, left-pad according to **width and radix**. For hexadecimal (width 8/16 characters):

```java
String hex32 = String.format("%08x", -1);   // "ffffffff"
String hex64 = String.format("%016x", -1L); // "ffffffffffffffff"
```

This snippet uses Java formatting and should be tested against locale/protocol rules. When you just want human-readable `uint32`/`uint64` text, `toUnsignedString` conveys intent clearly without leading zeros.

### 5.3. Note on invalid radix in the formatter

Per the API, `toUnsignedString(value, radix)` falls back to base **10** when `radix` is less than 2 or greater than 36. This **differs** from `parseUnsigned...(text,radix)`: the parser throws `NumberFormatException` if `radix` is invalid.

Do not rely on the formatter's silent fallback to accept bad radix configuration. Validate `radix` proactively at input boundaries so every parse and format step stays consistent.

## 6. Radix: bases 2–36 and parsing correctly

`radix` is the number base of the string, not a "bit count" or special unsigned flag. Examples:

| Text | Radix | Mathematical value | Call |
| --- | --- | --- | --- |
| `"255"` | 10 | 255 | `parseUnsignedInt("255")` |
| `"11111111"` | 2 | 255 | `parseUnsignedInt("11111111",2)` |
| `"377"` | 8 | 255 | `parseUnsignedInt("377",8)` |
| `"ff"` | 16 | 255 | `parseUnsignedInt("ff",16)` |
| `"FF"` | 16 | 255 | `parseUnsignedInt("FF",16)` |
| `"z"` | 36 | 35 | `parseUnsignedInt("z",36)` |
| `"ffffffff"` | 16 | 2³² − 1 | `parseUnsignedInt("ffffffff",16)` |
| `"ffffffffffffffff"` | 16 | 2⁶⁴ − 1 | `parseUnsignedLong("ffffffffffffffff",16)` |

Digits are recognized via `Character.digit(c,radix)`; Latin letters may be uppercase or lowercase for bases above 10. **Both radix and numeric range** are validated during parsing.

### 6.1. Prefixes `0x`, `0b`, and `#` are not recognized automatically

`parseUnsignedInt(s,16)` expects a **hex digit string** and does not strip `"0x"` automatically. Similarly, do not pass `"0b1010"` directly with radix 2 or `"#ff"` with radix 16.

```java
Integer.parseUnsignedInt("ff", 16);    // 255
// Integer.parseUnsignedInt("0xff", 16); // NumberFormatException
// Integer.parseUnsignedInt("0b1010", 2); // NumberFormatException
```

If your protocol **permits prefixes**, normalize **at the input boundary** after validating the format explicitly, then call the parser with the chosen radix. Do not accidentally allow arbitrary prefixes or blindly slice off the first two characters.

### 6.2. Leading zero does not auto-select octal

`Integer.parseUnsignedInt("010")` uses the default radix 10 and returns **10**, not 8. In Java source code, an integer literal starting with 0 can follow octal rules; however, **`parseUnsigned` is not a source-code literal parser**.

```java
Integer.parseUnsignedInt("010");    // 10
Integer.parseUnsignedInt("010", 8); // 8
```

### 6.3. Underscores in source literals are invalid when parsing

In Java source code, the literal `1_000` is accepted by the compiler as 1000. However, passing `"1_000"` to `parseUnsignedInt` is **not** a valid default numeric format; it throws `NumberFormatException`.

If input permits separators, enforce separator-removal rules in dedicated validation rather than doing blind replacements that might turn invalid input into valid numbers.

## 7. Signs, whitespace, limits, and `NumberFormatException`

`parseUnsignedInt`/`parseUnsignedLong` throw **`NumberFormatException`** (unchecked, extending `IllegalArgumentException`) when the string does not represent a valid unsigned number in the specified radix.

Typical errors:

| Input | Parser | Result |
| --- | --- | --- |
| `"4294967295"` | `Integer.parseUnsignedInt` | Valid, bit-pattern `-1` |
| `"4294967296"` | `Integer.parseUnsignedInt` | `NumberFormatException`: exceeds `uint32` |
| `"18446744073709551615"` | `Long.parseUnsignedLong` | Valid, bit-pattern `-1L` |
| `"18446744073709551616"` | `Long.parseUnsignedLong` | `NumberFormatException`: exceeds `uint64` |
| `"-1"` | Both | `NumberFormatException`: negative invalid |
| `"+42"` | Both | Valid, result 42 |
| `"+"` | Both | `NumberFormatException`: missing digits |
| `""` | Both | `NumberFormatException` |
| `null` with `String` overload | Both | `NumberFormatException` per contract |
| `" 42 "` | Both | `NumberFormatException` unless normalized |
| `"0xFF"` with radix 16 | Both | `NumberFormatException`: prefix unrecognized |
| `"1_000"` with radix 10 | Both | `NumberFormatException` |
| `"10"` with radix 1 | Both | `NumberFormatException`: radix outside [2,36] |

### 7.1. Whitespace normalization must be intentional

`parseUnsignedInt(" 42 ")` does not trim automatically; if the input format allows leading/trailing whitespace, call `trim()` before parsing:

```java
String input = " 42 ";
int value = Integer.parseUnsignedInt(input.trim()); // 42
```

`String.trim()` has existed since Java 8. `String.strip()` was added in Java 11, so **do not use it in code requiring Java 8**. Do not trim if the input is a protocol field requiring a byte-for-byte canonical format: whitespace may be an error that must be rejected.

### 7.2. `+` may be syntactically valid yet domain-invalid

The API allows `"+42"`, whereas an API protocol might require canonical `"42"` with no `+`, no leading zeros, and ASCII digits only. In that case, apply **domain validation** before parsing:

```java
static int parseCanonicalUint32(String s) {
    if (s == null || !s.matches("0|[1-9][0-9]*")) {
        throw new IllegalArgumentException("uint32 text is not canonical");
    }
    return Integer.parseUnsignedInt(s);
}
```

This is a **Java 8 method snippet**. The regex intentionally accepts **ASCII decimal** only and forbids leading zeros and `+`; that is an **application rule**, not a constraint of `Integer.parseUnsignedInt`. The parser still checks the **32-bit range** afterward. For untrusted user input, also limit string length before validating to avoid oversized inputs.

### 7.3. Do not rely on exception message text

Catch by **exception type**, or map to domain error codes such as `INVALID_UNSIGNED_INT` or `OUT_OF_RANGE` per your validation policy. Do not assert exact `NumberFormatException.getMessage()` strings in unit tests because wording can change across JDK versions.

```java
try {
    int value = Integer.parseUnsignedInt(untrustedText);
    consumeUnsignedBits(value);
} catch (NumberFormatException error) {
    reportInvalidUnsignedInput();
}
```

This is an architectural snippet; `untrustedText`, `consumeUnsignedBits`, and `reportInvalidUnsignedInput` are application-defined. Do not log raw input containing sensitive data just because parsing failed.

## 8. From `uint32` bits to positive `long`: `Integer.toUnsignedLong`

For 32 bits, Java 8 has a way to **convert to a positive mathematical value** using primitives only: `Integer.toUnsignedLong(int)`.

```java
int bits = Integer.parseUnsignedInt("4294967295");
long unsignedValue = Integer.toUnsignedLong(bits);

System.out.println(bits);          // -1
System.out.println(unsignedValue); // 4294967295
```

Because the `uint32` maximum `2³² − 1` is **less than** `Long.MAX_VALUE`, every `uint32` can be held accurately as a positive `long`.

Bit-level equivalent:

```java
long unsignedValue = bits & 0xffff_ffffL;
```

`0xffff_ffffL` is a **64-bit `long` literal**, so the bitwise AND keeps the lower 32 bits and yields a positive result. However, `Integer.toUnsignedLong(bits)` conveys intent more clearly and is easier to read when converting `uint32` to `long`.

### 8.1. Avoid signed casting

```java
int bits = Integer.parseUnsignedInt("4294967295");

long signedWidening = (long) bits;           // -1
long unsignedWidening = Integer.toUnsignedLong(bits); // 4294967295
```

The cast `(long) bits` performs **sign extension** from `int` to `long`, producing a negative number. `Integer.toUnsignedLong` widens under unsigned interpretation. This is a common trap when reading a `uint32` field and adding/subtracting with another `long`.

### 8.2. When `uint32` arithmetic can exceed 32 bits

For example, adding the two largest `uint32` values needs a range up to nearly `2³³`, so use `long`:

```java
int aBits = Integer.parseUnsignedInt("4294967295");
int bBits = Integer.parseUnsignedInt("4294967295");

long sum = Integer.toUnsignedLong(aBits)
    + Integer.toUnsignedLong(bBits);
// sum = 8589934590
```

Writing `int sumBits = aBits + bBits;` keeps only the **lower 32 bits** after overflow per Java semantics; that may suit certain **modulo 2³²** algorithms, but it is **not** unbounded mathematical addition.

## 9. When `uint64` needs a true positive number: `BigInteger`

For `uint64`, **no Java 8 primitive represents the full range `0…2⁶⁴ − 1` as positive**. When true positive mathematical arithmetic is required, the standard choice is `java.math.BigInteger`.

### 9.1. From a `long` holding unsigned bits to `BigInteger`

```java
long bits = Long.parseUnsignedLong("18446744073709551615");

BigInteger exact = new BigInteger(Long.toUnsignedString(bits));
BigInteger max = BigInteger.ONE.shiftLeft(64)
    .subtract(BigInteger.ONE);

boolean equal = exact.equals(max); // true
```

`Long.toUnsignedString` outputs an **unsigned decimal string**; `new BigInteger(text)` parses that decimal string and holds positive numbers beyond `Long.MAX_VALUE`.

**Do not write:**

```java
long bits = -1L;
BigInteger wrong = BigInteger.valueOf(bits);
// wrong is -1, NOT 18446744073709551615.
```

### 9.2. Converting a `BigInteger` in `uint64` range to `long` bits

When a valid `BigInteger` in `[0, 2⁶⁴−1]` must be packed into a `long` bit-pattern:

```java
static long toUnsignedLongBits(BigInteger value) {
    if (value == null || value.signum() < 0 || value.bitLength() > 64) {
        throw new IllegalArgumentException("Outside uint64 range");
    }
    return value.longValue();
}
```

This is a **method snippet** requiring `BigInteger`. Checking `signum` and `bitLength` ensures the value is in range; `longValue()` then intentionally keeps the **lower 64 bits**, even if the signed result is negative. **Do not** call `longValueExact()` for `uint64` values above `Long.MAX_VALUE`: that method checks the **signed `long`** range and throws `ArithmeticException` on valid `uint64` values.

### 9.3. `BigInteger` does not automatically enforce `uint64` bounds

`new BigInteger("18446744073709551616")` is still a valid `BigInteger`, since the type supports arbitrary magnitude. If the `uint64` range must be enforced, **validate `signum`/`bitLength` explicitly** or use `Long.parseUnsignedLong` to catch overflow directly from the string.

`BigInteger` fits when you need positive addition/subtraction/multiplication/division beyond signed range, storing huge decimals, or validating payload bounds. If you only forward a `uint64` ID **bit-for-bit**, storing `long` bits and formatting with `Long.toUnsignedString` is usually more compact and allocates less.

## 10. Unsigned comparison: `compareUnsigned`

Even after parsing, Java's comparison operators still use **signed interpretation**:

```java
int maxBits = Integer.parseUnsignedInt("4294967295");
boolean signedLess = maxBits < 1; // true because maxBits == -1

boolean unsignedGreater =
    Integer.compareUnsigned(maxBits, 1) > 0; // true
```

A `uint32` of `4,294,967,295` is clearly **greater than 1** mathematically; only `Integer.compareUnsigned` returns the result matching the unsigned domain. `Long.compareUnsigned` does the same for `uint64`:

```java
long maxBits = Long.parseUnsignedLong("18446744073709551615");
boolean largerUnsigned =
    Long.compareUnsigned(maxBits, 1L) > 0; // true
```

Both methods have existed since Java 8. Common mistakes:

- Sorting a `List<Integer>` of `uint32` bits with `Comparator.naturalOrder()` uses signed order, placing values with sign bit 1 ahead of positive values.
- Using `Math.max`/`Math.min` on two `long` unsigned bits can return the wrong element for `uint64`.
- Writing `if (bits < 0) throw...` rejects half of the valid unsigned range.
- Method references `Integer::compareUnsigned`/`Long::compareUnsigned` work cleanly when sorting bit-patterns in unsigned order.

Sorting example:

```java
List<Integer> values = Arrays.asList(1, -1, 0);
values.sort(Integer::compareUnsigned);
// Unsigned order: [0, 1, -1]
// because -1 represents 4294967295 in this comparison.
```

This snippet requires `Arrays` and `List`; the list still holds signed `int`s, only the **comparator** changed.

## 11. Unsigned division and remainder

Java 8 also includes:

- `Integer.divideUnsigned(int dividend, int divisor)`
- `Integer.remainderUnsigned(int dividend, int divisor)`
- `Long.divideUnsigned(long dividend, long divisor)`
- `Long.remainderUnsigned(long dividend, long divisor)`

Do not use plain `/` or `%` if both operands must be interpreted as unsigned and either can have its sign bit set to 1.

```java
long unsignedMaxBits = Long.parseUnsignedLong("18446744073709551615");

long quotient = Long.divideUnsigned(unsignedMaxBits, 10L);
long remainder = Long.remainderUnsigned(unsignedMaxBits, 10L);

System.out.println(Long.toUnsignedString(quotient));
// 1844674407370955161
System.out.println(Long.toUnsignedString(remainder));
// 5
```

If the divisor is 0, `ArithmeticException` is still thrown per integer division rules. If the quotient has sign bit 1, format it with `toUnsignedString` to view the correct unsigned value.

### 11.1. Modulo and overflow

Addition, subtraction, and multiplication on `int`/`long` in Java retain the lower bits modulo `2³²`/`2⁶⁴` at the bit-pattern level (without overflow alerts). In hashing, checksums, or modular counters, this may be intentional. However, if mathematical **no-overflow** semantics are required, check for overflow and/or use `long`/`BigInteger` accordingly.

`Math.addExact`/`multiplyExact` check overflow in the **signed range**, not as `uint32`/`uint64` overflow validators. Do not use them as unsigned validators without analyzing boundaries and ranges.

### 11.2. Right bit shift: `>>` vs. `>>>`

`>>` is **signed** (arithmetic) right shift; `>>>` shifts right and inserts 0 bits on the left. For data interpreted as unsigned, `>>>` may be needed for bit-level manipulation:

```java
int allOnes = -1;
int signedShift = allOnes >> 1;   // -1
int logicalShift = allOnes >>> 1; // 2147483647
```

This is not a parse/format method, but illustrates that **Java operators retain their own semantics** even after you parse an unsigned string.

## 12. Round-trip: does parsing then formatting lose data?

An important property is **bit-pattern preservation** when using the same width and a valid radix:

```java
int original32 = Integer.parseUnsignedInt("4294967295");
String encoded32 = Integer.toUnsignedString(original32);
int decoded32 = Integer.parseUnsignedInt(encoded32);
boolean same32 = original32 == decoded32; // true

long original64 = Long.parseUnsignedLong("18446744073709551615");
String encoded64 = Long.toUnsignedString(original64);
long decoded64 = Long.parseUnsignedLong(encoded64);
boolean same64 = original64 == decoded64; // true
```

Having `original32 == -1` and `original64 == -1L` loses no data. All bits are preserved and the unsigned formatted string reproduces the exact same bit-pattern.

### 12.1. Round-trip does not preserve verbatim input text

`toUnsignedString` produces a **minimal canonical representation**, so it does not retain:

- Leading `+` sign.
- Leading zeros.
- Uppercase hex letters.
- Custom separator characters handled at the input layer.
- `0x` or `0b` prefixes stripped by the application.

```java
int bits = Integer.parseUnsignedInt("0000", 16);
String canonical = Integer.toUnsignedString(bits, 16);
// canonical == "0", not "0000".
```

If preserving the original text is required for legal compliance, digital signatures, or transport protocols, keep the **verbatim text** or define an explicit canonicalization contract rather than keeping only the bit-pattern.

### 12.2. Round-trip across radices

```java
long bits = Long.parseUnsignedLong("ffffffffffffffff", 16);
String dec = Long.toUnsignedString(bits, 10);
String bin = Long.toUnsignedString(bits, 2);

System.out.println(dec);          // 18446744073709551615
System.out.println(bin.length()); // 64
```

The same bit-pattern can be formatted in decimal, hex, or binary. Parsing a string in radix 16 and outputting in radix 10 leaves the **unsigned mathematical value** unchanged.

## 13. Similar APIs easily confused

| API | Since Java 8? | Input/output interpretation |
| --- | --- | --- |
| `Integer.parseInt(String)` | Prior | **Signed `int`** number string |
| `Integer.parseUnsignedInt(String[,radix])` | Yes | `uint32` string → `int` bits |
| `Integer.toString(int)` | Prior | `int` bits formatted as **signed** |
| `Integer.toUnsignedString(int[,radix])` | Yes | `int` bits formatted as **unsigned** |
| `Integer.toUnsignedLong(int)` | Yes | `uint32` bits → exact positive `long` |
| `Integer.compareUnsigned` | Yes | Compares `int` bits as `uint32` |
| `Integer.divideUnsigned/remainderUnsigned` | Yes | Divides/remainder as `uint32` |
| `Long.parseLong(String)` | Prior | **Signed `long`** number string |
| `Long.parseUnsignedLong(String[,radix])` | Yes | `uint64` string → `long` bits |
| `Long.toString(long)` | Prior | `long` bits formatted as **signed** |
| `Long.toUnsignedString(long[,radix])` | Yes | `long` bits formatted as **unsigned** |
| `Long.compareUnsigned` | Yes | Compares as `uint64` |
| `Long.divideUnsigned/remainderUnsigned` | Yes | Divides/remainder as `uint64` |
| `Integer.parseUnsignedInt(CharSequence,start,end,radix)` | **Java 9+** | Parses a `CharSequence` slice; unavailable in Java 8 builds |
| `Long.parseUnsignedLong(CharSequence,start,end,radix)` | **Java 9+** | Same; unavailable in Java 8 builds |

**Special Note:** All APIs in the Java 8 column remain maintained. The two `CharSequence` overloads are current APIs **added in Java 9** and are noted here so learners do not get confused when reading modern Javadoc; the runnable program in this lesson uses only Java 8 APIs.

### 13.1. `Integer.toHexString` and `Long.toHexString`

These two methods also print bits as unsigned in **radix 16**. In many cases, `Integer.toHexString(bits)` produces the same text as `Integer.toUnsignedString(bits,16)` and `Long.toHexString(bits)` matches `Long.toUnsignedString(bits,16)`.

Choose `toUnsignedString(bits, radix)` when you want a uniform interface across bases 2, 8, 10, 16, and 36; choose `toHexString` when the intent is always strictly hex.

### 13.2. `Integer.decode` and `Long.decode` do not replace `parseUnsigned`

`Integer.decode("0xff")` supports prefixes per `decode`'s contract, yet its result is still bounded by the **signed** `int` range. It cannot read the full `uint32` range.

Likewise, `Long.decode` does not support the full unsigned `uint64` range. If inputs carry a prefix and require `uint64`, strip/validate the prefix explicitly and call `Long.parseUnsignedLong(digits,radix)`.

## 14. Runnable Java 8 program: boundaries, radices, errors, and round-trip

The following example intentionally **avoids external resources, locale, date/time, or thread scheduling** so all stdout is deterministic. It tests:

1. Maximum `uint32` bit pattern and the `2³¹` threshold.
2. Maximum `uint64` bit pattern and the `2⁶³` threshold.
3. Conversion to decimal, hex, binary, and octal.
4. Distinguishing signed vs. unsigned comparisons.
5. Parse/format round-trip.
6. Converting `uint32` to positive `long` and `uint64` to `BigInteger`.
7. Unsigned division and remainder.
8. Invalid inputs: overflow, minus sign, hex prefix, underscore, whitespace, invalid radix digit, and invalid radix.
9. Normalization of hex text with leading zeros and casing.

Create **`UnsignedParsingDemo.java`**:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

public class UnsignedParsingDemo {
    private static void expectIntError(String input, int radix) {
        try {
            Integer.parseUnsignedInt(input, radix);
            System.out.println("int rejected " + input + ": false");
        } catch (NumberFormatException expected) {
            System.out.println("int rejected " + input + ": true");
        }
    }

    private static void expectLongError(String input, int radix) {
        try {
            Long.parseUnsignedLong(input, radix);
            System.out.println("long rejected " + input + ": false");
        } catch (NumberFormatException expected) {
            System.out.println("long rejected " + input + ": true");
        }
    }

    public static void main(String[] args) {
        int uint32Max = Integer.parseUnsignedInt("4294967295");
        System.out.println("uint32 signed bits: " + uint32Max);
        System.out.println("uint32 decimal: " + Integer.toUnsignedString(uint32Max));
        System.out.println("uint32 as long: " + Integer.toUnsignedLong(uint32Max));
        System.out.println("uint32 hex: " + Integer.toUnsignedString(uint32Max, 16));
        System.out.println("uint32 binary width: " +
            Integer.toUnsignedString(uint32Max, 2).length());

        int uint32Boundary = Integer.parseUnsignedInt("2147483648");
        System.out.println("uint32 boundary signed: " + uint32Boundary);
        System.out.println("uint32 boundary unsigned: " +
            Integer.toUnsignedString(uint32Boundary));
        System.out.println("int plus sign: " +
            Integer.toUnsignedString(Integer.parseUnsignedInt("+42")));
        System.out.println("int hex parse: " +
            Integer.toUnsignedString(Integer.parseUnsignedInt("ff00", 16), 16));
        System.out.println("int octal parse: " +
            Integer.toUnsignedString(Integer.parseUnsignedInt("377", 8)));
        System.out.println("int zero string: " + Integer.toUnsignedString(0, 2));
        System.out.println("int signed vs unsigned comparison: " +
            ((Integer.compare(uint32Max, 1) < 0) &&
             (Integer.compareUnsigned(uint32Max, 1) > 0)));

        long uint64Max = Long.parseUnsignedLong("18446744073709551615");
        System.out.println("uint64 signed bits: " + uint64Max);
        System.out.println("uint64 decimal: " + Long.toUnsignedString(uint64Max));
        System.out.println("uint64 hex: " + Long.toUnsignedString(uint64Max, 16));
        System.out.println("uint64 binary width: " +
            Long.toUnsignedString(uint64Max, 2).length());

        long uint64Boundary = Long.parseUnsignedLong("9223372036854775808");
        System.out.println("uint64 boundary signed: " + uint64Boundary);
        System.out.println("uint64 boundary unsigned: " +
            Long.toUnsignedString(uint64Boundary));
        System.out.println("long plus sign: " +
            Long.toUnsignedString(Long.parseUnsignedLong("+42")));
        System.out.println("long hex parse equals max: " +
            (Long.parseUnsignedLong("ffffffffffffffff", 16) == uint64Max));
        System.out.println("long signed vs unsigned comparison: " +
            ((Long.compare(uint64Max, 1L) < 0) &&
             (Long.compareUnsigned(uint64Max, 1L) > 0)));

        System.out.println("int round trip: " +
            (Integer.parseUnsignedInt(Integer.toUnsignedString(uint32Max))
                == uint32Max));
        System.out.println("long round trip: " +
            (Long.parseUnsignedLong(Long.toUnsignedString(uint64Max))
                == uint64Max));
        System.out.println("long decimal BigInteger: " +
            new BigInteger(Long.toUnsignedString(uint64Max))
                .equals(BigInteger.ONE.shiftLeft(64).subtract(BigInteger.ONE)));

        System.out.println("unsigned quotient of max by 10: " +
            Long.toUnsignedString(Long.divideUnsigned(uint64Max, 10L)));
        System.out.println("unsigned remainder of max by 10: " +
            Long.remainderUnsigned(uint64Max, 10L));

        expectIntError("4294967296", 10);
        expectIntError("-1", 10);
        expectIntError("0xFF", 16);
        expectIntError("1_000", 10);
        expectIntError(" 42 ", 10);
        expectIntError("A", 10);
        expectIntError("10", 1);
        expectLongError("18446744073709551616", 10);
        expectLongError("-1", 10);
        expectLongError("0xFF", 16);

        List<String> hexStrings = Arrays.asList("0000", "7f", "ff", "80000000");
        for (String value : hexStrings) {
            int bits = Integer.parseUnsignedInt(value, 16);
            String encoded = Integer.toUnsignedString(bits, 16);
            System.out.println("hex normalized " + value + ": " + encoded);
        }
    }
}
```

Compile with a modern JDK while restricting to Java 8 APIs:

```bash
javac --release 8 -encoding UTF-8 UnsignedParsingDemo.java
java UnsignedParsingDemo
```

On **JDK 8 itself**, run `javac -encoding UTF-8 UnsignedParsingDemo.java` (`--release` was added after Java 8). **Exact, tested stdout:**

```text
uint32 signed bits: -1
uint32 decimal: 4294967295
uint32 as long: 4294967295
uint32 hex: ffffffff
uint32 binary width: 32
uint32 boundary signed: -2147483648
uint32 boundary unsigned: 2147483648
int plus sign: 42
int hex parse: ff00
int octal parse: 255
int zero string: 0
int signed vs unsigned comparison: true
uint64 signed bits: -1
uint64 decimal: 18446744073709551615
uint64 hex: ffffffffffffffff
uint64 binary width: 64
uint64 boundary signed: -9223372036854775808
uint64 boundary unsigned: 9223372036854775808
long plus sign: 42
long hex parse equals max: true
long signed vs unsigned comparison: true
int round trip: true
long round trip: true
long decimal BigInteger: true
unsigned quotient of max by 10: 1844674407370955161
unsigned remainder of max by 10: 5
int rejected 4294967296: true
int rejected -1: true
int rejected 0xFF: true
int rejected 1_000: true
int rejected  42 : true
int rejected A: true
int rejected 10: true
long rejected 18446744073709551616: true
long rejected -1: true
long rejected 0xFF: true
hex normalized 0000: 0
hex normalized 7f: 7f
hex normalized ff: ff
hex normalized 80000000: 80000000
```

### 14.1. Output explanation by group

- **First 12 `uint32` lines:** `"4294967295"` is the largest `uint32`; `int` stores all 1 bits so signed printing shows `-1`, while `toUnsignedString`/`toUnsignedLong` both display the positive number. `2147483648` is the boundary setting sign bit = 1; signed and unsigned comparisons produce opposite outcomes relative to 1.
- **`uint64` lines:** `"18446744073709551615"` yields `long` bits `-1L`. Hex has 16 `f` digits and binary is 64 bits wide. Threshold `9223372036854775808` prints signed as `Long.MIN_VALUE`.
- **Round-trip:** parse/format loses no bits, even when the signed value appears negative.
- **BigInteger:** the positive mathematical representation of `uint64` max equals `2⁶⁴ − 1`, not to be confused with `BigInteger.valueOf(-1L)`.
- **Unsigned division:** dividing `uint64` max by 10 gives quotient `1844674407370955161` and remainder `5`. Plain `/` on `long -1L` would not produce that result.
- **Ten invalid-input lines:** the parser throws `NumberFormatException`; the test checks **exception type** without relying on message text. `-` is disallowed; prefixes/underscores/spaces are not handled automatically by the parser.
- **Canonical hex lines:** `0000` formats back to `0`; the other strings normalize away unnecessary leading zeros. Formatting does not preserve the original input text.

### 14.2. Why not test high-bit values using positive `int` or `long` literals?

A Java source literal `4294967295` does not automatically become an unsigned `int`; writing a decimal `int` literal outside the signed range fails to compile. Use a **string** with `parseUnsignedInt` or a known bit-pattern expression like `-1`/`0xffff_ffff` when the protocol needs exact bit preservation.

Likewise, `18446744073709551615L` is not a valid positive decimal `long` literal. Use `Long.parseUnsignedLong("18446744073709551615")`, `-1L` for all-ones bits, or `BigInteger` depending on semantics.

## 15. Practical integration with binary files, JSON, databases, and APIs

### 15.1. `ByteBuffer` reads raw 32/64-bit values without deciding business signedness

If a binary protocol has `uint32`/`uint64` fields, an API like `ByteBuffer.getInt()`/`getLong()` returns `int`/`long` with the right bit-pattern. When formatting as decimal text, use `Integer.toUnsignedString`/`Long.toUnsignedString`; when comparing, use `compareUnsigned`.

```java
int rawUint32Bits = buffer.getInt();
String displayed = Integer.toUnsignedString(rawUint32Bits);
long positive32 = Integer.toUnsignedLong(rawUint32Bits);
```

This is a snippet requiring an application-supplied `ByteBuffer buffer` and `import java.nio.ByteBuffer`. Pay attention to **byte order** (big-endian/little-endian), offset, bounds, and encoding per the protocol spec; unsigned formatting **cannot fix wrong endianness**.

### 15.2. JSON numbers for `uint64` can lose precision in other systems

A Java backend can accept/return `uint64` max as a decimal string, but if it sends a JSON number to a JavaScript client using IEEE-754 `Number`, integers larger than `2⁵³ − 1` may **not be represented accurately**.

For `uint64` identifiers requiring exact preservation, prefer a **decimal string** in JSON with an explicit schema, or a protocol natively supporting 64-bit integers with a client that handles them properly.

```json
{
  "counterId": "18446744073709551615"
}
```

The example uses a **string** to avoid passing through client floating-point parsing. Do not claim every JSON number parser loses precision: that depends on the client's parser and numeric type. With default JavaScript `Number`, however, the risk is real.

### 15.3. Signed `BIGINT` in databases is not automatically `uint64`

An SQL `BIGINT` column typically represents signed 64-bit integers; to store `18446744073709551615` as a **positive number**, you may need `DECIMAL(20,0)`, database-specific unsigned support, or decimal string/byte storage per schema.

If you store `long` bits `-1` in a signed `BIGINT` and run `ORDER BY`, sorting is usually **signed**, differing from the desired `uint64` order. Define storage, indexing, comparison, and ORM mapping contracts clearly rather than fixing formatting only at display time.

### 15.4. Digital signatures, tokens, and leading zeros

If an identifier or token is signed over its **verbatim text**, `"00042"` and `"42"` can differ at the byte level even though they parse to the same number. `toUnsignedString` normalizes to `"42"`. Never parse and reformat **before verifying a signature** if the signature scheme requires preserving the original payload.

### 15.5. Formatting and validation must be consistent end-to-end

At API boundaries, define one clear contract:

1. **Canonical unsigned decimal:** ASCII `0` or digits with no leading zeros, no plus sign, bounded to `uint32`/`uint64`.
2. **Lenient unsigned decimal:** allows `+` or whitespace per policy, then normalizes.
3. **Unsigned hex:** hex characters only, with or without prefix and fixed width explicitly specified.
4. **Binary field:** read raw bytes with fixed endianness, no text parsing.

Avoid mixing contracts so that one system emits `0xFFFFFFFF` while the receiver passes `"0xFFFFFFFF"` to `parseUnsignedLong(...,16)` and throws an exception.

## 16. Input validation, security pitfalls, and performance limits

### 16.1. Untrusted input needs a maximum length limit

The parser throws if a number exceeds the range, but that does not mean you should accept a tens-of-megabytes request string before checking. For a `uint32`/`uint64` field, enforce a character limit matching the **defined format**, such as at most 10 digits for canonical decimal `uint32` and 20 digits for `uint64`.

**Note:** if the domain allows thousands of leading zeros or a `+` prefix, a 10/20-char cap will reject some strings that the parser itself could parse. That is an **API validation choice**, not a general rule of `parseUnsigned...`.

### 16.2. Unicode rules of `Character.digit`

Javadoc states that digits are recognized via `Character.digit(char, radix)`. Therefore, do not claim that `parseUnsigned...` accepts **ASCII digits only** in all cases. If a security protocol requires ASCII decimal/hex, **check ASCII explicitly at the boundary** via regex or an allowed-character loop before parsing.

Also watch for Unicode normalization if user input can contain visually similar characters. Do not blindly "normalize everything" when doing so could alter an identifier or signed payload.

### 16.3. Avoid creating `BigInteger` unnecessarily

When you only need to store, compare, and format **`uint32`/`uint64` bit-patterns**, `parseUnsigned...`/`compareUnsigned`/`toUnsignedString` are lean enough. `BigInteger` is the right tool for positive arithmetic **beyond signed primitive ranges**, yet it allocates objects and adds conversion cost. Base optimization choices on correctness requirements and real workloads.

### 16.4. A negative signed parse result is not a validation error

Do not write:

```java
long bits = Long.parseUnsignedLong(input);
if (bits < 0) {
    throw new IllegalArgumentException("must be unsigned");
}
```

This is an **anti-pattern**. It rejects every valid `uint64` above `Long.MAX_VALUE`. To cap a maximum below `uint64` max, use `Long.compareUnsigned(bits,limitBits)` or `BigInteger` per policy.

## 17. Common pitfalls and fixes

1. **Treating `-1` after parsing as a failure.** Wrong: it can be the bit-pattern of max `uint32`/`uint64`. **Fix:** use `toUnsignedString` or unsigned comparison.
2. **Using `Integer.parseInt("4294967295")`.** Out of signed range. **Fix:** use `parseUnsignedInt`.
3. **Using `Long.parseLong("18446744073709551615")`.** Out of signed range. **Fix:** use `parseUnsignedLong`.
4. **Using `Integer.toString(bits)` to display `uint32`.** Can print negative. **Fix:** `Integer.toUnsignedString(bits)`.
5. **Using `Long.toString(bits)` to display a `uint64` ID.** Can print negative. **Fix:** `Long.toUnsignedString(bits)`.
6. **Using `(long)intBits` to turn `uint32` into a positive `long`.** Signed cast sign-extends. **Fix:** `Integer.toUnsignedLong(intBits)`.
7. **Assuming `parseUnsignedLong` returns `BigInteger`.** No; it returns `long` bits. **Fix:** use `BigInteger` when positive arithmetic is needed.
8. **Using `BigInteger.valueOf(-1L)` to read `uint64` max.** Yields negative 1. **Fix:** `new BigInteger(Long.toUnsignedString(bits))`.
9. **Using `<`/`>` operators to compare unsigned bits.** Wrong when sign bits differ. **Fix:** `compareUnsigned`.
10. **Using `/`/`%` operators when unsigned division is needed.** Wrong result. **Fix:** `divideUnsigned`/`remainderUnsigned`.
11. **Passing `"0xFF"` straight to `parseUnsignedInt(s,16)`.** Prefix unsupported. **Fix:** validate/strip prefix per protocol.
12. **Passing `"1_000"` as a numeric string.** Java source literals differ from text parsing. **Fix:** validate input with explicit separator policy.
13. **Assuming `"010"` defaults to octal.** The `String` parser defaults to radix 10. **Fix:** pass radix 8 when required.
14. **Passing `"-1"` to represent `uint64` max.** The parser rejects it. **Fix:** use the corresponding unsigned decimal string.
15. **Returning fallback 0 on parse failure.** Confuses invalid input with an actual `uint32`/`uint64` of 0. **Fix:** report a domain error or `Result`/`Optional` per contract.
16. **Expecting `NumberFormatException` to wrap/truncate bits.** The parser checks overflow and rejects. **Fix:** if modular wrapping is needed, write explicit bit conversion.
17. **Calling `longValueExact()` on large `uint64` `BigInteger` values.** It checks signed range. **Fix:** validate `signum`/`bitLength`, then intentionally call `longValue()`.
18. **Assuming `toUnsignedString` keeps leading zeros, prefixes, or uppercase.** It does not. **Fix:** keep original text or format/pad per schema.
19. **Using `parseUnsignedInt(CharSequence,...)` when compiling with `--release 8`.** That API is Java 9+. **Fix:** use Java 8 `String`/radix overloads.
20. **Storing `uint64` max in floating-point numbers.** Can drop bits. **Fix:** decimal strings, `BigInteger`, or integer-preserving binary protocols.
21. **Storing `long` bits in a signed DB column and sorting as `uint64`.** Can misorder rows. **Fix:** schema and comparators matching unsigned semantics.
22. **Calling `parseUnsignedInt(text,37)`.** Radix outside `[2,36]`. **Fix:** validate radix beforehand.
23. **Using `String.strip()` in Java 8 source.** That API is Java 11+. **Fix:** use `trim()` if policy permits.
24. **Assuming every digit accepted by the parser is ASCII.** Not guaranteed by `Character.digit`. **Fix:** validate ASCII explicitly if the protocol requires it.
25. **Treating `Math.addExact` overflow as `uint64` overflow.** `addExact` checks signed range. **Fix:** apply appropriate unsigned checks or `BigInteger`.

## 18. `uint32`/`uint64` API design checklist

- [ ] Is the data interpreted as a **bit-pattern** or a non-negative mathematical integer?
- [ ] Is the range `uint32`, `uint64`, or larger?
- [ ] Is the input decimal, hex, binary, or raw bytes?
- [ ] Are `+` signs, leading zeros, whitespace, prefixes, or Unicode digits allowed?
- [ ] Is the radix determined at the boundary and validated within `[2,36]`?
- [ ] Does parsing use `Integer.parseUnsignedInt` / `Long.parseUnsignedLong` matching the bit width?
- [ ] Is overflow detected via `NumberFormatException` rather than checking for negative signed results?
- [ ] When outputting to UI/JSON, is `toUnsignedString` used to preserve unsigned decimal?
- [ ] When `uint32` requires positive arithmetic, is `Integer.toUnsignedLong` used?
- [ ] When `uint64` needs `BigInteger`, is it converted via the unsigned decimal string?
- [ ] When converting `BigInteger` back to `long` bits, are `signum`/`bitLength` checked?
- [ ] When sorting or comparing, is `compareUnsigned` used?
- [ ] When dividing or taking remainders, are `divideUnsigned`/`remainderUnsigned` used?
- [ ] If fixed-width hex/binary is needed, are padding and case normalization applied?
- [ ] Is precision loss avoided when sending JSON numbers to JavaScript `Number`?
- [ ] Does the database have schema, sorting, and indexing aligned with unsigned semantics?
- [ ] Are boundary values tested: 0, 1, 2³¹−1, 2³¹, 2³²−1, 2³², 2⁶³−1, 2⁶³, 2⁶⁴−1, 2⁶⁴?
- [ ] Are minus signs, plus signs, empty strings, `null`, invalid radix digits, separators, and whitespace tested?
- [ ] Is the parse → format → parse round-trip tested for each supported radix?
- [ ] Are input errors logged safely without exposing sensitive IDs, paths, or tokens?

## 19. Self-practice and answers

**1. Is `Integer.parseUnsignedInt("4294967295")` returning `-1` a bug?**  
No. `-1` is how signed `int` interprets 32 all-ones bits. `Integer.toUnsignedString` outputs `4294967295` back.

**2. What is the maximum value accepted by `parseUnsignedInt`?**  
`2³² − 1 = 4294967295`.

**3. Is `Long.parseUnsignedLong("18446744073709551615")` valid?**  
Yes. It is `2⁶⁴ − 1`, returning the `long` bit-pattern `-1L`.

**4. What does `Long.parseUnsignedLong("18446744073709551616")` do?**  
Throws `NumberFormatException` because it exceeds `uint64`.

**5. What should you use to get a positive `uint32` from `int -1`?**  
`Integer.toUnsignedLong(-1)` gives `4294967295L`.

**6. How do you obtain a positive mathematical value from `long` bits `-1L` using `BigInteger`?**  
`new BigInteger(Long.toUnsignedString(-1L))`.

**7. Does `BigInteger.valueOf(-1L)` represent `uint64` max?**  
No, it is the mathematical integer negative 1.

**8. What is `parseUnsignedInt("ff",16)`?**  
255.

**9. Is `parseUnsignedInt("0xff",16)` valid?**  
No. This parser does not accept the `0x` prefix automatically.

**10. What does `parseUnsignedInt("010")` return by default?**  
10, since the default radix is 10; `parseUnsignedInt("010",8)` returns 8.

**11. Can `parseUnsignedLong("-1")` be used to read `uint64` max?**  
No. Minus signs are rejected in unsigned input.

**12. Is a leading `+` sign valid?**  
Yes, if followed by valid digits; for example `"+42"`.

**13. If only canonical ASCII decimal is allowed, is the parse API alone enough?**  
No. Enforce domain format checks separately because the parser permits `+` and uses `Character.digit`.

**14. Does `Integer.toUnsignedString(15,16)` return `"0000000f"`?**  
No, it returns `"f"`; pad explicitly if fixed width is needed.

**15. What does `Long.toUnsignedString(-1L,16)` return?**  
`"ffffffffffffffff"`.

**16. Why is `-1L < 1L` true yet `Long.compareUnsigned(-1L,1L) > 0`?**  
The first comparison is signed; the second interprets `-1L` as `2⁶⁴−1`.

**17. Which operations divide `uint64` max by 10?**  
`Long.divideUnsigned(maxBits,10L)` and `Long.remainderUnsigned(maxBits,10L)`.

**18. Does the round-trip `Long.parseUnsignedLong(Long.toUnsignedString(bits)) == bits` preserve the bit-pattern?**  
Yes, for every valid `long` bit-pattern.

**19. Were the `CharSequence, beginIndex, endIndex, radix` overloads added in Java 8?**  
No, they were added in Java 9. Java 8 code uses the `String` overloads.

**20. How should a large `uint64` JSON ID be transmitted to a JavaScript client that needs exact precision?**  
Typically as a **decimal string** or an agreed integer-safe serialization schema; do not rely blindly on JSON `Number`.

## 20. Official documentation and API versions

The core APIs **have existed since Java 8 and remain current**, rather than relying on deprecated legacy techniques:

- [`Integer` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): `parseUnsignedInt`, `toUnsignedString`, `toUnsignedLong`, `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`; handling of radix, plus sign, and `uint32` range.
- [`Long` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html): `parseUnsignedLong`, `toUnsignedString`, `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`, unsigned 64-bit limits.
- [`Integer` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/Integer.html): verifies overloads present since Java 8.
- [`Long` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/Long.html): confirms Java 8 support for unsigned 64-bit parsing and formatting.
- [`BigInteger` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): positive arithmetic beyond `Long.MAX_VALUE`, `signum`, `bitLength`, and checked conversions.
- [`Character` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): `MIN_RADIX`, `MAX_RADIX`, `digit`.
- [`ByteBuffer` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): reading raw bits and controlling byte order for binary protocols.

**Summary:** `parseUnsignedInt`/`parseUnsignedLong` convert unsigned strings into **32/64-bit patterns** stored in `int`/`long`. `toUnsignedString` converts bit-patterns back into **unsigned number strings**. Correctness must be maintained throughout **comparison, division, widening, serialization, and validation**, not just at the parsing step.
