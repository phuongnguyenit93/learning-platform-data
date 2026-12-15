# Math.addExact, Math.subtractExact, and Math.multiplyExact in Java 8+

> **Parent topic:** Arithmetic. The three methods `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact` detect **integer overflow** when adding, subtracting, or multiplying within the `int` or `long` range. If the mathematical result is representable, the method returns the exact value; otherwise, it throws `ArithmeticException` instead of silently wrapping around (*wrap-around*) like ordinary integer operators. These APIs have been available since Java 8 and remain supported on modern JDKs.

## 1. Objectives

After this lesson, you can: recognize signed integer overflow/underflow; read all six `int`/`long` signatures of the trio; check multiplication, addition, and subtraction at both negative and positive boundaries; widen operands **before computing**, rather than casting after overflow; combine with `Math.toIntExact` when narrowing; separate exception handling from business validation; use `BigInteger`/`BigDecimal` when the integer range or representation is insufficient; and understand why checked arithmetic does not automatically guarantee transactions or atomic updates across threads.

## 2. Why is integer overflow dangerous?

`int` is a 32-bit signed integer from `-2_147_483_648` to `2_147_483_647`. `long` is a 64-bit signed integer from `-9_223_372_036_854_775_808L` to `9_223_372_036_854_775_807L`. Java integer types use two's complement representation, and `+`/`-`/`*` by default **report no error** when a result exceeds the range.

```java
int positiveOverflow = Integer.MAX_VALUE + 1;
// -2147483648, instead of 2147483648.

int negativeOverflow = Integer.MIN_VALUE - 1;
// 2147483647, instead of -2147483649.

int productOverflow = 50_000 * 50_000;
// -1794967296, instead of 2500000000.
```

Bugs of this kind can turn total amounts negative, corrupt inventory counts, miscalculate file offsets or buffer sizes, or bypass quota checks. You cannot rely on a result "still being an `int`" as proof that the data is valid.

**Both sides matter:** `Integer.MAX_VALUE+1` overflows on the positive side; `Integer.MIN_VALUE-1` overflows on the negative side (commonly called *underflow*). `Integer.MIN_VALUE * -1` also does not fit in `int` because positive 2,147,483,648 lies outside the range.

## 3. Standard APIs since Java 8

| Method | `int` overload | `long` overload | On overflow |
| --- | --- | --- | --- |
| `addExact` | `int addExact(int x,int y)` | `long addExact(long x,long y)` | `ArithmeticException` |
| `subtractExact` | `int subtractExact(int x,int y)` | `long subtractExact(long x,long y)` | `ArithmeticException` |
| `multiplyExact` | `int multiplyExact(int x,int y)` | `long multiplyExact(long x,long y)` | `ArithmeticException` |

All are static methods of `java.lang.Math`, requiring no object instantiation or separate import. They do not return `null`, do not automatically promote `int` to `long` on `int` overflow, do not saturate at `MAX_VALUE`, and do not operate on `float`/`double`.

**Version note:** Java 9 added the `multiplyExact(long,int)` overload. To keep code runnable on **Java 8**, the examples in this lesson use `multiplyExact(int,int)` or `multiplyExact(long,long)`.

## 4. `Math.addExact`: checked addition

```java
int sum = Math.addExact(2_000_000_000, 100_000_000);
// 2100000000, still fits in int.

long bigSum = Math.addExact(9_000_000_000L, 10_000L);
// 9000010000, still fits in long.
```

If the calculation exceeds max or min:

```java
try {
    int failed = Math.addExact(Integer.MAX_VALUE, 1);
} catch (ArithmeticException ex) {
    System.out.println("integer overflow");
}
```

`Math.addExact(Integer.MIN_VALUE,-1)` also throws an exception because the result is below min. Do not check only positive overflow: adding two negative numbers can wrap around to positive.

When summing across multiple steps, check every step:

```java
int total = 0;
for (int item : values) {
    total = Math.addExact(total, item);
}
```

This snippet assumes `values` is an `int[]`. There are cases where the **final sum fits in `int`, yet an intermediate sum does not**, such as `MAX_VALUE,1,-1`: the `MAX_VALUE+1` step overflows even though the final mathematical sum is `MAX_VALUE`. If you must compute a final sum independent of grouping order, use `long` if sufficient, or `BigInteger` when an unbounded range is needed, then check convertibility back to the target type.

## 5. `Math.subtractExact`: checked subtraction

```java
int remaining = Math.subtractExact(125, 35);
// 90.

int signed = Math.subtractExact(-2_000_000_000, 100_000_000);
// -2100000000.
```

`subtractExact(x,y)` means `x-y`; operand order is **not commutative**. Failure cases:

```java
Math.subtractExact(Integer.MIN_VALUE, 1);    // Throws.
Math.subtractExact(Integer.MAX_VALUE, -1);   // Throws.
Math.subtractExact(Long.MIN_VALUE, 1L);       // Throws.
```

**Distinguish overflow from business errors:** `Math.subtractExact(10L,12L)` returns -2, which is completely valid in `long`; however, negative stock may be forbidden. Enforce domain rules separately:

```java
if (available < 0 || requested < 0 || requested > available) {
    throw new IllegalArgumentException("invalid stock request");
}
long left = Math.subtractExact(available, requested);
```

The snippet assumes `available`/`requested` are `long` variables. Do not replace `x-y` with `x+(-y)` when `y` can be `Integer.MIN_VALUE`: negating `-MIN_VALUE` can itself overflow. Use `subtractExact` directly, or `Math.negateExact` when negation is truly needed.

## 6. `Math.multiplyExact`: checked multiplication

```java
int valid = Math.multiplyExact(30_000, 40_000);
// 1200000000.

long validLong = Math.multiplyExact(3_000_000_000L, 2L);
// 6000000000.
```

```java
Math.multiplyExact(50_000, 50_000);
// Throws ArithmeticException: mathematical product is 2500000000.

Math.multiplyExact(Long.MAX_VALUE, 2L);
// Throws: product exceeds long.
```

The product of two negative numbers can also overflow on the positive side; `Integer.MIN_VALUE * -1` is an easily missed edge case. Multiplying by 0 always fits in `int`/`long`. Exact multiplication checks the range of **the overload being invoked**.

### 6.1. Widen before computing, do not cast afterward

```java
int units = 50_000;
int price = 50_000;

long wrong = (long) (units * price);
// -1794967296: int multiplication overflows before the cast.

long right = (long) units * price;
// 2500000000, multiplication happens in long.

long checked = Math.multiplyExact((long) units, (long) price);
// 2500000000 and catches overflow if it exceeds long.
```

`long result = Math.multiplyExact(units,price)` with two `int` arguments **still selects the `int` overload**, even though the receiving variable is `long`. The **argument types at the call site** determine the overload, not the type of the assigned variable.

### 6.2. `long` is not infinite

`Math.multiplyExact(long,long)` also throws `ArithmeticException` if the product exceeds 64 bits. For problems needing integers larger than `long`, use `BigInteger.multiply` or change the algorithm to control bounds, rather than widening `int` to `long` and assuming overflow is impossible.

## 7. Types and overloads table

| Call | Checked range | Result |
| --- | --- | --- |
| `Math.addExact(100,20)` | `int` | 120 of type `int` |
| `Math.addExact(100L,20L)` | `long` | 120L |
| `Math.multiplyExact(50000,50000)` | `int` | Throws |
| `Math.multiplyExact(50000L,50000L)` | `long` | 2500000000L |
| `long x=Math.addExact(Integer.MAX_VALUE,1)` | `int` | Throws before assignment |
| `long x=Math.addExact((long)Integer.MAX_VALUE,1L)` | `long` | 2147483648L |

`byte`/`short`/`char` are normally promoted to `int` during arithmetic; these three `Exact` methods have no separate overloads for those smaller types. If a result must be narrowed back to `byte`/`short`, casting can lose data even when the preceding `int` arithmetic was checked.

### 7.1. `Math.toIntExact` when narrowing

```java
long computed = Math.multiplyExact(50_000L, 50_000L);
// 2500000000: valid in long.

// int loss = (int)computed;        // Truncation, does not throw automatically.
// int value = Math.toIntExact(computed); // Throws.
```

`Math.toIntExact(long)` is a Java 8 API that checks whether a `long` value fits in `int`. Combining `multiplyExact(long,long)` + `toIntExact` lets you compute in a wider range and validate boundaries when `int` is genuinely required.

## 8. Business case: invoices and inventory

Use `long` to hold money in the currency's **smallest minor unit** when the business model allows. Check `price * quantity` multiplication **before** adding fees.

```java
static long totalCents(long unitPrice, long quantity, long shipping) {
    if (unitPrice < 0 || quantity < 0 || shipping < 0) {
        throw new IllegalArgumentException("negative input");
    }
    long subtotal = Math.multiplyExact(unitPrice, quantity);
    return Math.addExact(subtotal, shipping);
}
```

This is a method snippet; the complete program below names it `lineTotalCents`. For example, `1_999 * 3 + 250 = 6_247` cents. If an enormous quantity overflows `long`, the program must **fail with an error**, not silently return a negative invoice.

Similarly, `remainingStock` should verify that the requested quantity does not exceed available stock before calling `Math.subtractExact`. Subtraction that does not overflow can still produce a business-invalid value.

**Currency note:** Do not assume every currency has two decimal places or that conversions/taxes divide evenly. For decimal amounts, interest, exchange rates, or rounding, typically use `BigDecimal` with an explicit scale and rounding policy.


## 9. `ArithmeticException`: signaling failure, not hiding bugs

`ArithmeticException` is an unchecked exception. You can let it propagate to the caller or catch it and translate it to a **stable business error code**, such as `NUMERIC_OVERFLOW`.

```java
try {
    long total = Math.addExact(subtotal, shipping);
    // Commit only after arithmetic and validation succeed.
} catch (ArithmeticException overflow) {
    // Report validation/business error; never accept wrapped values.
}
```

The snippet assumes `subtotal` and `shipping` are `long`. Do not branch on `overflow.getMessage()` strings because the message text is not a fixed API contract. Never write `catch (Exception ex) { return 0; }` to swallow all errors: a fake zero price can corrupt billing or quota systems.

### 9.1. "Checked" does not turn multiple steps into a transaction

Suppose a program writes `subtotal` to an object or DB first, and only then calls `Math.addExact` to compute `total`. If the addition fails, partial data may **already be persisted**. `Math.*Exact` checks only the current operation and does not roll back side effects.

A better approach is to compute everything into local variables, validate business rules, and only then commit under an appropriate transaction, lock, or immutable state update:

```java
long computedSubtotal = Math.multiplyExact(price, quantity);
long computedTotal = Math.addExact(computedSubtotal, shipping);
// Once successful: atomically commit computedSubtotal/computedTotal.
```

This does not create a transaction by itself: if atomicity across multiple fields or DB tables is needed, use a dedicated transaction mechanism.

### 9.2. Domain-specific handling

- Out-of-bounds input price/quantity: reject the request and identify the offending field rather than silently clamping.
- Internal invariant that should never overflow: log an error with event ID, monitor, and halt processing to investigate.
- Numeric type too narrow: upgrade from `int` to `long` or `BigInteger` after reviewing schema, APIs, and storage.
- Algorithms intentionally using 32/64-bit modulo arithmetic (hashes, bit mixing, certain protocols): use intentional wrap-around; `Exact` is not needed everywhere.

## 10. Concurrency: `Exact` does not equal atomic update

`Math.*Exact` are pure static functions and can be called concurrently from multiple threads. However, a **read → compute → write** sequence on a shared field can suffer race conditions:

```java
// Wrong when multiple threads update a shared count:
count = Math.addExact(count, 1);
```

Two threads can read the same old value and write the same new result (**lost update**), even when neither thread's addition overflows. To update atomically and detect overflow, Java 8 provides:

```java
AtomicLong counter = new AtomicLong(0L);
long after = counter.updateAndGet(
        old -> Math.addExact(old, 1L));
```

`AtomicLong.updateAndGet` may re-invoke the lambda on CAS contention, so the lambda must be **side-effect-free** (no sending emails, writing to DB, or incrementing another counter inside). On overflow, the `Exact` method throws before the atomic variable is updated to a wrapped value.

`AtomicLong.addAndGet`/`incrementAndGet` perform **atomic updates**, yet their arithmetic still wraps if it exceeds `long`. `LongAdder` improves throughput under high contention but does not provide `Math.addExact`-style overflow detection. Distinguish **atomicity, overflow checking, and business transactions**.

## 11. When to use `BigInteger`/`BigDecimal`?

### 11.1. `BigInteger` for integers exceeding `long`

```java
BigInteger huge = BigInteger.valueOf(Long.MAX_VALUE)
        .add(BigInteger.ONE);
// 9223372036854775808: outside the long range.
```

`BigInteger` computes integers up to arbitrary digit counts bounded by machine resources, without wrapping at 32/64 bits. Use it when products or sums can genuinely exceed `long`, or when an **exact final mathematical sum** is required despite large intermediate values. Still bound inputs and memory because huge `BigInteger` values can consume substantial RAM/CPU.

### 11.2. `BigDecimal` for decimals requiring precision

```java
BigDecimal price = new BigDecimal("9.99");
BigDecimal total = price.multiply(BigDecimal.valueOf(2L));
// 19.98.
```

`BigDecimal` suits currency, tax, and exchange rates with explicit scale and `RoundingMode` policies. Do not use `new BigDecimal(0.1)` when you want exact decimal 0.1 (the `double` literal already has an inexact binary representation). Construct from a `String` or `BigDecimal.valueOf(...)` according to your data semantics.

`Math.addExact` has no overload for `double`/`float`; it does not fix floating-point issues like `0.1+0.2 != 0.3`. "Exact integer overflow checking" and "decimal financial precision" are two distinct requirements.

## 12. Streams and accumulation

```java
int result = IntStream.of(10, 20, 30)
        .reduce(0, Math::addExact);
// 60.
```

Regular `IntStream.sum()` can wrap if the `int` total overflows. `reduce(0,Math::addExact)` checks **each addition**, yet it can throw when an **intermediate sum** overflows `int` even if the final mathematical total fits, such as `MAX_VALUE + 1 - 1`. In parallel reductions, grouping order can vary, so you should not rely on execution order to determine whether overflow occurs.

When a sufficiently wide final sum is needed, use `long` if the range is provable, or `BigInteger` when intermediate-order independence is required:

```java
BigInteger[] numbers = {
    BigInteger.valueOf(Integer.MAX_VALUE),
    BigInteger.ONE,
    BigInteger.ONE.negate()
};
BigInteger exactSum = Arrays.stream(numbers)
        .reduce(BigInteger.ZERO, BigInteger::add);
// 2147483647, no intermediate overflow.
```

The example uses `java.util.Arrays` and `java.math.BigInteger`. Note that `LongStream.sum()` can still overflow `long`; widening `int` to `long` solves the `int` range limit, not infinity.

## 13. Related `Exact` methods

Java 8 also provides:

| Method | Purpose | Overflow case |
| --- | --- | --- |
| `incrementExact(int/long)` | Add 1 | `MAX_VALUE+1` |
| `decrementExact(int/long)` | Subtract 1 | `MIN_VALUE-1` |
| `negateExact(int/long)` | Negate sign | `MIN_VALUE` has no positive counterpart in the same type |
| `toIntExact(long)` | Narrow `long` to `int` | `long` outside `int` range |
| `addExact`/`subtractExact`/`multiplyExact` | Addition/subtraction/multiplication | Result exceeds type range |

```java
int x = Math.incrementExact(41);       // 42.
int y = Math.decrementExact(41);       // 40.
int z = Math.negateExact(-5);          // 5.
int n = Math.toIntExact(123L);         // 123.
```

`Math.divideExact` is an API in newer JDKs (since Java 18) and is **not available in Java 8**. For `int`/`long` division in Java 8, handle divide-by-zero and the `MIN_VALUE / -1` case explicitly if overflow detection is required.

## 14. Performance and when to use them

Prefer `Math.*Exact` on calculations where **overflow risk causes business errors**. Avoid writing error-prone manual bit-twiddling checks when the JDK provides standard methods; the JVM can optimize these calls. Still, never assume overhead is always zero or negligible: speed depends on exception frequency, JIT, CPU, and workload. Measure with JMH if performance is critical.

Do not turn overflow into a normal control-flow path inside high-frequency loops: throwing and catching exceptions repeatedly is not efficient saturating or modular arithmetic. If saturation is desired, implement an explicit policy and test it separately rather than expecting `Exact` to saturate.

## 15. Review and boundary-test checklist

| Check | Question |
| --- | --- |
| Type limits | Is `int`/`long` sufficient for real and intermediate ranges? |
| Addition | Are `MAX+1`, `MIN-1`, and two negative numbers tested? |
| Subtraction | Are `MIN-1`, `MAX-(-1)`, and operand order `x-y` verified? |
| Multiplication | Are `50000*50000` `int`, `Long.MAX*2`, and `MIN*(-1)` tested? |
| Promotion | Are operands widened **before** computing? |
| Casting | Does narrowing `long` to `int` use `toIntExact`? |
| Domain | Are non-negative / stock-limit rules validated separately? |
| Side effects | Are all computations completed before committing? |
| Concurrency | Are atomic updates, locks, or transactions handled properly? |
| Fallback | Does overflow report an error instead of arbitrarily returning 0? |
| Streams | Can intermediate totals overflow even if the final total fits? |
| Finance | Are decimal scale, minor units, and rounding policy explicit? |

## 16. Complete, self-verifying Java 8 example

Save as **`ExactArithmeticDemo.java`**. The program uses `int`/`long` checked arithmetic, compares against standard operator wrapping, tests casting before vs. after, uses `toIntExact`, and simulates invoicing in cents, inventory, `BigInteger`, and `BigDecimal`. The `checkedInt`/`checkedLong` helpers convert exceptions to the string `OVERFLOW` **solely for easy stdout verification**; this is not a production money policy.



```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.function.IntSupplier;
import java.util.function.LongSupplier;

public class ExactArithmeticDemo {
    private static String checkedInt(IntSupplier operation) {
        try {
            return Integer.toString(operation.getAsInt());
        } catch (ArithmeticException ex) {
            return "OVERFLOW";
        }
    }
    private static String checkedLong(LongSupplier operation) {
        try {
            return Long.toString(operation.getAsLong());
        } catch (ArithmeticException ex) {
            return "OVERFLOW";
        }
    }
    private static long lineTotalCents(long unitPriceCents,
                                       long quantity,
                                       long shippingCents) {
        if (unitPriceCents < 0 || quantity < 0 || shippingCents < 0) {
            throw new IllegalArgumentException("negative money or quantity");
        }
        long products = Math.multiplyExact(unitPriceCents, quantity);
        return Math.addExact(products, shippingCents);
    }
    private static long remainingStock(long available, long requested) {
        if (available < 0 || requested < 0 || requested > available) {
            throw new IllegalArgumentException("invalid stock request");
        }
        return Math.subtractExact(available, requested);
    }
    public static void main(String[] args) {
        int add = Math.addExact(2_000_000_000, 100_000_000);
        int subtract = Math.subtractExact(-2_000_000_000, 100_000_000);
        int multiply = Math.multiplyExact(30_000, 40_000);
        long multiplyLong = Math.multiplyExact(3_000_000_000L, 2L);
        long addLong = Math.addExact(9_000_000_000L, 10_000L);
        int rawAdd = Integer.MAX_VALUE + 1;
        int rawSubtract = Integer.MIN_VALUE - 1;
        int rawMultiply = 50_000 * 50_000;
        long wrongWiden = (long) (50_000 * 50_000);
        long correctWiden = Math.multiplyExact((long) 50_000, 50_000L);
        String addFailure = checkedInt(
                () -> Math.addExact(Integer.MAX_VALUE, 1));
        String subtractFailure = checkedInt(
                () -> Math.subtractExact(Integer.MIN_VALUE, 1));
        String multiplyFailure = checkedInt(
                () -> Math.multiplyExact(50_000, 50_000));
        String narrowFailure = checkedInt(
                () -> Math.toIntExact(correctWiden));
        String longAddFailure = checkedLong(
                () -> Math.addExact(Long.MAX_VALUE, 1L));
        String longSubtractFailure = checkedLong(
                () -> Math.subtractExact(Long.MIN_VALUE, 1L));
        String longMultiplyFailure = checkedLong(
                () -> Math.multiplyExact(Long.MAX_VALUE, 2L));
        long cents = lineTotalCents(1_999L, 3L, 250L);
        long stock = remainingStock(14L, 8L);
        String invoiceOverflow = checkedLong(
                () -> lineTotalCents(Long.MAX_VALUE, 2L, 0L));
        BigInteger huge = BigInteger.valueOf(Long.MAX_VALUE)
                .add(BigInteger.ONE);
        BigDecimal decimal = new BigDecimal("9.99")
                .multiply(BigDecimal.valueOf(2L));

        System.out.println("add int: " + add);
        System.out.println("subtract int: " + subtract);
        System.out.println("multiply int: " + multiply);
        System.out.println("multiply long: " + multiplyLong);
        System.out.println("add long: " + addLong);
        System.out.println("unchecked max+1: " + rawAdd);
        System.out.println("addExact max+1: " + addFailure);
        System.out.println("unchecked min-1: " + rawSubtract);
        System.out.println("subtractExact min-1: " + subtractFailure);
        System.out.println("unchecked 50000*50000: " + rawMultiply);
        System.out.println("multiplyExact overflow: " + multiplyFailure);
        System.out.println("cast after multiply: " + wrongWiden);
        System.out.println("widen before multiply: " + correctWiden);
        System.out.println("toIntExact overflow: " + narrowFailure);
        System.out.println("long add overflow: " + longAddFailure);
        System.out.println("long subtract overflow: " + longSubtractFailure);
        System.out.println("long multiply overflow: " + longMultiplyFailure);
        System.out.println("invoice cents: " + cents);
        System.out.println("remaining stock: " + stock);
        System.out.println("invoice overflow: " + invoiceOverflow);
        System.out.println("BigInteger result: " + huge);
        System.out.println("BigDecimal result: " + decimal);

        if (add != 2_100_000_000 || subtract != -2_100_000_000
                || multiply != 1_200_000_000
                || multiplyLong != 6_000_000_000L
                || addLong != 9_000_010_000L
                || rawAdd != Integer.MIN_VALUE
                || rawSubtract != Integer.MAX_VALUE
                || rawMultiply != -1_794_967_296
                || wrongWiden != -1_794_967_296L
                || correctWiden != 2_500_000_000L
                || !addFailure.equals("OVERFLOW")
                || !subtractFailure.equals("OVERFLOW")
                || !multiplyFailure.equals("OVERFLOW")
                || !narrowFailure.equals("OVERFLOW")
                || !longAddFailure.equals("OVERFLOW")
                || !longSubtractFailure.equals("OVERFLOW")
                || !longMultiplyFailure.equals("OVERFLOW")
                || cents != 6_247L || stock != 6L
                || !invoiceOverflow.equals("OVERFLOW")
                || !huge.toString().equals("9223372036854775808")
                || !decimal.toPlainString().equals("19.98")) {
            throw new AssertionError("Exact math mismatch");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ targeting Java 8, or use a JDK 8 compiler:

```bash
javac --release 8 ExactArithmeticDemo.java
java ExactArithmeticDemo
```

**Verified stdout on OpenJDK 24:**


```text
add int: 2100000000
subtract int: -2100000000
multiply int: 1200000000
multiply long: 6000000000
add long: 9000010000
unchecked max+1: -2147483648
addExact max+1: OVERFLOW
unchecked min-1: 2147483647
subtractExact min-1: OVERFLOW
unchecked 50000*50000: -1794967296
multiplyExact overflow: OVERFLOW
cast after multiply: -1794967296
widen before multiply: 2500000000
toIntExact overflow: OVERFLOW
long add overflow: OVERFLOW
long subtract overflow: OVERFLOW
long multiply overflow: OVERFLOW
invoice cents: 6247
remaining stock: 6
invoice overflow: OVERFLOW
BigInteger result: 9223372036854775808
BigDecimal result: 19.98
Checks passed.
```

### 16.1. Output explanation

The `add int`/`subtract int`/`multiply int`/`multiply long` lines show valid operations. The two `unchecked` lines with `MAX+1`/`MIN-1` show wrapping at both ends of the `int` range; the corresponding `addExact`/`subtractExact` calls throw exceptions and the helper prints `OVERFLOW`.

`50000*50000` equals 2,500,000,000 mathematically, which does not fit in `int`. Consequently, both `unchecked 50000*50000` and `cast after multiply` yield -1,794,967,296. `widen before multiply` returns 2,500,000,000 accurately in `long`. `toIntExact` then rejects narrowing back to `int`. The three checked `long` operations also detect overflow when `long` is exceeded.

`invoice cents` is 1999 × 3 + 250 = 6247; `remaining stock` is 14 − 8 = 6. An oversized invoice reports `OVERFLOW` rather than using a corrupted value. `BigInteger result` is one greater than `Long.MAX_VALUE`. `BigDecimal result` is 19.98. `Checks passed` confirms all programmatic assertions without relying on `-ea`.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `+ - *` throw automatically on `int`/`long` overflow | Numbers silently wrap | Use `Math.*Exact` where needed |
| Assuming assigning to a `long` widens `int` multiplication | `int` overload is still selected | Cast operands before computing |
| Writing `(long)(a*b)` | Overflow already occurred before the cast | `(long)a*b`/`multiplyExact(long,long)` |
| Casting `long` to `int` without checking | Data loss | `Math.toIntExact` |
| Testing positive overflow only | `MIN_VALUE` cases slip through | Test both negative and positive sides |
| Computing `-Integer.MIN_VALUE` with unary operator | Wraps to `MIN_VALUE` itself | `negateExact` |
| Assuming `subtractExact` prevents negative inventory | -2 still fits in `long` | Separate domain validation |
| Writing `subtotal` to DB before `total` addition fails | Partial write left behind | Compute/validate first, transaction afterward |
| Catching `ArithmeticException` and returning 0 arbitrarily | Masks data errors | Explicit error codes |
| Using `Math.addExact` to update shared `count` non-atomically | Lost updates | `AtomicLong.updateAndGet` or synchronization |
| Using `AtomicLong.addAndGet` assuming overflow checks | Atomicity does not include overflow checks | CAS update with `Math.addExact` |
| Intermediate sum overflows despite valid final sum | Checked `reduce` can throw early | Wider range/`BigInteger` |
| Picking `long` for values exceeding 64 bits | `long` still overflows | `BigInteger` |
| Using `double` for money thinking `Exact` fixes rounding | API does not support `float`/`double` | `BigDecimal`/minor units |
| Comparing `ex.getMessage()` text | Not a fixed contract | Use application error codes |

## 18. Exercises and answers

**1.** `Math.addExact(Integer.MAX_VALUE,0)` and `Math.addExact(Integer.MAX_VALUE,1)`? — The first returns `MAX_VALUE`; the second throws `ArithmeticException`.

**2.** Does `Math.subtractExact(Integer.MIN_VALUE,0)` fail? — No. Subtracting 1 crosses the negative boundary.

**3.** What does `Math.multiplyExact(1000,2000)` return? — `2,000,000` of type `int`.

**4.** Does `Math.multiplyExact(50000,50000)` return a negative `int`? — No, it throws an exception; unchecked multiplication wraps instead.

**5.** Why does `(long)(50000*50000)` produce a negative number? — `int` multiplication runs first and `long` cast comes afterward. Widen one operand first.

**6.** If two arguments are `int` and the receiving variable is `long`, which `Math.addExact` overload is called? — `int,int`.

**7.** After a checked `long` multiplication, how do you return `int`? — Call `Math.toIntExact` before assigning, which may throw if it does not fit in `int`.

**8.** Does `Math.subtractExact(10L,12L)` block negative stock? — No, it returns `-2L`; business validation is a separate step.

**9.** How can you hold a product larger than 64 bits? — Use `BigInteger.multiply`.

**10.** How do you compute decimal 9.99 multiplied by 2 accurately? — `new BigDecimal("9.99").multiply(BigDecimal.valueOf(2))`.

**11.** Does using `Math.addExact` across multiple threads prevent lost updates? — No; you need `AtomicLong`/CAS, locks, or an appropriate transaction.

**12.** Does `Math.divideExact` compile with `--release 8`? — No; this API was added in a newer JDK.

## 19. Maintained official documentation

- [Oracle Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): overloads, `ArithmeticException`, integer ranges, and `Exact` APIs.
- [Oracle Java SE 8 — Math](https://docs.oracle.com/javase/8/docs/api/java/lang/Math.html): confirms `addExact`/`subtractExact`/`multiplyExact` since Java 8.
- [Oracle Java SE 26 — BigInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html): large integers not limited to 32/64 bits.
- [Oracle Java SE 26 — BigDecimal](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic, scale, and rounding.
- [Oracle Java SE 26 — AtomicLong](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): atomic updates and `updateAndGet`.
- [JLS — Operators and Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): integer arithmetic rules.

**Summary:** `Math.addExact`, `subtractExact`, and `multiplyExact` are the standard way to catch **integer overflow** that ordinary operators can conceal. Choose the right overload via **argument types**, widen **before** computing, narrow with `toIntExact`, pair with domain validation and transactions, and switch to `BigInteger`/`BigDecimal` when finite integer types are insufficient. "Exact" does not make operations thread-safe atomic updates or eliminate floating-point inaccuracy.
