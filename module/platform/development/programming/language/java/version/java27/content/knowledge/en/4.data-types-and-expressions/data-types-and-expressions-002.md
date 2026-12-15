# Primitive Types, Literals, and Representation Limits

In Java 27, a primitive type determines the kind of value a variable can store, the operations that can be performed, and the range of values a program can represent. A literal is a direct written representation of a value in source code, such as an integer, floating-point number, character, or boolean value. Writing accurate expressions requires understanding both the type of a literal and how the data type represents values internally.

Java has eight primitive types: `byte`, `short`, `int`, `long`, `char`, `float`, `double`, and `boolean`. The rules below are the rules of the Java SE 27 language, described in the Java Language Specification (JLS). This is foundational knowledge still in effect in Java 27; this lesson does not rely on removed syntax or APIs.

## 1. What is a primitive type?

Java is a statically typed language. The types of variables and expressions are determined at compile time. The compiler uses type information to check assignments, select operations, perform conversions, and catch many errors before the program runs.

Primitive types are predefined in the language. A primitive variable directly holds a value of that type. They are divided into three groups:

- **Integral types:** `byte`, `short`, `int`, `long`, and `char`.
- **Floating-point types:** `float` and `double`.
- **Boolean type:** `boolean`.

`char` belongs to the integral types according to the specification, even though its common use is storing a UTF-16 code unit. `boolean` is a primitive type but is not a numeric type and does not participate in arithmetic conversions.

Reference types such as `String`, arrays, classes, and records are not primitive types. Certain wrapper classes corresponding to primitives—such as `Integer`, `Long`, `Double`, and `Character`—are reference types. They can hold `null`, have methods, and can be used as generic type arguments; primitives cannot.

## 2. The eight primitive types and their value ranges

### 2.1. Summary table

| Type | Value size | Value range | Common uses |
|---|---:|---|---|
| `byte` | 8 bits | -128 to 127 | Binary data, buffers, small-range data |
| `short` | 16 bits | -32,768 to 32,767 | Small-range integer data when required by a protocol or format |
| `int` | 32 bits | -2,147,483,648 to 2,147,483,647 | Default integers, indices, counters, quantities |
| `long` | 64 bits | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Timestamps, numeric IDs, large counters |
| `char` | 16 bits | 0 to 65,535 | A single UTF-16 code unit |
| `float` | 32-bit IEEE 754 | Approximately ±3.4028235 × 10³⁸ with ~7 decimal digits of precision | Calculations needing memory savings and accepting single precision |
| `double` | 64-bit IEEE 754 | Approximately ±1.7976931348623157 × 10³⁰⁸ with ~15–16 decimal digits of precision | General-purpose floating-point calculations |
| `boolean` | JVM implementation-defined | `true` or `false` | Conditions, true/false state |

The 8/16/32/64-bit sizes of integral types and the binary32/binary64 formats of floating-point types are properties of the types in the specification. By contrast, the physical storage size of `boolean` or how a JVM lays out a field must not be inferred from this table.

### 2.2. Signed integer types

`byte`, `short`, `int`, and `long` are signed integers in two's complement representation. For an n-bit type, the value range is:

\[
-2^{n-1} \le x \le 2^{n-1}-1
\]

Because one bit is used for the sign in two's complement representation, the negative range has one more value than the positive range. For example, `byte` has 256 values: from -128 to 127.

`int` is the appropriate default choice for most integer arithmetic. Only switch to `long` when the value range can exceed the limits of `int` or when an API/protocol requires a 64-bit type. Choosing `byte` or `short` just to save a few bits in a local variable rarely provides a clear benefit; choose them based on data contracts, large arrays, or specific storage formats.

Java does not provide general-purpose unsigned primitive types parallel to `byte`, `short`, `int`, and `long`; all four are signed. `char` is a 16-bit unsigned type but has UTF-16 code unit semantics, not a general unsigned replacement for `short`. When working with unsigned data in protocols or binary formats, you can use the unsigned helper methods on `Byte`, `Integer`, and `Long`, or use a wider type to hold the required range. Do not assume an `int` variable will automatically be interpreted as an unsigned number.

### 2.3. The char type and Unicode

`char` is a 16-bit unsigned integer with a range from 0 to 65,535. Its value represents a **UTF-16 code unit**, and is not guaranteed to always correspond to a complete user-perceived Unicode character.

Unicode has code points from U+0000 to U+10FFFF. Code points greater than U+FFFF are encoded as a pair of UTF-16 code units (a surrogate pair). Therefore, a character such as an emoji may require two `char` values.

Example:

~~~java
String text = "😀";

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 1 code point
~~~

If processing multilingual text, do not assume `char` is one user-perceived character. When you need to iterate by Unicode code point, use APIs such as `String.codePoints()` or the code point methods of the `Character` class. `char` remains suitable when handling a single code unit, characters in the Basic Multilingual Plane, or Java syntax that requires the `char` type.

### 2.4. The boolean type

`boolean` has only two values: `true` and `false`. It is used for conditions and logical state:

~~~java
boolean authenticated = true;
boolean canEdit = authenticated && hasPermission;
~~~

Java does not automatically convert integers to boolean or vice versa. Expressions such as `if (1)` or assignments such as `boolean enabled = 1;` are invalid. Conditions in `if`, `while`, and corresponding constructs must be boolean expressions.

Do not assign a fixed bit size to `boolean` when describing memory layout. The specification defines the value range and semantics of the type, while concrete storage depends on the JVM.

### 2.5. Default values and variable initialization

Class fields, object fields, and array elements are initialized with default values when created: integer types receive 0, `float` and `double` receive positive 0, `char` receives U+0000, `boolean` receives `false`; reference-type variables receive `null`.

Local variables inside a method do not automatically receive default values under this rule. Before being read, a local variable must be assigned a value on every execution path that can reach the read statement; the compiler checks this:

~~~java
class Defaults {
    int fieldCount;       // 0
    boolean enabled;      // false
    char marker;          // U+0000

    void run() {
        int localCount;
        // System.out.println(localCount); // error: local variable not yet assigned
        localCount = 0;
        System.out.println(localCount);
    }
}
~~~

## 3. Floating-point types and precision limits

### 3.1. float and double under IEEE 754

`float` corresponds to the IEEE 754 binary32 format, while `double` corresponds to binary64.

| Characteristic | `float` | `double` |
|---|---:|---:|
| Total bits | 32 | 64 |
| Sign bit | 1 | 1 |
| Exponent bits | 8 | 11 |
| Stored significand bits | 23 | 52 |
| Effective precision | 24 binary bits | 53 binary bits |
| Approximate decimal precision | 6–7 digits | 15–16 digits |
| Largest positive finite value | `Float.MAX_VALUE` ≈ 3.4028235 × 10³⁸ | `Double.MAX_VALUE` ≈ 1.7976931348623157 × 10³⁰⁸ |
| Smallest positive nonzero value | `Float.MIN_VALUE` ≈ 1.4 × 10⁻⁴⁵ | `Double.MIN_VALUE` ≈ 4.9 × 10⁻³²⁴ |

Effective precision includes the implicit leading bit of normalized numbers, not only the stored significand bits in the data field.

A common point of confusion is that `Float.MIN_VALUE` and `Double.MIN_VALUE` are not the smallest negative number or the smallest finite negative value. They are the **smallest positive nonzero value** that the respective type can represent, including subnormal numbers. The smallest positive normal values can be inspected via `Float.MIN_NORMAL` and `Double.MIN_NORMAL`, respectively.

### 3.2. Why 0.1 is not represented exactly

The binary system represents fractions as sums of negative powers of 2. Some decimal fractions have finite binary representations, but many others have infinite repeating bit sequences. The value 0.1 is one example: it cannot be represented exactly with a finite number of bits in binary32 or binary64.

~~~java
double a = 0.1;
double b = 0.2;
double sum = a + b;

System.out.println(sum);       // typically prints 0.30000000000000004
System.out.println(sum == 0.3); // false
~~~

Therefore, floating-point calculations can produce rounding errors. This is not a bug specific to Java; it is a consequence of finite IEEE 754 representation.

When comparing approximate calculation results, determine an acceptable tolerance appropriate for the data domain:

~~~java
double actual = 0.1 + 0.2;
double expected = 0.3;
double tolerance = 1e-12;

boolean closeEnough = Math.abs(actual - expected) < tolerance;
~~~

Do not pick an arbitrary tolerance for every problem. Acceptable error depends on measurement units, data magnitude, number of operations, and business requirements. For financial calculations requiring explicit decimal rounding rules, consider `BigDecimal` created from a decimal string, or store currency in the smallest unit using integers.

### 3.3. Infinity, NaN, subnormal numbers, and signed zero

In addition to finite numbers, `float` and `double` have special values under IEEE 754:

- Positive and negative infinity: `Float.POSITIVE_INFINITY`, `Float.NEGATIVE_INFINITY`, `Double.POSITIVE_INFINITY`, and `Double.NEGATIVE_INFINITY`.
- Not-a-Number (NaN): represents a result that is not a normal real number, such as 0.0 divided by 0.0.
- Subnormal numbers: allow representing very small values near 0 with gradually reduced precision.
- Positive 0 and negative 0: have different bit representations, though arithmetic comparison `+0.0 == -0.0` evaluates to `true`.

Example:

~~~java
double positiveInfinity = 1.0 / 0.0;
double notANumber = 0.0 / 0.0;

System.out.println(Double.isInfinite(positiveInfinity)); // true
System.out.println(Double.isNaN(notANumber));             // true
System.out.println(notANumber == notANumber);             // false
~~~

Unlike integer division by 0, floating-point division by 0 does not throw `ArithmeticException` in the cases above; the result can be infinity or NaN according to IEEE 754 rules. When receiving floating-point data from external sources, check `Double.isFinite(value)` or the corresponding methods if business logic does not accept NaN and infinity.

## 4. Literals in Java

A literal is a token that directly represents a value in source code. A literal's type affects the expression's type, operations, and assignability to variables.

### 4.1. Integer literals

Java supports four bases for integer literals:

| Base | Prefix | Example | Decimal value |
|---|---|---|---:|
| Decimal | None | `42` | 42 |
| Binary | `0b` or `0B` | `0b0010_1010` | 42 |
| Octal | Leading `0` | `052` | 42 |
| Hexadecimal | `0x` or `0X` | `0x2A` | 42 |

Example:

~~~java
int decimal = 42;
int binary = 0b0010_1010;
int octal = 052;
int hexadecimal = 0x2A;
~~~

Note: a leading 0 on an integer literal indicates octal base. Therefore, `052` is 42 in decimal, not 52. If you do not intend to use octal, write decimal literals without unnecessary leading zeros.

An unsuffixed decimal integer literal defaults to type `int` if it fits within the allowed range. The suffix `L` or `l` specifies type `long`; prefer uppercase `L` to avoid confusion with the digit 1:

~~~java
int maxInt = 2_147_483_647;
long population = 8_100_000_000L;
~~~

Java does not have separate literal suffixes for `byte` or `short`. Integer literals normally start as `int` or `long` and are converted by assignment context if they satisfy the language rules.

### 4.2. Floating-point literals

A floating-point literal defaults to `double`. Use the suffix `f` or `F` to create a `float` literal; the suffix `d` or `D` can be used to explicitly specify `double`.

~~~java
double defaultDouble = 3.14;
double scientific = 6.022e23;
float ratio = 0.75f;
double explicitDouble = 3.14d;
~~~

The decimal form can use a decimal point and an exponent `e` or `E`. The hexadecimal form uses the `0x` prefix and an exponent `p` or `P`; the `p` exponent indicates a power of 2:

~~~java
double decimal = 3.0;
double hexadecimalFloat = 0x1.8p1; // 1.5 * 2^1 = 3.0
~~~

For hexadecimal floating-point literals, the `p` exponent part is mandatory. Do not confuse `e` in decimal literals with `p` in hexadecimal literals.

### 4.3. The minus sign is an operator, not part of the literal

In the expression `-25`, the minus sign is a unary operator applied to the literal `25`. This distinction matters at the minimum bound of integer types:

~~~java
int minInt = -2_147_483_648;
long minLong = -9_223_372_036_854_775_808L;
~~~

The specification has a special rule for a decimal literal representing the absolute value of the smallest negative value: that literal may appear only as the operand of the unary minus operator. Consequently, the corresponding positive value cannot be used as a regular literal.

### 4.4. Underscores in literals

Underscores can be placed between digits to group long numbers and improve readability:

~~~java
int population = 1_234_567;
long accountNumber = 1234_5678_9012_3456L;
double measurement = 12_345.678_9;
int mask = 0b1111_0000;
~~~

Underscores cannot be placed arbitrarily. For example, do not place them immediately after a base prefix, at the beginning or end of digits, or adjacent to a type suffix:

~~~java
// Valid
int valid = 1_000;
int binary = 0b1010_0011;

// Invalid
// int invalid1 = 0x_FF;
// int invalid2 = 1000_;
// int invalid3 = 1_L;
~~~

## 5. Character literals, boolean literals, and the null literal

### 5.1. Character literals

Character literals are enclosed in single quotes and represent a `char` value:

~~~java
char initial = 'J';
char newline = '\n';
char letterA = '\u0041';
~~~

A character literal must represent a single UTF-16 code unit. A supplementary code point requires two code units and therefore cannot be represented completely by a single `char` literal. In that case, use a string or code point processing APIs.

### 5.2. Boolean literals

The only two boolean literals are `true` and `false`:

~~~java
boolean active = true;
boolean expired = false;
~~~

They have no numeric suffix and cannot be used as the numbers 1 or 0.

### 5.3. The null literal is not a primitive value

`null` is the literal for an empty reference and can only be assigned to variables of reference types. A primitive variable cannot accept `null`:

~~~java
Integer boxedValue = null; // valid: Integer is a reference type
// int primitiveValue = null; // compilation error
~~~

This is a practical difference between primitives and wrappers. Unboxing a wrapper that currently holds `null` can throw `NullPointerException`:

~~~java
Integer value = null;
// int number = value; // NullPointerException at runtime
~~~

If input data may be missing, check for null before unboxing or keep the reference type until validation is complete.

## 6. Type conversions and numeric promotion

### 6.1. Widening primitive conversion

Widening converts to a numeric type with a broader representation range according to Java's rules, usually without requiring an explicit cast:

~~~java
byte small = 12;
int number = small;
long large = number;
double measurement = large;
~~~

However, widening does not always preserve every value exactly. For example, converting `long` or `int` to `float` can lose significant bits because `float` only has 24 bits of binary precision. Converting `long` to `double` can also lose precision when the integer exceeds the range of integers exactly representable in binary64.

### 6.2. Narrowing primitive conversion

Narrowing converts to a type with a smaller representation range and usually requires an explicit cast. The result may lose data:

~~~java
int source = 130;
byte result = (byte) source;

System.out.println(result); // -126
~~~

When converting from an integer type to a smaller integer type, the high-order bits are discarded according to conversion rules. When converting from a floating-point number to an integer, the fractional part is truncated toward 0; values outside the target range are clamped to the min or max of the target type, and NaN converts to 0.

Casting only makes the conversion syntactically valid. It does not prove that the source data lies within the target range. When converting untrusted data, check bounds before casting.

### 6.3. Assigning int constants to byte, short, or char

Java allows certain direct assignments from a constant expression of type `int` to `byte`, `short`, or `char` if the constant value fits within the target type's range:

~~~java
byte portOffset = 100; // valid: constant 100 fits in byte range
char letterCode = 65;  // valid: constant 65 fits in char range

int dynamicValue = 100;
// byte another = dynamicValue; // error: int variable is not a compile-time constant
~~~

This rule does not apply generally to all `int` variables, even if the variable's actual runtime value is small. If you want to convert a variable, check its value range and cast explicitly.

### 6.4. Numeric promotion in expressions

Before performing many arithmetic operations, Java applies numeric promotion. In particular, `byte`, `short`, and `char` operands are typically promoted to `int`:

~~~java
byte first = 10;
byte second = 20;

// byte total = first + second; // error: addition result has type int
int total = first + second;
byte narrowed = (byte) (first + second);
~~~

If one operand is `long`, `float`, or `double`, the result type is determined according to the corresponding promotion rules. This explains why the type of an expression result is sometimes wider than the types of the participating variables.

### 6.5. Integer division and floating-point division

When both operands of division are integers, the result is integer division and the fractional remainder is discarded:

~~~java
int whole = 5 / 2;       // 2
double decimal = 5 / 2.0; // 2.5
double stillWhole = 5 / 2; // int division first, result 2.0
~~~

If a fractional result is needed, at least one operand must be converted to a floating-point type before the division. Merely assigning the result to a `double` variable does not change the type of division that was performed.

## 7. Representation limits and integer overflow

### 7.1. Integer overflow

Java's integer operations do not automatically throw an exception when the result exceeds the range of `int` or `long`. The result keeps the bits fitting the width of the type, producing wrap-around behavior:

~~~java
int max = Integer.MAX_VALUE;
int overflow = max + 1;

System.out.println(overflow); // -2147483648
~~~

This can cause subtle bugs in counters, buffer size calculations, time calculations, or permission checks. Do not assume integer addition, subtraction, or multiplication will automatically report overflow.

If you want to detect overflow, use checking methods such as `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact`:

~~~java
int safe = Math.addExact(100, 200);

// Throws ArithmeticException if the result cannot be represented as int
int checked = Math.addExact(Integer.MAX_VALUE, 1);
~~~

When an integer range larger than 64 bits is needed, use `BigInteger`. It is a reference class supporting arbitrary-precision integers, not a primitive type.

### 7.2. Limits of floating-point numbers

Floating-point numbers have two distinct kinds of limits:

1. **Magnitude limits:** the largest finite value and smallest nonzero value the format can represent.
2. **Precision limits:** the number of significant digits that can be retained when representing values and performing operations.

A number can lie within the magnitude range and still not be exactly representable. `float` represents every consecutive integer up to 2²⁴ exactly; beyond that mark, the gap between consecutive representable values increases to 2. Similarly, `double` represents every consecutive integer up to 2⁵³ exactly; past that mark, the gap between consecutive representable values is greater than 1.

Therefore, do not use `float` or `double` to store identifiers, large counts, or integers requiring exact precision. Use `int`/`long` if within range; use `BigInteger` if exceeding the 64-bit range.

## 8. Choosing data types by requirements

| Data | Commonly suitable type | What to check |
|---|---|---|
| Quantities, indices, loops | `int` | Could it exceed `Integer.MAX_VALUE`? |
| Timestamps or large counters | `long` | Time unit and overflow risk |
| Small values in binary formats | `byte` or `short` | Value range, signed/unsigned, and protocol rules |
| A single UTF-16 code unit | `char` | Do we need to handle code points outside the BMP? |
| General approximate calculations | `double` | Rounding errors and value range |
| Large-volume data needing memory savings | `float` | Is binary32 precision acceptable? |
| True/false state | `boolean` | Do not substitute 0/1 |
| Arbitrarily large integers | `BigInteger` | Memory cost and operation performance |
| Decimal numbers needing rounding rules | `BigDecimal` | Scale, rounding mode, and construction from string |

Some practical guidelines:

- Prefer `int` for ordinary integers; use `long` when the data range or API requires it.
- Use `double` as the default for general-purpose floating-point calculations, unless there is a clear reason to use `float`.
- For currency, consider `BigDecimal` or integers in the smallest unit; define rounding rules clearly.
- For Unicode text, distinguish code units, code points, and grapheme clusters. `char` only represents one UTF-16 code unit.
- For data from networks, files, or databases, verify value ranges and signed/unsigned rules before converting types.

## 9. Comprehensive example

The following example illustrates default literal types, numeric promotion, overflow checks, and using limit constants:

~~~java
public class PrimitiveLimits {
    public static void main(String[] args) {
        int count = 42;                  // int literal
        long totalBytes = 5_000_000_000L; // long literal
        float ratio = 0.75f;             // float literal
        double average = 12.5;           // double literal
        char grade = 'A';                // char literal
        boolean available = true;        // boolean literal

        byte left = 10;
        byte right = 20;
        int sum = left + right;           // byte is promoted to int

        System.out.println(count);
        System.out.println(totalBytes);
        System.out.println(ratio);
        System.out.println(average);
        System.out.println((int) grade);  // 65
        System.out.println(available);
        System.out.println(sum);

        try {
            int next = Math.addExact(Integer.MAX_VALUE, 1);
            System.out.println(next);
        } catch (ArithmeticException ex) {
            System.out.println("Integer overflow detected");
        }
    }
}
~~~

When testing boundary examples, you can use constants from the wrapper classes instead of typing large numbers manually:

~~~java
System.out.println(Byte.MIN_VALUE);
System.out.println(Byte.MAX_VALUE);
System.out.println(Integer.MIN_VALUE);
System.out.println(Integer.MAX_VALUE);
System.out.println(Long.MIN_VALUE);
System.out.println(Long.MAX_VALUE);
System.out.println(Float.MAX_VALUE);
System.out.println(Double.MAX_VALUE);
~~~

These constants keep source code readable and reduce mistakes when entering limits by hand.

## 10. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `char` is always a complete Unicode character | `char` is a UTF-16 code unit; supplementary code points require two code units |
| `float` holds every number up to 7 decimal digits exactly | 6–7 digits is only approximate precision; many decimal fractions cannot be represented exactly |
| `Double.MIN_VALUE` is the smallest negative number | It is the smallest positive nonzero number of type `double` |
| `int` overflow throws an exception | Regular integer operations do not automatically detect overflow |
| Assigning the result to `double` turns integer division into floating-point division | The division type is determined by the operands before assignment |
| `byte` + `byte` returns `byte` | Numeric promotion causes the result to normally have type `int` |
| The literal `3.14` is a `float` | Floating-point literals default to `double`; use `3.14f` for `float` |
| `null` can be assigned to any type | `null` is only for reference types |
| Primitives can be used directly as generic type arguments | Java generics use reference types; wrappers like `Integer` or `Long` are needed |

## 11. Self-check questions

1. Why does `char` have a range from 0 to 65,535 yet cannot represent every Unicode code point in a single `char` variable?
2. Why does `double result = 5 / 2;` produce 2.0 instead of 2.5?
3. What is the type of the expression `byteA + byteB` and why?
4. What value does `Float.MIN_VALUE` represent?
5. When should `Math.addExact` be used instead of the `+` operator?
6. Why can `0.1 + 0.2 == 0.3` return `false` with type `double`?
7. How do the literals `42` and `42L` differ in type?
8. When should `BigInteger` or `BigDecimal` be used instead of primitives?

## 12. References

- [Java Language Specification, Java SE 27 — Chapter 3: Lexical Structure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html): literal syntax for integers, floating-point numbers, characters, and booleans.
- [Java Language Specification, Java SE 27 — Chapter 4: Types, Values, and Variables](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html): primitive types, value ranges, floating-point numbers, and default values.
- [Java Language Specification, Java SE 27 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html): widening, narrowing, assignment conversion, and numeric promotion.
- [Java SE 27 API — Integer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Integer.html): `int` limits, unsigned helper methods, and integer checking operations.
- [Java SE 27 API — Float](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Float.html) and [Double](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html): constants and methods for checking IEEE 754 values.
- [Java SE 27 API — BigInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html) and [BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): arbitrary-precision integers and decimal numbers.
