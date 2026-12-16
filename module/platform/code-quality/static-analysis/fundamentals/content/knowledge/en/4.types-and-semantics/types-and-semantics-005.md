# Type Conversions, Boxing, Unboxing, and Their Impact on Results

> **Learning Context:** This lesson belongs to the **Types and Semantics** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. To understand how a static analysis tool reads Java source code and bytecode, reasons about data flow, detects bugs, and evaluates warnings, you must first understand the language's **type conversion rules**. Even a single cast or implicit unboxing can alter a value, a comparison result, the method invoked, or which exception is thrown.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish primitive conversions, reference conversions, **boxing**, and **unboxing** in Java.
2. Predict the outcomes of **widening**, **narrowing**, **numeric promotion**, and operations before versus after casting.
3. Identify cases of **precision loss**, **overflow**, **fractional truncation**, `NullPointerException`, and `ClassCastException` caused by type conversions.
4. Explain why `==` on wrappers differs from `equals`, and why autoboxing does not guarantee two references point to the same object.
5. Read, verify, and resolve static analysis warnings related to type conversions, `null` values, and arithmetic operations in Java projects.

## 1. Data Types Determine Expression Meaning

An expression has not only a **value** but also a **type**; the type determines which operations are allowed, which conversions occur, and how the final result is represented. Java is statically typed: most type constraints are checked by the compiler, yet certain conversions still carry runtime risks.

Java has two primary groups:

| Group | Examples | Characteristics |
| --- | --- | --- |
| **Primitive** | `byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean` | Stores primitive values directly; cannot be `null` |
| **Reference** | `String`, `Integer`, `Long`, `Double`, `Boolean`, arrays, interfaces, classes, records | Expressions hold references to objects or `null`; have object identity |

The wrapper `Integer` is an **object holding an `int` value**, not an alternate spelling of `int`. The two types can convert via boxing/unboxing, yet they do not share the same semantics regarding `null`, object identity, or comparison.

Throughout this lesson, distinguish:

- **Implicit conversion:** applied by the compiler when language rules permit, such as `int` to `long` or `int` to `Integer`.
- **Explicit cast:** requested by the programmer with `(TargetType) expression`. A cast does not mean the conversion is safe or preserves the value.
- **Runtime checks:** some risks surface only when executing an expression: unboxing `null` or casting a reference to an incompatible object type.
- **Evaluate then assign:** the receiving variable's type **does not retroactively change** the types or operations performed inside the expression.

## 2. Map of Type Conversions

| Kind | Example | Critical check |
| --- | --- | --- |
| **Widening primitive** | `int n = 7; long x = n;` | Usually implicit; floating-point targets can lose precision |
| **Narrowing primitive** | `int n = 130; byte b = (byte) n;` | Usually requires a cast; can change the value |
| **Boxing** | `Integer boxed = 7;` | Creates or obtains a wrapper object holding a primitive value |
| **Unboxing** | `Integer boxed = 7; int n = boxed;` | Extracts the primitive value; throws `NullPointerException` if wrapper is `null` |
| **Widening reference** | `Integer x = 7; Number n = x;` | Views the reference under a supertype; does not alter the object |
| **Narrowing reference** | `Number n = Integer.valueOf(7); Integer x = (Integer) n;` | Checks actual object class at runtime; can throw `ClassCastException` |
| **Widening + boxing/unboxing via calls/assignment** | `Integer x = 7; long y = x;` | Unboxes to `int`, then widens to `long`; still carries `null` risk |

Not every combination of conversions is valid. For instance, `int` to `Long` is **not** a direct boxing conversion: boxing `int` produces `Integer`. To obtain a `Long` wrapper, first convert the value to `long`, then box:

```java
int count = 7;
Long boxedLong = (long) count; // int -> long -> Long
// Long wrong = count;        // Compilation error: cannot box int directly to Long
```

To predict an expression, ask **which conversions the compiler actually inserts, and in what order**.

## 3. Widening Primitive: Wider Types Do Not Always Preserve Precision

**Widening numeric conversion** moves from a numeric type to one the language considers wider. Typical chains:

```text
byte  -> short -> int -> long -> float -> double
char  -> int   -> long -> float -> double
```

This diagram shows common paths rather than all relationships. For instance, `short` can also widen directly to `float` or `double`; `char` does not widen to `short` because their value ranges differ. `boolean` has no numeric conversions.

### When Is the Value Preserved?

- `byte` → `short`/`int`/`long`; `short` → `int`/`long`; `int` → `long`: preserves the exact **integer value**.
- `char` → `int`/`long`: preserves the unsigned UTF-16 code unit from 0 to 65535. `char` represents one **code unit**, not every full Unicode character.
- Some paths to `float`/`double` may round because significant digits are finite; **widening does not mean lossless conversion**.

Example:

```java
int original = 16_777_217;
float rounded = original;
int recovered = (int) rounded;

System.out.println(rounded);  // 1.6777216E7 (16_777_216)
System.out.println(recovered); // 16777216
System.out.println(recovered == original); // false
```

`float` has roughly 24 bits of significand precision, so it cannot represent **every** large integer accurately. Similarly, `double` cannot represent every `long` exactly:

```java
long id = 9_007_199_254_740_993L; // 2^53 + 1
double asDouble = id;              // Rounded to 2^53
long back = (long) asDouble;

System.out.println(back == id);    // false
```

A static analysis tool may warn when code uses a conversion that risks precision loss, especially with monetary amounts, large IDs, or values involved in comparisons. However, the tool needs to know **actual value ranges**: converting an `int` guaranteed to be in 0..100 to `float` is exact.

## 4. Narrowing Primitive: Casting Can Alter Data

**Narrowing numeric conversion** targets a type with a smaller range or representational capacity. It usually requires an explicit cast because the compiler cannot assume the value is always safe.

### 4.1. Narrowing Integers

```java
int raw = 130;
byte stored = (byte) raw;

System.out.println(stored); // -126
```

`byte` is an 8-bit signed integer with range `-128..127`. Java's narrowing rule retains the appropriate low-order bits; when interpreted as signed, `130` becomes `-126`. **Casting does not throw a runtime error simply because a number falls outside the target range.**

Examples:

| Expression | Result | Reason |
| --- | --- | --- |
| `(byte) 127` | `127` | Within `byte` range |
| `(byte) 128` | `-128` | Overflows `byte` range |
| `(byte) 255` | `-1` | All low-order bits are 1 |
| `(short) 65_535` | `-1` | Bit interpretation in signed `short` |
| `(char) -1` | UTF-16 code `65535` | `char` is unsigned, 16-bit |

### 4.2. Floating-Point to Integer

```java
double price = 19.99;
int roundedDown = (int) price;

System.out.println(roundedDown); // 19
```

For finite values within the target range, converting to an integer **truncates toward zero**, rather than rounding to nearest. Thus `(int) -3.9` yields `-3`. If you need a specific rounding rule, pick an explicit API and policy such as `Math.round` (still accounting for range/precision).

Special cases are also defined by Java:

```java
int fromNaN = (int) Double.NaN;
int fromPositiveInfinity = (int) Double.POSITIVE_INFINITY;
int fromNegativeInfinity = (int) Double.NEGATIVE_INFINITY;

System.out.println(fromNaN);              // 0
System.out.println(fromPositiveInfinity); // 2147483647
System.out.println(fromNegativeInfinity); // -2147483648
```

When casting `float`/`double` to `int`/`long`, out-of-range values clamp to the bounds of the target type per Java rules; `NaN` becomes 0. Never assume out-of-range casts throw an exception.

### 4.3. Compile-Time Constant Exception

Java allows certain **constant expressions of type `int`** to be assigned directly to `byte`, `short`, or `char` when their values fit within the target range:

```java
byte max = 127;  // Valid: int constant within byte range
// byte bad = 128; // Compilation error: outside byte range

int input = 127;
// byte n = input; // Compilation error: input is an int variable
byte n = (byte) input; // Explicit cast
```

Assigning `127` on the previous line **does not turn** a normal `int` variable into a constant expression under Java rules. This exception applies per language rules for constant expressions, not by guessing that a variable "looks small right now."

## 5. Numeric Promotion and Order of Operations

A common source of bugs is an **intermediate result** having a different type from the target variable.

### 5.1. Arithmetic on `byte`/`short` Usually Becomes `int`

```java
byte a = 100;
byte b = 20;

// byte sum = a + b; // Compilation error: a + b has type int
int sum = a + b;      // 120
```

In many binary arithmetic operations, Java applies *binary numeric promotion*. `byte`, `short`, and `char` are normally promoted to `int` before addition, subtraction, multiplication, division, or numeric comparison.

**Compound assignment** has a special rule: `x += y` is equivalent in value to `x = (T) (x + y)` (where `T` is the type of `x`), except the left-hand side expression is evaluated only once. Compound assignment can therefore **silently narrow the result**:

```java
byte counter = 127;
counter += 1;

System.out.println(counter); // -128
```

This is syntactically valid yet may be a business logic bug. Static analysis tools must understand the semantics of `+=` to detect overflow risks.

### 5.2. Assigning to `long` Does Not Save an Overflowed `int` Multiplication

```java
int unitPrice = 50_000;
int quantity = 50_000;

long wrong = unitPrice * quantity;
long correct = (long) unitPrice * quantity;

System.out.println(wrong);   // -1794967296
System.out.println(correct); // 2500000000
```

In `unitPrice * quantity`, both operands are `int`, so multiplication **runs in `int` and can overflow** before the overflowed result is converted to `long`. Casting **one operand** to `long` before multiplying promotes the other operand to `long` and computes in `long`.

```text
Wrong:   int * int  -> overflowed int result -> assigned to long
Right:   long * int -> long multiplication   -> assigned to long
```

Remember `long` also has limits. When you want to detect overflow instead of silently wrapping around, use `Math.addExact` or `Math.multiplyExact`:

```java
int price = 50_000;
int count = 50_000;

try {
    int total = Math.multiplyExact(price, count);
    System.out.println(total);
} catch (ArithmeticException overflow) {
    System.out.println("Exceeded int range");
}
```

If the business domain allows exceeding `long`, consider `BigInteger`; for monetary amounts with decimals, consider `BigDecimal` with an explicit rounding policy.

### 5.3. Casting After an Operation Does Not Change the Prior Operation

```java
int a = 5;
int b = 2;

double wrong = (double) (a / b);
double correct = (double) a / b;

System.out.println(wrong);   // 2.0
System.out.println(correct); // 2.5
```

On the first line, `a / b` already performed **integer division** yielding `2`; casting the result to `double` only gives `2.0`. On the second line, casting `a` before dividing performs floating-point division.

Even without overflow, `double` can exhibit binary representation error:

```java
double sum = 0.1 + 0.2;
System.out.println(sum == 0.3); // false
```

When comparing floating-point numbers, account for tolerance and purpose; for currency, use appropriate types/units and rounding rules. `double` is not an exact decimal representation.

## 6. Boxing and Unboxing: Converting Between Primitives and Wrappers

**Boxing** converts a primitive value to its corresponding wrapper; **unboxing** extracts the primitive value from a wrapper.

| Primitive | Wrapper |
| --- | --- |
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

```java
int age = 21;
Integer boxed = age; // Autoboxing: int -> Integer
int restored = boxed; // Unboxing: Integer -> int
```

Writing `Integer boxed = age` in Java does not mean a brand-new wrapper object must always be allocated: Java can reuse appropriate wrapper instances. For that exact reason, never rely on object identity to test value equality.

### 6.1. Unboxing `null` Is a Runtime Error

```java
Integer maybeCount = null;
// The next line compiles cleanly but throws NullPointerException:
int count = maybeCount;
```

Sites that trigger unboxing **do not necessarily show an explicit cast**:

```java
static int next(Integer count) {
    return count + 1; // Unboxes count before adding
}

static boolean isPositive(Integer number) {
    return number > 0; // Unboxes number before numeric comparison
}

static boolean isEnabled(Boolean enabled) {
    return enabled; // Unboxes Boolean before returning boolean
}
```

With a `null` argument, each example above can throw `NullPointerException`. Static analysis must examine **operator types**, not merely scan for `(int)` or `.intValue()` syntax.

By contrast, comparing a reference to `null` does not trigger unboxing:

```java
Integer value = null;
System.out.println(value == null); // true, does not throw exception

// System.out.println(value == 0); // Unboxes value: NullPointerException
```

### 6.2. Risks at Wrapper-Returning APIs

A common example is `Map.get`: when a key does not exist, the result can be `null`.

```java
import java.util.Map;

static int readQuantity(Map<String, Integer> quantities, String sku) {
    return quantities.get(sku); // Auto-unboxing can throw NPE
}
```

If business logic accepts a default of 0, check explicitly:

```java
static int readQuantity(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    return value == null ? 0 : value;
}
```

Note that `map.getOrDefault(sku, 0)` only substitutes the default when **there is no mapping**; for `Map` implementations that permit keys explicitly mapped to `null`, the method can still return `null`, causing an error if unboxed. Choose handling based on the actual `Map` contract.

### 6.3. Conditional Operators Can Insert Unboxing

```java
static int choose(boolean ready, Integer fallback) {
    return ready ? 1 : fallback;
}
```

The two branches have types `int` and `Integer`; under numeric conditional expression typing rules, `fallback` can be unboxed when that branch is selected. If `ready == false` and `fallback == null`, the method throws `NullPointerException`.

A warning need not appear on the line declaring the wrapper: it may appear **where the wrapper is used as a primitive** after flowing through multiple methods.

## 7. Comparing Wrappers: `==` Does Not Always Compare Values

For **two references**, `==` asks whether they point to the same object; `equals` is normally implemented by wrappers to compare values for the **same wrapper type**.

```java
Integer first = 1_000;
Integer second = 1_000;

System.out.println(first.equals(second)); // true
System.out.println(first == second);       // Do not rely on the result
```

`Integer` is guaranteed by Java to reuse the same boxed object for constant values within a certain range, including `-128..127`. Implementations may cache wider ranges, so `==` between two `Integer` objects outside the guaranteed range **is not a value-comparison contract**:

```java
Integer smallA = 100;
Integer smallB = 100;
System.out.println(smallA == smallB); // true per boxing guarantee for this value

Integer largeA = 1_000;
Integer largeB = 1_000;
System.out.println(largeA.equals(largeB)); // true
```

When one operand is primitive, Java can **unbox** the wrapper to perform a numeric comparison:

```java
Integer wrapped = 1_000;

System.out.println(wrapped == 1_000); // true: numeric comparison after unboxing
```

This simultaneously creates a `NullPointerException` risk if `wrapped` is `null`.

### Safe and Meaningful Comparisons

- For two nullable `Integer`s, use `Objects.equals(a, b)` to check value equality without dereferencing `null`.
- For wrappers guaranteed non-`null`, `a.equals(b)` checks value per the wrapper's contract.
- For two primitives of the same or compatibly promoted types, `==` compares numeric values after promotion.
- Never assume `Integer.valueOf(5).equals(Long.valueOf(5))` is `true`: the two wrappers are **different types** and `equals` returns `false` even though their displayed numeric values match.

```java
import java.util.Objects;

Integer a = null;
Integer b = null;

System.out.println(Objects.equals(a, b)); // true
System.out.println(Integer.valueOf(5).equals(Long.valueOf(5))); // false
```

Note: `Objects.equals(null, null)` returns `true`; if business rules forbid treating two absent values as "equal," add conditions matching the contract.

## 8. Reference Casts Are Completely Different from Numeric Value Conversions

A **reference cast** checks/reinterprets the **runtime class of an object**; it does not convert one wrapper's numeric content into another numeric wrapper type.

```java
Number number = Integer.valueOf(7);

Integer ok = (Integer) number; // Valid because actual object is Integer

// Compiles, but fails at runtime:
Long wrong = (Long) number; // ClassCastException
```

If you genuinely need a `long` value, use the appropriate numeric API:

```java
Number number = Integer.valueOf(7);
long primitiveLong = number.longValue();
Long boxedLong = primitiveLong;

System.out.println(boxedLong); // 7
```

`number.longValue()` means **converting the numeric value** as defined by `Number`. Conversely, `(Long) number` requires the object to **already be** a `Long`. When the runtime class is uncertain, check beforehand:

```java
static long parseKnownNumber(Number value) {
    if (value == null) {
        throw new IllegalArgumentException("Missing value");
    }
    if (value instanceof Integer integer) {
        return integer.longValue();
    }
    if (value instanceof Long longValue) {
        return longValue;
    }
    throw new IllegalArgumentException("Unsupported Number type");
}
```

The `instanceof` pattern-variable syntax in the example requires Java versions supporting pattern matching (standard since Java 16). In real code, supported types and exception handling must fit business requirements.

**Why does static analysis care?** A narrowing cast can be completely valid at compile time yet throw `ClassCastException` at runtime. Tools can infer which object classes may reach a cast site or warn about suspicious casts.

## 9. Conversions Also Affect Overload Selection

The compiler chooses among overloads using call-applicability rules, including primitive widening and boxing. In certain cases, **primitive widening takes precedence over boxing** when an applicable method exists in an earlier phase.

```java
static void printType(long value) {
    System.out.println("long");
}

static void printType(Integer value) {
    System.out.println("Integer");
}

public static void main(String[] args) {
    printType(5); // Prints "long": widening int -> long takes precedence
}
```

Do not assume that because `Integer` "matches" `int` via autoboxing, it must win. Overload resolution follows JLS rules; changing argument types, adding overloads, or adding casts can **change which method is selected**, thereby changing program behavior.

For static analysis, you must determine the **actual method signature invoked** before tracing interprocedural data flow. Pay special attention to heavily overloaded APIs and calls with `null` that may create ambiguity across unrelated reference types.

## 10. Synthesis Scenario: Calculating Amount in Cents

A service receives quantity as an `Integer` (because data may be absent) and unit price in cents as an `int`, and wants to return a `long` total.

Risky version:

```java
static long totalCents(Integer quantity, int unitPriceCents) {
    return quantity * unitPriceCents;
}
```

There are **two independent risks**:

1. `quantity == null`: the `*` operator requires an `int`, so Java unboxes `quantity` and throws `NullPointerException`.
2. If `quantity` is present, multiplication between **two `int`s** happens in the `int` domain. The value can overflow **before** being assigned to `long`.

For example, with `quantity = 3_000` and `unitPriceCents = 1_000_000`, the true product is `3_000_000_000`, exceeding `Integer.MAX_VALUE`. Even though the method returns `long`, the first version produces a wrong result due to `int` multiplication overflow.

Contract-clarifying version:

```java
static long totalCents(Integer quantity, int unitPriceCents) {
    if (quantity == null) {
        throw new IllegalArgumentException("Missing quantity");
    }
    if (quantity < 0 || unitPriceCents < 0) {
        throw new IllegalArgumentException("Values must be non-negative");
    }
    return Math.multiplyExact(quantity.longValue(), (long) unitPriceCents);
}
```

Explanation:

- Check `null` before `quantity < 0`, because that comparison also requires unboxing.
- The non-negative rule is an example of a **business contract**, not a universal Java requirement.
- `quantity.longValue()` retrieves the `int` value as `long`; the other operand is also converted to `long` before multiplying.
- `Math.multiplyExact(long, long)` signals the intent to check `long` overflow and throw `ArithmeticException` if the target range is exceeded. For two non-negative `int`s in this example, the maximum product still fits in `long`, yet the API makes the overflow-control policy explicit should input domains change.

### Analyzer Reasoning Path

```mermaid
flowchart TD
    A["quantity: Integer; unitPriceCents: int"] --> B{"quantity == null?"}
    B -->|"Yes"| C["IllegalArgumentException per contract"]
    B -->|"No"| D{"quantity and unit price non-negative?"}
    D -->|"No"| E["IllegalArgumentException"]
    D -->|"Yes"| F["Unbox quantity, convert both to long"]
    F --> G["Math.multiplyExact(long, long)"]
    G --> H["long result or ArithmeticException on overflow"]
```

A useful static analysis report must pinpoint **each value's type, feasible conditions, and conversion points**. Never inspect only the `long` return signature and conclude the multiplication is safe.

## 11. Reading Type-Conversion Warnings Using Evidence

Different tools use different rule IDs. The examples below are illustrative only:

| Hypothetical warning | Verification question | Common resolution |
| --- | --- | --- |
| `POSSIBLE_NULL_UNBOXING` | Can the wrapper be `null` on a path to the operation? | Check `null`, apply an intentional default, or adjust contract |
| `LOSSY_NUMERIC_CONVERSION` | Can the source range exceed target precision/range? | Keep a sufficiently wide type; check range; handle rounding |
| `INTEGER_OVERFLOW` | In which type does the calculation execute; can it overflow before assignment? | Widen before operating or use `Exact` math |
| `REFERENCE_CAST_MAY_FAIL` | Might the runtime object not belong to the target type? | Check `instanceof`, fix type design, or avoid casting |
| `BOXED_VALUE_IDENTITY_COMPARISON` | Does `==` compare two wrapper references? | Use `equals` or `Objects.equals` per contract |
| `SUSPICIOUS_COMPOUND_ASSIGNMENT` | Does `+=` hide narrowing and lose data? | Change variable type or convert explicitly with checks |

When a warning appears, follow this order:

1. **Identify types at each operand:** `int` or `Integer`? `long` or `Long`? This is the most important step.
2. **Write down implicit conversions:** boxing, unboxing, numeric promotion, widening, narrowing, or reference cast?
3. **Determine evaluation order:** which operation happens before assignment? Is there an intermediate operation in a narrower type than the destination?
4. **Check value ranges and nullability:** can inputs be absent, out of range, or hold `NaN`/infinity?
5. **Construct a concrete counterexample:** e.g., `(byte)130`, `null` used in `+`, `50_000 * 50_000`.
6. **Fix semantically:** guard conditions, convert types **before** operations, round by policy, or use the right comparison API.
7. **Re-run checks:** IDE/build/CI must confirm the warning is resolved. For runnable bugs, add a small test to protect the contract.

### False Positives and Inference Limits

Consider:

```java
static int safeUnbox(Integer count) {
    if (count == null) {
        return 0;
    }
    return count + 1;
}
```

A branch-aware analyzer can confirm `count` is non-`null` before adding. A simpler tool might still warn about unboxing because it inspects only the `Integer` type without tracking the guard. In that case, the null-unboxing warning can be a **false positive**, provided no other write or side effect alters the checked condition.

Likewise, a narrowing warning does not necessarily prove data loss:

```java
static byte checkedByte(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException("Outside byte range");
    }
    return (byte) value; // No value loss on the remaining path
}
```

A tool without *range analysis* might still warn about casting `int` → `byte`. You must distinguish **a conversion that is potentially lossy in general** from **a specific path proven to stay within bounds**. Suppress only after verifying assumptions and scope.

## 12. Summary Table of Common Pitfalls

| Code / symptom | Why is it dangerous? | Principle to remember |
| --- | --- | --- |
| `long total = intA * intB;` | `int` multiplication can overflow before widening | Widen operands before multiplying |
| `byte value = (byte) 130;` | Narrowing keeps low bits; value becomes `-126` | Cast is not a range check |
| `double d = veryLargeLong;` | `double` can round large integers | Wider range does not guarantee exactness |
| `(int) 9.9` | Loses fractional part | Cast truncates toward 0, does not round |
| `Integer x = null; int y = x;` | Unboxing throws `NullPointerException` | Wrappers can be `null` |
| `Integer a = 1000, b = 1000; a == b` | Compares reference identity | Compare values with `equals`/`Objects.equals` |
| `Number n = Integer.valueOf(7); (Long) n` | Runtime object is not a `Long` | Reference cast does not convert wrapper types |
| `byte b = 127; b += 1;` | Compound assignment hides narrowing | Check operation type and storage type |
| `(double)(intA / intB)` | Integer division already happened before cast | Cast an operand before dividing |

## 13. Self-Check Exercises

**Exercise 1 — Predict Values.** Without running the program, predict the output and explain types at each step:

```java
int x = 130;
byte b = (byte) x;
int p = 5;
int q = 2;

System.out.println(b);
System.out.println((double) (p / q));
System.out.println((double) p / q);
```

**Exercise 2 — Two Bugs in One Expression.** In what two ways can `static long amount(Integer qty, int cents) { return qty * cents; }` fail? Give one concrete input illustrating each and fix the method.

**Exercise 3 — Wrappers and Comparisons.** Evaluate three expressions:

```java
Integer a = 100;
Integer b = 100;
Integer c = null;

System.out.println(a == b);
System.out.println(a.equals(b));
// System.out.println(c == 0); // What happens if uncommented?
```

**Exercise 4 — Reference Casting.** Why does `Number n = Integer.valueOf(7); Long x = (Long) n;` compile yet fail at runtime? Write how to obtain the value as a `long`.

**Exercise 5 — Evaluating a Warning.** `checkedByte` in section 11 casts `int` → `byte`. Can we assert it loses data? What evidence is needed to confirm or dismiss the warning?

### Suggested Answers

- **Exercise 1:** `-126`, `2.0`, `2.5`. `byte` retains low bits interpreted as signed; `p/q` performs integer division before casting; casting `p` before dividing switches division to floating point.
- **Exercise 2:** `qty == null` causes `NullPointerException` via unboxing; large quantity with large unit price overflows `int` before assigning to `long`. For example, `qty = 3_000`, `cents = 1_000_000`. Check `null`, enforce valid ranges, and convert to `long` **before** multiplying.
- **Exercise 3:** `a == b` is `true` due to constant boxing guarantee within `-128..127`; `a.equals(b)` is `true` because types and values match; `c == 0` requires unboxing `null`, throwing `NullPointerException`.
- **Exercise 4:** `n` points to an `Integer`, not a `Long`; the reference cast throws `ClassCastException`. Use `long value = n.longValue();` if `n` is non-`null` and the `Number` supports the desired conversion.
- **Exercise 5:** No; after both boundary checks, all remaining values lie within the `byte` range. Check path invariants, whether the value can mutate between check and cast, and rule limitations.

## 14. Core Knowledge

- **Expression type governs the outcome:** operations can overflow or perform integer division before assigning to a wider type.
- **Widening is not always exact**, especially when converting large integers to `float`/`double`.
- **Narrowing requires evaluating range and rounding/truncation rules:** casting does not protect against data loss.
- **Boxing and unboxing carry object semantics:** wrappers can be `null`; unboxing can introduce hidden exceptions in arithmetic, conditionals, or method calls.
- **Comparing wrappers with `==`** may test identity rather than value; use appropriate comparison APIs.
- **Reference casting differs from numeric value conversion:** casting does not turn an `Integer` into a `Long`.
- In Java static analysis, track **types, value ranges, nullability, conversion order, and feasible paths** to separate real bugs from false positives. This understanding enables evidence-based warning triage in IDEs, builds, and CI.

**Terms:** primitive conversion, widening, narrowing, binary numeric promotion, boxing, unboxing, autoboxing, reference cast, numeric overflow, precision loss, nullability, range analysis, false positive, `NullPointerException`, `ClassCastException`.
