# Performing Decimal Arithmetic with Explicit Rounding Policies

## 1. Comprehensive Practical Problem

An invoicing service needs to sum line items, apply a discount, calculate tax at a configured rate, and output the final amount. These seemingly simple operations easily introduce discrepancies if the program uses binary floating-point numbers, rounds at inconsistent steps, or lets each component choose its own precision.

Sample requirements for this lab:

- Each line item has a decimal unit price and a positive integer quantity.
- Input unit prices are represented with at most 4 digits after the decimal point.
- The illustrative currency has **2 decimal places**; this is an assumption of the exercise, not a rule for all currencies.
- Discount and tax percentage rates are supplied by the caller.
- **Mandatory policy:** sum exact line amounts and round the subtotal once; compute discount from subtotal and round; subtract discount; compute tax on the remaining amount and round; finally add taxable amount and tax.
- All monetary rounding uses `RoundingMode.HALF_UP`.
- Reject negative amounts, percentages outside 0–100, zero quantities, or invalid numeric strings from entering calculations.
- Every monetary result output must have exact scale 2.

Note: tax policies, discount application order, and rounding boundaries vary by contract, product, and legal regulations. This example is an **illustrative business convention** to learn how to write deterministic programs; do not infer that it is a universal invoicing or tax standard.

The technical goal is applying foundations still used in modern Java, specifically `BigDecimal`, the `RoundingMode` enum, generic collections, input validation, and automated checks. All of these core APIs exist in Java 5.

## 2. Why Not Use double for Money?

`double` and `float` use binary floating-point representations. Many decimal fractions like 0.1 have no finite binary representation, so the stored value is only an approximation.

~~~java
double a = 0.1;
double b = 0.2;

System.out.println(a + b);         // thường in 0.30000000000000004
System.out.println(a + b == 0.3);  // false
~~~

This does not mean `double` is broken. It is designed for floating-point computation and excels in speed, range, and math libraries. The issue is that it is **unsuitable as a default representation for money requiring verifiable decimal rounding rules**.

`BigDecimal` represents a number using an unscaled integer and a decimal scale exponent. Conceptually, a value equals:

\[
\text{value}=\text{unscaledValue}\times 10^{-\text{scale}}
\]

Thus, the string `"0.1"` can be held as an exact decimal number rather than a `double` approximation.

~~~java
import java.math.BigDecimal;

BigDecimal exact = new BigDecimal("0.1");
BigDecimal approximate = new BigDecimal(0.1);

System.out.println(exact.toPlainString());        // 0.1
System.out.println(approximate.toPlainString());  // nhiều chữ số do xấp xỉ nhị phân
~~~

**First rule:** when input data represents an exact decimal number, construct `BigDecimal` from a **validated decimal string**, never directly from a `double` literal.

## 3. Correct and Incorrect Ways to Construct BigDecimal

| Approach | Meaning | Recommendation |
| --- | --- | --- |
| `new BigDecimal("12.34")` | Exact 12.34. | Preferred for decimal data from APIs, files, or databases. |
| `BigDecimal.valueOf(1234, 2)` | Unscaled 1234, scale 2, exact 12.34. | Useful when already holding integer minor units. |
| `BigDecimal.valueOf(0.1)` | Based on string representation of `double`. | Reasonable when source truly is `double`, though it cannot fix prior accumulated error. |
| `new BigDecimal(0.1)` | Captures exact binary value near 0.1 stored in `double`. | Avoid for monetary data. |
| `new BigDecimal("1,234.56")` | Not a valid decimal string for this constructor. | Normalize format at the API boundary before parsing. |

Commonly used constants:

~~~java
BigDecimal zero = BigDecimal.ZERO;
BigDecimal one = BigDecimal.ONE;
BigDecimal ten = BigDecimal.TEN;

BigDecimal price = new BigDecimal("19.99");
BigDecimal quantity = BigDecimal.valueOf(3L);
BigDecimal lineAmount = price.multiply(quantity); // 59.97
~~~

`BigDecimal` is immutable: `add`, `multiply`, `divide`, and `setScale` return new value objects; they do not mutate the original instance.

~~~java
BigDecimal total = BigDecimal.ZERO;
total.add(new BigDecimal("10.00"));        // không cập nhật total
total = total.add(new BigDecimal("10.00")); // đúng
~~~

## 4. Distinguishing scale and precision

`scale()` is the number of digits to the right of the decimal point in the representation; `precision()` is the number of significant digits in the unscaled value.

~~~java
BigDecimal x = new BigDecimal("123.4500");

System.out.println(x.scale());     // 4
System.out.println(x.precision()); // 7
~~~

To present a monetary amount with 2 decimal places, use `setScale(2, mode)`:

~~~java
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("12.345");
BigDecimal money = raw.setScale(2, RoundingMode.HALF_UP);

System.out.println(money.toPlainString()); // 12.35
~~~

Rounding by **scale** is not the same as rounding by **precision**. For example, `MathContext(4, HALF_EVEN)` keeps at most four significant digits, which does not mean keeping four digits after the decimal point.

~~~java
import java.math.MathContext;

BigDecimal value = new BigDecimal("12345.678");
MathContext context = new MathContext(4, RoundingMode.HALF_EVEN);

System.out.println(value.round(context).toPlainString()); // 12350
~~~

For monetary calculations, policy must define the scale of the **output currency unit** and the rounding points. Never assume `MathContext.DECIMAL64` is a monetary policy: it limits precision and uses `HALF_EVEN`, without guaranteeing scale 2.

## 5. RoundingMode and Policy Semantics

Java 5 added the `java.math.RoundingMode` enum. Key modes:

| Mode | Rule |
| --- | --- |
| `UP` | Round away from 0 when any discarded fraction is non-zero. |
| `DOWN` | Truncate fractional part toward 0. |
| `CEILING` | Round toward positive infinity. |
| `FLOOR` | Round toward negative infinity. |
| `HALF_UP` | On exact halfway ties, round away from 0. |
| `HALF_DOWN` | On exact halfway ties, round toward 0. |
| `HALF_EVEN` | On exact halfway ties, choose the result with an even last digit. |
| `UNNECESSARY` | Forbid rounding; throws `ArithmeticException` if not exact at the requested scale. |

Examples at scale 2:

| Input Value | HALF_UP | HALF_EVEN | DOWN |
| --- | ---: | ---: | ---: |
| 2.345 | 2.35 | 2.34 | 2.34 |
| 2.355 | 2.36 | 2.36 | 2.35 |
| -2.345 | -2.35 | -2.34 | -2.34 |

`HALF_UP` is often easy to explain to users; `HALF_EVEN` helps reduce bias from halfway ties across many calculations. No single mode fits every problem. Choose based on contract, business rules, or relevant regulations, and stay consistent throughout the system.

Do not confuse `DOWN` with `FLOOR` for negative numbers: DOWN moves toward 0, while FLOOR moves toward negative infinity.

## 6. Where You Round Matters as Much as How You Round

The following two strategies can yield different totals:

**A — Round per line:** round `unitPrice × quantity` for each line before summing.

**B — Sum exact values then round subtotal:** keep each line's product at exact decimal precision, sum them, then round once.

With two lines having raw value 0.335:

~~~text
Chính sách A:
  round(0.335, 2, HALF_UP) = 0.34
  round(0.335, 2, HALF_UP) = 0.34
  subtotal = 0.68

Chính sách B:
  exact subtotal = 0.335 + 0.335 = 0.670
  round(0.670, 2, HALF_UP) = 0.67
~~~

The difference is 0.01. Both approaches can be valid in different systems, yet **must not be mixed** if reproducible results are expected.

In this lesson, policy B is chosen for subtotal. Next, discount and tax **are rounded separately at defined boundaries**. A real system must document operation order, tax calculation basis, rounding allocation rules, and refund handling in its business specification.

## 7. Data Contract and Invariants

The problem uses these fields:

| Field | Type | Constraints |
| --- | --- | --- |
| Line unit price | `BigDecimal` | Non-negative, input at most 4 fractional digits per example contract. |
| Quantity | `int` | Greater than 0. |
| Discount rate | `BigDecimal` | From 0 to 100, in percent. |
| Tax rate | `BigDecimal` | From 0 to 100 per illustrative problem. |
| Currency scale | `int` | 2 for example; configurable via policy. |
| Rounding mode | `RoundingMode` | `HALF_UP` across all monetary rounding boundaries. |

Formulas:

\[
\begin{aligned}
\text{subtotal} &= \operatorname{roundMoney}\left(\sum_i \text{price}_i\cdot\text{qty}_i\right)\\
\text{discount} &= \operatorname{roundMoney}(\text{subtotal}\cdot r_d/100)\\
\text{taxable} &= \text{subtotal}-\text{discount}\\
\text{tax} &= \operatorname{roundMoney}(\text{taxable}\cdot r_t/100)\\
\text{total} &= \text{taxable}+\text{tax}
\end{aligned}
\]

In this example, `taxable` and `total` are still passed through the policy to guarantee an output scale of exactly 2.

Invariants to check:

- `subtotal = discount + taxable`.
- `total = taxable + tax`.
- `subtotal`, `discount`, `taxable`, `tax`, and `total` all have scale 2.
- No negative components in a problem accepting only non-negative unit prices/rates.
- One set of inputs and one policy version must produce deterministic results, independent of server timezone or locale.

## 8. Designing the DecimalPolicy Class

Instead of scattering `setScale(2, HALF_UP)` everywhere, centralize rounding rules in an immutable value object:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class DecimalPolicy {
    private final int scale;
    private final RoundingMode rounding;

    public DecimalPolicy(int scale, RoundingMode rounding) {
        if (scale < 0 || scale > 4) {
            throw new IllegalArgumentException("Unsupported money scale");
        }
        if (rounding == null) {
            throw new IllegalArgumentException("Rounding mode is required");
        }
        this.scale = scale;
        this.rounding = rounding;
    }

    public BigDecimal money(BigDecimal raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Amount is required");
        }
        return raw.setScale(scale, rounding);
    }

    public BigDecimal percentOf(BigDecimal base,
                                BigDecimal percent) {
        if (base == null || percent == null) {
            throw new IllegalArgumentException("Value is required");
        }
        // Chia 100 chính xác bằng cách dời dấu thập phân.
        BigDecimal exact = base.multiply(percent).movePointLeft(2);
        return money(exact);
    }
}
~~~

Restricting `scale` from 0 to 4 is a choice of the exercise, **not a limitation of BigDecimal or of currencies in general**. Production systems must support per-unit policies, different rounding rules at different stages if required, and policy version tracking.

`movePointLeft(2)` equals exact division by 100 in decimal because 100 is a power of 10. The example needs no floating-point division and no intermediate `double` value.

## 9. Capstone: Complete Invoice Calculation Program

The following code can be placed in `InvoiceDemo.java`, using Java 5-compatible syntax and APIs. To keep the file self-contained, policy is placed as a nested class instead of depending on the previous section's file.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Arrays;
import java.util.List;

public final class InvoiceDemo {
    private InvoiceDemo() {
    }

    public static final class Policy {
        private final int scale;
        private final RoundingMode rounding;

        public Policy(int scale, RoundingMode rounding) {
            if (scale < 0 || scale > 4 || rounding == null) {
                throw new IllegalArgumentException("Invalid money policy");
            }
            this.scale = scale;
            this.rounding = rounding;
        }

        public BigDecimal money(BigDecimal input) {
            return input.setScale(scale, rounding);
        }

        public BigDecimal percentage(BigDecimal base,
                                     BigDecimal rate) {
            // exact percent, sau đó chỉ làm tròn một lần
            BigDecimal exact = base.multiply(rate).movePointLeft(2);
            return money(exact);
        }
    }

    public static final class Line {
        private final BigDecimal unitPrice;
        private final int quantity;

        public Line(BigDecimal unitPrice, int quantity) {
            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid unit price");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (unitPrice.scale() > 4 || unitPrice.precision() > 13) {
                throw new IllegalArgumentException("Price exceeds input limits");
            }
            this.unitPrice = unitPrice;
            this.quantity = quantity;
        }

        public BigDecimal exactAmount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static final class Totals {
        public final BigDecimal subtotal;
        public final BigDecimal discount;
        public final BigDecimal taxable;
        public final BigDecimal tax;
        public final BigDecimal total;

        private Totals(BigDecimal subtotal, BigDecimal discount,
                       BigDecimal taxable, BigDecimal tax,
                       BigDecimal total) {
            this.subtotal = subtotal;
            this.discount = discount;
            this.taxable = taxable;
            this.tax = tax;
            this.total = total;
        }
    }

    private static void checkPercent(String name, BigDecimal value) {
        BigDecimal hundred = new BigDecimal("100");
        if (value == null || value.signum() < 0
                || value.compareTo(hundred) > 0
                || value.scale() > 4) {
            throw new IllegalArgumentException("Invalid " + name);
        }
    }

    public static Totals calculate(List<Line> lines,
                                   BigDecimal discountRate,
                                   BigDecimal taxRate,
                                   Policy policy) {
        if (lines == null || lines.isEmpty() || policy == null) {
            throw new IllegalArgumentException("Missing invoice data");
        }
        checkPercent("discountRate", discountRate);
        checkPercent("taxRate", taxRate);

        BigDecimal rawSubtotal = BigDecimal.ZERO;
        for (Line line : lines) {
            if (line == null) {
                throw new IllegalArgumentException("Null invoice line");
            }
            rawSubtotal = rawSubtotal.add(line.exactAmount());
        }

        // Ranh giới 1: tổng chính xác rồi làm tròn subtotal.
        BigDecimal subtotal = policy.money(rawSubtotal);
        // Ranh giới 2: làm tròn tiền chiết khấu.
        BigDecimal discount = policy.percentage(
                subtotal, discountRate);
        BigDecimal taxable = policy.money(subtotal.subtract(discount));
        // Ranh giới 3: làm tròn tiền thuế sau chiết khấu.
        BigDecimal tax = policy.percentage(taxable, taxRate);
        BigDecimal total = policy.money(taxable.add(tax));

        return new Totals(subtotal, discount, taxable, tax, total);
    }

    private static void expect(String label,
                               String expected,
                               BigDecimal actual) {
        BigDecimal wanted = new BigDecimal(expected);
        if (!wanted.equals(actual)) {
            throw new AssertionError(label + ": expected "
                    + wanted.toPlainString() + " but got "
                    + actual.toPlainString());
        }
    }

    public static void main(String[] args) {
        Policy policy = new Policy(2, RoundingMode.HALF_UP);
        List<Line> lines = Arrays.asList(
                new Line(new BigDecimal("9.99"), 2),
                new Line(new BigDecimal("39.99"), 1));

        Totals result = calculate(
                lines,
                new BigDecimal("10"),
                new BigDecimal("8.25"),
                policy);

        expect("subtotal", "59.97", result.subtotal);
        expect("discount", "6.00", result.discount);
        expect("taxable", "53.97", result.taxable);
        expect("tax", "4.45", result.tax);
        expect("total", "58.42", result.total);

        System.out.println("subtotal=" + result.subtotal.toPlainString());
        System.out.println("discount=" + result.discount.toPlainString());
        System.out.println("taxable=" + result.taxable.toPlainString());
        System.out.println("tax=" + result.tax.toPlainString());
        System.out.println("total=" + result.total.toPlainString());
    }
}
~~~

Notable points:

- `Line` and `Policy` are immutable: `final` fields, no setters; `BigDecimal` is also immutable.
- `List<Line>` leverages generics, reducing wrong-type casts.
- `RoundingMode` is an enum, avoiding legacy `int` constants `BigDecimal.ROUND_*` in modern Java.
- `rawSubtotal` is summed accurately before calling `policy.money`.
- Discount and tax steps receive only the rounded values from the preceding step, strictly matching the lesson contract.
- `expect` intentionally uses `equals` to check **both value and scale** of the output; a later section explains why ordinary arithmetic comparisons should use `compareTo`.

### 9.1. Output

~~~text
subtotal=59.97
discount=6.00
taxable=53.97
tax=4.45
total=58.42
~~~

Explanation:

~~~text
subtotal = 9.99 × 2 + 39.99 × 1 = 59.97
discount exact = 59.97 × 10 / 100 = 5.997
discount rounded = 6.00
taxable = 59.97 - 6.00 = 53.97
tax exact = 53.97 × 8.25 / 100 = 4.452525
tax rounded = 4.45
total = 53.97 + 4.45 = 58.42
~~~

There is no conversion to `double` anywhere along the calculation path.

## 10. Division Must Declare a Rounding Mode

`BigDecimal.divide(BigDecimal)` requires an exact decimal quotient. Non-terminating repeating decimals throw `ArithmeticException` if no rounding rule is supplied.

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// Có thể ném ArithmeticException: 1/3 không hữu hạn thập phân.
// BigDecimal invalid = one.divide(three);

BigDecimal rounded = one.divide(
        three, 4, RoundingMode.HALF_UP);

System.out.println(rounded.toPlainString()); // 0.3333
~~~

If the result must be **strictly exact**, use division without specifying rounding and treat the exception as a data-rule error, or use `RoundingMode.UNNECESSARY` to assert that the division is exact at the chosen scale.

~~~java
BigDecimal exact = new BigDecimal("1")
        .divide(new BigDecimal("8"));
System.out.println(exact.toPlainString()); // 0.125

BigDecimal mustBeExact = new BigDecimal("12.30")
        .setScale(2, RoundingMode.UNNECESSARY); // hợp lệ
~~~

Do not pick `HALF_UP` automatically for every division. Allocation ratios, unit prices, taxes, and scientific figures may require different scales or modes. Policies must be defined by business semantics.

## 11. Remainder Allocation: Splitting 10.00 Across Three Recipients

When allocating a fixed amount across multiple recipients, independent division and rounding can leave the sum of shares different from the original amount:

~~~text
10.00 / 3 = 3.33333...
round(3.33333..., 2, HALF_UP) = 3.33
3.33 + 3.33 + 3.33 = 9.99  // thiếu 0.01
~~~

A common policy is working in integer **minor units** and distributing the remainder in a fixed order:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

public final class MoneyAllocator {
    public static List<BigDecimal> allocate(BigDecimal amount,
                                             int recipients) {
        if (amount == null || amount.signum() < 0
                || recipients <= 0) {
            throw new IllegalArgumentException("Invalid allocation");
        }

        // Không tự làm tròn số tiền đầu vào khi phân bổ.
        BigDecimal normalized = amount.setScale(
                2, RoundingMode.UNNECESSARY);
        long cents = normalized.movePointRight(2).longValueExact();

        long base = cents / recipients;
        long extra = cents % recipients;
        List<BigDecimal> shares = new ArrayList<BigDecimal>();

        for (int i = 0; i < recipients; i++) {
            long units = base + (i < extra ? 1L : 0L);
            shares.add(BigDecimal.valueOf(units, 2));
        }
        return shares;
    }
}
~~~

Result:

~~~text
allocate(10.00, 3) = [3.34, 3.33, 3.33]
sum = 10.00
~~~

In this problem, recipient order determines who receives the extra minor units. To maintain fairness over multiple periods, you can rotate the starting index per a transparent rule, while always preserving the per-period sum.

The example only accepts non-negative amounts and currencies with 2 decimal places. `longValueExact()` rejects cent counts exceeding `long` range; this is intentional to prevent overflow. If the domain allows huge amounts or negative values (refunds), define an appropriate policy and representation before extending.

## 12. Parsing Numeric Strings from APIs, Files, and Users

Decimal formatting is part of the data contract. For example, an API using a dot as the decimal separator may require:

- No thousand grouping separators.
- No leading/trailing whitespace.
- No plus/minus sign for non-negative unit prices.
- No scientific notation such as `1E5`.
- At most 9 integer digits and 4 fractional digits.

Simple parser example for that contract:

~~~java
public static BigDecimal parseUnitPrice(String text) {
    if (text == null
            || !text.matches("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,4})?")) {
        throw new IllegalArgumentException("Invalid decimal input");
    }
    return new BigDecimal(text);
}
~~~

This is an input rule for the example, not a universal regex for every language and product. If a UI accepts `1.234,56` per locale, the UI layer must parse using the configured locale format and then convert to an exact `BigDecimal` before calling domain services. Never silently rely on the server's default locale.

When reading from JSON, databases, or other services, agree on serialization format and scale semantics. Do not pass through `double` along the way just because a framework parses JSON numbers as binary floats by default.

In multi-tenant systems or when accepting untrusted input, cap string length, digit count, scale, and magnitude. `BigDecimal` can consume significant CPU/memory if callers submit extreme values or huge exponents.

## 13. Comparing BigDecimal: equals and compareTo

`BigDecimal.equals()` requires identical **value and scale**:

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));             // false
System.out.println(a.compareTo(b) == 0);     // true
~~~

When checking whether two monetary amounts are **numerically equal**, use `compareTo() == 0`. When verifying that an output contract has exact scale 2, use `equals()` against an expected scale-2 value or also check `scale()`.

Do not mix `HashSet<BigDecimal>` (which uses `equals`) carelessly with `TreeSet<BigDecimal>` (which uses natural order/`compareTo`) if the application expects them to group numbers by the same criterion. The two collections can behave differently for 2.0 and 2.00.

`stripTrailingZeros()` can change scale and even produce a negative scale for numbers like 1000. Do not call it before serializing money if outputs must retain two decimal places.

## 14. Testing Boundary Values and Calculation Properties

Beyond the happy path, test:

| Case | Expected |
| --- | --- |
| Subtotal 0.335 + 0.335, HALF_UP scale 2 | Per sum-first policy: 0.67, not 0.68. |
| 2.345 at scale 2, HALF_UP | 2.35. |
| 2.345 at scale 2, HALF_EVEN | 2.34. |
| 2.355 at scale 2, HALF_EVEN | 2.36. |
| -2.345 at scale 2, HALF_UP | -2.35, illustrating negative rounding. |
| 1 divided by 3 without rounding | `ArithmeticException`. |
| 1 divided by 3, scale 2, HALF_UP | 0.33. |
| Negative unit price, zero quantity | Rejected at validation. |
| Discount outside 0–100 | Rejected. |
| No lines or null line | Rejected. |
| 100% discount | Taxable and total equal 0.00 per lesson policy. |
| Allocate 10.00 across three recipients | Sum of shares must equal 10.00. |
| String `"0.10"` | Parsed accurately without going through `double`. |
| String `"1E9"` or `"1,23"` | Rejected by the example parser. |

Invariants to verify across many valid inputs:

~~~java
if (totals.subtotal.compareTo(
        totals.discount.add(totals.taxable)) != 0) {
    throw new AssertionError("Subtotal invariant violated");
}

if (totals.total.compareTo(
        totals.taxable.add(totals.tax)) != 0) {
    throw new AssertionError("Total invariant violated");
}

if (totals.total.scale() != 2) {
    throw new AssertionError("Output scale is not 2");
}
~~~

The `totals` snippet references the result object from `InvoiceDemo`. In a real project, move these checks into unit tests and property-based tests; there is no need to keep manual assertions in production request paths.

## 15. Common Mistakes in Decimal Arithmetic

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `new BigDecimal(0.1)` | Brings binary approximation into decimal business logic. | Use `new BigDecimal("0.1")` or unscaled integer. |
| Using `double` in intermediate steps | Rounding error before final rounding. | Keep `BigDecimal` end to end. |
| Omitting rounding mode on non-terminating division | Unexpected `ArithmeticException`. | Specify scale/mode explicitly at division. |
| Rounding every line then rounding subtotal when contract specifies sum-first | Result diverges from policy. | Define rounding boundaries in docs and code. |
| Using `MathContext` instead of `setScale` without understanding precision | Wrong number of fractional digits. | Choose rounding by business meaning. |
| Using `equals` for arithmetic comparison | 2.0 differs from 2.00 despite equal numeric value. | Use `compareTo` for arithmetic. |
| Dividing and rounding each share during allocation | Allocated sum fails to match original amount. | Allocate remainder over minor units. |
| Confusing `DOWN` and `FLOOR` | Wrong results for negative numbers. | Check rounding direction and test negatives. |
| Serializing money through `double` | Loss of precision or scale. | Pass decimal strings or standard decimal types. |
| Assuming every currency has scale 2 | Violates conventions of certain currencies/points. | Choose policy by unit and contract. |
| Changing rounding policy without versioning | Two services compute different totals for the same order. | Version policies and run compatibility tests. |
| Using `RoundingMode.UNNECESSARY` everywhere | Exception at steps that genuinely require rounding. | Use it to **assert exactness**, not replace rounding policy. |

## 16. Safe Operation in Production Systems

Monetary calculations often span multiple services and storage layers. For consistent results:

1. **Standardize the contract:** specify currency, scale, parser, discount/tax order, rounding mode, and rounding points.
2. **Share policies:** services and batch jobs must use the same logic or the same versioned parameters.
3. **Check data sources:** if the database uses DECIMAL/NUMERIC, avoid mapping money columns to `double`. Choose an appropriate decimal retrieval type.
4. **Validate inputs:** bound values, scale, digits, line count, and quantities to prevent business overflow or excessive resource usage.
5. **Audit trails:** record policy version, normalized inputs, and subtotal/discount/tax/total components when auditing is required.
6. **Do not recalculate with a new policy:** when re-issuing historical documents, preserve confirmed values and their original policy.
7. **Cross-testing:** send the same input set through API, batch, service, and database layers to compare outputs.
8. **Handle concurrency at the transaction layer:** `BigDecimal` immutability does not mean a shared invoice total is safely updated by multiple threads. If multiple requests modify an invoice concurrently, use database transactions, locking, or optimistic concurrency.

Do not use `BigDecimal` as a substitute for validating business validity. An arithmetically exact calculation is still wrong if it applies the wrong tax rate, effective date, currency, or discount order.

## 17. Extension Exercises

**Exercise 1 — Swap rounding policy.** Re-run the example with `RoundingMode.HALF_EVEN`. Create a dataset with exact halfway ties to observe differences from HALF_UP. Explain why changing mode does not necessarily produce differences on every input.

**Exercise 2 — Line-level policy.** Create `LineRoundingPolicy` rounding each line before summing. Test two lines of 0.335 and compare subtotal 0.68 with 0.67 from the lesson policy.

**Exercise 3 — Currency with different scale.** Change policy to scale 0 and verify outputs have no decimal digits. Explain why this changes not only display digits, but also business rounding boundaries.

**Exercise 4 — Discount allocation.** Allocate a total discount across multiple line items using minor units. Ensure the sum of allocated discounts equals the original discount with no lost remainder.

**Exercise 5 — Refunds.** Design rules for negative values and adapt the allocation algorithm to handle refunds clearly. Add tests verifying rounding direction and allocated sums.

**Exercise 6 — API boundary.** Write a parser accepting decimal strings with digit/scale limits. Test inputs including `"19.9900"`, `"19.99999"`, `"1E9"`, thousand separators, whitespace, and negative numbers.

**Exercise 7 — Policy-version regression.** Create a golden-case table containing inputs, policy, intermediate results, and outputs. Use it to compare two implementation versions and catch unintended changes.

## 18. Key Takeaways

Decimal arithmetic requires **two independent elements**: exact representation via `BigDecimal` and an **explicitly documented rounding policy**. Keep `double` out of monetary calculation paths; construct decimals from strings or integer minor units, and keep addition/multiplication exact up to the chosen rounding boundaries. Use the `RoundingMode` enum, `setScale`, and `divide` with explicit rules; distinguish scale from precision, `equals` from `compareTo`, and preserve sums when allocating remainders. In real systems, version policies, test each boundary, and reconcile numbers across services.

### References

- [Java SE API — BigDecimal](https://docs.oracle.com/javase/8/docs/api/java/math/BigDecimal.html): decimal arithmetic, scale, precision, division, and rounding operations.
- [Java SE API — RoundingMode](https://docs.oracle.com/javase/8/docs/api/java/math/RoundingMode.html): complete definitions of rounding modes.
- [Java SE API — MathContext](https://docs.oracle.com/javase/8/docs/api/java/math/MathContext.html): precision limits and rounding modes for operations.
- [Java SE API — java.util.Currency](https://docs.oracle.com/javase/8/docs/api/java/util/Currency.html): currency metadata; does not replace business rounding policies.
