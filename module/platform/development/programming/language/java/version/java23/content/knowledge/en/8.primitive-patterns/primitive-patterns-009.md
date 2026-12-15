# Exhaustiveness and unconditionally exact conversions

The two concepts of **exhaustiveness** and **unconditionally exact conversion** used to be an important part of the design of Primitive Types in Patterns, instanceof, and switch. That feature allowed pattern matching to test primitive values and match only when converting to the target type loses no information.

However, Primitive Patterns was withdrawn from the development roadmap by OpenJDK Amber in November 2026. Therefore, this article explains the meaning of these two concepts so readers understand Java 23 history and avoid confusing preview code with current Java. The practical sections focus on stable mechanisms: exhaustive switches over enums and sealed types, pattern matching for reference types, and safe numeric conversion APIs.

## 1. Status of Primitive Patterns

Primitive Patterns began as a preview in Java 23. The feature was tested across multiple releases but never became a stable part of Java SE.

| Release | JEP | Status |
|---|---|---|
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview |
| Java 27 | JEP 532 | Fifth and final preview |
| November 2026 | Draft JEP 8393282 | Intended as sixth preview, subsequently withdrawn |
| Java 28 | OpenJDK Amber decision | Primitive Patterns will be removed, even when preview is enabled |

On 9/11/2026, the development team announced stopping work on Primitive Types in Patterns, instanceof, and switch. Draft JEP 8393282 was withdrawn and the feature will no longer exist in JDK 28. Thus, the fact that JDK 27 shipped a preview is not a reason to start using this feature in production code. The --enable-preview flag will also not make the feature reappear in JDK 28.

Inside Java Newscast #117 explained part of the reason: Project Valhalla is bringing value classes to Java and opening questions around user-defined numeric types. Numeric conversion rules for these new types need to be designed together with pattern matching. The development team chose to stop Primitive Patterns to avoid prematurely locking in a conversion model that might have to change.

## 2. Exhaustiveness and exactness in the preview design

In the Primitive Patterns proposal, the two concepts worked together to determine whether a switch covers its value domain and whether the ordering of case patterns is valid.

### Exhaustiveness

A switch is exhaustive when its case labels cover every value that can appear in the selector. If no branch handles a valid value, a switch could miss cases or fail to produce a result for a switch expression.

Examples of the general idea:

- For an enum, case labels list all constants.
- For a sealed hierarchy, case labels cover all permitted subclasses or subinterfaces.
- In the Primitive Patterns design, coverage was extended to primitive types, wrappers, and conversion patterns between numeric types.

That final extension is preview content. You should not infer that current Java can use primitive type patterns to switch on long, float, double, or boolean.

### Exact testing conversion

In the preview proposal, a testing conversion is considered exact if the result loses no information and throws no exception. If the conversion alters magnitude, precision, value range, or sign, the conversion is inexact.

Examples:

- An int value of 10 converted to byte remains 10, so the conversion loses no information.
- An int value of 1000 converted to byte becomes -24, losing both magnitude and sign.
- Large int values converted to float can lose low-order significant bits because float cannot represent every int value.
- A float value with a fractional part is rounded toward 0 when converted to int.

The preview JLS also described checking via a sufficiently wide intermediate type to compare the original value against the converted value. This avoids the pitfall of a naive round-trip check: a forward and reverse conversion can both lose information yet happen to yield the original value.

### Unconditionally exact conversion

The preview proposal divided unconditionally exact conversions into two groups:

| Group in preview spec | Meaning | Example |
|---|---|---|
| Type-based | Provable from the pair of types alone that every source value converts exactly | byte to int |
| Value-based | Only a specific constant expression is proven to convert exactly | Constant int 42 to byte |

For example, byte to int always preserves the value because int has a wider representation range. Conversely, int to byte is not always exact, but the constant 42 can be proven to fit within the byte range.

The preview specification used this property to check dominance between patterns in a switch. An earlier pattern can make a later pattern unreachable; the compiler needs to know which conversions always match in order to detect such cases.

**Limit to remember:** the terms exact testing conversion and unconditionally exact testing conversion here belong to the Primitive Patterns preview extension. The official Java SE 27 JLS does not include primitive widening/narrowing conversions in pattern matching testing contexts. They are not conversion-checking APIs that applications can call in stable Java.

## 3. Exhaustiveness checking mechanisms that remain stable

Modern Java already provides stable tools for writing exhaustive switches over determinable value domains.

A switch expression must be exhaustive. An enhanced switch statement using pattern labels or null labels must also be exhaustive; a traditional switch statement not using these labels retains legacy compatibility rules and is not required to list every case.

### Switch expressions with enums

A switch expression must yield a result for every case. When the selector is an enum and labels list every constant, default can be omitted. If the enum is extended and the source code is recompiled, the compiler can detect unhandled new branches.

    enum OrderStatus {
        NEW,
        PAID,
        CANCELLED
    }

    static String label(OrderStatus status) {
        return switch (status) {
            case NEW -> "New";
            case PAID -> "Paid";
            case CANCELLED -> "Cancelled";
            case null -> "Missing status";
        };
    }

The null label handles the case where the selector is null separately. Without a null label, switching on a null reference throws NullPointerException. This is a rule of reference switches, unrelated to Primitive Patterns.

When you want the compiler to help detect new enum constants, avoid adding default just to silence missing-case warnings. If the data domain may expand beyond known enum constants, default may be appropriate; choose based on the application's compatibility requirements.

### Switch expressions with sealed hierarchies

A sealed class or sealed interface restricts the direct types permitted to extend or implement it. When all permitted branches are handled, a switch expression can be exhaustive without default.

    sealed interface Payment permits CardPayment, CashPayment {}

    record CardPayment(String lastFourDigits) implements Payment {}
    record CashPayment() implements Payment {}

    static String describe(Payment payment) {
        return switch (payment) {
            case null -> "No payment";
            case CardPayment card ->
                "Card ending " + card.lastFourDigits();
            case CashPayment cash -> "Cash";
        };
    }

The compiler knows CardPayment and CashPayment are the complete set of permitted types implementing Payment in this example. If the hierarchy changes, recompile switches that depend on it. A class compiled against an old hierarchy may throw MatchException at runtime if it encounters a new branch not handled by the old bytecode.

If a permitted subtype is non-sealed, that branch can still represent all of its subclasses via a single type pattern. When a hierarchy is not closed or the selector has an open type like Object, use default to handle the remainder.

### Pattern matching for reference types

Pattern matching for instanceof has been stable since Java 16. Pattern matching for switch and record patterns have been stable since Java 21. These mechanisms remain available to classify objects by reference type.

    static String describeObject(Object value) {
        return switch (value) {
            case null -> "null";
            case String text -> "text: " + text;
            case Integer number -> "integer: " + number;
            default -> "other reference type";
        };
    }

The pattern Integer number checks whether the object is an Integer and binds that object to the variable number. It does not check whether a primitive int value can convert exactly to another primitive type.

### Switching on current primitive numeric types

Switch with primitive selectors char, byte, short, and int alongside constant labels has long existed. It can be used to classify status codes or discrete values:

    static String describeCode(int code) {
        return switch (code) {
            case 0 -> "Success";
            case 1 -> "Retry";
            case 2 -> "Rejected";
            default -> "Unknown code: " + code;
        };
    }

For numeric ranges or value-dependent conditions, use if/else or a range-checking method. Do not replace them with preview primitive type patterns.

## 4. Exact numeric conversions using stable Java APIs

Standard primitive conversion rules still apply in Java. A widening conversion does not mean every bit is always preserved. For instance, int to float and long to float/double can lose precision. Narrowing conversions can lose range, truncate fractional parts, or flip signs.

| Conversion | Behavior to note |
|---|---|
| int to long | Always preserves value |
| int to double | Always preserves value |
| int to float | Can lose precision bits for large values |
| long to float or double | Can lose precision |
| int to byte | Drops high bits; value may change sign |
| double to int | Truncates fractional part toward 0; NaN becomes 0; overly large or small values saturate to int bounds |

Because regular primitive casts do not report errors on information loss, use checked APIs when business requirements demand exact results.

### Converting long to int with Math.toIntExact

Math.toIntExact(long) returns an int if the value lies within the int range and throws ArithmeticException if it exceeds limits.

    long databaseId = 2_000_000_000L;
    int id = Math.toIntExact(databaseId);

    // Throws ArithmeticException because the value exceeds Integer.MAX_VALUE.
    int invalidId = Math.toIntExact(3_000_000_000L);

Math.addExact, subtractExact, multiplyExact, incrementExact, and decrementExact also help detect integer overflow. Regular int/long addition or multiplication can overflow without throwing an exception.

    int quantity = 50_000;
    int unitPrice = 50_000;
    int total = Math.multiplyExact(quantity, unitPrice);

If the result falls outside the int range, the multiplication above throws ArithmeticException instead of silently wrapping bits around.

### Converting BigDecimal to integers

When data originates from currency, JSON, CSV, or decimal database columns, BigDecimal provides methods checking fractional parts and target type bounds:

    BigDecimal whole = new BigDecimal("42.00");
    int count = whole.intValueExact();       // 42

    BigDecimal fraction = new BigDecimal("42.50");
    int invalidCount = fraction.intValueExact();
    // Throws ArithmeticException because a fractional part remains.

byteValueExact, shortValueExact, intValueExact, and longValueExact all throw ArithmeticException if the value cannot be represented exactly in the target type. For integers larger than long, use BigInteger and intValueExact/longValueExact when narrowing is required.

When input data is a decimal string, create BigDecimal directly from the string to preserve the exact decimal value. Avoid constructing BigDecimal from a double literal if the goal is to preserve the exact decimal number a user entered.

### Converting double to int with explicit checks

Java has no single standard method equivalent to Math.toIntExact for all double-to-int conversions. If you need to accept only finite whole numbers within the int range, check before casting:

    static int toIntExact(double value) {
        boolean negativeZero =
                Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0d);

        if (!Double.isFinite(value)
                || negativeZero
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            throw new ArithmeticException(
                    "Value is not an exact int: " + value);
        }

        return (int) value;
    }

    int accepted = toIntExact(42.0);   // 42
    int rejected = toIntExact(42.5);   // ArithmeticException

What the check enforces:

1. The value must be finite; NaN and both infinities are rejected.
2. The value must fall within Integer.MIN_VALUE to Integer.MAX_VALUE.
3. The value must be a whole number; Math.rint helps detect fractional parts.
4. The example also rejects -0.0 so the negative sign of zero is not lost. If business logic treats -0.0 and 0.0 as identical, you can omit that condition alone.

Once all conditions pass, casting to int loses none of the information the function requires preserving. If converting double to long, accept the lower bound -2^63 while excluding the upper bound 2^63 because Long.MAX_VALUE cannot be represented exactly as a double. Do not compare against (double) Long.MAX_VALUE as if it were still the largest exact integer.

## 5. Choosing handling strategies by scenario

| Scenario | Current mechanism to use |
|---|---|
| Classifying an enum and wanting to detect new constants upon recompilation | Switch expression listing every enum constant, omitting default if unnecessary |
| Classifying a closed hierarchy | Sealed types combined with exhaustive reference type pattern switch |
| Classifying String, Integer, or other objects | Stable pattern matching for instanceof or switch |
| Choosing an action by a fixed int code | Switch on int with case constants |
| Choosing an action by numeric range | if/else or a range classification function |
| Narrowing long to int | Math.toIntExact |
| Converting decimals to integral types | BigDecimal.*ValueExact |
| Detecting overflow when adding/multiplying int or long | Math.addExact, subtractExact, multiplyExact |
| Converting floating-point to integer without losing fractional part | Check finiteness, value range, and fractional part before casting |

## 6. Migrating code that experimented with Primitive Patterns

If a project previously tested JEP 455, 488, 507, 530, or 532, audit sections using primitive type patterns, primitive instanceof patterns, and long/float/double/boolean switch selectors.

1. Locate patterns with primitive types and switches using selectors unsupported in stable switch.
2. For switches on discrete int codes, switch to case constants. For range conditions, migrate to if/else or helper check functions.
3. For object classification, use stable reference type patterns.
4. For switches needing full domain coverage, use an enum or sealed hierarchy if the data domain is genuinely closed; otherwise add an intentional default.
5. For lossless requirements, use Math exact methods, BigDecimal exact methods, or range checks before casting.
6. Remove preview flags from build configurations once the project no longer uses any other preview features. If other preview features remain, evaluate and configure them separately per target JDK.
7. Recompile and retest using the target JDK. Do not treat the fact that JDK 27 runs preview code as proof the code will run on JDK 28.

## 7. Key takeaways

- Primitive Patterns was a preview feature withdrawn from the roadmap; do not use it as a foundation for new Java code.
- Exhaustiveness remains an important principle and has stable support via switch expressions, enums, sealed types, and reference patterns.
- The concepts of exact testing conversion and unconditionally exact belong to the Primitive Patterns proposal. The official Java SE 27 JLS does not include primitive conversions in stable pattern testing contexts.
- Widening conversions can lose precision; narrowing conversions can lose magnitude, sign, or fractional parts.
- When numeric preservation is required, choose explicit checking APIs such as Math.toIntExact, Math.addExact, and BigDecimal.intValueExact.
- Always verify the exact JDK version and preview status before adopting a language proposal in production.

## References

1. [OpenJDK / Inside Java — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — decision halting development and removing from JDK 28.
2. [OpenJDK Amber — Primitive Patterns withdrawal announcement](https://mail.openjdk.org/archives/list/amber-spec-experts%40openjdk.org/message/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — preview history and draft JEP 8393282.
3. [Inside Java Newscast #117 — Numeric Conversion and Primitive Patterns](https://inside.java/newscast/117/) — context on interaction with Project Valhalla's Value Classes.
4. [JEP 455](https://openjdk.org/jeps/455), [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532) — preview rounds of Primitive Patterns.
5. [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern switch finalized in Java 21.
6. [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — record patterns stable since Java 21.
7. [JEP 409: Sealed Classes](https://openjdk.org/jeps/409) — sealed classes stable since Java 17.
8. [JEP 361: Switch Expressions](https://openjdk.org/jeps/361) — switch expressions stable since Java 14.
9. [JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394) — pattern matching for reference types stable since Java 16.
10. [Java Language Specification 27 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html) — primitive, widening, and narrowing conversion rules in stable Java.
11. [Java Language Specification 27 — Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html) — switch blocks and exhaustiveness of enhanced switch.
12. [Oracle Java SE 27 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html) — exhaustive switch, enums, and sealed hierarchies.
13. [Oracle Java SE 27 — Math API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — exact methods for integer arithmetic.
14. [Oracle Java SE 27 — BigDecimal API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — integer conversion methods with loss-of-information checks.
