# Identifying Numeric Conversion Risks When Refactoring to `var` (Java 10+)

## 1. Objectives and Most Important Principle

Since Java 10, `var` provides **compile-time local variable type inference**. It remains a standard modern Java feature, not a legacy mechanism or "dynamic typing".

When replacing an explicit type declaration with `var`, you must check the **static type of the initializer**, because the original declared type may differ from the initializer's type due to *assignment conversion*. For numeric data, this difference affects:

1. Value ranges of `int` vs. `long` and the risk of **integer overflow**.
2. Precision of `float` vs. `double`.
3. Narrow types `byte`, `short`, `char` vs. `int`.
4. Integer division, numeric promotion, and multiplication/bit-shift operations.
5. Primitives vs. wrappers, boxing/unboxing, and method overload resolution.
6. Semantics of the conditional operator `?:` when the two branches have different numeric types.

**Key point:** the compiler determines the type of `var x = initializer;` from the **type of the `initializer` expression**, not from the deleted old type, not from the author's intent, and not from the actual runtime value.

```java
long oldValue = 7; // oldValue has type long
var newValue = 7;  // newValue has type int
var fixed = 7L;    // fixed has type long
```

All three variables start with the value 7, yet subsequent operators and method calls may treat `int` and `long` differently. Therefore, replacing `long` with `var` is not merely shortening syntax if the initializer remains an `int` literal.

## 2. Three Layers to Separate When Analyzing Bugs

For a statement such as `long total = a + b;`, distinguish:

- **Operand types:** the types of `a` and `b`.
- **Expression type:** the type of `a + b` after applying numeric promotion rules.
- **Target variable type:** `long`; Java may perform a conversion when assigning the result to the variable.

For instance:

```java
int a = 1_500_000_000;
int b = 1_500_000_000;

long result = a + b; // int overflows BEFORE widening to long
```

The addition `a + b` is performed in `int` because both operands are `int`. The result overflows to `-1294967296` before being widened to `long`. Writing `var result = a + b;` gives the target variable type `int`, yet **the overflow bug inside the expression already existed even with `long`**.

To fix it, change the **operation type before computing**:

```java
var correct = (long) a + b; // long + int -> long: 3000000000
// Or:
long alsoCorrect = (long) a + b;
```

This illustrates proper review discipline: separate "pre-existing bug in the expression" from "new consequence caused by the variable's type changing after adopting `var`".

## 3. Refactoring Table: Which Examples Change Type?

Each row in the table is an independent example, not repeated declarations in the same method.

| Before Declaration | Direct Replacement with `var` | Old Type → New Type | What to Watch Out For |
| --- | --- | --- | --- |
| `long n = 7;` | `var n = 7;` | `long` → `int` | Range of subsequent operations narrows |
| `byte n = 7;` | `var n = 7;` | `byte` → `int` | `byte` overload differs from `int` |
| `short n = 7;` | `var n = 7;` | `short` → `int` | Loss of small type info in APIs |
| `char n = 65;` | `var n = 65;` | `char` → `int` | Character display differs from numeric display |
| `float n = 1;` | `var n = 1;` | `float` → `int` | Subsequent calculations may use integer division |
| `double n = 1.5f;` | `var n = 1.5f;` | `double` → `float` | Precision and overload selection change |
| `Long n = 9L;` | `var n = 9L;` | `Long` → `long` | Loss of wrapper nullability |
| `Integer n = 9;` | `var n = 9;` | `Integer` → `int` | Boxing and overloads differ |
| `double n = 5 / 2;` | `var n = 5 / 2;` | `double` → `int` | **Division is already integer division in both cases** |
| `long n = 9L;` | `var n = 9L;` | Unchanged: `long` | Equivalent variable-type replacement |

Not every `var` is dangerous. A good refactor is one where you **know the exact inferred type** and have checked every subsequent use of that variable.

## 4. Literals: A Single Suffix Character Can Decide the Whole Type

Familiar numeric literals get their static type from syntax:

| Literal | Type |
| --- | --- |
| `1`, `1_000`, `0xFF` | `int` if the literal is valid within the required range |
| `1L`, `1l` | `long`, prefer uppercase `L` |
| `1.0`, `1.0d` | `double` |
| `1.0f`, `1.0F` | `float` |
| `'A'` | `char`, distinct from integer `65` |

```java
var integer = 1;          // int
var longValue = 1L;       // long
var real = 1.0;           // double
var floatValue = 1.0f;    // float
var letter = 'A';         // char
var capacity = 3_000_000_000L; // long
```

You cannot fix an out-of-range decimal literal merely by writing `var`:

```java
// var wrong = 3_000_000_000;  // Compile error: decimal integer literal exceeds int
var correct = 3_000_000_000L; // long
```

Similarly, `var rate = 0.5;` is `double`, not `float`. If an API truly requires `float`, use `0.5f` or an appropriate explicit type.

Note: an expression containing an `int` literal does not necessarily yield an `int` result if another operand has type `long`/`double`. Inspect the **entire expression**, not just the first literal.

## 5. Large Integer Risks: New Bugs Introduced After Changing the Variable Type

Compare:

```java
long capacity = 1_500_000_000; // long
var requested = 1_500_000_000; // int

System.out.println(capacity + capacity);   // 3000000000
System.out.println(requested + requested); // -1294967296
```

Same initial value of 1.5 billion, yet the addition happens in two different numeric ranges:

- `long + long` is evaluated in 64 bits, able to represent 3 billion.
- `int + int` is evaluated in 32 bits, exceeding `Integer.MAX_VALUE` and wrapping around.

This is a **real bug that can arise from replacing a `long` declaration with `var`** without updating the literal. Fix:

```java
var requested = 1_500_000_000L; // long from initializer
var total = requested + requested;
System.out.println(total); // 3000000000
```

Or keep an explicit `long` type if it is part of the data contract (file size, duration, total quantity, monetary amount in integer units...).

### Overflow Before Assigning to `long`: Pre-Existing Bug

```java
long stillWrong = 1_500_000_000 + 1_500_000_000;
// Value is still -1294967296: int addition already overflowed
```

Even though the target variable is `long`, there is no "re-computation" in 64 bits. Fix at the source:

```java
var correct1 = 1_500_000_000L + 1_500_000_000;
var correct2 = (long) 1_500_000_000 + 1_500_000_000;
System.out.println(correct1); // 3000000000
System.out.println(correct2); // 3000000000
```

Putting a cast outside the entire calculation is **not enough**:

```java
var tooLate = (long) (1_500_000_000 + 1_500_000_000);
// Result is long but still holds -1294967296.
```

### Multiplication Risks

```java
int units = 80_000;
int unitPrice = 40_000;

long wrong = units * unitPrice; // int * int: overflow before assigning to long
var correct = (long) units * unitPrice; // long * int
System.out.println(correct); // 3200000000
```

If values can exceed `long`, use arbitrary-precision `BigInteger` or checked arithmetic; `var` does not enlarge numeric ranges.

## 6. Integer Division Risks: Do Not Blame `var` by Mistake

```java
double oldResult = 5 / 2; // double 2.0
var newResult = 5 / 2;    // int 2
var accurate = 5.0 / 2;   // double 2.5
```

`5 / 2` is evaluated in `int`, so the result is **always 2**, after which `double oldResult` receives `2.0` via widening conversion. `var` keeps the `int` type of the initializer; it does not create integer division on its own.

Fixing the intent to compute an average:

```java
int total = 5;
int count = 2;

var average = total / (double) count;
System.out.println(average); // 2.5
```

When a quotient must be computed in floating point, at least one operand in the division must have an appropriate floating-point type. If `count` can be 0, add explicit validation per application rules; dividing a `double` by 0 can produce Infinity/NaN instead of the integer division exception.

In legacy code `double average = total / count;`, the integer division bug already existed **before adopting `var`**. Therefore, reviews should note clearly: changing the variable type may affect downstream behavior, whereas the faulty division is an expression bug that must be fixed independently.

## 7. Risks of Losing `byte`/`short`/`char`

The following declarations are valid because Java allows *narrowing* an **integer constant expression within range** in an assignment context:

```java
byte level = 7;
short index = 100;
char symbol = 65; // character 'A'
```

However:

```java
var level = 7;  // int
var index = 100; // int
var symbol = 65; // int, not char
```

Consequences: different overload resolution, methods expecting `byte`/`short`/`char` may reject `int`, and `System.out.println(symbol)` prints `65` rather than `A`.

When the narrow type carries important meaning, **keep the explicit type declaration**. Or where necessary:

```java
var small = (byte) 7; // byte
var letter = (char) 65; // char
```

However, narrowing casts can lose data on out-of-range values; do not sprinkle casts indiscriminately just to use `var`.

### Arithmetic Operations Automatically Promote `byte` to `int`

```java
byte left = 10;
byte right = 20;
var total = left + right; // int
```

This is **binary numeric promotion**. Even though both operands are `byte`, the addition expression has type `int`. You cannot assume `var` always preserves the type of the first operand.

## 8. `float`/`double` and Precision Risks

```java
double oldRate = 1.5f; // float literal is widened to double
var newRate = 1.5f;    // float
```

Although the initial value is the same here, subsequent calculations may run with different precision and rounding because `oldRate` is `double` while `newRate` is `float`.

To keep `double` with `var`, supply a `double` initializer:

```java
var rate = 1.5;  // double
var otherRate = (double) 1.5f; // double, after converting from float
```

Do not confuse **widening `float` to `double`** with restoring decimal exactness; if a literal was already rounded at `float` precision, widening to `double` does not recover lost bits.

Both `float` and `double` are binary floating-point types, so:

```java
var sum = 0.1 + 0.2; 
System.out.println(sum); // 0.30000000000000004
```

If a financial problem truly requires exact decimal arithmetic, choose `BigDecimal` and an appropriate input representation:

```java
var tenCents = new java.math.BigDecimal("0.1");
var twentyCents = new java.math.BigDecimal("0.2");
var exact = tenCents.add(twentyCents);
System.out.println(exact); // 0.3
```

`var` here merely infers `BigDecimal`; the data type and construction method determine precision, not the `var` keyword.

## 9. Boxing/Unboxing Risks: `Long` Is Not Equivalent to `long`

```java
Long oldId = 9L;           // Long: boxed wrapper
var newId = 9L;            // long: primitive
var keptWrapper = Long.valueOf(9L); // Long
```

Both start with 9, yet:

- `oldId` can be `null`; `newId` cannot.
- Wrapper instance methods can be called on `oldId` when non-null; `newId` is a primitive and has no instance methods.
- Overloads `f(long)` and `f(Long)` may be resolved differently by the compiler.
- Passing through generic/collection APIs can trigger boxing, yet that does not turn `newId`'s variable type into `Long`.

The snippet below illustrates overloading and must be placed inside a class with both `kind` methods:

```java
static String kind(long n) { return "long"; }
static String kind(Long n) { return "Long"; }

// Inside main:
Long first = 9L;
var second = 9L;
System.out.println(kind(first));  // Long
System.out.println(kind(second)); // long
```

The same distinction applies to `Integer` vs. `int`. If the initializer itself already has a wrapper type, `var` keeps the wrapper:

```java
Integer nullable = null;
var copy = nullable; // Integer, not int
```

At that declaration no unboxing happens. Only if `copy` is later used in a context requiring a primitive can unboxing `null` throw `NullPointerException`. Do not assume every `var` infers a primitive or that every `var` avoids `null` errors.

## 10. Risks with Operators and the Conditional Operator

By numeric promotion rules, an expression's result type can differ from each operand:

```java
var x = 1 + 2L;  // long
var y = 1 + 2.0; // double
var z = 5 / 2;   // int

byte small = 1;
var promoted = small + small; // int
```

With `?:`, the compiler considers both branches:

```java
boolean condition = true;
var mixed = condition ? 1 : 2L; // long
```

Even though branch `1` is chosen at runtime, `mixed` has type `long` because a numeric conditional expression's type is determined from both branches. Special rules exist for numeric conditionals with narrow types or wrappers; do not substitute a simplistic "pick the widest type" rule for the full JLS specification.

### Bit-Shift Risks

```java
long wrong = 1 << 35;  // 8, because the left operand is int
var correct = 1L << 35; // long 34359738368
```

With `int`, the shift distance `35` is masked to its lowest 5 bits (becoming 3); the shift runs in `int` and the resulting 8 is widened into `long wrong`. With `1L`, the `long` left operand makes the shift execute in 64 bits. This is another case where **operand type matters more than target variable type**.

Remember that replacing an explicit type with `var` can also affect how **subsequent expressions using the variable** are evaluated, even if the initializer itself causes no error.

## 11. Complete Java 10+ Example with Verified Output

Create file **`VarNumericDemo.java`**:

```java
public final class VarNumericDemo {
    static String kind(byte value) { return "byte"; }
    static String kind(int value) { return "int"; }
    static String kind(long value) { return "long"; }
    static String kind(Long value) { return "Long"; }
    static String kind(float value) { return "float"; }
    static String kind(double value) { return "double"; }

    public static void main(String[] args) {
        long declaredLong = 7;
        var inferredInt = 7;
        System.out.println("long vs var: " + kind(declaredLong) + " / " + kind(inferredInt));

        byte declaredByte = 7;
        var inferredAnotherInt = 7;
        System.out.println("byte vs var: " + kind(declaredByte) + " / " + kind(inferredAnotherInt));

        Long declaredBox = 9L;
        var inferredPrimitive = 9L;
        System.out.println("Long vs var: " + kind(declaredBox) + " / " + kind(inferredPrimitive));

        double declaredDouble = 1.5f;
        var inferredFloat = 1.5f;
        System.out.println("double vs var: " + kind(declaredDouble) + " / " + kind(inferredFloat));

        long wide = 1_500_000_000;
        var narrow = 1_500_000_000;
        System.out.println("wide sum=" + (wide + wide));
        System.out.println("var sum=" + (narrow + narrow));

        long tooLate = 1_500_000_000 + 1_500_000_000;
        var right = 1_500_000_000L + 1_500_000_000;
        System.out.println("late widening=" + tooLate);
        System.out.println("long arithmetic=" + right);

        double dividedDouble = 5 / 2;
        var dividedInt = 5 / 2;
        var fractional = 5.0 / 2;
        System.out.println("division=" + dividedDouble + " / " + dividedInt + " / " + fractional);

        boolean preferLong = true;
        var mixedNumber = preferLong ? 1 : 2L;
        System.out.println("conditional type=" + kind(mixedNumber));

        try {
            Math.addExact(Integer.MAX_VALUE, 1);
            System.out.println("unexpected");
        } catch (ArithmeticException overflow) {
            System.out.println("addExact=overflow");
        }
    }
}
```

Compile with a JDK supporting `--release 10` and run:

```bash
javac --release 10 VarNumericDemo.java
java VarNumericDemo
```

**Exact** stdout result:

```text
long vs var: long / int
byte vs var: byte / int
Long vs var: Long / long
double vs var: double / float
wide sum=3000000000
var sum=-1294967296
late widening=-1294967296
long arithmetic=3000000000
division=2.0 / 2 / 2.5
conditional type=long
addExact=overflow
```

Result interpretation:

1. The first four lines show that **the static type changed** when the left-hand type name was removed. The compiler selects overloads by variable type, not by identical numeric values.
2. `wide sum` and `var sum` differ because `long + long` does not overflow at 3 billion, while `int + int` overflows.
3. `late widening` proves that `int` overflow already occurs even with a `long` target variable; `long arithmetic` widens one operand before the addition.
4. `division` distinguishes `double 2.0`, `int 2`, and `double 2.5`.
5. `conditional type` confirms the numeric conditional rule between `int` and `long`.
6. `Math.addExact(int,int)` throws `ArithmeticException` on overflow instead of silently wrapping around.

The example has no third-party dependencies and uses supported Java SE APIs.

## 12. Controlling Overflow with Appropriate APIs

`var` has no built-in overflow detection. For calculations that must fail when exceeding range, use `Math.*Exact` APIs with the **appropriate operand types**:

```java
int count = Integer.MAX_VALUE;

try {
    var sum = Math.addExact(count, 1);
    System.out.println(sum);
} catch (ArithmeticException exception) {
    System.out.println("overflow");
}
```

There are also methods like `Math.subtractExact`, `Math.multiplyExact`, `Math.incrementExact`, `Math.decrementExact`, and `Math.toIntExact`. Use the `int` or `long` overload depending on the range you need to protect.

Example checking `long` overflow:

```java
long maximum = Long.MAX_VALUE;
try {
    var next = Math.addExact(maximum, 1L);
    System.out.println(next);
} catch (ArithmeticException ex) {
    System.out.println("overflow");
}
```

However, `Math.addExact(a + b, c)` can still let `a + b` overflow **before calling the method** if `a` and `b` are both `int`. You must structure the calculation so each step is checked or uses sufficiently wide operand types from the start.

If the required numeric range exceeds even `long`, use `BigInteger`:

```java
var maximum = new java.math.BigInteger("9223372036854775807");
var beyondLong = maximum.add(java.math.BigInteger.ONE);
System.out.println(beyondLong); // 9223372036854775808
```

`BigInteger` is a data-modeling choice, not an automatic consequence of writing `var`.

## 13. Review Process Before Refactoring to `var`

**Step 1: record the old type.** `long`, `double`, `byte`, and `Long` carry distinct meanings. When the old type expresses a business contract, keeping the explicit type can be the best option.

**Step 2: infer the initializer type.** Check literal suffixes `L`, `f`, casts, method return types, and numeric promotion. The compiler infers the type from the **entire expression**, not from the value in an active runtime branch.

**Step 3: compare before and after types.** Check whether primitive widening, constant narrowing, or boxing/unboxing relied on the old left-hand type. If so, `var` can alter the actual target type.

**Step 4: audit all usages of the variable.** Look for additions/multiplications, divisions, bit shifts, casts, reassignments of larger values, overloads, generic APIs, nullability, and serialization. Risks often sit in **later lines using the variable**, not on the initial declaration.

**Step 5: test boundaries.** Test near `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, `Long.MAX_VALUE`, divisions, negative numbers, 0, null wrappers, and binary floating-point values. Testing with small inputs alone is not enough to ensure a safe refactor.

**Step 6: fix deliberately, do not bulk-refactor.** If `long` is needed, use an `L` literal or a `long` operand **before computing**, or keep `long` explicitly. If `byte`/`short`/`char` or a nullable wrapper is needed, keeping the target type can be more readable than adding casts/constructors solely to use `var`.

Checklist:

- [ ] The newly inferred type matches the old type contract, or any difference has been intentionally handled.
- [ ] All critical integer operations run in a sufficiently large range **before producing a result**.
- [ ] Integer vs. floating-point division is an intentional choice.
- [ ] Primitive/wrapper types and method overloads have not changed unintentionally.
- [ ] Narrow types and character operations remain compatible with required APIs.
- [ ] Floating-point precision matches business needs; decimal money amounts use an appropriate data model.
- [ ] Boundary-value tests and behavioral tests are in place.

## 14. Common Mistakes to Avoid

### 14.1. "Same initial value means same type"

False. `long n = 7;` and `var n = 7;` both hold 7, yet have different types; subsequent additions, overloads, and value ranges can differ.

### 14.2. "Declaring `long` automatically makes an `int` addition safe"

False. `long result = a + b;` with `int` `a, b` can already overflow before assignment. Use `(long) a + b` or check each operation.

### 14.3. "Assigning to `double` turns integer division into floating-point division"

False. `double result = 5 / 2;` receives `2.0`, not `2.5`. Change an operand before dividing.

### 14.4. "Replacing `Long` with `var` does not affect APIs"

Can be false. `Long x = 1L;` declares a wrapper, while `var x = 1L;` declares primitive `long`. Nullability, overload selection, and object operations differ.

### 14.5. "`var` picks the type of the executed branch in `?:`"

False. The compiler determines the type from the whole expression; for example, `var x = true ? 1 : 2L;` is `long`.

### 14.6. "Casting after calculating eliminates overflow"

False. `(long) (a * b)` with `int` `a, b` does not rescue an already overflowed `int` result. Widen an operand **before multiplication**.

### 14.7. "Replacing explicit types with `var` always makes code more readable"

Not always. When the numeric type is part of the business contract, `long totalBytes`, `double probability`, or `Long optionalId` is often clearer than `var` when the initializer does not sufficiently convey intent.

## 15. Self-Check Questions

**1.** Do `long x = 1;` and `var x = 1;` have the same type?

**Answer:** No. The first is `long`, the second `int`. For `var` to keep `long`, use `1L`.

**2.** Why can `long total = 2_000_000_000 + 200_000_000;` be wrong?

**Answer:** Both operands are `int`, so the addition overflows `int` before converting to `long`. Use `2_000_000_000L + 200_000_000` or cast one operand before adding.

**3.** What type is `var x = 5 / 2;`? Does `double y = 5 / 2;` equal 2.5?

**Answer:** `x` is `int` with value 2. `y` is `double 2.0`; the division was integer division before widening. For 2.5, use `5.0 / 2`.

**4.** Can `byte b = 7;` be replaced with `var b = 7;` without changing type?

**Answer:** No; `var` infers `int`. Java allows narrowing a suitable integer constant to `byte` in the original declaration, but does not impose `byte` on a `var` initializer.

**5.** How does `Long id = 2L;` differ from `var id = 2L;`?

**Answer:** The first uses the `Long` wrapper and can hold `null`; the second uses primitive `long`. To keep the wrapper, you can use `var id = Long.valueOf(2L);`.

**6.** What type does `var x = true ? 1 : 2L;` have?

**Answer:** `long`, because a numeric conditional evaluates both branches, not just the selected one.

**7.** Why does `long mask = 1 << 35;` produce a different value from `var mask = 1L << 35;`?

**Answer:** An `int` left operand masks the shift distance to its lowest 5 bits, giving `1 << 35 == 8`. With `1L`, the shift runs in 64 bits, yielding `34359738368`.

**8.** Given `int` `a, b`, does `var result = (long) (a * b);` guarantee no overflow?

**Answer:** Not yet; the `int` multiplication can still overflow before the cast. Use `var result = (long) a * b;` if `long` range suffices, or check overflow per contract.

## Official Documentation Still Applicable in Modern Java

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` type inference rules introduced in Java 10.
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): how to ensure types and intent stay clear when using `var`.
- [Java Language Specification — Assignment Contexts, Section 5.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.2): widening, boxing, and constant narrowing.
- [Java Language Specification — Numeric Contexts, Section 5.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6): unary/binary numeric promotion rules.
- [Java Language Specification — Multiplicative Operators, Section 15.17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.17): multiplication and division.
- [Java Language Specification — Conditional Operator, Section 15.25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25): result type of `?:`.
- [Java SE Math API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, and integer overflow checks.