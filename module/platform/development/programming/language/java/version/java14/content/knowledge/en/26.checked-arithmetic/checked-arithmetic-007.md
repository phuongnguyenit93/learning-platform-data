# Choosing Checked Operations Based on Data Domain Contracts in Java

## 1. Objective: valid representation range *and* valid business rules

When working with integers in Java, **integer overflow** can corrupt results without raising an exception. For operations involving monetary amounts, item quantities, quotas, file sizes, or security counters, a negative or wrapped result can allow business checks to be bypassed unnoticed.

Java provides the **`Math.*Exact`** group of checked operations. They return an integer result when representable in `int` or `long`, and throw `ArithmeticException` if the type range is exceeded. However, **not every value that fits in `long` is valid under the data domain**. For example, if an invoice is capped at 100,000,000 cents and the total reaches 100,000,001 cents, the addition does not overflow `long`, yet it still **violates the business limit**.

Therefore, "choosing checked operations based on data domain contracts" means:

1. **Define the valid domain**: data type, unit, sign (negative/positive), min/max bounds, precision, and whether rounding is permitted.
2. **Choose the representation**: `int`, `long`, `BigInteger`, `BigDecimal`, or an appropriate domain type.
3. **Choose non-lossy operations**: `Math.addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, `toIntExact`, or equivalent APIs.
4. **Validate business limits separately** before and/or after computations at appropriate checkpoints.
5. **Distinguish failure modes**: invalid input, `int`/`long` type overflow, arithmetically valid results exceeding domain caps, or division requiring a rounding policy.
6. **Test at boundaries**: min, max, max+1, 0, negative values, large products, casts, and `Integer.MIN_VALUE`/`Long.MIN_VALUE` cases.

These APIs **remain supported in Java 17/21/25 and modern JDKs**. This lesson uses Java 17+ for standalone runnable programs and notes when an API was added in a later release.

## 2. Two kinds of limits that must be treated independently

### 2.1. Java integer type limits

| Type | Range | Ordinary operator behavior |
| --- | --- | --- |
| `int` | -2,147,483,648 to 2,147,483,647 | Overflowing addition/subtraction/multiplication **wraps within 32 bits** |
| `long` | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Overflowing addition/subtraction/multiplication **wraps within 64 bits** |

Primitive integers use signed two's complement representation. Addition, subtraction, and multiplication via ordinary `+`, `-`, `*` operators **do not throw exceptions on overflow**, retaining low-order bits per Java rules.

Example:

~~~java
int next = Integer.MAX_VALUE + 1;
System.out.println(next); // -2147483648
~~~

If using:

~~~java
int next = Math.addExact(Integer.MAX_VALUE, 1);
~~~

`Math.addExact` throws `ArithmeticException` instead of returning a wrong negative number.

**Note:** `Math.*Exact` checks the limits **of the chosen operand/operation type**. It has no knowledge of monetary caps, quantities, warehouse capacity, or maximum API field lengths in your application.

### 2.2. Data domain contract limits

A system might define:

| Field | Example contract | Why `long` alone is not enough |
| --- | --- | --- |
| `quantity` | Integer 1–1,000,000 | `-5` and `1,000,001` fit in `int` yet are invalid |
| `unitPriceCents` | Non-negative cents | `-1` fits in `long` yet is invalid if refunds are disallowed |
| `invoiceTotalCents` | 0–100,000,000 cents | Total 100,000,001 cents does not overflow `long` yet exceeds the cap |
| `fileOffset` | Non-negative and within file bounds | `-1L` or past-EOF offsets are still representable |
| `retryCount` | Non-negative and at most 10 retries | `Math.incrementExact(10)` yields 11, violating the rule |
| `percentage` | 0–100% or 0–10,000 basis points | Non-overflowing addition can still produce 125% |

**Domain contracts must be written down** before choosing operations. Refunds, allowed negative balances, taxes, dates, and item counts all follow different rules; never blindly apply "all numbers must be non-negative" to every project.

Example method accepting only quantities from 1 to 1,000,000:

~~~java
static int validateQuantity(int quantity) {
    if (quantity < 1 || quantity > 1_000_000) {
        throw new IllegalArgumentException("quantity outside contract");
    }
    return quantity;
}
~~~

This is a **method snippet** to place in a class, not a standalone program. It checks business domain rules, **not overflow**.

## 3. Selecting the right `Math.*Exact` operation

The functions below are current Java APIs in `java.lang.Math` and require no special imports.

| Scenario | API | Fails when |
| --- | --- | --- |
| Add two integers | `Math.addExact(a,b)` | Sum exceeds `int` or `long` accordingly |
| Subtract two integers | `Math.subtractExact(a,b)` | Difference falls outside representable range |
| Multiply two integers | `Math.multiplyExact(a,b)` | Product falls outside representable range |
| Increment counter by 1 | `Math.incrementExact(value)` | Already at `MAX_VALUE` |
| Decrement counter by 1 | `Math.decrementExact(value)` | Already at `MIN_VALUE` |
| Negate | `Math.negateExact(value)` | Value is `MIN_VALUE` |
| Absolute value | `Math.absExact(value)` | Value is `MIN_VALUE` |
| Narrow `long` to `int` | `Math.toIntExact(longValue)` | Not exactly representable as `int` |
| Overflow-checked integer division | `Math.divideExact(x,y)` | Divisor is 0 or `MIN_VALUE / -1` overflows |

**Version notes:** `addExact`/`subtractExact`/`multiplyExact`/`incrementExact`/`decrementExact`/`negateExact`/`toIntExact` exist since Java 8; `absExact` since Java 15; `divideExact` since Java 18. Therefore, standalone examples targeting **Java 17** only call APIs present in Java 17. To use `Math.divideExact`, the build and runtime must be **Java 18+**.

This family is not like `Math.abs` or `Math.max`:

~~~java
System.out.println(Math.abs(Integer.MIN_VALUE));
// -2147483648, not a positive number.

Math.absExact(Integer.MIN_VALUE);
// ArithmeticException.
~~~

**Using `Exact` on every operation is not mandatory.** Use it where the contract requires overflow detection. For algorithms intentionally performing arithmetic modulo \(2^{32}\) or \(2^{64}\), such as certain hash functions or bit manipulation, wraparound can be the intended behavior. What matters is **choosing intentionally**, rather than letting default overflow behavior dictate business outcomes.

### `int` vs. `long` result depends on overload

~~~java
int count = 2;
int price = 1_500_000_000;

long wrong = price * count; // Multiplies int * int first, then assigns to long.
long correct = Math.multiplyExact((long) price, (long) count);
System.out.println(correct); // 3000000000
~~~

`wrong` is a `long`, yet it **received an already overflowed `int` result**. Assigning to a wider type **after** the calculation cannot recover the true value. To multiply in `long` range, **widen at least one operand before multiplying**, or use the proper `Math.multiplyExact(long,long)`/`Math.multiplyExact(long,int)` overload.

**For calculations whose results fit in `long` but exceed `int`:** compute in `long` and check business limits in `long`, rather than forcing `Math.multiplyExact(int,int)` and getting unnecessary `ArithmeticException`s.

## 4. Workflow for choosing types and operations by contract

Answer these questions in order:

### 4.1. Is the value a **true integer**?

- **Quantities, byte counts, offsets, item counts, cents in smallest units**: usually representable as `int` or `long`.
- **Money with decimal fractions, taxes, rates, interest, division needing rounding policies**: consider `BigDecimal` with explicit scale/rounding.
- **Integers with no practical upper bound** or intermediates potentially exceeding `long`: consider `BigInteger`.
- **Approximate measurements, scientific values, graphics**: `double`/`float` may fit, though integer `Math.*Exact` methods **do not check floating-point errors**.

### 4.2. Does the valid domain fit in `int`?

For instance, `quantity` only ranges from 1 to 1,000,000: `int` makes sense. Yet the product `quantity × unitPriceCents` can exceed `int`, so **do not pick an `int` result type just because both operands are small**.

If a calculation may exceed `int` while remaining inside `long` per contract, compute in `long`:

~~~java
long subtotal = Math.multiplyExact(
        unitPriceCents, (long) quantity);
~~~

This snippet requires declared variables. It still throws if **the product exceeds `long`**, even after avoiding `int` overflow.

### 4.3. Is the valid domain guaranteed to fit in `long`?

If every value and intermediate sum has a provable bound within `long`, `long` combined with `Math.*Exact` is straightforward.

If **valid results can exceed `Long.MAX_VALUE`**, do not use `long` and swallow exceptions or clamp to max. Use `BigInteger` or change the specification/representation unit.

If **only intermediate values exceed `long` while the final result fits in `long`**, use `BigInteger` for intermediates followed by `longValueExact()` when converting back to `long`, or use an algorithm proven not to overflow. Computing the intermediate with `long` operators first and converting to `BigInteger` afterward **is already too late**.

### 4.4. What should happen when a calculation fails?

Depends on the contract:

| Policy | Approach | Suitable for money/quotas? |
| --- | --- | --- |
| **Fail fast** | `Math.*Exact` → `ArithmeticException`, handle at proper boundary | Usually **yes**, avoids corrupted results |
| **Reject out-of-domain inputs** | Check min/max, return clear contract error | Usually **yes** |
| **Compute with wider precision** | `BigInteger`/`BigDecimal` | When the domain truly requires it |
| **Saturation/clamping** | Return min/max when exceeded **per explicit requirement** | Only when business explicitly allows it; not a default |
| **Modulo/wrap** | Use intentional operators/bit widths | Unsuitable for invoice totals, quotas, accounting |
| **Decimal rounding** | `BigDecimal.setScale(...,RoundingMode)` | Only when the contract permits rounding |

No single policy fits all cases. "Not crashing" is not equivalent to "business-correct"; returning `0` or `Long.MAX_VALUE` on overflow can be more dangerous than returning an error.

## 5. Business example: invoice total in integer cents

Define an illustrative contract:

- Each invoice has **1 to 1,000 lines**.
- `quantity` per line is **1 to 1,000,000**.
- `unitPriceCents` is a **non-negative integer**.
- Final `totalCents` must not exceed **100,000,000 cents**.
- All multiplications/additions must **not overflow `long`**.
- No automatic rounding; values are already **integer cents**.
- When input violates domain rules, throw `IllegalArgumentException`; on machine-type overflow, `Math.*Exact` throws `ArithmeticException`.
- This is an **example contract**. Applications allowing discounts/refunds or different caps must redefine the rules rather than copying numbers arbitrarily.

### 5.1. Why checking only `total <= MAX` is insufficient

Error-prone code:

~~~java
long subtotal = unitPriceCents * quantity; // Can overflow long.
long total = previousTotal + subtotal;      // Can overflow long.
if (total > MAX_INVOICE_CENTS) {
    throw new IllegalArgumentException("invoice limit");
}
~~~

This is an **anti-pattern snippet**. If earlier operations overflowed, `total` can become negative or falsely small, causing the cap comparison to miss the violation.

Better approach:

~~~java
long subtotal = Math.multiplyExact(
        unitPriceCents, (long) quantity);
long nextTotal = Math.addExact(previousTotal, subtotal);
if (nextTotal > MAX_INVOICE_CENTS) {
    throw new IllegalArgumentException("invoice limit");
}
~~~

Checking **type overflow** and **business limits** are **two independent steps**. If the contract forbids negative numbers, validate that **before multiplying/adding**.

### 5.2. Complete Java 17+ program

Create **`CheckedDomainArithmeticDemo.java`** (UTF-8). The code below compiled and ran on OpenJDK 24 with `--release 17`.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.List;

public class CheckedDomainArithmeticDemo {
    private static final long MAX_INVOICE_CENTS = 100_000_000L;

    record Line(long unitPriceCents, int quantity) { }

    static long totalCents(List<Line> lines) {
        if (lines == null || lines.isEmpty() || lines.size() > 1_000) {
            throw new IllegalArgumentException("line count");
        }

        long total = 0L;
        for (Line line : lines) {
            if (line == null || line.unitPriceCents() < 0
                    || line.quantity() < 1 || line.quantity() > 1_000_000) {
                throw new IllegalArgumentException("invalid line");
            }

            long subtotal = Math.multiplyExact(
                    line.unitPriceCents(), (long) line.quantity());
            total = Math.addExact(total, subtotal);

            if (total > MAX_INVOICE_CENTS) {
                throw new IllegalArgumentException("invoice limit");
            }
        }
        return total;
    }

    static void expectFailure(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=UNEXPECTED_SUCCESS");
        } catch (ArithmeticException exception) {
            System.out.println(name + "=ARITHMETIC");
        } catch (IllegalArgumentException exception) {
            System.out.println(name + "=DOMAIN");
        }
    }

    public static void main(String[] args) {
        System.out.println("valid-total=" + totalCents(
                List.of(new Line(1_250, 2), new Line(350, 3))));

        expectFailure("domain-excess", () ->
                totalCents(List.of(new Line(100_000_001L, 1))));
        expectFailure("machine-overflow", () ->
                totalCents(List.of(new Line(Long.MAX_VALUE, 2))));

        System.out.println("wrap=" + (Integer.MAX_VALUE + 1));
        expectFailure("int-add-overflow", () ->
                Math.addExact(Integer.MAX_VALUE, 1));
        expectFailure("abs-min", () ->
                Math.absExact(Integer.MIN_VALUE));
        expectFailure("narrow-overflow", () ->
                Math.toIntExact(3_000_000_000L));

        System.out.println("widen-first=" +
                Math.multiplyExact((long) 1_500_000_000, 2L));
        System.out.println("big-product=" +
                BigInteger.valueOf(Long.MAX_VALUE)
                    .multiply(BigInteger.TWO));
        System.out.println("exact-cents=" +
                new BigDecimal("12.34")
                    .movePointRight(2).longValueExact());
        expectFailure("fractional-cent", () ->
                new BigDecimal("12.345")
                    .movePointRight(2).longValueExact());
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 CheckedDomainArithmeticDemo.java
java CheckedDomainArithmeticDemo
~~~

**Verified output on OpenJDK 24:**

~~~text
valid-total=3550
domain-excess=DOMAIN
machine-overflow=ARITHMETIC
wrap=-2147483648
int-add-overflow=ARITHMETIC
abs-min=ARITHMETIC
narrow-overflow=ARITHMETIC
widen-first=3000000000
big-product=18446744073709551614
exact-cents=1234
fractional-cent=ARITHMETIC
~~~

### 5.3. Analysis of each result

**Valid invoice:**

- Line one: `1,250 × 2 = 2,500` cents.
- Line two: `350 × 3 = 1,050` cents.
- Total `2,500 + 1,050 = 3,550` cents, within limit.
- Both `Math.multiplyExact` and `Math.addExact` succeed; output `valid-total=3550`.

**Domain cap exceeded:** `100,000,001 × 1` is nowhere near `Long.MAX_VALUE`, so it causes no machine overflow. However, it exceeds `MAX_INVOICE_CENTS` and raises `IllegalArgumentException`, yielding `domain-excess=DOMAIN`.

**Machine-type overflow:** `Long.MAX_VALUE × 2` does not fit in `long`, so `Math.multiplyExact` throws `ArithmeticException`. Thus `machine-overflow=ARITHMETIC`; no wrapped amount is ever used as a total.

**Exceeding `int`:** `Integer.MAX_VALUE + 1` with Java's ordinary operator wraps to `-2147483648`. `Math.addExact` catches that case and reports `ARITHMETIC`.

**Absolute value:** `Integer.MIN_VALUE` has no corresponding positive `int`. `Math.absExact` throws instead of returning a wrong negative value.

**Type narrowing:** `3,000,000,000L` fits in `long` but not `int`. `Math.toIntExact` throws instead of truncating bits.

**Multiplying in `long`:** one operand is converted to `long` **before multiplication**, so `1,500,000,000 × 2 = 3,000,000,000` is accurate.

**Large intermediate:** `BigInteger` represents `Long.MAX_VALUE × 2` as integer 18,446,744,073,709,551,614 without `long` wraparound.

**Decimal money:** `"12.34"` shifts to `1,234` integer cents. `"12.345"` shifts to `1,234.5` cents, which is not integer cents. `longValueExact()` rejects the fractional part via `ArithmeticException`. **Do not interpret every `ArithmeticException` as integer overflow**: here the failure is **fractional loss**, whereas in `long` multiplication it is **range overflow**.

### 5.4. Purpose and scope of the test harness

`expectFailure` intentionally prints **ARITHMETIC** or **DOMAIN** labels to demonstrate branching. This is a **demo helper**, not complete production error handling. Real code should provide safe contextual error messages, log root causes at appropriate levels, and never swallow exceptions.

Do not test by matching specific English strings from `ArithmeticException.getMessage()`; message text is not a stable contract across implementations/JDKs. Assert **error type, state, invariants, and behavior**.

## 6. Distinguishing input validation, overflow checks, and output checks

A safe calculation typically follows this sequence:

~~~text
Input from API/database/file
    |
    v
Validate contract: unit, non-null, min/max domain bounds
    |
    v
Choose sufficiently wide representation and operation
    |
    v
Compute with Math.*Exact / BigInteger / BigDecimal
    |
    v
Validate domain limits on result
    |
    v
Convert/persist data (use *Exact if narrowing)
~~~

If a calculation requires intermediates larger than `long`, **choose `BigInteger` upfront**. Converting an already overflowed `long a*b` to `BigInteger` afterward fixes nothing.

### 6.1. Invalid input differs from overflow

For instance, a quantity of `-2` does not overflow `int`; it is simply invalid because the contract forbids negative quantities. Validation should raise `IllegalArgumentException` or a suitable validation error.

### 6.2. Arithmetic overflow differs from domain cap violation

A total of `100_000_001L` is a completely valid `long`. If the domain only allows up to `100_000_000L`, reject it for that domain reason.

**Do not write conditions like:**

~~~java
if (total < 0) {
    // Surely it overflowed?
}
~~~

A negative total may be **valid** in a domain allowing debit balances, or result from negative inputs that the application forgot to validate. Conversely, **overflow can also produce positive numbers**, not just negative ones. Sign checks cannot replace `Math.*Exact`.

### 6.3. Check at every step of an accumulation loop

Across thousands of lines, each `Math.addExact(total, subtotal)` preserves exactness. Using ordinary addition and checking the total only at the end lets intermediate values wrap beforehand.

In domains **allowing only non-negative numbers**, you can also check the domain cap right after each addition to fail early. In domains allowing negative numbers and offsets, do not apply that same "intermediate sum exceeds max" rejection without reviewing the calculation/transaction specification.

## 7. When to choose int, long, BigInteger, or BigDecimal?

| Data kind | Preferred choice | Watch out for |
| --- | --- | --- |
| Small quantities with known min/max | `int` | Validate domain; sums or products may still need `long` |
| Money in **integer smallest units** with known cap | `long` + `Math.*Exact` | Use correct currency scale; enforce domain cap |
| Large offsets, sizes, timestamp counts | `long` + overflow/domain checks | Do not cast to `int` before checking |
| Integers without a valid `long` bound | `BigInteger` | No fixed-width `long` overflow, yet still bounded by CPU/memory and domain |
| Prices, taxes, interest, rates needing decimals | `BigDecimal` + scale/rounding policy | Rounding rules must be explicit; avoid `double` unnecessarily |
| Hash/cyclic/bit-mask counters with intentional modulo | `int/long` with deliberate wrap | Document modulus; never apply that logic to money/quotas |

### A contract can prove a smaller type always suffices

If a multiplication has both operands bounded to `0..1_000`, the maximum product is 1,000,000 and is guaranteed to fit in `int`. In that case, ordinary `int` multiplication is mathematically safe by domain proof, and calling `multiplyExact` everywhere is not strictly mandatory.

Nevertheless, adding `multiplyExact` at sensitive boundaries protects code if contracts evolve or validation is missed. Decide based on **correctness requirements, invariant reliability, and actual testing**, not mere syntactic preference.

### Every unit needs an explicit type/contract

Do not multiply `"12.34 dollars"` as a `double` directly with cents without unit conversion. Similarly, adding `"milliseconds"` to a variable holding `"nanoseconds"` is wrong even if `Math.addExact` reports no overflow.

For time data, prefer types like `Duration`/`Instant` where appropriate; for money, consider a value object or record whose field names clarify units (`amountCents`), currency, and invariants.

**Arithmetic types do not automatically prove that two variables share the same unit.**

## 8. Narrowing traps and multiplication before widening

A common bug:

~~~java
int unitPriceCents = 1_500_000_000;
int quantity = 2;

// Wrong: multiplication runs in int before widening to long.
long alreadyOverflowed = unitPriceCents * quantity;

// Right if domain allows products below Long.MAX_VALUE.
long accurate = Math.multiplyExact(
        (long) unitPriceCents, (long) quantity);
~~~

Detailed explanation:

- In `int × int`, **binary numeric promotion** keeps the result in `int`.
- A `long` variable on the left does not change the arithmetic type used on the right.
- Casting **after** multiplication like `(long)(a * b)` cannot recover lost bits.
- Casting **before** multiplication like `(long)a * b` executes multiplication in `long`, though if the contract can still exceed `long`, use `Math.multiplyExact` to check.
- If the operation is `int` and the contract also mandates an `int` result, call `Math.multiplyExact(int,int)` directly.

There is also `Math.multiplyFull(int,int)` (Java 9+), which returns the full mathematical product of two `int`s as `long`. It helps when results can exceed `int` yet always fit in `long`. When starting from `long` inputs, however, use the matching exact overload.

### Example: dividing before vs. after multiplying

Suppose you compute `(a*b)/c`. Even if the final result fits in `long`, `a*b` may exceed `Long.MAX_VALUE`. When `Math.multiplyExact` throws there, **it is throwing correctly**, not being "overly strict."

When intermediates legitimately exceed `long`, use `BigInteger` and convert back to `long` **only after checking the result**:

~~~java
import java.math.BigInteger;

BigInteger a = BigInteger.valueOf(3_000_000_000L);
BigInteger b = BigInteger.valueOf(3_000_000_000L);
BigInteger c = BigInteger.valueOf(3_000_000_000L);

BigInteger product = a.multiply(b);
BigInteger[] qr = product.divideAndRemainder(c);

if (!qr[1].equals(BigInteger.ZERO)) {
    throw new ArithmeticException("non-integral quotient");
}

long result = qr[0].longValueExact(); // 3000000000
~~~

This is an **illustrative snippet** and need not appear in the demo class. Using `divideAndRemainder` detects when division does not yield an **exact integer**. A standalone `BigInteger.divide(c)` **discards remainders**, depending on requirements. `longValueExact()` only checks whether the reduced quotient fits in `long`.

## 9. Integer division: an easily missed special case

Note that integer division has a different overflow mode from addition/subtraction/multiplication.

In Java:

~~~java
int result = Integer.MIN_VALUE / -1;
System.out.println(result); // -2147483648, DOES NOT throw exception.
~~~

The mathematical quotient is `2147483648`, which does not fit in `int`. Per the Java Language Specification, **the special case `MIN_VALUE / -1` returns `MIN_VALUE` itself without throwing**. Conversely, integer division by 0 throws `ArithmeticException`.

**From Java 18 onward**, you can use:

~~~java
int quotient = Math.divideExact(x, y);
~~~

This is a **Java 18+ snippet** and must not be inserted into Section 5's Java 17 example. It throws `ArithmeticException` on division by 0 or quotient overflow. Current APIs also provide `Math.floorDivExact` and `Math.ceilDivExact` (Java 18+) for other integer-division rounding rules.

If you must support Java 17, guard the `int` overflow case manually:

~~~java
static int checkedDivision17(int x, int y) {
    if (y == 0) {
        throw new ArithmeticException("division by zero");
    }
    if (x == Integer.MIN_VALUE && y == -1) {
        throw new ArithmeticException("integer division overflow");
    }
    return x / y;
}
~~~

This is a valid Java 17 method snippet; for `long`, apply the same logic to `Long.MIN_VALUE / -1L`.

**`divideExact` does not mean the quotient has no remainder.** For instance, `7 / 2` in integer division equals `3` without overflow; `Math.divideExact(7,2)` likewise returns **3** in Java 18+. If the contract requires exact divisibility, **check the remainder separately**:

~~~java
if (x % y != 0) {
    throw new ArithmeticException("non-integral result");
}
int result = checkedDivision17(x, y);
~~~

This snippet assumes `y != 0` has already been verified; to be sure, invoke checked division first and then check the remainder, or guard `y` upfront. Do not interpret "Exact" as "infinite-precision rational arithmetic."

## 10. Narrowing conversions also need contracts

### 10.1. Long to int

~~~java
long rowCount = 3_000_000_000L;

int wrong = (int) rowCount; // Truncates bits, wrong value.
int checked = Math.toIntExact(rowCount); // ArithmeticException.
~~~

`Math.toIntExact` fits well at boundaries of APIs accepting only `int`: buffer indices, legacy method parameters, 32-bit SQL columns, or array lengths. Never cast merely to satisfy a method signature.

**Note:** overflow checking does not prove an index is in bounds. A `long offset=100` converts cleanly to `int` yet still exceeds an array of length 50; check `0 <= index < length` separately.

### 10.2. BigInteger/BigDecimal to primitive

~~~java
import java.math.BigInteger;
import java.math.BigDecimal;

long a = new BigInteger("123456789").longValueExact();
long b = new BigDecimal("1200.00").longValueExact();
~~~

Both conversions above lose no value (`BigDecimal` has only zeros after the decimal point). By contrast:

- `new BigInteger("999999999999999999999").longValueExact()` throws if exceeding `long`.
- `new BigDecimal("1.5").longValueExact()` throws due to fractional loss.
- `new BigDecimal("1.5").longValue()` returns 1, **dropping the fractional part**, which is unsuitable when the contract requires exactness.

If an output API only accepts `int`/`long`, convert using `*ValueExact()` and handle errors explicitly rather than truncating numbers.

## 11. Monetary values, scale, and rounding policies

Monetary contracts are often harder than integer overflow checks because they involve **units, currency, decimal places, and rounding**.

### 11.1. Using long cents when money is normalized to integers

If an API only takes integer cents, values can be stored as `long` with a cap. Conditions:

- The currency's decimal scale matches the system's "cents" unit (not every currency has 2 decimal places).
- Input sources must not silently round.
- Unit price, quantity, and total all have validated bounds.
- All additions/subtractions/multiplications use the right width and check for overflow risk.

### 11.2. Accepting decimal values from APIs

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("12.34");
long cents = amount.movePointRight(2).longValueExact();
// cents == 1234
~~~

Passing `"12.345"` shifts right by two digits to `1234.5`, which cannot become integer `long` cents without loss; `longValueExact()` throws `ArithmeticException`.

This **differs** from `long` overflow. It signals precision incompatible with the **integer-cents contract**.

### 11.3. When business logic *permits* rounding

Another contract may allow two decimal places with `RoundingMode.HALF_EVEN` or `HALF_UP`. In that case, state the policy explicitly:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal rounded =
        new BigDecimal("12.345")
            .setScale(2, RoundingMode.HALF_EVEN);
// With HALF_EVEN, 12.345 becomes 12.34.
~~~

This is a **code snippet**. `HALF_EVEN` rounds ties to the nearest even final digit; an organization may mandate a different mode per accounting/tax standards.

**Never insert a `RoundingMode` just to silence an exception.** Choosing a rounding rule is a business decision, not an arbitrary workaround. For contracts **forbidding rounding**, use `RoundingMode.UNNECESSARY`/`longValueExact()` to reject non-conforming inputs.

### 11.4. Why not use double for decimal-exact money?

IEEE 754 `double` floating-point numbers cannot represent many decimal fractions accurately. `Math.addExact` **has no `double` overload** and cannot detect floating-point drift.

If the protocol requires exact decimals, prefer transmitting values as **contracted decimal strings**, constructing `BigDecimal(String)`, or transmitting `long` in smallest units. Never construct `new BigDecimal(double)` from an already imprecise `double` thinking precision will be restored.

## 12. Choosing overflow, wrap, clamp, or BigInteger by intent

### 12.1. Exact/fail-fast: safe computation

Billing, inventory, account quotas, financial reconciliation, file sizes/offsets, or security counters should normally **reject unrepresentable calculations** and report invalid data clearly.

~~~java
long next = Math.addExact(current, delta);
if (next > maximumAllowed) {
    throw new IllegalArgumentException("domain limit");
}
~~~

If the domain allows negative numbers, also check **`minAllowed`** per contract. `Math.addExact` does not know business bounds.

### 12.2. Wrap-around: only when the contract defines modulo

Some bit-manipulation, checksum, or hash algorithms deliberately use modulo \(2^{32}\) arithmetic. There **wrapping can be part of the algorithm**. Document it clearly and write tests verifying specification behavior; never copy that code to money or quotas.

### 12.3. Saturation/clamping: must be defined *upfront*

In telemetry or UI progress indicators, a contract might state "any value above 100 displays as 100." That saturates the **displayed value**, not necessarily the underlying stored data.

Do not write:

~~~java
// Wrong if addition already overflowed before clamping:
long displayed = Math.min(100L, current + delta);
~~~

If `current + delta` overflows, calling `Math.min` afterward cannot salvage the data.

To saturate safely, **check before adding** (watching negative signs too) or compute in `BigInteger` and compare against bounds before converting. More importantly, confirm the contract truly allows discarding the excess.

### 12.4. BigInteger does not mean unlimited resources

`BigInteger` does not wrap at 32/64 bits like `int`/`long`, yet operations still consume CPU, memory, and face implementation limits. For untrusted inputs, limit:

- Number of digits / input string length.
- Operation counts and exponentiation sizes.
- Intermediate data size and processing timeouts/budgets.
- Business domain rules after computation.

**`BigInteger` does not replace validation.** If a contract caps totals at 100,000,000 cents, using `BigInteger` and accepting 10^50 cents is still a business bug.

## 13. Concurrency contracts: AtomicLong can still overflow

In a multi-threaded system, multiple `Math.addExact` calls on an ordinary `long` variable **do not automatically become atomic**.

Anti-pattern:

~~~java
long current = balance;
long updated = Math.addExact(current, delta);
balance = updated; // Lost update possible under concurrent access.
~~~

If `balance` is shared across threads, read/compute/write must be synchronized. One current Java option is `AtomicLong.updateAndGet`:

~~~java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong used = new AtomicLong();
long maximumAllowed = 1000L;
long delta = 10L;

long updated = used.updateAndGet(current -> {
    long next = Math.addExact(current, delta);
    if (next < 0 || next > maximumAllowed) {
        throw new IllegalArgumentException("quota outside contract");
    }
    return next;
});
~~~

This is a **valid code snippet inside a method**. The `updateAndGet` callback may be invoked **multiple times when CAS retries**, so the update function must **have no side effects** (never send emails, write invoices, place orders, or increment other counters inside the callback).

`AtomicLong.addAndGet(delta)` provides update atomicity but **does not check overflow**: it still uses ordinary `long` arithmetic. If the contract needs both atomic and checked behavior, combine them as above or use proper locks/transactions.

For monetary accounts in distributed systems, an in-JVM `AtomicLong` **cannot replace** database transactions, inter-process concurrency control, and system consistency rules.

## 14. Input from JSON, databases, or text

A program can get every `Math.*Exact` call right and still accept bad input:

- String `"999999999999999999999"` overflows `long` when parsed with `Long.parseLong`.
- String `"-5"` fits in `long` yet violates a non-negative quantity contract.
- JSON integers processed by a client through a floating-point type may already lose precision before reaching the server.
- A database `INT` column cannot store a valid `long` without checking on write.
- A field without explicit units causes confusion between **dollars/cents**, **seconds/milliseconds**, or **bytes/KiB**.

**Separate error layers:**

| Layer | Issue | Check with |
| --- | --- | --- |
| Parse | Non-numeric string or wider than `long` | `Long.parseLong`, `NumberFormatException`, schema validation |
| Domain | Negative value, out of min/max, wrong scale or currency | Contract validation functions |
| Computation | Addition/subtraction/multiplication exceeds `int`/`long` | `Math.*Exact` |
| Conversion | `long→int` or `BigDecimal→long` loses information | `Math.toIntExact`, `*ValueExact()` |
| Persistence | DB/file/protocol cannot store the value | Column types, serialization, and round-trip tests |

Do not work around a `NumberFormatException` from an oversized input by **parsing as `double` and casting to `long`**; that can corrupt the value. Choose matching schemas and types right at the boundary.

## 15. Error handling at API boundaries and within the system

A good contract specifies both **success outputs and failure outcomes**.

Example API accepting quantity:

- Non-numeric, missing field, over 1,000,000, or negative: return a **validation error** per API protocol (e.g., HTTP 400/422 per contract) without creating an invoice.
- An unexpected calculation exceeds `long` bounds: **do not persist wrapped results**. This may signal insufficiently bounded input, a logic bug, or evolving requirements; log safely and map to an appropriate error code.
- Machine-valid total exceeding cap: return an explicit **domain error**.
- System needs to support values genuinely larger than `long`: upgrade the contract and storage types rather than faking it by swallowing `ArithmeticException`.

Example:

~~~java
try {
    long total = Math.addExact(current, amount);
    validateTotal(total);
    save(total);
} catch (ArithmeticException overflow) {
    // Do not save corrupted value. Log/translate to domain error
    // at the proper boundary; never arbitrarily pick total = 0.
}
~~~

This is an **illustrative snippet**: `validateTotal` and `save` must be defined by the application. In a real service, ensure **no partial state is persisted** before validation/computation finishes; use transactions if multiple mutations must succeed or fail together.

Do not rely on English wording in `ArithmeticException.getMessage()` for API branching. Software can change JDKs, locales, and logging tools; test exception type and invariants instead.

**Do not use `assert` as input validation**: Java assertions are usually disabled in production unless `-ea` is passed; moreover, invalid external input differs from an internal invariant assertion.

## 16. Boundary and property-based testing

Key unit tests for the contract "invoice 1–1,000 lines, quantity 1–1,000,000, total ≤100,000,000 cents":

| Case | Illustrative input | Expected outcome |
| --- | --- | --- |
| Valid calculation | 1250×2 + 350×3 | 3550 cents |
| Exactly at limit | 100,000,000×1 | Success |
| One cent over limit | 100,000,001×1 | Domain error |
| Negative price | -1×1 | Validation error |
| Quantity 0 | 100×0 | Validation error |
| Quantity too large | 100×1,000,001 | Validation error |
| Null line | `List.of` forbids null; use another list with null | Validation error |
| Empty list | `List.of()` | Validation error |
| Over 1,000 lines | 1,001 lines | Validation error |
| `long` overflow on multiply | `Long.MAX_VALUE × 2` | `ArithmeticException` |
| `int` overflow on add | `Integer.MAX_VALUE + 1` | `ArithmeticException` with `addExact` |
| Narrow `long→int` | `3_000_000_000L` | `ArithmeticException` with `toIntExact` |
| Extreme negative abs | `Integer.MIN_VALUE` | `ArithmeticException` with `absExact` |
| Integer cents | `"12.34"` | 1234 |
| Fractional cents | `"12.345"` | `ArithmeticException` with `longValueExact` |

### Test boundaries, not just small examples

In particular, test:

1. `minAllowed-1`, `minAllowed`, `minAllowed+1`.
2. `maxAllowed-1`, `maxAllowed`, `maxAllowed+1`.
3. `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `Long.MIN_VALUE`, `Long.MAX_VALUE`.
4. Bounds on **iteration counts** and record counts.
5. Chained operations, especially multiplication followed by aggregation.
6. Computed results **wide enough to fit the type yet rejected by the domain**.
7. JSON/database inputs requiring type conversion.

### Property-based testing

For any pair `a,b` whose mathematical sum fits in `int`, `Math.addExact(a,b)` must equal the mathematical sum. If the sum does not fit, it must throw. `BigInteger` can serve as a **reference oracle** in tests.

Conceptual example:

~~~java
BigInteger exact = BigInteger.valueOf(a)
        .add(BigInteger.valueOf(b));
if (exact.compareTo(BigInteger.valueOf(Integer.MIN_VALUE)) >= 0
        && exact.compareTo(BigInteger.valueOf(Integer.MAX_VALUE)) <= 0) {
    int expected = exact.intValueExact();
    int actual = Math.addExact(a, b);
    // Compare expected and actual via test framework.
} else {
    // Test framework must verify Math.addExact(a,b) throws
    // ArithmeticException, rejecting silent wrap.
}
~~~

This is a **test-guiding snippet**, requiring `BigInteger` import and `int` variables `a,b`. Never write "always-passing tests" that catch and ignore exceptions; use real framework assertions or invariant checks.

## 17. Common mistakes to avoid

| Misconception | Reality |
| --- | --- |
| "If a number fits in `long`, it's always valid." | Domain caps, units, negative signs, and scale still apply. |
| "`Math.addExact` checks the maximum invoice total." | It only checks `long`/`int` overflow, not business caps. |
| "Assigning an `int` multiplication to `long` prevents overflow." | `int` multiplication happens before assignment. |
| "`(long)(a*b)` is safe enough." | If `a,b` are both `int`, it casts after multiplying/overflowing. |
| "Checking `result < 0` is enough." | Overflow can yield positive or negative values; negatives are sometimes domain-valid. |
| "`Math.abs(Integer.MIN_VALUE)` is always positive." | It returns `MIN_VALUE` itself; use `absExact` to detect it. |
| "`Math.divideExact` works on Java 17." | Added in Java 18; guard manually or use a newer JDK. |
| "`divideExact(7,2)` catches remainders." | It returns 3 via integer division; check remainder separately. |
| "`Math.toIntExact` validates array indices." | Only checks `int` fit; still check against length. |
| "`BigInteger` solves every problem." | Domain caps, input budgets, CPU/memory, and system limits still apply. |
| "`BigDecimal` never throws `ArithmeticException`." | Can throw on non-terminating division, fractional loss, or range/scale overflow. |
| "Catching `ArithmeticException` and returning 0 prevents bugs." | Corrupts data and hides incidents; handle per contract. |
| "Clamping after `a+b` prevents overflow." | Addition may have overflowed before clamping. |
| "`AtomicLong.addAndGet` uses checked arithmetic." | Update is atomic, yet arithmetic still wraps past `long`. |
| "`BigDecimal("12.345")` converts to `long` cents losslessly." | 12.345 units = 1234.5 cents; must reject or pick a rounding policy. |
| "Upgrading JDK removes the need for `Math.*Exact`." | These APIs remain valuable; domain contracts remain the app's responsibility. |
| "Validation with `assert` always runs." | Assertions can be disabled; never use instead of input validation. |
| "Testing small values is enough." | Overflow bugs lurk at min/max bounds and chained calculations. |

## 18. Checklist when choosing checked operations

1. **Meaning:** is the field a quantity, money, capacity, offset, rate, or counter?
2. **Units:** cents, major currency units, milliseconds, bytes, KiB… are they consistent?
3. **Domain:** are negative values, zero, null, min/max, and element counts constrained?
4. **Types:** are `int`/`long` wide enough for **all intermediates**, not just the final output?
5. **Operations:** which additions/subtractions/multiplications/increments/decrements/negations/conversions need `Math.*Exact`?
6. **Version:** are the chosen methods present on the target JDK (`absExact` from 15, `divideExact` from 18)?
7. **Widening:** is widening done before multiplication, not after overflow?
8. **Precision:** does division need remainder detection? Which rounding policy do decimals require?
9. **Domain cap:** are domain limits checked separately after checked arithmetic?
10. **Errors:** are invalid inputs, type overflows, and domain excesses properly distinguished?
11. **Persistence:** can the database/file/API hold the result? Does narrowing use `*Exact`?
12. **Concurrency:** does shared data need atomic updates and concurrent invariants?
13. **Security:** do huge inputs have length/CPU/memory budgets? Do errors avoid leaking data?
14. **Tests:** do they cover min/max, max±1, negatives, zero, huge products, and rounding?
15. **Special behaviors:** if modulo/saturation is required, is it written as an explicit contract?

## 19. Self-practice exercises and answers

### Exercise 1 — When the sum does not overflow long yet exceeds the limit

An invoice is capped at `100_000_000` cents. Exact addition produces `100_000_001L`. Should success be returned because `Math.addExact` did not throw?

**Answer:** no. `Math.addExact` only checks `long` overflow. The result exceeds the **domain limit** and must be rejected per contract.

### Exercise 2 — Widening before multiplying

~~~java
int a = 1_500_000_000;
int b = 2;
long result = a * b;
~~~

**Question:** will `3_000_000_000L` be obtained?

**Answer:** no. `a*b` is `int` multiplication and overflows before assignment to `long`. Fix with `Math.multiplyExact((long)a, (long)b)`.

### Exercise 3 — Choosing BigInteger

A product `Long.MAX_VALUE*2` is valid under a contract representing very large integers. Should you catch `Math.multiplyExact` and return `Long.MAX_VALUE`?

**Answer:** no. Use `BigInteger.valueOf(Long.MAX_VALUE).multiply(BigInteger.TWO)` from the start to get **18446744073709551614**. Enforce resource limits if inputs can be very large.

### Exercise 4 — Division with remainder

In Java 18+, does `Math.divideExact(7,2)` throw?

**Answer:** no, it returns 3. "Exact" here checks **integer overflow**, not whether the quotient is an exact mathematical integer with no remainder. If exact divisibility is required, check `7 % 2`.

### Exercise 5 — Absolute value of minimum int

Run `Math.abs(Integer.MIN_VALUE)` and `Math.absExact(Integer.MIN_VALUE)`. Why do they differ?

**Answer:** `2147483648` is not representable in `int`; `abs` returns negative `MIN_VALUE`, while `absExact` throws `ArithmeticException`.

### Exercise 6 — Money with three decimal places

An API only accepts integer cents yet receives `"12.345"`. Should it convert with `movePointRight(2).longValue()`?

**Answer:** no if the contract forbids rounding or dropping fractional cents. Use `longValueExact()` to reject, or define a `RoundingMode` via business policy before converting.

### Exercise 7 — Shared counter

A service increments quota using `AtomicLong.addAndGet(delta)`. Does it detect overflow or business caps?

**Answer:** no. It guarantees atomic updates, but arithmetic can still wrap; use `updateAndGet` with `Math.addExact` and domain checks inside a pure lambda, or use an appropriate transaction/lock design.

### Exercise 8 — Design your own tests

Write unit tests for `totalCents`:

- A value **equal** to `MAX_INVOICE_CENTS` must succeed.
- A value **one cent over** must report a domain error.
- `Long.MAX_VALUE × 2` must report arithmetic overflow.
- `quantity=0` and `quantity=1_000_001` must report validation errors.
- No failure path may persist an invoice with a wrapped amount.

### Exercise 9 — Final result fits in long but intermediate does not

You need `(3_000_000_000 × 3_000_000_000) / 3_000_000_000`, which equals 3 billion. Why should you avoid computing the product in `long` first?

**Answer:** the product here is 9×10^18 (which fits in `long`), so in **this exact example** it *does* fit in `long`. However, if the operands were larger such that the product exceeded `Long.MAX_VALUE`, `long` multiplication would overflow. Compute intermediate bounds **for actual possible inputs**, not by looking only at the final result; when intermediates can exceed `long`, use `BigInteger` or a proven algebraic transformation. (Section 8 includes a `BigInteger` example for practicing this fallback.)

## 20. Current official references

- [Oracle Java 25 — Math API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): `addExact`, `subtractExact`, `multiplyExact`, `absExact`, `divideExact`, `toIntExact`, and `Since` info.
- [Oracle Java 17 — Math API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): identifies methods immediately usable on Java 17.
- [Oracle Java 25 — BigInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): arbitrary-length integers, `multiply`, `divideAndRemainder`, `longValueExact`, and resource bounds.
- [Oracle Java 25 — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic, `movePointRight`, `setScale`, `longValueExact`, and selecting rounding modes.
- [Oracle Java 25 — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): rounding rules replacing legacy `int` constants.
- [Java Language Specification 25 — Integer operations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.2): integer overflow and type semantics.
- [Java Language Specification 25 — Division operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.17.2): the special `MIN_VALUE / -1` case and division by zero.