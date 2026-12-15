# Type Width, Signedness, and the `long` Suffix in Modern Java

> **Lesson Scope:** Understand the exact bit counts of primitive types, how Java interprets signed numbers, the types of *numeric literals*, the `L` suffix, promotion/casting rules, and overflow bugs. This is foundational Java knowledge that applies intact on modern JDKs. The syntax parts directly tied to Java 7 are **binary literals `0b...`** and **underscores `_` in numeric literals**; the `int`/`long`/signedness rules existed prior to Java 7 but remain essential when reading and writing code today.

## 1. What Is Type Width, and Why Does It Matter?

**Type width (bit width)** is the number of bits Java uses to represent a value of a primitive type. For integer types, the bit count determines the value range, how the sign bit is interpreted, and the results of conversions, bit shifts, and overflow. This is part of the Java language specification and **does not depend on whether the machine runs a 32-bit or 64-bit operating system**.

| Primitive Type | Width | Signed? | Value Range / Meaning |
| --- | ---: | --- | --- |
| `byte` | 8 bits | Yes | -128 to 127 |
| `short` | 16 bits | Yes | -32,768 to 32,767 |
| `int` | 32 bits | Yes | -2,147,483,648 to 2,147,483,647 |
| `long` | 64 bits | Yes | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |
| `char` | 16 bits | **No** | 0 to 65,535; one **UTF-16** code unit, not necessarily a complete Unicode character |
| `float` | 32 bits | Floating-point | IEEE 754 binary32; has sign bit, exponent, and significand |
| `double` | 64 bits | Floating-point | IEEE 754 binary64; has sign bit, exponent, and significand |

`boolean` only has `true`/`false`, **is not a numeric type**, and the Java Language Specification does not mandate a fixed storage width for each `boolean` value. The table above refers to *primitive values*, not the size of wrapper objects like `Integer` or the memory of an array element.

Verification code running on JDK 17+; save as `NumericWidthsDemo.java`:

```java
public class NumericWidthsDemo {
    public static void main(String[] args) {
        System.out.println("byte=" + Byte.SIZE + " " + Byte.MIN_VALUE + ".." + Byte.MAX_VALUE);
        System.out.println("short=" + Short.SIZE + " " + Short.MIN_VALUE + ".." + Short.MAX_VALUE);
        System.out.println("int=" + Integer.SIZE + " " + Integer.MIN_VALUE + ".." + Integer.MAX_VALUE);
        System.out.println("long=" + Long.SIZE + " " + Long.MIN_VALUE + ".." + Long.MAX_VALUE);
        System.out.println(
            "char=" + Character.SIZE + " "
            + (int) Character.MIN_VALUE + ".." + (int) Character.MAX_VALUE
        );
        System.out.println("float=" + Float.SIZE + " double=" + Double.SIZE);
    }
}
```

```bash
javac -encoding UTF-8 --release 17 NumericWidthsDemo.java
java NumericWidthsDemo
```

```text
byte=8 -128..127
short=16 -32768..32767
int=32 -2147483648..2147483647
long=64 -9223372036854775808..9223372036854775807
char=16 0..65535
float=32 double=64
```

In real code, use `Byte.MIN_VALUE`/`MAX_VALUE`, `Integer.MIN_VALUE`/`MAX_VALUE`, and `Long.MIN_VALUE`/`MAX_VALUE` to avoid mistyping limits. `SIZE` is the number of bits, not bytes.

## 2. What Does "Signed" Mean?

### 2.1. Signed Integer Types

`byte`, `short`, `int`, and `long` represent signed integers using **two's complement**. With width `n` bits, the value range is from `-2^(n-1)` to `2^(n-1)-1`. The highest bit indicates the sign under two's complement interpretation: for example, the 8-bit `byte` bit pattern `1111_1111` is **-1**, whereas `0111_1111` is **127**.

That is why the negative range has one more value than the positive range: `Integer.MIN_VALUE` is -2,147,483,648, whereas `Integer.MAX_VALUE` is only 2,147,483,647. You cannot take the corresponding positive value of `Integer.MIN_VALUE` within `int` itself without overflowing.

**`char` is the exception:** `char` is also 16 bits, but **unsigned**, used as a UTF-16 code unit. In arithmetic operations, `char` is usually promoted to `int`. For Unicode characters outside the BMP (such as many emojis), one code point uses **two** `char` values (a surrogate pair); therefore do not assume a single `char` represents every Unicode character.

### 2.2. Type Conversion Does Not Change Bit Meaning to Match the Writer's Wish

For example, `(byte) 0xFF` keeps the low 8 bits `1111_1111`, so the `byte` value is -1. When you need to read an octet in a protocol as an **unsigned number 0..255**, you can change the interpretation using:

```java
byte raw = (byte) 0xFF;
int unsignedValue = raw & 0xFF;            // 255
int sameValue = Byte.toUnsignedInt(raw);    // 255: Java 8+ API
```

This is a *snippet* placed inside a method; it is not a program with `main`. In Java, `Byte.toUnsignedInt` returns `int` and **does not create a new `unsigned byte` type**. Similarly, `Integer.toUnsignedLong`, `Integer.compareUnsigned`, and `Long.parseUnsignedLong` are utilities added in **Java 8** for working with unsigned interpretations; `int` and `long` themselves remain signed types.

## 3. Integer Literals: Type Is Decided at Compile Time

An *integer literal* is an integer constant written directly in source code: `42`, `0xFF`, `0b1010`, `1_000`, `3_000_000_000L`. Java does not infer that a literal "too large for `int`" should automatically become `long`.

**Core rules:**

- An integer literal **without an `L`/`l` suffix** has type `int`.
- An integer literal **with an `L`/`l` suffix** has type `long`.
- Always prefer uppercase **`L`** because lowercase `l` is easily confused with the digit `1`.
- The minus sign `-` is a **unary operator**, not part of the literal. Thus `-42L` is parsed as the `-` operator applied to the literal `42L`.
- Distinguish the *type of a literal* from the *type of the receiving variable*: declaring `long` on the left-hand side **cannot save** an out-of-range `int` literal or an `int` expression that already overflowed.

### 3.1. When Is the `L` Suffix Needed?

```java
int okInt = 2_000_000_000;
long smallLong = 1_000;            // int literal, widened to long
long largeLong = 3_000_000_000L;  // long literal from the start
long mask = 0xFFFF_FFFFL;         // type long, positive value 4294967295
```

The following declarations **do not compile** and are only for error analysis; do not copy them into a runnable file:

```java
long invalid = 3_000_000_000;  // ERROR: decimal literal missing L, exceeds int
int tooLarge = 3_000_000_000L; // ERROR: long does not automatically narrow to int
byte outOfRange = 128;         // ERROR: outside byte range
```

At the positive boundary of `long`, `9_223_372_036_854_775_807L` is valid; values larger than `Long.MAX_VALUE` cannot be represented as `long`. For integers exceeding 64 bits, consider `java.math.BigInteger` instead of casting or expecting overflow.

**Special case at the negative boundary:** `-2147483648` and `-9223372036854775808L` are valid syntax thanks to a special rule for boundary literals placed immediately after the `-` operator. By contrast, standalone positive literals `2147483648` or `9223372036854775808L` are invalid. In ordinary code, using `Integer.MIN_VALUE`/`Long.MIN_VALUE` is easier to read and less error-prone.

### 3.2. Bases and Underscores: Java 7 Syntax That Remains Useful

Java 7 introduced:

- **Binary** literals starting with `0b` or `0B`, for example `0b1010_0101`.
- Underscores `_` to group digits in numeric literals: `1_000_000`, `3_000_000_000L`, `0xFF_00`, `0b1111_0000`. Underscores **do not change the value or type** of a literal.

Hexadecimal literals `0x` remain useful for bitmasks. Keep type and width in mind: `0xFFFF_FFFF` is an `int` literal with a 32-bit all-ones pattern and therefore represents **-1**; `0xFFFF_FFFFL` is a 64-bit `long` literal with the same low 32 bits and 32 zero high bits, representing **4,294,967,295**.

```java
int binary = 0b1010_0101;     // 165
int grouped = 1_000_000;      // 1000000
int signedHex = 0xFFFF_FFFF;  // -1
long positiveHex = 0xFFFF_FFFFL; // 4294967295
```

`_` may only be used **between digits of a literal**. Forms like `1_`, `_1000` (standalone), `0b_1010`, `1_.5`, and `12_L` are all invalid as numeric literals. When reading data from strings, `Long.parseLong("3_000")` does **not** accept underscores, whereas `Long.parseLong("3000")` does; the `L` notation also belongs solely to *source code* syntax and cannot be passed directly to a parser.

### 3.3. Program to Observe Literal Types

Save as `LongLiteralDemo.java`:

```java
public class LongLiteralDemo {
    public static void main(String[] args) {
        int binary = 0b1010_0101;
        int grouped = 1_000_000;
        long big = 3_000_000_000L;
        int signedHex = 0xFFFF_FFFF;
        long positiveHex = 0xFFFF_FFFFL;

        System.out.println("binary=" + binary);
        System.out.println("grouped=" + grouped);
        System.out.println("big=" + big);
        System.out.println("hex int=" + signedHex);
        System.out.println("hex long=" + positiveHex);
        System.out.println("parsed=" + Long.parseLong("3000000000"));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 LongLiteralDemo.java
java LongLiteralDemo
```

```text
binary=165
grouped=1000000
big=3000000000
hex int=-1
hex long=4294967295
parsed=3000000000
```

## 4. Expression Type and Target Variable Type Are Two Different Matters

### 4.1. Numeric Promotion

Java performs *numeric promotion* before many operations:

- `byte`, `short`, and `char` are normally promoted to `int` when used together in addition/subtraction/multiplication/division. Therefore `byte + byte` yields **`int`**, not `byte`.
- `int` combined with `long` produces an expression of type `long`; for example, `intValue + 1L` is `long`.
- `long` combined with `float` produces a `float` result, which can lose precision in the integer part; `float` combined with `double` yields `double`.
- Assigning an `int` expression to a `long` variable only performs *widening* **after** the expression has been evaluated.

```java
byte a = 100;
byte b = 27;
int sum = a + b;             // 127; result is int
long widened = (long) a + b; // addition is performed in long
```

For a **compile-time constant** within the target range, Java allows certain narrowing conversions in declarations: `byte b = 100 + 20;` is valid because the constant value 120 fits in `byte`, but `byte b = 100 + 40;` fails because 140 exceeds the limit. This exception for constants does not mean adding two `byte` variables produces a `byte`.

### 4.2. Widening and Narrowing

| Conversion | Example | Key Point |
| --- | --- | --- |
| `int` → `long` | `long n = someInt;` | No value loss because `long`'s range contains `int`'s range |
| `byte` → `int` | `int n = someByte;` | Negative values stay negative (*sign extension*) |
| `long` → `int` | `int n = (int) someLong;` | Discards high bits; can drastically alter the value |
| `int` → `byte` | `byte n = (byte) 130;` | Keeps only low 8 bits: result is -126 |
| `long` → `double` | `double d = someLong;` | Not guaranteed to preserve every 64-bit integer due to finite precision |

**Explicit casts do not check for overflow.** When you need to convert `long` to `int` **without accepting data loss**, use `Math.toIntExact(long)` (a **Java 8** API) to receive an `ArithmeticException` if out of range.

## 5. Overflow: Why `long` on the Left Can Still Be Wrong

Suppose you need to convert 30 days to milliseconds:

```java
long wrongMillis = 30 * 24 * 60 * 60 * 1_000;
long rightMillis = 30L * 24 * 60 * 60 * 1_000;
```

**The first line is wrong:** all operands are `int`, so the multiplication is computed in `int`, overflows past 2,147,483,647, and **only then** assigns the overflowed result to `long`. The second line starts with `30L`, causing the multiplication chain to run in `long`. You can use `(long) days * ...` if `days` is an `int` variable.

**Java integers do not automatically throw an exception on overflow in normal addition/subtraction/multiplication**; the result wraps around modulo the fixed width (two's complement). For calculations that must preserve exact values, use `Math.addExact`, `subtractExact`, `multiplyExact`, `toIntExact` (available since **Java 8**), or `BigInteger` when values may exceed `long`.

Save as `OverflowDemo.java`:

```java
public class OverflowDemo {
    public static void main(String[] args) {
        long wrongMillis = 30 * 24 * 60 * 60 * 1_000;
        long rightMillis = 30L * 24 * 60 * 60 * 1_000;

        System.out.println("wrong ms=" + wrongMillis);
        System.out.println("right ms=" + rightMillis);
        System.out.println("wrapped=" + (Integer.MAX_VALUE + 1));

        try {
            System.out.println(Math.addExact(Integer.MAX_VALUE, 1));
        } catch (ArithmeticException error) {
            System.out.println("checked addition: overflow");
        }

        try {
            System.out.println(Math.toIntExact(3_000_000_000L));
        } catch (ArithmeticException error) {
            System.out.println("narrowing: outside int range");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 OverflowDemo.java
java OverflowDemo
```

```text
wrong ms=-1702967296
right ms=2592000000
wrapped=-2147483648
checked addition: overflow
narrowing: outside int range
```

**Related pitfalls:**

1. `(long) (a * b)` can cast **too late** if both `a` and `b` are `int`; use `(long) a * b` so the multiplication has type `long` from the beginning.
2. `-Integer.MIN_VALUE` still produces `Integer.MIN_VALUE` due to overflow; `Math.negateExact(Integer.MIN_VALUE)` throws `ArithmeticException`.
3. `long` can also overflow; the `L` suffix selects the 64-bit type but **does not** create an infinite range.
4. Do not rely on overflow as input validation; check value ranges and use checked arithmetic if business rules require strict correctness.

## 6. Bit Shifting: Width and Sign Determine the Result

Bitwise operators continue to appear frequently in binary protocol handling, status flags, checksums, and serialization:

- `<<`: left shift; bits shifted beyond the width are discarded.
- `>>`: **signed** right shift; fills the left side with the sign bit.
- `>>>`: **zero-fill** right shift; commonly used when handling unsigned bit patterns.

**The left operand's type determines the shift width.** For `int`, the shift distance uses only the **low 5 bits** of the right operand (equivalent to modulo 32); for `long`, it uses the **low 6 bits** (modulo 64). Therefore:

- `1 << 40` actually shifts an `int` by 8 positions, producing **256**.
- `1L << 40` shifts a `long` by 40 positions, producing **1,099,511,627,776**.
- `(long) (1 << 40)` still produces **256**, because the cast happens after the shift.

Save as `BitWidthDemo.java`:

```java
public class BitWidthDemo {
    public static void main(String[] args) {
        byte raw = (byte) 0xFF;

        System.out.println("signed byte=" + raw);
        System.out.println("unsigned byte=" + (raw & 0xFF));
        System.out.println("int shift=" + (1 << 40));
        System.out.println("long shift=" + (1L << 40));
        System.out.println("signed right=" + (-8 >> 1));
        System.out.println("zero-fill right=" + (-8 >>> 1));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 BitWidthDemo.java
java BitWidthDemo
```

```text
signed byte=-1
unsigned byte=255
int shift=256
long shift=1099511627776
signed right=-4
zero-fill right=2147483644
```

`>>>` does not turn `int` into an unsigned type; the result still has type `int`. When processing bit sequences from a network or file, explicitly state the **width, endianness, bit masks, and sign extension rules** according to the data contract. Avoid assuming that a "64-bit JVM" means all shift operations automatically use `long`.

## 7. `float`/`double` Have Widths Too, but Differ from `int`/`long`

Floating-point numbers have a different representation from integers: `float` uses 32 bits (binary32) and `double` uses 64 bits (binary64). Their bits are divided into **sign, exponent, and significand**. The sign here does not form a two's complement integer range; both can represent `NaN`, positive/negative infinity, and exhibit rounding errors.

- `1.0` and `1.0d` are `double` literals; `1.0f` is a `float` literal. These are the **`F`/`D` suffixes**, distinct from the `L` suffix used only for integers.
- `float value = 1.0;` does not compile merely because the number is 1.0: the literal on the right has type `double`; you need `1.0f` or an intentional conversion.
- `double` has about **53 bits of binary precision**, so many large `long` integer values cannot be represented exactly in `double` even though `double` also occupies 64 bits.
- `0.1 + 0.2` in `double` is not exact in decimal; the result can display as `0.30000000000000004`. For money or decimals requiring exactness, use `BigDecimal` (with string/`valueOf` inputs as appropriate) or store the smallest unit as an integer, along with explicit rounding rules.

Save as `PrecisionDemo.java`:

```java
import java.math.BigDecimal;

public class PrecisionDemo {
    public static void main(String[] args) {
        long original = 9_007_199_254_740_993L;
        double asDouble = original;

        System.out.println("round-trip equal=" + (original == (long) asDouble));
        System.out.println("round-trip value=" + (long) asDouble);
        System.out.println("double sum=" + (0.1 + 0.2));
        System.out.println(
            "decimal sum=" +
            new BigDecimal("0.1").add(new BigDecimal("0.2")).toPlainString()
        );
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PrecisionDemo.java
java PrecisionDemo
```

```text
round-trip equal=false
round-trip value=9007199254740992
double sum=0.30000000000000004
decimal sum=0.3
```

Therefore, **choose `long` instead of `double`** for a large integer ID or a count that needs exact integer values. Switch to floating-point only when the problem permits approximate representation.

## 8. Common Type-Selection Scenarios

| Scenario | Usually Suitable Type/Syntax | Reason and Caveat |
| --- | --- | --- |
| Small counts, array indices, loops | `int` | Standard, sufficient width for APIs using `int`; still check bounds |
| Epoch milliseconds, large timeouts, sizes or counters that may exceed `int` | `long`, `...L` | Wider range; input calculations must be promoted to `long` early |
| 64-bit numeric ID received from another system | `long` if the contract uses signed 64-bit | Do not pass through `double` or JavaScript Number if every bit must be preserved |
| A protocol byte 0..255 | `byte` to store raw bits, `& 0xFF` when interpreting | Java `byte` is signed; explicitly specify byte order for multi-byte fields |
| Bitmasks, status flags | `int`/`long` with `0b...`/`0x...` | Clearly define bit indices, masks, and shift operations |
| Calculations at risk of exceeding range | `Math.*Exact` or `BigInteger` | Choose overflow checking or large range based on requirements |
| Money/decimals with exact rounding rules | `BigDecimal` or integer of smallest unit | `float`/`double` have binary representation error |
| Numeric values parsed from text | `Integer.parseInt`, `Long.parseLong`, `BigInteger` | Parsers accept valid digit strings; source notations `L` and `_` are not parsing syntax |

For storage/communication applications, Java types must align with the **numeric range specifications of databases, JSON, APIs, and other clients**. For example, JSON can carry a 64-bit integer, but JavaScript `Number` cannot represent all 64-bit integers accurately; sometimes API contracts need to pass IDs as strings. This decision belongs to protocol design and does not change the nature of `long`.

## 9. Common Mistakes to Spot Yourself

1. **Thinking a `long` declaration makes the expression before `=` run in `long`.** Wrong: `long ms = 30 * 24 * 60 * 60 * 1000;` overflows `int`. Fix with `30L` or by casting the first operand.
2. **Forgetting `L` on an integer literal larger than `Integer.MAX_VALUE`.** Fix as `3_000_000_000L`.
3. **Using lowercase `l` suffix.** Valid but easy to misread; prefer `L`.
4. **Assuming `0xFFFF_FFFF` is 4,294,967,295 in `int`.** It is signed in 32 bits, so its value is -1; you need `0xFFFF_FFFFL` if you want that positive value as `long`.
5. **Thinking `byte + byte` has type `byte`.** The result is promoted to `int`; if casting back to `byte`, account for potential data loss.
6. **Writing `(long) (a * b)` instead of `(long) a * b`.** Casting after multiplication cannot rescue overflow that has already occurred.
7. **Using `1 << 40` to get bit 40.** The left operand is `int`; you must use `1L << 40`.
8. **Confusing `>>>` with an unsigned type.** It is a zero-fill shift operator; it does not change the data type.
9. **Believing a 64-bit `double` preserves every 64-bit `long`.** `double`'s binary precision is insufficient for all 64-bit integers.
10. **Mixing source suffixes with text data:** `Long.parseLong("123L")` or `Long.parseLong("1_000")` throws `NumberFormatException`; parse according to the input format actually accepted.
11. **Confusing a 16-bit `char` with a Unicode code point.** Unicode data outside the BMP needs to be processed with code point APIs when required.
12. **Relying on overflow for critical business data.** Java integers wrap without throwing an error; use range checks or checked arithmetic.

## 10. Practice with Answers

**Exercise 1.** Given `long x = 2_147_483_648;`. Will this run?  
**Answer:** No. The decimal literal without `L` exceeds the `int` range. Correct: `long x = 2_147_483_648L;`.

**Exercise 2.** What does `long result = 2_000_000_000 + 2_000_000_000;` produce?  
**Answer:** `-294967296`. Both operands are `int` and are added as `int` before widening. Fix to `2_000_000_000L + 2_000_000_000` to get `4000000000`.

**Exercise 3.** Given `byte b = (byte) 255; int value = b & 0xFF;`, what are `b` and `value`?  
**Answer:** `b = -1`; `value = 255`.

**Exercise 4.** What is the difference between `1 << 40` and `1L << 40`?  
**Answer:** The results are `256` and `1099511627776`, respectively. The width of the left operand determines how the shift distance is computed.

**Exercise 5.** Can a single `char` element hold every Unicode character?  
**Answer:** No. It holds one UTF-16 code unit; some Unicode code points require two code units.

**Exercise 6.** Why does `long value = 9_007_199_254_740_993L; double d = value;` fail to preserve the original integer?  
**Answer:** `double` has 64 bits of storage but only about 53 bits of significand precision; `d` gets rounded.

**Practice A.** Write a method `long durationMillis(int days)` that computes milliseconds using `long` multiplication and uses `Math.multiplyExact` when overflow must be reported. Test `days = 1`, `30`, `365`, and very large values.

**Practice B.** Accept a user-supplied 8-bit hex value, parse it in radix 16 into a number 0..255, convert it to `byte` for storage, and print both the signed and unsigned values. Verify that out-of-range input is rejected.

**Practice C.** Compare `Long.MAX_VALUE` with `Long.MAX_VALUE + 1`, then replace the addition with `Math.addExact`. Explain why the result and error-reporting behavior differ.

## 11. Official Reference Documentation

- [Java Language Specification — Integer Literals (`3.10.1`)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.1): `int`/`long` rules, `L` suffix, binary syntax, and `_` character.
- [Java Language Specification — Primitive Types and Values (`4.2`)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.2): value ranges, signed integers, `char`, `float`/`double`.
- [Java Language Specification — Numeric Contexts (`5.6`)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.6): type promotion in arithmetic expressions.
- [Java Language Specification — Shift Operators (`15.19`)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.19): bit-shifting rules and bits used from the shift operand.
- [Java SE 17 API — Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, `toIntExact`, and overflow-checking operations.

**Key Takeaway:** `int` is always 32-bit signed and `long` is always 64-bit signed; the **`L`** suffix determines a literal's type, while the type of the **entire expression** determines whether computation overflows before assignment. Java 7 added `0b` and `_` to make literals more readable; in modern Java, you must continue to clearly distinguish width, sign bit, promotion, and value limits.