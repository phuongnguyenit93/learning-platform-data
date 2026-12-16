# Designing Invoices with Immutable Value Objects and Pricing Rules

A billing bug does not only come from wrong addition. An invoice can go wrong when a program uses `double` and rounds inconsistently, mixes VND with USD, allocates discounts that fail to sum to the total, or holds a mutable `List` that elsewhere in the codebase mutates after issuance. These bugs are especially hard to catch if a single method calculates totals, mutates the shopping cart, queries live price tables, and writes to the database.

In this hands-on exercise, we build a **Java 17 invoice calculator** following the principles of the **FUNCTIONAL_PROGRAMMING** module: domain data consists of **immutable values**, calculation steps are **pure transformations**, data has explicit types and invariants, and I/O reads/writes stay outside.

~~~text
Order + pricing policy
        |
        v
    validate
        |
        v
Pre-discount subtotal
        |
        v
Compute invoice-level discount
        |
        v
Allocate discount across lines
        |
        v
Post-discount net total
        |
        v
Compute tax on post-discount net
        |
        v
IMMUTABLE INVOICE (reconcilable)
~~~

**Goals after this lesson:**

- Know how to turn pricing requirements into **testable invariants** rather than an unexplained chain of expressions.
- Build `CurrencyCode`, `Money`, `Rate`, `OrderLine`, `InvoiceLine`, and `Invoice` using `record` and defensive copies.
- Avoid binary floating-point for monetary totals; use **minor currency units** with `BigInteger` for exact arithmetic.
- Distinguish **line-level rounding** from **invoice-level rounding**, and choose an explicitly named policy.
- Allocate a rounded total discount across lines using the **largest remainder method** with a deterministic tie-breaker.
- Write a **pure function** `createInvoice(draft, policy)` without calling any clock, random generator, network, file, or repository.
- Test correctness, immutability, very large amounts, currency errors, stability under line permutation, and **reconciliation equations**.
- Recognize production concerns that belong at different boundaries: regional tax rules, persistence, idempotency, refunds, versioning, concurrency, and auditing.

Examples use **Java 17** with no external runtime libraries. Tests are illustrated with **JUnit Jupiter 5** (requires declaring the dependency in your project). The discount/tax rules in this exercise are **well-defined simulated rules**, not legal regulations or tax guidance for any specific jurisdiction.

## 1. From a Real-World Problem to a Data Contract

Suppose a shopping cart contains:

| Line ID | SKU | Quantity | Unit Price | Pre-Discount Gross |
| --- | --- | ---: | ---: | ---: |
| `L02` | `JAVA` | 2 | 125,000 VND | 250,000 VND |
| `L01` | `FP` | 1 | 79,000 VND | 79,000 VND |
| `L03` | `NOTE` | 3 | 19,500 VND | 58,500 VND |
| **Total** | | | | **387,500 VND** |

Simulated policy: **10% discount on the pre-discount subtotal**, then **8% tax on the post-discount net**. Both percentages are computed at the **invoice level**, not applied line-by-line and rounded independently.

~~~text
Subtotal                   387,500 VND
10% Discount                38,750 VND
Post-discount Net          348,750 VND
8% Tax on Net               27,900 VND
Total Payable              376,650 VND
~~~

### 1.1. What Must the Business Contract Answer?

Before writing code, specify:

1. **Currency:** all lines on an invoice share the same currency.
2. **Unit:** money is stored in the **smallest minor unit of the currency**, never binary floating-point.
3. **Quantity:** positive integer; unit price may be 0 for free items.
4. **Discount:** value in the range 0–100% applied to the subtotal.
5. **Tax:** in this lesson, computed on the post-discount net; no multiple tax tiers or exemptions.
6. **Rounding:** HALF_UP to the nearest minor unit, at designated stages.
7. **Allocation:** the sum of line discounts **must exactly equal** the invoice-level discount.
8. **Reconciliation:** subtotal − discount = net; net + tax = total.
9. **Immutability:** outputs cannot be mutated via references to the input list, order lines, or price table.
10. **Ordering:** output lines are sorted by `lineId`; ties during allocation break by `lineId`.

If a company chooses a different policy—for instance, **rounding each line before summing** or SKU-specific tax tiers—create **a different contract and test suite**. Never silently reorder calculations, as that alters monetary amounts.

### 1.2. Functional Programming Elements

| FP Principle | Application in This Lesson |
| --- | --- |
| Pure function | `createInvoice(draft, policy)` computes solely from immutable inputs |
| Immutable data | `record`, `List.copyOf`, `BigInteger` |
| Higher-order functions | `map`, `sorted`, `reduce`, comparators, factories |
| Function composition | Lines → gross → allocation → net → tax → Invoice |
| Algebraic properties | Associative `BigInteger` addition, identity 0, reconciliation equations |
| Explicit effects | Database, clock, and email sending stay outside the core |
| Testability | Same inputs always yield equal values; law/property testing |

## 2. Monetary Values Are More Than Just a Number

A simple mistake:

~~~java
double total = 0.1 + 0.2;
System.out.println(total); // 0.30000000000000004
~~~

`double` is binary floating-point and cannot represent every decimal fraction exactly. In an invoicing system, mixing floating-point amounts with implicit rounding makes testing and reconciliation harder.

### 2.1. Choosing the Smallest Unit

We represent:

~~~text
Money(minorUnits = 125000, currency = VND)
Money(minorUnits = 1234, currency = USD)
~~~

For **VND**, for instance, taking **1 dong** as the smallest unit, `125000` means 125,000 VND. For **USD**, if an application works in cents, `1234` means 12.34 USD. `Money` does not infer decimal formatting for display; rendering belongs to an adapter configured per currency/locale and currency policy.

**Never** add `Money(VND, 1000)` to `Money(USD, 1000)` and return 2000 without an exchange rate and conversion policy.

### 2.2. Why Use `BigInteger`?

`long` is efficient for many systems, but has a limit around \(\pm 9.22\times10^{18}\). Very large quantities, multi-line sums, or unusual input figures can cause overflow. With `BigInteger`:

- Addition and multiplication are **exact over integers**.
- There is no fixed primitive overflow; it remains **bounded by CPU and memory**.
- Calculations are easy to state with algebraic laws.
- Business caps can be added if the system only accepts up to a maximum monetary amount.

Trade-off: `BigInteger` allocates objects and is slower than primitive arithmetic in many workloads. In this exercise we prioritize **arithmetic correctness** first and discuss optimization later.

### 2.3. Is Non-Negative Money the Only Option?

This lesson models **purchase lines and receivable invoices**, so `Money` rejects negative numbers. An accounting system supporting **refunds, negative adjustments, or debit/credit entries** requires a different model: e.g., `SignedMoney`, `Adjustment`, `CreditNote`, or distinct domain types. Do not drop the non-negative check just to "allow anything" without adjustment rules.

## 3. CurrencyCode and Money as Value Objects

A value object describes **a value and its rules**; two equal values do not need to be the same object reference.

~~~java
record CurrencyCode(String code) {
    CurrencyCode {
        code = java.util.Objects.requireNonNull(code, "code")
            .strip()
            .toUpperCase(java.util.Locale.ROOT);
        if (!code.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency syntax");
        }
    }
}
~~~

This illustrative validator only checks **three-letter syntax**; it **does not validate against recognized ISO 4217 codes**. A real application should integrate a supported currency registry and per-currency fraction-digit policy.

~~~java
record Money(java.math.BigInteger minorUnits, CurrencyCode currency) {
    Money {
        java.util.Objects.requireNonNull(minorUnits, "minorUnits");
        java.util.Objects.requireNonNull(currency, "currency");
        if (minorUnits.signum() < 0) {
            throw new IllegalArgumentException("Money must be non-negative");
        }
    }

    static Money of(long amount, CurrencyCode currency) {
        return new Money(
            java.math.BigInteger.valueOf(amount), currency
        );
    }

    static Money zero(CurrencyCode currency) {
        return new Money(java.math.BigInteger.ZERO, currency);
    }

    private void requireSameCurrency(Money other) {
        java.util.Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }

    Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(minorUnits.add(other.minorUnits), currency);
    }

    Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(minorUnits.subtract(other.minorUnits), currency);
    }

    Money times(long quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }
        return new Money(
            minorUnits.multiply(java.math.BigInteger.valueOf(quantity)),
            currency
        );
    }
}
~~~

In the complete program later, these types are declared inside one main class; the snippet above highlights each value object's responsibility.

### 3.1. Invariants of Money

~~~text
minorUnits >= 0
currency != null
Money(a, VND) + Money(b, VND) = Money(a+b, VND)
Money(a, VND) + Money(b, USD) -> IllegalArgumentException
Money(a, VND) - Money(b, VND) is valid only when a >= b
Money(a, VND) × quantity >= 0 when quantity >= 0
~~~

The constructor of the newly returned `Money` checks for negatives, so `minus` automatically rejects subtracting more money than is available. **Do not use null to represent "missing price"**; a missing price is an explicit validation/lookup failure or a dedicated domain state.

### 3.2. Never Compare Money by Object Identity

~~~java
Money a = Money.of(100, new CurrencyCode("VND"));
Money b = Money.of(100, new CurrencyCode("vnd"));

System.out.println(a.equals(b)); // true
// a == b is typically false and is not how values are compared.
~~~

The two records hold equal values; allocating a new object does not change the monetary meaning. This underpins snapshot creation, result testing, and value caching if needed.

## 4. Rate: Representing Percentages in Basis Points

To avoid parsing `10%` as `0.1` in `double`, we express rates in **basis points**:

~~~text
1 bp     = 0.01%
800 bps  = 8%
1000 bps = 10%
10000 bps= 100%
~~~

In this exercise, rates are bounded to **0–10000 bps** for both discount and VAT since this is an illustrative model.

### 4.1. Named Rounding Rule

For a non-negative amount \(A\) in minor units and rate \(r\) bps:

\[
\operatorname{roundHalfUp}\left(\frac{A\times r}{10000}\right).
\]

**HALF_UP** on non-negative numbers means a fractional part **of 0.5 or greater** rounds up; below 0.5 rounds down. In Java `BigInteger`, this can be computed using `divideAndRemainder` without `double`.

~~~java
static java.math.BigInteger halfUpNonNegative(
        java.math.BigInteger numerator,
        java.math.BigInteger denominator) {
    if (numerator.signum() < 0 || denominator.signum() <= 0) {
        throw new IllegalArgumentException("Invalid rounding inputs");
    }
    java.math.BigInteger[] qr = numerator.divideAndRemainder(denominator);
    return qr[1].shiftLeft(1).compareTo(denominator) >= 0
        ? qr[0].add(java.math.BigInteger.ONE)
        : qr[0];
}
~~~

Examples:

~~~text
Amount 11 units, rate 3333 bps
11 × 3333 / 10000 = 3.6663 -> 4 units.

Amount 1 unit, rate 5000 bps
1 × 5000 / 10000 = 0.5 -> 1 unit.

Amount 8 units, rate 800 bps
8 × 800 / 10000 = 0.64 -> 1 unit.
~~~

This rule does not claim to be the legal rounding method for every country or tax type. Real applications need a **named policy**, version, and tests aligned with specific business requirements.

### 4.2. Why Avoid `double` Followed by `Math.round`?

Binary floats approximate decimal rates; chaining multiplications and divisions can nudge fractions near a rounding boundary. `BigInteger` keeps exact integer numerators and denominators right up to the rounding step. If using `BigDecimal`, you must explicitly set `scale`, `RoundingMode`, and rounding points; **picking a numeric type alone is not enough without defining a policy**.

## 5. Defining Immutable Input and Output Data

An invoice should not hold a reference to a caller's shopping cart `ArrayList` that might later be cleared, sorted, or modified after calculation.

We use:

~~~text
InvoiceDraft(invoiceId, currency, List<OrderLine>)
  - OrderLine(lineId, sku, quantity, unitPrice)

PricingPolicy(discountRate, vatRate)

createInvoice(InvoiceDraft, PricingPolicy) -> Invoice

Invoice(invoiceId, currency, List<InvoiceLine>,
        subtotal, discount, net, vat, total)
  - InvoiceLine(lineId, sku, quantity, unitPrice,
                gross, discount, net)
~~~

`InvoiceDraft` is a **snapshot of the data to be calculated**, distinct from a mutable cart in the UI or ORM. `Invoice` is a **validated value result**, not a mutable entity with setters.

### 5.1. Key Invariants

| Value Object | Invariant |
| --- | --- |
| `CurrencyCode` | Normalized code, valid syntax, non-null |
| `Money` | Non-negative, currency present |
| `Rate` | 0–10000 bps |
| `OrderLine` | Non-blank ID/SKU, positive quantity, unit price present |
| `InvoiceDraft` | At least one line; unique line IDs; matching currency |
| `InvoiceLine` | gross = unitPrice × quantity; net = gross − discount |
| `Invoice` | Sum(gross lines) = subtotal; sum(discount lines) = discount; sum(net lines) = net; net + VAT = total |

Invariants are checked immediately in **constructors** or **factory functions**. This reduces the chance of an invalid value propagating through multiple processing stages.

### 5.2. Why Does `record` Still Need Defensive Copying?

~~~java
record Draft(List<String> skus) {}

List<String> mutable = new java.util.ArrayList<>(List.of("JAVA"));
Draft bad = new Draft(mutable);
mutable.add("FP");

System.out.println(bad.skus()); // [JAVA, FP]
~~~

A `record` generates final fields, but does not deep-copy referenced objects. Use a compact constructor:

~~~java
record SafeDraft(List<String> skus) {
    SafeDraft {
        skus = List.copyOf(skus);
    }
}
~~~

In the complete program, every list element is a **record containing only immutable types**, so `List.copyOf` suffices to sever aliasing to an external mutable `List`. If a `List<MutableTag>` were added to each line in the future, each element would also need protection.

## 6. Defining Calculation Order Before Coding

Let:

- \(g_i\): line \(i\) gross = unitPrice × quantity.
- \(S\): subtotal = sum of all \(g_i\).
- \(r_d\): discount rate in bps.
- \(D\): total discount = `roundHalfUp(S × r_d / 10000)`.
- \(N\): post-discount net = \(S - D\).
- \(r_t\): tax rate in bps.
- \(T\): tax = `roundHalfUp(N × r_t / 10000)`.
- \(P\): total payable = \(N + T\).

\[
\begin{aligned}
S &= \sum_i g_i\\
D &= \operatorname{HALF\_UP}(S\cdot r_d/10000)\\
N &= S-D\\
T &= \operatorname{HALF\_UP}(N\cdot r_t/10000)\\
P &= N+T.
\end{aligned}
\]

Values are computed in **minor units using exact integer types**; `HALF_UP` applies at **two points**: total discount and total tax.

### 6.1. Reconciliation Equations

~~~text
subtotal = sum(line.gross)
discount = sum(line.discount)
net      = sum(line.net)
subtotal = discount + net
total    = net + tax
all money fields have same currency
0 <= line.discount <= line.gross
0 <= discount <= subtotal
~~~

With these invariants, an invoice cannot be valid if the sum of line discounts differs from the invoice discount, even if the final payable total happens to look right.

### 6.2. Why Not Swap Tax and Discount Order?

Suppose \(S=100\), discount 10%, tax 8%:

~~~text
This lesson's policy:
  discount = 10
  net = 90
  tax = 7 (HALF_UP of 7.2 units)
  total = 97

If tax is applied to subtotal first:
  tax = 8
  discount = 10
  total = 98
~~~

In this example, `90 × 8% = 7.2`, which rounds HALF_UP to **7** units; the two methods yield different amounts. **There is no universal default order across all businesses**; it must follow the specification, contract, and applicable tax rules.

## 7. Discount Allocation: Line Totals Must Equal the Invoice Total

The total discount \(D\) is rounded at the **invoice level**. If you calculate and round discounts **independently per line**, their sum may not equal \(D\).

### 7.1. Three 1-Unit Lines Counterexample

~~~text
Line A: 1 unit
Line B: 1 unit
Line C: 1 unit
Subtotal = 3
Discount = 3333 bps ≈ 33.33%

Invoice-level discount:
  HALF_UP(3 × 3333 / 10000) = 1

If rounded line by line:
  HALF_UP(1 × 3333 / 10000) = 0
  HALF_UP(1 × 3333 / 10000) = 0
  HALF_UP(1 × 3333 / 10000) = 0
  Sum of line discounts = 0 != 1
~~~

Do not **force the invoice total** by silently altering the rate or adding an "unexplained adjustment." We need a deterministic allocation rule.

### 7.2. Largest Remainder Method

After computing total discount \(D\) and subtotal \(S>0\), each line has an **ideal discount share**:

\[
q_i = D \cdot g_i/S.
\]

Algorithm:

1. Compute `base_i = floor(D × gross_i / subtotal)` using integer division.
2. Record `remainder_i = (D × gross_i) mod subtotal`.
3. Compute `leftover = D − sum(base_i)`.
4. Award **1 extra minor unit** to the lines with the largest remainders until leftover reaches 0.
5. On tied remainders, prefer **ascending `lineId`**, independent of execution schedule or input order.

~~~text
D = 1, S = 3

      gross   quota     floor   remainder
A       1      1/3       0         1
B       1      1/3       0         1
C       1      1/3       0         1

leftover = 1 - 0 = 1
All remainders tie -> lineId A receives 1.

Discount lines: A=1, B=0, C=0
Total           1    = D
~~~

For non-negative gross values and \(0\le D\le S\), the algorithm guarantees:

~~~text
sum(discount_i) = D
0 <= discount_i <= gross_i
net_i = gross_i - discount_i >= 0
sum(net_i) = S - D
~~~

### 7.3. The Zero-Subtotal Case

If all lines are free items, subtotal is `0`, so discount must be `0`. **Never divide by `S=0`** in the allocation algorithm. Every line gets discount `0`, net `0`, tax `0`, total `0`.

### 7.4. An Allocation Algorithm Choice Is Not a Legal Fact

A real system may use **line-item discounts**, category-level discounts, promotional-line priority, or another allocation strategy. Largest remainder is chosen here because it:

- Reconciles exactly in minor units.
- Is roughly proportional to gross weights.
- Has a stable, testable tie-breaker.
- Does not rely on `double`.

**Issued rules must be versioned** if the algorithm changes later, because line-level amounts and refunds can shift even when grand totals match.

## 8. Complete Java 17 Case Study: ImmutableInvoicePractice

This is a self-contained program illustrating the entire flow. The `record` types are **nested inside one class** so all code fits in a single file `ImmutableInvoicePractice.java`. In a real application, each value object may live in its own file depending on packaging conventions.

### 8.1. Full Source Code

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public final class ImmutableInvoicePractice {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000);

    record CurrencyCode(String code) {
        CurrencyCode {
            code = Objects.requireNonNull(code, "code")
                .strip().toUpperCase(Locale.ROOT);
            if (!code.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid currency syntax"
                );
            }
        }
    }

    record Money(BigInteger minorUnits, CurrencyCode currency) {
        Money {
            Objects.requireNonNull(minorUnits, "minorUnits");
            Objects.requireNonNull(currency, "currency");
            if (minorUnits.signum() < 0) {
                throw new IllegalArgumentException(
                    "Money must be non-negative"
                );
            }
        }

        static Money of(long units, CurrencyCode currency) {
            return new Money(BigInteger.valueOf(units), currency);
        }

        static Money zero(CurrencyCode currency) {
            return new Money(BigInteger.ZERO, currency);
        }

        private void checkCurrency(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currency mismatch");
            }
        }

        Money plus(Money other) {
            checkCurrency(other);
            return new Money(minorUnits.add(other.minorUnits), currency);
        }

        Money minus(Money other) {
            checkCurrency(other);
            return new Money(minorUnits.subtract(other.minorUnits), currency);
        }

        Money times(long quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException("Negative quantity");
            }
            return new Money(
                minorUnits.multiply(BigInteger.valueOf(quantity)),
                currency
            );
        }
    }

    record Rate(int basisPoints) {
        Rate {
            if (basisPoints < 0 || basisPoints > 10_000) {
                throw new IllegalArgumentException(
                    "Rate must be in [0,10000]"
                );
            }
        }

        Money apply(Money amount) {
            Objects.requireNonNull(amount, "amount");
            BigInteger numerator = amount.minorUnits()
                .multiply(BigInteger.valueOf(basisPoints));
            return new Money(
                roundHalfUpNonNegative(numerator, BPS),
                amount.currency()
            );
        }
    }

    record PricingPolicy(Rate discountRate, Rate taxRate) {
        PricingPolicy {
            Objects.requireNonNull(discountRate, "discountRate");
            Objects.requireNonNull(taxRate, "taxRate");
        }
    }

    record OrderLine(
        String lineId, String sku, long quantity, Money unitPrice
    ) {
        OrderLine {
            lineId = Objects.requireNonNull(lineId, "lineId").strip();
            sku = Objects.requireNonNull(sku, "sku")
                .strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (lineId.isEmpty() || sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    record InvoiceDraft(
        String invoiceId,
        CurrencyCode currency,
        List<OrderLine> lines
    ) {
        InvoiceDraft {
            invoiceId = Objects.requireNonNull(
                invoiceId, "invoiceId"
            ).strip();
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (invoiceId.isEmpty() || lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invoice ID and lines are required"
                );
            }

            Set<String> ids = new HashSet<>();
            for (OrderLine line : lines) {
                if (!line.unitPrice().currency().equals(currency)) {
                    throw new IllegalArgumentException(
                        "Mixed currencies"
                    );
                }
                if (!ids.add(line.lineId())) {
                    throw new IllegalArgumentException(
                        "Duplicate line ID: " + line.lineId()
                    );
                }
            }
        }
    }

    record InvoiceLine(
        String lineId, String sku, long quantity,
        Money unitPrice, Money gross, Money discount, Money net
    ) {
        InvoiceLine {
            Objects.requireNonNull(lineId, "lineId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            Objects.requireNonNull(gross, "gross");
            Objects.requireNonNull(discount, "discount");
            Objects.requireNonNull(net, "net");

            if (lineId.isBlank() || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid invoice line"
                );
            }
            if (!gross.equals(unitPrice.times(quantity))
                    || !net.equals(gross.minus(discount))) {
                throw new IllegalArgumentException(
                    "Invoice line does not reconcile"
                );
            }
        }
    }

    record Invoice(
        String invoiceId,
        CurrencyCode currency,
        List<InvoiceLine> lines,
        Money subtotal,
        Money discount,
        Money net,
        Money tax,
        Money total
    ) {
        Invoice {
            Objects.requireNonNull(invoiceId, "invoiceId");
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(discount, "discount");
            Objects.requireNonNull(net, "net");
            Objects.requireNonNull(tax, "tax");
            Objects.requireNonNull(total, "total");

            if (invoiceId.isBlank() || lines.isEmpty()) {
                throw new IllegalArgumentException("Empty invoice");
            }

            Money sumGross = Money.zero(currency);
            Money sumDiscount = Money.zero(currency);
            Money sumNet = Money.zero(currency);
            String lastId = null;

            for (InvoiceLine line : lines) {
                if (lastId != null
                        && lastId.compareTo(line.lineId()) >= 0) {
                    throw new IllegalArgumentException(
                        "Lines must be sorted and have unique IDs"
                    );
                }
                lastId = line.lineId();

                sumGross = sumGross.plus(line.gross());
                sumDiscount = sumDiscount.plus(line.discount());
                sumNet = sumNet.plus(line.net());
            }

            if (!subtotal.equals(sumGross)
                    || !discount.equals(sumDiscount)
                    || !net.equals(sumNet)
                    || !subtotal.equals(discount.plus(net))
                    || !total.equals(net.plus(tax))) {
                throw new IllegalArgumentException(
                    "Invoice totals do not reconcile"
                );
            }
        }
    }

    private record GrossLine(OrderLine input, Money gross) {}

    private record RemainderShare(
        int index, BigInteger remainder
    ) {}

    // HALF_UP for non-negative numerator and positive denominator.
    private static BigInteger roundHalfUpNonNegative(
            BigInteger numerator, BigInteger denominator) {
        if (numerator.signum() < 0 || denominator.signum() <= 0) {
            throw new IllegalArgumentException("Invalid division inputs");
        }
        BigInteger[] qr = numerator.divideAndRemainder(denominator);
        return qr[1].shiftLeft(1).compareTo(denominator) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Allocate D proportionally by gross; tie-break by ID after sorting.
    private static BigInteger[] allocateDiscount(
            List<GrossLine> rows, Money subtotal, Money discount) {
        BigInteger[] allocated = new BigInteger[rows.size()];
        Arrays.fill(allocated, BigInteger.ZERO);

        if (subtotal.minorUnits().signum() == 0) {
            // Under this lesson's policy, discount when S=0 is also 0.
            return allocated;
        }

        BigInteger used = BigInteger.ZERO;
        List<RemainderShare> shares = new ArrayList<>();
        BigInteger denominator = subtotal.minorUnits();
        BigInteger d = discount.minorUnits();

        for (int i = 0; i < rows.size(); i++) {
            BigInteger numerator = d.multiply(
                rows.get(i).gross().minorUnits()
            );
            BigInteger[] qr =
                numerator.divideAndRemainder(denominator);

            allocated[i] = qr[0];
            used = used.add(qr[0]);
            shares.add(new RemainderShare(i, qr[1]));
        }

        // Sort descending by remainder, then ascending by lineId on ties.
        shares.sort(
            Comparator.comparing(RemainderShare::remainder)
                .reversed()
                .thenComparing(
                    share -> rows.get(share.index()).input().lineId()
                )
        );

        int leftover = d.subtract(used).intValueExact();
        for (int j = 0; j < leftover; j++) {
            int index = shares.get(j).index();
            allocated[index] = allocated[index].add(BigInteger.ONE);
        }
        return allocated;
    }

    // Functional core: reads only two immutable values.
    static Invoice createInvoice(
            InvoiceDraft draft, PricingPolicy policy) {
        Objects.requireNonNull(draft, "draft");
        Objects.requireNonNull(policy, "policy");

        List<GrossLine> rows = draft.lines().stream()
            .sorted(Comparator.comparing(OrderLine::lineId))
            .map(line -> new GrossLine(
                line,
                line.unitPrice().times(line.quantity())
            ))
            .toList();

        Money subtotal = rows.stream()
            .map(GrossLine::gross)
            .reduce(Money.zero(draft.currency()), Money::plus);

        Money discount = policy.discountRate().apply(subtotal);
        BigInteger[] shares =
            allocateDiscount(rows, subtotal, discount);

        // Local mutable List never handed out to caller.
        List<InvoiceLine> computed = new ArrayList<>();
        for (int i = 0; i < rows.size(); i++) {
            GrossLine row = rows.get(i);
            Money lineDiscount = new Money(
                shares[i], draft.currency()
            );
            Money lineNet = row.gross().minus(lineDiscount);

            computed.add(new InvoiceLine(
                row.input().lineId(),
                row.input().sku(),
                row.input().quantity(),
                row.input().unitPrice(),
                row.gross(),
                lineDiscount,
                lineNet
            ));
        }

        Money net = subtotal.minus(discount);
        Money tax = policy.taxRate().apply(net);
        Money total = net.plus(tax);

        // Invoice constructor re-verifies all equations.
        return new Invoice(
            draft.invoiceId(),
            draft.currency(),
            computed,
            subtotal,
            discount,
            net,
            tax,
            total
        );
    }

    public static void main(String[] args) {
        CurrencyCode vnd = new CurrencyCode("vnd");
        List<OrderLine> mutableCart = new ArrayList<>(List.of(
            new OrderLine("L02", " java ", 2, Money.of(125_000, vnd)),
            new OrderLine("L01", "FP", 1, Money.of(79_000, vnd)),
            new OrderLine("L03", "NOTE", 3, Money.of(19_500, vnd))
        ));

        InvoiceDraft draft = new InvoiceDraft(
            "INV-001", vnd, mutableCart
        );
        PricingPolicy policy = new PricingPolicy(
            new Rate(1_000), new Rate(800)
        );

        Invoice invoice = createInvoice(draft, policy);
        System.out.println(
            invoice.lines().stream()
                .map(InvoiceLine::lineId).toList()
        ); // [L01, L02, L03]

        System.out.println(invoice.subtotal().minorUnits()); // 387500
        System.out.println(invoice.discount().minorUnits()); // 38750
        System.out.println(invoice.net().minorUnits());      // 348750
        System.out.println(invoice.tax().minorUnits());      // 27900
        System.out.println(invoice.total().minorUnits());    // 376650

        // Mutating the original List must not change InvoiceDraft.
        mutableCart.clear();
        System.out.println(draft.lines().size()); // 3
        System.out.println(
            createInvoice(draft, policy).equals(invoice)
        ); // true
    }
}
~~~

### 8.2. An *Invariant-First* Design

The code intentionally checks reconciliation inside the `Invoice` constructor rather than merely trusting `createInvoice` to always be right. This ensures:

- Other code cannot easily construct an `Invoice` whose lines sum to 100 while subtotal says 99.
- Tests can deliberately attempt to build a mismatched invoice and verify it is rejected.
- If the allocation algorithm changes later, any line/total discrepancy is caught at **value construction time**.
- Across serialization/deserialization or factory changes, the invariants serve as living documentation of a valid invoice.

However, `Invoice` does not store the `Rate` policy used to re-verify discount/tax against the original rates; the constructor verifies **reconciliation** only. If issued invoices require full replay/auditing, persist the **pricing policy version, price table source, and required legal inputs** in the issuance snapshot/record.

### 8.3. Why Is It Still a Pure Function Despite Local Mutation?

`allocateDiscount` uses `BigInteger[] allocated` and an `ArrayList` to sort remainders; `createInvoice` uses `ArrayList<InvoiceLine> computed`. These structures:

- Are freshly allocated within a single call.
- Do not mutate inputs owned by the caller.
- Never escape as mutable references.
- Hold/transform only immutable records and `BigInteger`.
- Are protected with `List.copyOf` when creating `Invoice`.

Thus, **the observable behavior of `createInvoice` is a pure function** of its inputs, even though the implementation uses private mutation for calculation. Purity lies in the **input–output and side-effect contract**, not in banning every reassignable variable.

## 9. Manually Reconciling the Case Study

Lines after sorting by ID:

| ID | Gross | Allocated Discount | Net |
| --- | ---: | ---: | ---: |
| `L01` | 79,000 | 7,900 | 71,100 |
| `L02` | 250,000 | 25,000 | 225,000 |
| `L03` | 58,500 | 5,850 | 52,650 |
| **Total** | **387,500** | **38,750** | **348,750** |

Because the discount is 10%, each line happens to divide evenly into whole units; no remainder units need awarding. Still, the algorithm in section 7 handles fractional minor units cleanly.

~~~text
Invariant 1:
  79,000 + 250,000 + 58,500 = 387,500

Invariant 2:
  7,900 + 25,000 + 5,850 = 38,750

Invariant 3:
  71,100 + 225,000 + 52,650 = 348,750

Invariant 4:
  387,500 - 38,750 = 348,750

Invariant 5:
  348,750 × 8% = 27,900

Invariant 6:
  348,750 + 27,900 = 376,650
~~~

**Important observation:** `createInvoice` produces a verified result based on the **captured** input values. Lambda invocation order, `BigInteger` object identity, garbage collector runs, or compiler method inlining are not part of the invoice model.

## 10. Tracing a Case Requiring Rounding and Remainder Allocation

Pick three lines priced at **1 VND each** with `discountRate=3333 bps` and `taxRate=5000 bps`.

~~~text
Input (before sort):
  L-C: 1 VND
  L-A: 1 VND
  L-B: 1 VND

After sorting by ID:
  L-A: 1
  L-B: 1
  L-C: 1

Subtotal  S = 3
Discount  D = HALF_UP(3 × 3333 / 10000) = 1

Quota per line = 1/3.
Base per line  = 0.
Leftover       = 1.

Tie on lineId -> L-A receives 1.

L-A: gross=1, discount=1, net=0
L-B: gross=1, discount=0, net=1
L-C: gross=1, discount=0, net=1

Total Net = 2.
50% VAT   = HALF_UP(2 × 5000 / 10000) = 1.
Total     = 3.
~~~

If a developer rounded each line separately first and then summed them, all three discounts would be 0 and the invoice discount would fail to equal 1. Tests must distinguish the two methods instead of checking amounts only on "clean" inputs that hide rounding issues.

### 10.1. What If There Is Only One 1-VND Line with 50% Discount?

~~~text
S = 1
D = HALF_UP(1 × 5000 / 10000) = 1
N = 0
T = 0
P = 0
~~~

The HALF_UP rule gives a discount of one unit, **not 0**. If the business specifies HALF_EVEN, the result at the 0.5 boundary can differ; hence boundary tests are mandatory.

### 10.2. Invoice-Level Tax Is Not Allocated to Lines

The case study stores `Invoice.tax()` at the **invoice level**, without adding `tax` to each `InvoiceLine`. This is **intentional** to avoid implying an undefined per-line VAT allocation policy.

If per-line tax must be output, you must specify a second allocation algorithm (for example, weighted by **post-discount net**) with its own rounding/tie-breaker, exemptions, and domain tax rates. **Never blindly apply 8% to each line and expect the sum to match** the invoice-level tax.

## 11. State Diagram and Differences Between Draft, Invoice, and Payment

~~~text
Mutable cart (UI/ORM)
      |
      v
InvoiceDraft: snapshot of pricing lines
      |
      | createInvoice(draft, policy) — pure
      v
Invoice: amounts, taxes, and allocations fixed
      |
      | effects managed by shell
      v
Persisted invoice / Payment / Audit event
~~~

Do not treat `Invoice` like a mutable `ShoppingCart`. A cart can keep changing, whereas an **issued invoice** represents an event and calculation rules at a fixed point in time. If the policy changes, issue an **adjustment invoice** or a **new draft version** per legal/business rules; do not silently mutate amounts on an object serving as a historical record.

### 11.1. Functional Core and Imperative Shell

~~~java
// Core knows nothing about the database:
Invoice invoice = ImmutableInvoicePractice.createInvoice(
    draftSnapshot, pricingPolicy
);

// Calls below are boundary pseudocode, not part of the runnable file:
// repository.save(invoice);
// audit.recordInvoiceIssued(invoice.invoiceId(), invoice.total());
// paymentGateway.requestPayment(invoice.total());
~~~

Saving, auditing, and charging all have **side effects** and their own requirements for transactions, retries, idempotency, and system errors. They must not happen implicitly inside `Money` constructors or inside a `map` callback computing totals.

### 11.2. Unit Prices Must Be Snapshots, Not Live Catalog Reads

In the case study, `OrderLine` holds a **captured unit price**. There is no `repository.currentPrice(sku)` inside `createInvoice`. If a real system receives SKUs and looks up prices:

~~~text
Imperative shell:
  OrderRequest + CatalogSnapshot
    -> validate + build InvoiceDraft with explicit unitPrice

Functional core:
  InvoiceDraft + PricingPolicy -> Invoice
~~~

When prices change, a new request builds a new `InvoiceDraft` with the new unit prices; old invoices retain the prices applied when they were calculated. This prevents catalog reads at different timestamps from breaking reproducibility.

## 12. Structured Testing: From Examples to Invariants

Before writing tests, group goals into categories:

| Test Group | What Must Be Proven |
| --- | --- |
| Canonical example | 387,500 → discount 38,750 → VAT 27,900 → total 376,650 |
| Decimal/rounding | 0.5 HALF_UP; remainders allocated to the right lines |
| Invariants | Line sums = invoice totals; net + tax = total |
| Input validation | Reject quantity 0, duplicate IDs, currency mismatch |
| Immutability/aliasing | Mutating cart list after snapshot does not change InvoiceDraft/Invoice |
| Equivalence | Value-equal inputs produce `Invoice.equals` equivalent outputs |
| Canonical order | Permuting input does not change output when IDs and policy match |
| Large numbers | `BigInteger` avoids `long` overflow on multiplication/addition |
| Free goods | Price 0 is valid; subtotal and total are 0 when all items are free |
| Contract errors | `Invoice` constructor rejects unreconciled data |

With FP, testing does not only ask "what is the output?", it also asks "**were inputs mutated?**", "**does the function depend on hidden state?**", and "**do aggregate laws hold for all valid data?**"

## 13. JUnit Jupiter Test Suite for the Program

Place `ImmutableInvoicePracticeTest` in the **same package** as the main class and declare JUnit Jupiter in the project. The nested types have package-private visibility in the example, so tests in the same package can access them.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableInvoicePracticeTest {

    private static ImmutableInvoicePractice.CurrencyCode vnd() {
        return new ImmutableInvoicePractice.CurrencyCode("VND");
    }

    private static ImmutableInvoicePractice.PricingPolicy policy() {
        return new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(1_000),
            new ImmutableInvoicePractice.Rate(800)
        );
    }

    private static ImmutableInvoicePractice.InvoiceDraft sample() {
        var currency = vnd();
        return new ImmutableInvoicePractice.InvoiceDraft(
            "INV-001",
            currency,
            List.of(
                new ImmutableInvoicePractice.OrderLine(
                    "L02", "JAVA", 2,
                    ImmutableInvoicePractice.Money.of(125_000, currency)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L01", "FP", 1,
                    ImmutableInvoicePractice.Money.of(79_000, currency)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L03", "NOTE", 3,
                    ImmutableInvoicePractice.Money.of(19_500, currency)
                )
            )
        );
    }

    private static void hasUnits(
            long expected, ImmutableInvoicePractice.Money actual) {
        assertEquals(BigInteger.valueOf(expected), actual.minorUnits());
        assertEquals(vnd(), actual.currency());
    }

    @Test
    void sampleInvoiceHasCorrectTotals() {
        var result = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        hasUnits(387_500, result.subtotal());
        hasUnits(38_750, result.discount());
        hasUnits(348_750, result.net());
        hasUnits(27_900, result.tax());
        hasUnits(376_650, result.total());
    }

    @Test
    void lineDiscountsReconcileWithInvoiceDiscount() {
        var invoice = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        assertEquals(List.of("L01", "L02", "L03"),
            invoice.lines().stream()
                .map(ImmutableInvoicePractice.InvoiceLine::lineId)
                .toList());

        hasUnits(7_900, invoice.lines().get(0).discount());
        hasUnits(25_000, invoice.lines().get(1).discount());
        hasUnits(5_850, invoice.lines().get(2).discount());

        var sumDiscount = invoice.lines().stream()
            .map(ImmutableInvoicePractice.InvoiceLine::discount)
            .reduce(
                ImmutableInvoicePractice.Money.zero(vnd()),
                ImmutableInvoicePractice.Money::plus
            );
        assertEquals(invoice.discount(), sumDiscount);
    }

    @Test
    void tieOnRemainderUsesLineId() {
        var c = vnd();
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "TINY",
            c,
            List.of(
                new ImmutableInvoicePractice.OrderLine(
                    "L-C", "C", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L-A", "A", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L-B", "B", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                )
            )
        );
        var p = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(3_333),
            new ImmutableInvoicePractice.Rate(5_000)
        );

        var invoice = ImmutableInvoicePractice.createInvoice(draft, p);

        hasUnits(3, invoice.subtotal());
        hasUnits(1, invoice.discount());
        hasUnits(2, invoice.net());
        hasUnits(1, invoice.tax());
        hasUnits(3, invoice.total());

        assertEquals(List.of("L-A", "L-B", "L-C"),
            invoice.lines().stream()
                .map(ImmutableInvoicePractice.InvoiceLine::lineId)
                .toList());

        hasUnits(1, invoice.lines().get(0).discount());
        hasUnits(0, invoice.lines().get(1).discount());
        hasUnits(0, invoice.lines().get(2).discount());
    }

    @Test
    void halfUpRoundsExactlyOneHalfUp() {
        var c = vnd();
        var one = ImmutableInvoicePractice.Money.of(1, c);
        var half = new ImmutableInvoicePractice.Rate(5_000);

        hasUnits(1, half.apply(one));
        hasUnits(0, new ImmutableInvoicePractice.Rate(4_999)
            .apply(one));
    }

    @Test
    void freeGoodsRemainValidWithZeroSubtotal() {
        var c = vnd();
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "FREE", c,
            List.of(new ImmutableInvoicePractice.OrderLine(
                "F1", "GIFT", 50,
                ImmutableInvoicePractice.Money.zero(c)
            ))
        );
        var invoice = ImmutableInvoicePractice.createInvoice(
            draft,
            new ImmutableInvoicePractice.PricingPolicy(
                new ImmutableInvoicePractice.Rate(3_333),
                new ImmutableInvoicePractice.Rate(800)
            )
        );

        hasUnits(0, invoice.subtotal());
        hasUnits(0, invoice.discount());
        hasUnits(0, invoice.net());
        hasUnits(0, invoice.tax());
        hasUnits(0, invoice.total());
    }

    @Test
    void valueSnapshotsIgnoreLaterSourceListChanges() {
        var c = vnd();
        var source = new ArrayList<>(List.of(
            new ImmutableInvoicePractice.OrderLine(
                "L1", "JAVA", 2,
                ImmutableInvoicePractice.Money.of(100, c)
            )
        ));
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "SNAPSHOT", c, source
        );
        var p = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(0),
            new ImmutableInvoicePractice.Rate(0)
        );
        var before = ImmutableInvoicePractice.createInvoice(draft, p);

        source.clear();
        source.add(new ImmutableInvoicePractice.OrderLine(
            "L2", "DIFFERENT", 1,
            ImmutableInvoicePractice.Money.of(999, c)
        ));

        assertEquals(1, draft.lines().size());
        assertEquals(before,
            ImmutableInvoicePractice.createInvoice(draft, p));
        hasUnits(200, before.total());
    }

    @Test
    void invoiceAndDraftCollectionsCannotBeChanged() {
        var draft = sample();
        var invoice = ImmutableInvoicePractice.createInvoice(
            draft, policy()
        );

        assertThrows(UnsupportedOperationException.class,
            () -> draft.lines().clear());
        assertThrows(UnsupportedOperationException.class,
            () -> invoice.lines().clear());
    }

    @Test
    void permutingInputDoesNotChangeCanonicalInvoice() {
        var original = sample();
        List<ImmutableInvoicePractice.OrderLine> reversed =
            new ArrayList<>(original.lines());
        Collections.reverse(reversed);
        var shuffled = new ImmutableInvoicePractice.InvoiceDraft(
            original.invoiceId(), original.currency(), reversed
        );

        assertEquals(
            ImmutableInvoicePractice.createInvoice(original, policy()),
            ImmutableInvoicePractice.createInvoice(shuffled, policy())
        );
    }

    @Test
    void invalidDataAndCurrencyMixingAreRejected() {
        var c = vnd();
        var usd = new ImmutableInvoicePractice.CurrencyCode("USD");

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.Rate(10_001));
        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.OrderLine(
                "L", "SKU", 0,
                ImmutableInvoicePractice.Money.of(1, c)
            ));
        assertThrows(IllegalArgumentException.class,
            () -> ImmutableInvoicePractice.Money.of(-1, c));
        assertThrows(IllegalArgumentException.class,
            () -> ImmutableInvoicePractice.Money.of(1, c).plus(
                ImmutableInvoicePractice.Money.of(1, usd)
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.InvoiceDraft(
                "MIXED", c,
                List.of(new ImmutableInvoicePractice.OrderLine(
                    "L", "SKU", 1,
                    ImmutableInvoicePractice.Money.of(1, usd)
                ))
            ));
    }

    @Test
    void duplicateLineIdsAreRejectedWithoutChangingInput() {
        var c = vnd();
        var sameId = new ArrayList<>(List.of(
            new ImmutableInvoicePractice.OrderLine(
                "A", "SKU1", 1,
                ImmutableInvoicePractice.Money.of(10, c)
            ),
            new ImmutableInvoicePractice.OrderLine(
                "A", "SKU2", 1,
                ImmutableInvoicePractice.Money.of(20, c)
            )
        ));
        var before = List.copyOf(sameId);

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.InvoiceDraft(
                "DUP", c, sameId
            ));
        assertEquals(before, sameId);
    }

    @Test
    void forgedInvoiceTotalsAreRejected() {
        var valid = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.Invoice(
                valid.invoiceId(),
                valid.currency(),
                valid.lines(),
                valid.subtotal(),
                valid.discount(),
                valid.net(),
                valid.tax(),
                ImmutableInvoicePractice.Money.of(1, vnd())
            ));
    }

    @Test
    void veryLargeAmountDoesNotOverflowLong() {
        var c = vnd();
        BigInteger huge = BigInteger.TEN.pow(35);
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "HUGE", c,
            List.of(new ImmutableInvoicePractice.OrderLine(
                "H1", "BIG", Long.MAX_VALUE,
                new ImmutableInvoicePractice.Money(huge, c)
            ))
        );
        var zero = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(0),
            new ImmutableInvoicePractice.Rate(0)
        );

        var invoice =
            ImmutableInvoicePractice.createInvoice(draft, zero);
        assertEquals(
            huge.multiply(BigInteger.valueOf(Long.MAX_VALUE)),
            invoice.total().minorUnits()
        );
    }

    @Test
    void repeatablePureCalculationUsesValueEquality() {
        var draft = sample();
        var p = policy();

        var first = ImmutableInvoicePractice.createInvoice(draft, p);
        var second = ImmutableInvoicePractice.createInvoice(draft, p);

        assertEquals(first, second);
        // Do not require first == second: that is reference identity.
    }
}
~~~

### 13.1. Which Test Catches Which Bug?

| Test | Example Bug Caught |
| --- | --- |
| `sampleInvoiceHasCorrectTotals` | Computing VAT before discount, wrong 10%, or wrong addition |
| `lineDiscountsReconcileWithInvoiceDiscount` | Sum of line discounts differs from total discount |
| `tieOnRemainderUsesLineId` | Line-by-line rounding, non-deterministic tie-breaker |
| `halfUpRoundsExactlyOneHalfUp` | Using HALF_EVEN or truncating fractions wrongly |
| `freeGoodsRemainValidWithZeroSubtotal` | Division by 0 during allocation |
| `valueSnapshotsIgnoreLaterSourceListChanges` | Missing defensive copy of list into draft |
| `invoiceAndDraftCollectionsCannotBeChanged` | Exposing a mutable `ArrayList` externally |
| `permutingInputDoesNotChangeCanonicalInvoice` | Awarding remainders based on input traversal order |
| `invalidDataAndCurrencyMixingAreRejected` | Mixing currencies or invalid quantities |
| `duplicateLineIdsAreRejectedWithoutChangingInput` | Allowing duplicate IDs or mutating source during validation |
| `forgedInvoiceTotalsAreRejected` | Constructor allowing an unreconciled invoice |
| `veryLargeAmountDoesNotOverflowLong` | Calculating with `long` and overflowing |
| `repeatablePureCalculationUsesValueEquality` | Execution depending on call count or hidden state |

**Note:** This test suite is **illustrative test code**, not a substitute for an actual test run or dedicated QA. Within the scope of STEP 4, this document is authored and reviewed; compiling, running JUnit, and checking coverage and performance belong to a separately orchestrated test pass.

## 14. Property-Based Testing: Checking Laws Instead of a Single Invoice

A 387,500 VND invoice can be "clean" enough not to expose rounding bugs. Property-based testing (PBT) generates many inputs with non-negative money, positive quantities, uniform currencies, and valid rates to verify laws that **must hold for every valid invoice**.

### 14.1. Reconciliation Laws

For every invoice produced by `createInvoice`, check:

\[
\sum gross_i=S,\quad
\sum discount_i=D,\quad
\sum net_i=N,\quad
S-D=N,\quad N+T=P.
\]

In addition:

~~~text
each discount_i >= 0
each discount_i <= gross_i
each net_i >= 0
each money has invoice currency
lines sorted by unique lineId
0 <= discount rate <= 10000
0 <= tax rate <= 10000
~~~

These invariants can be checked even when the expected total is hard to compute by hand. Still, **do not rely solely on the implementation's own constructor invariants** to prove it correct: you need an **independent oracle** and concrete example tests to catch two bugs that might "cancel out."

### 14.2. Permutation Law

Because output is **sorted by `lineId`** and the allocation algorithm breaks ties by `lineId`, for any **permutation** of a set of `OrderLine` items with unique IDs:

~~~text
createInvoice(draft(lines), policy)
  ==
createInvoice(draft(permutation(lines)), policy)
~~~

within the same invoice ID, currency, unit prices, and policy. This is a *metamorphic property*. If a future requirement calls for **preserving cart encounter order**, this law must be revised; never force a product requiring entry order into canonical order just to make testing easier.

### 14.3. Identity Law for Rate 0

With discount rate 0:

~~~text
D = 0
N = S
lineDiscount_i = 0
lineNet_i = gross_i
~~~

With both discount rate and tax rate equal to 0:

~~~text
P = S
~~~

This is a very effective test for catching accidental tax or hidden fees.

### 14.4. 100% Discount Law

With discount rate `10000 bps`:

~~~text
D = S
N = 0
T = 0 for tax on net
P = 0
lineDiscount_i = gross_i
lineNet_i = 0
~~~

This property only holds under **this lesson's VAT-on-post-discount-net policy**. If there are shipping charges, minimum tax floors, or different tax rules, update the contract.

### 14.5. Monotonicity? Specify Which Variables Are Held Fixed

With a fixed subtotal and non-negative amounts, as **discount rate increases**, discount never decreases and net never increases. However, **total** can be affected by tax rounding on net, so you must verify the exact policy relationship rather than assuming the delta scales linearly like real numbers.

If product prices or tax rates change, you cannot simply assert the total stays unchanged. A property must state **which variables vary and which are held fixed**.

### 14.6. Data Generation and Counterexample Shrinking

A good generator produces:

- 1–100 lines, unique IDs, optionally permuted.
- Quantities 1, 2, 3, and very large boundary values.
- Unit prices 0, 1, 2, 3, and numbers leaving remainders when multiplied by rates.
- Discount/tax rates of 0, 1, 3333, 5000, 9999, 10000 bps.
- One currency per invoice, plus mixed-currency inputs to test rejection separately.

When a test fails, a PBT framework can **shrink** the failure down to a minimal counterexample like **three 1-unit lines with 3333 bps discount**. That is why "ugly" small values are essential alongside regular price datasets.

## 15. Metamorphic Testing and the Limits of Associativity

`BigInteger` addition is associative and has identity `ZERO`:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

Because of this, subtotal can be computed via sequential or parallel `reduce` over **immutable data**, yielding the same integer result:

~~~java
BigInteger subtotalUnits = lines.parallelStream()
    .map(line -> line.unitPrice().minorUnits()
        .multiply(BigInteger.valueOf(line.quantity())))
    .reduce(BigInteger.ZERO, BigInteger::add);
~~~

In this snippet, `lines` is a `List<OrderLine>` already validated to share a currency. `BigInteger::add` is exact integer addition; parallel reduction has no shared mutable accumulator.

### 15.1. However, Rounding Does Not Distribute Over Addition

Avoid asserting:

\[
\operatorname{round}(a r)+\operatorname{round}(b r)
=\operatorname{round}((a+b)r)
\]

for all \(a,b,r\). Counterexample:

~~~text
3 lines × 1 unit, r = 3333 bps:

sum(round(1 × r)) = 0 + 0 + 0 = 0
round(sum(1+1+1) × r) = 1
~~~

Therefore, **invoice-level discount and VAT** cannot be arbitrarily refactored into **line-level discount/VAT** merely because intermediate steps are written with `map`.

### 15.2. Pure Functions Do Not Guarantee Every Reordering Is Valid

Pure functions reduce side effects during composition; nevertheless, **the order of operations matters**: discount-then-tax differs from tax-then-discount in many cases. Non-commutative operations and rounding do not obey free distributive laws.

When refactoring in FP, you must prove **algebraic laws for the actual numeric types and rounding points** rather than merely proving "inputs are not mutated."

## 16. Distinguishing HALF_UP, HALF_EVEN, and Truncation

| Unrounded Value | Truncate Toward Zero (non-negative) | HALF_UP | HALF_EVEN |
| --- | ---: | ---: | ---: |
| 0.49 | 0 | 0 | 0 |
| 0.50 | 0 | 1 | 0 |
| 1.50 | 1 | 2 | 2 |
| 2.50 | 2 | 3 | 2 |
| 2.51 | 2 | 3 | 3 |

The case study **chooses HALF_UP**, without claiming HALF_UP is the legal default for all invoices. A system may need:

- Rounding by currency fraction digits.
- Line-level vs. invoice-level rounding.
- Different VAT, deduction, and tax-exemption rules.
- Variances from multiple tax rates, coupons, and shipping fees.
- Policies for negative totals or refund adjustments.

**The most important practice:** encode these decisions into **named, versioned value objects/policies**, rather than burying them in a few `Math.round` calls.

### 16.1. Why Does `BigDecimal` Still Require Discipline?

~~~java
var amount = new java.math.BigDecimal("1.00");
var rate = new java.math.BigDecimal("0.075");
var tax = amount.multiply(rate)
    .setScale(2, java.math.RoundingMode.HALF_UP);
~~~

`BigDecimal` represents decimal values accurately from **strings** in this example. Yet rounding (`scale=2`), rounding stages, subtraction/multiplication behavior, or avoiding `new BigDecimal(double)` still require an explicit policy. For a model using only integer bps and minor units, `BigInteger` makes reconciliation checks more direct.

### 16.2. Should You Round Line by Line and Sum?

You can, **if the contract specifies it**. However, changing from invoice-level rounding to line-level rounding requires:

1. Updating the algorithm and policy version.
2. Recomputing expected examples.
3. Updating allocation and VAT invariants.
4. Reviewing how refunds and credit notes are handled.
5. Updating APIs/schemas and audit trails for already-issued invoices.

Never just swap out a `round` function and assume all historical invoices remain consistent.

## 17. Multiple Promotions: Order and Calculation Basis Must Be Modeled

A system might support:

- Per-SKU discounts.
- A 10% invoice-wide coupon.
- A fixed-amount reduction.
- Exemptions for specific customer tiers.
- Threshold-gated promotions triggered by subtotal.

These rules **cannot be applied in an arbitrary order**.

### 17.1. Two-Coupon Example

Suppose subtotal is 1,000 units, with two rules:

~~~text
Coupon A: fixed reduction of 100 units
Coupon B: 10% off eligible amount at time of application
~~~

If A then B:

~~~text
1000 - 100 = 900
900 - 10% × 900 = 810
~~~

If B then A:

~~~text
1000 - 10% × 1000 = 900
900 - 100 = 800
~~~

The final totals **differ by 10 units**. Each individual transformation is pure, yet **composing them in different orders** yields different results. Purity does not make computations commutative.

### 17.2. Use a Policy with Explicit Ordering

Instead of burying rules in nested `if`s:

~~~text
PricingPolicy(version="2026-1"):
  1. Apply item-specific discounts
  2. Apply coupon to post-item-discount total
  3. Allocate invoice-level discount
  4. Determine tax basis
  5. Compute taxes
  6. Compute total payable
~~~

Each step is a **value transformation** with inputs, outputs, and invariants. A `sealed interface DiscountRule` can represent `FixedAmount`, `Percent`, `Threshold`, and `CategoryLimited`; the pipeline then applies the rules in a **versioned order**.

### 17.3. Fixed Discount Larger Than the Subtotal

A 200,000 VND coupon on a 100,000 VND invoice requires an explicit rule:

1. Cap the reduction at **0**, never producing a negative net.
2. Or reject the coupon as invalid.
3. Or issue a **credit balance** in a separate model.

Do not let `Money.minus` go negative and then try to "fix" it by allowing negative `Money` everywhere. In this case study, only 0–100% rates exist, so discount never exceeds subtotal.

### 17.4. Function Composition Should Keep Policy as Data

~~~java
// Pseudocode:
// PriceState afterItemRules = itemRules.apply(initial);
// PriceState afterOrderCoupon = orderCoupon.apply(afterItemRules);
// Invoice result = finalizeInvoice(afterOrderCoupon, taxPolicy);
~~~

When inputs are immutable values and each function returns **a new state**, inspecting intermediate steps or reproducing bugs is far easier than mutating `subtotal`, `discount`, and `tax` fields on a shared object.

## 18. Do Not Mix Currencies and Exchange Rates

In the `Money` model, equal numeric values in different currencies **do not share the same unit**:

~~~text
Money(1000, VND) != Money(1000, USD)
~~~

Note: `1000` in VND is **1,000 VND** in the example; `1000` minor units of USD is **10.00 USD** when using cents. Comparing two integers without checking currency is a **unit-of-measure bug**, akin to adding meters and kilograms.

### 18.1. If Currency Conversion Is Required

A proper conversion function needs at least:

~~~text
convert(
  sourceMoney,
  targetCurrency,
  exchangeRateSnapshot,
  conversionRoundingPolicy
) -> ConvertedMoney
~~~

`exchangeRateSnapshot` needs a timestamp, source, currency pair, and traceable precision. The `convert` function **can be pure** if all dependencies are passed as immutable values; **fetching the live exchange rate** from a bank/API is a shell side effect.

### 18.2. Issued Invoices Must Lock Their Currency

If an invoice was issued in VND, do not mutate its `Money` values into USD in place and treat it as the same document. You can generate a separate **converted display view** paired with the exchange rate/timestamp, or create an appropriate accounting entry. The original currency of the invoice must remain auditable.

### 18.3. Fraction Digits Vary by Currency

Do not assume every currency uses **two decimal places**: USD typically uses cents, whereas VND in the example uses whole dong. When serializing for an API, include **currency code, unit/scale, minor units**, or a standardized Money schema. Avoid sending a bare `1234` without specifying whether it represents 1,234 VND or 12.34 USD.

## 19. Tax and Rounding in Production Environments

The case study uses a **single VAT rate for the entire invoice**, calculated on post-discount net. Real systems can be much more complex:

| Scenario | Needed Addition to the Model |
| --- | --- |
| Tax rate per item category | `TaxCategory`/rate per line |
| Tax-exempt items | `TaxExemption` with reason/rule |
| Tax-inclusive pricing | Policy to extract tax from gross price |
| Multiple stacked taxes | Ordering rules and tax-on-tax |
| Coupons applying to select lines | Per-line eligibility/allocated discount |
| Shipping fees | `ShippingCharge` and separate tax basis |
| Line-item refunds | Reversible per-line tax/discount allocation |
| Statutory rounding rules | Versioned `RoundingPolicy` |
| Multiple jurisdictions | Jurisdiction, point of sale, effective date |

**Do not treat exercise formulas as legal tax standards**. Before real-world deployment, consult accounting requirements, applicable tax laws, and market-specific e-invoicing integrations.

### 19.1. Rounding Stage Is Business Data

Two rules:

~~~text
Rule A:
  round(sum(lineTaxUnrounded))

Rule B:
  sum(round(lineTaxUnrounded))
~~~

are not always equivalent. With multiple tax rates, total tax must be calculated per **tax bucket or line** depending on the contract before allocation. Persist the **policy version** so results can be reproduced after rules change.

### 19.2. Avoid Uncontrolled Floating-Point Division and Addition

`BigDecimal` can be a solid choice for complex tax formulas, provided you specify:

~~~text
input scale
calculation precision
RoundingMode
rounding stage
currency minor unit
policy effective date/version
~~~

An exact numeric type **does not carry tax law by itself**; your code must model and test those rules.

## 20. Taking Consistent Order Snapshots in Multithreaded Environments

`InvoiceDraft` holds an immutable `List` **after creation**, yet its upstream source may be a mutable shopping cart object.

~~~text
Thread A: reads quantity = 2
Thread B: updates SKU and quantity
Thread A: reads new SKU

Captured result could be:
  new SKU + old quantity
~~~

A new record built from that mix is **immutable**, yet may not represent a **business state that ever existed atomically**. That is the difference between:

- **Immutable result:** the created state does not change afterward.
- **Consistent snapshot:** fields are read from a single valid version/state under the contract.

### 20.1. Ways to Capture Data Safely

| Source | Appropriate Mechanism |
| --- | --- |
| Cart owned by a single thread | Convert directly to immutable draft |
| Mutable cart with multiple writers | Shared lock across all updates and snapshots |
| Versioned config/price tables | `AtomicReference<ImmutableSnapshot>` |
| ORM/database | Appropriate transaction isolation or version check |
| Distributed APIs | Data versioning and end-to-end consistency contract |

Do not treat `List.copyOf` as a "transaction" over a mutable object graph. It protects the **list structure once read**, not mutations occurring before or during the copy.

### 20.2. A Synchronized Boundary Pattern

~~~java
// Shell method pattern; not part of the runnable class.
//
// synchronized InvoiceDraft snapshotDraft() {
//     List<OrderLine> lines = mutableCart.stream()
//         .map(x -> new OrderLine(
//             x.lineId, x.sku, x.quantity, x.unitPriceSnapshot))
//         .toList();
//     return new InvoiceDraft(invoiceId, currency, lines);
// }
//
// Every writer to mutableCart must use the exact same lock.
~~~

If another component retains a reference to a mutable `CartLine` and mutates fields **without acquiring the lock**, snapshot consistency is no longer guaranteed. Protocol thread safety depends on **all** writers obeying ownership rules.

## 21. Issuing, Persisting, and Sending Invoices: Separating Side Effects from Computation

`createInvoice` **must not itself**:

- Generate invoice numbers from a database sequence.
- Read the issue date from a `Clock`.
- Check live inventory.
- Send emails or PDFs.
- Write the invoice and ledger entries to a database.
- Request payment collection from a payment gateway.

Those belong in the **imperative shell**, with dedicated error handling and transaction policies.

### 21.1. A Testable Flow Model

~~~text
1. Receive request
2. Authenticate/authorize
3. Validate input + capture catalog/cart snapshot
4. Determine invoice ID / policy version
5. createInvoice(draft, policy)           <-- pure
6. Persist invoice + related records     <-- effect
7. Commit transaction                    <-- effect
8. Publish audit/payment/email command   <-- effect
9. Return response                       <-- effect
~~~

Real deployments may need a **transactional outbox** or idempotency key so step 8 is neither lost nor duplicated on retries. Choosing the mechanism is a system architecture decision; a pure function does not magically provide exactly-once delivery.

### 21.2. Do Not Generate IDs or Read Clocks Inside the Pure Core

~~~java
// Avoid if purity is required:
// String id = UUID.randomUUID().toString();
// Instant createdAt = Instant.now();
// return new Invoice(id, ...);
~~~

Have the shell generate `invoiceId` and `issuedAt` according to protocol, then pass them in the request's **value snapshot**. That is why the case study accepts `InvoiceDraft.invoiceId` upfront instead of calling random or a clock inside.

### 21.3. Idempotency When Issuing Invoices

Suppose a client times out after the server already saved the invoice and retries the same request. If each attempt generates a new ID and saves a new record, the system can issue **two invoices** for one transaction.

You need a contract:

~~~text
(tenant, idempotencyKey, requestFingerprint)
  -> one stably recorded issuance outcome
~~~

This requires **transactions and uniqueness** at storage level, which cannot be solved merely by `Invoice.equals()` or an in-memory `Map`. The functional core helps because it is easy to **recompute and verify values**, while the shell enforces the issuance protocol.

### 21.4. Retries Must Not Recompute Against Live Prices Without Checking Policy

If a retry with the same request ID reads a **newer** price table on the second attempt, calculated amounts may differ despite the same idempotency key. You must lock the **snapshot/policy associated with the transaction**, or detect conflicts if the fingerprint changes. This is a clear case where explicit inputs and immutable snapshots make auditing simpler.

## 22. Adjustment Invoices, Refunds, and Versioning

Once an invoice is issued, changing an amount should never be:

~~~java
// Do not treat this as a valid way to amend a document:
// invoice.setTotal(newAmount);
~~~

Instead, the domain can model:

~~~text
IssuedInvoice(original immutable snapshot)
      |
      +--> CreditNote(refund/adjustment)
      |
      +--> CancellationEvent(reason)
      |
      +--> ReplacementInvoice(new snapshot, version)
~~~

**Why?** An invoice used for payment, accounting, or reconciliation must allow identifying the **original document**. Mutating a shared object referenced in multiple places alters history without leaving an event trail.

### 22.1. A Refund Is Not Implicitly Negative Money

The case study uses **non-negative** `Money` for collections. For refunds:

~~~text
CreditNote(
  originalInvoiceId,
  refundedAmount: Money(positive),
  reason,
  effectiveDate
)
~~~

or a `LedgerEntry` with explicit sign/debit/credit is much clearer than passing `Money(-1000)` through every function and hoping subtraction works out.

### 22.2. Discount Allocation Affects Refunds

If a customer returns a single line, the system must know **how much discount was applied to that line**. That is why `InvoiceLine` stores `discount` and `net` rather than only the grand total.

Under the largest remainder rule, a line may have received **1 extra unit** via tie-break; a line-item refund must use the **amounts actually issued for that line**, not recompute discounts across the remaining lines, which could introduce rounding discrepancies.

### 22.3. Version Policies and Rule Identifiers

`PricingPolicy` in the demo only holds discount/tax rates. A real document may require:

~~~text
policyId, policyVersion
catalogSnapshotId
roundingPolicyVersion
taxRuleVersion, jurisdiction
currencyScalePolicy
issuedAt
calculationAlgorithmVersion
~~~

This is **meaningful business metadata**, not mere technical logging; it lets you recalculate and explain numbers years after the software's algorithm has evolved.

## 23. API/JSON/ORM Boundaries and Mapping Pitfalls

`record Invoice` is a Java domain model, not automatically a complete JSON contract or database schema.

### 23.1. Monetary Amounts Over JSON

With very large `BigInteger` values, many JavaScript clients lose precision when parsing JSON numbers exceeding **2^53 − 1** into `Number`. Consider serializing minor units as **decimal strings** in an explicitly documented DTO:

~~~json
{
  "currency": "VND",
  "minorUnits": "376650"
}
~~~

This is a **suggested contract pattern**, not the default behavior of every Java serializer. APIs should document `minorUnits`, currency, scale, and version, and test round-trip serialization/deserialization.

### 23.2. Deserialization Must Pass Through Validation

A JSON payload might arrive as:

~~~json
{
  "invoiceId": "INV-001",
  "quantity": -3,
  "currency": "VND",
  "unitPriceMinorUnits": "12000"
}
~~~

`quantity=-3` must never become a valid `OrderLine`. The adapter must return a validation error per the API contract, never bypass constructors or silently flip it to 3.

### 23.3. Mutable ORM Entities Are Not Invoice Values

An ORM may require no-arg constructors, lazy proxies, and mutation for dirty-checking. Do not make the entire domain invoice mutable just to appease the ORM. Separate them:

~~~text
PersistenceEntity (ORM mapping / I/O)
      |
      | toImmutableValue()
      v
Invoice (domain value)
      |
      | toPersistenceModel()
      v
PersistenceEntity / commands
~~~

Choose clear transaction boundaries so a captured view never mixes fields from different data versions.

### 23.4. Formatting Money for Display

Do not use a record's `Money.toString()` as a customer-facing invoice format; it is only a default debug representation. A presentation adapter must define:

- Currency, locale, and formatting rules.
- Grouping separators and display units.
- Decimal places per currency.
- Handling errors or huge amounts.
- Any **display** rounding must never silently alter committed data values.

In real products, internal monetary amounts and display strings should stay separate, avoiding re-computing values by parsing formatted strings.

## 24. Performance and Memory Characteristics of Immutable Models

A frequent concern: "Isn't allocating new objects on every calculation too expensive?"

### 24.1. Real Costs

- `BigInteger.add`/`multiply` allocate new values, carrying CPU and allocation costs.
- `List.copyOf` or `stream().toList()` allocates the resulting collection.
- `sorted` over many lines typically costs around \(O(n\log n)\).
- Largest remainder allocation sorts lines by remainder: another \(O(n\log n)\) cost.
- Invariant checks in `Invoice` re-scan lines: an extra linear pass.

In return, **not mutating inputs** simplifies testing, allows exact replay, and prevents shared-state bugs across concurrent requests.

### 24.2. When to Optimize?

| Signal | Action |
| --- | --- |
| Few lines, moderate amounts | Prioritize clear code and verified invariants |
| Very many lines | Benchmark sort/allocation and enforce input limits |
| Heavy `BigInteger` allocation | Profile/benchmark with JMH before switching to `long` |
| Complex tax/discount policies | Separate stages and measure each operation |
| Repeated requests on identical snapshots | Memoize with immutable keys/values if hit rate justifies it |
| Database writes / API calls dominate latency | Optimize I/O and batching, not just the pure core |

`Money` must never silently overflow. If switching to `long` for performance, use `Math.addExact`/`Math.multiplyExact`, enforce business bounds, and test thoroughly; **never change numeric types merely because a microbenchmark runs faster**.

### 24.3. Parallel Execution Is Not Guaranteed to Be Faster

Subtotal is associative `BigInteger` addition and can mathematically run in parallel. However, a full invoice also requires:

1. Sorting by `lineId`.
2. Summing to determine the invoice-level discount.
3. Allocating remainders.
4. Computing line nets and tax.
5. Re-verifying invariants.

These steps have dependencies and overhead. For an invoice of a few dozen lines, `parallelStream()` rarely justifies the extra complexity. **Never share a mutable `ArrayList` accumulator** across workers and call it a functional optimization.

### 24.4. Immutable Inputs Facilitate Memoization

An `InvoiceDraft` holding an immutable `List<OrderLine>` can serve as a value-based cache key alongside `PricingPolicy` and any dependent snapshots if truly complete. Still:

- Hashing keys with many lines can be expensive.
- Caches need size bounds, TTLs, and versioning.
- Never omit policy version or catalog version from keys when results can change.
- Caching `Invoice` must never skip **issuance**, audit logging, or payment side effects in the shell.

Memoization is a performance optimization, **not a replacement for transactions or idempotency protocols**.

## 25. Common Invoice Design Mistakes

| Mistake | Likely Consequence | Correct Approach |
| --- | --- | --- |
| Storing money as `double` | Binary error, irreproducible rounding | Minor units + integers or `BigDecimal` with explicit policy |
| Adding money without currency check | Mixing USD and VND into nonsense | `Money` enforces matching currency |
| `record` holding caller's `ArrayList` | Source mutation changes invoice | `List.copyOf` and immutable elements |
| Using `Long::sum` for huge amounts | Silent overflow | Appropriate numeric type, `addExact`, or `BigInteger` |
| Rounding per line when spec is invoice-level | Line sums fail to match invoice total | Define rounding stage, allocate remainders |
| Allocating leftovers by thread execution order | Non-deterministic invoices | Break ties using stable business keys |
| Allocating remainders by arbitrary input order | Permuting list changes line values | Sort by `lineId`/explicit key |
| Computing only grand total | Hard to explain/refund per line | Store gross/discount/net per line |
| Overwriting `invoice.total` on cart edits | Destroys historical audit trail | Create versioned snapshots/adjustments |
| Reading live catalog inside `map` | Different lines may see different prices | Snapshot catalog/unit prices upfront |
| Generating UUID and clock in `createInvoice` | Same input gives different output | Generate in shell, pass snapshot to core |
| Sending email inside `map` or constructor | Retries duplicate effects, hard to roll back | Separate I/O into commands/workflows |
| Allowing `invoice.lines().add(...)` | Issued invoice gets mutated | Unmodifiable output, value objects |
| Returning `null` for missing price | NPE or fake 0 amount | Validation error / typed `Result` |
| Using `Math.round` without documenting policy | Readers cannot tell rounding rules | Explicit `RoundingPolicy`/rate/version |
| Guessing tax always applies to subtotal | Wrong when policy specifies post-discount net | Document explicit tax basis |
| Computing percentage discounts with floats | Hard to reconcile down to 1 minor unit | Basis points + integer rounding |
| Allowing duplicate line IDs on an invoice | Non-deterministic allocation/tie-break | Validate ID uniqueness |
| Tests checking only grand total | Misses wrong line discounts summing to right total | Check every line and invariant |
| Testing `before = source` | Expected value mutates via alias | Independent immutable value snapshots |
| Cache key omitting pricing policy | Price/time changes hit stale cached values | Include all dependencies/versions in key |
| Retries generating new invoice IDs | Double-issuing or double-charging | Idempotency at persistent boundary |
| Changing allocation algorithm without versioning | Refunds and audits drift over time | Persist policy/algorithm version |
| Comparing `Money` equality by units alone | Different currencies treated as equal | Value equality includes currency |
| Formatting `record.toString()` for customers | Unstable locale and schema | Currency-aware formatting adapter |

### 25.1. Debug with a Value Trace, Not Core Side-Effect Logs

When an invoice is off by 1 unit, inspect:

~~~text
each line's gross
subtotal
discountRate and rounded total discount
each line's quota/base/remainder
leftover and tie-break
line-level and invoice-level net
tax basis, taxRate, rounded tax
total and reconciliation equations
policy/algorithm version
~~~

An FP-idiomatic approach is letting the core return **typed intermediate values** or an immutable `PricingTrace` in diagnostic mode. The shell then decides whether to log the trace. Do not scatter `System.out.println` inside calculation functions and try to infer execution order from logs, especially under parallelism.

### 25.2. When Two Systems Compute Different Results

Compare in order:

1. Currency and minor-unit scale.
2. Unit prices and quantities per line.
3. Eligibility/discount policy version.
4. Application order of discounts and taxes.
5. Rounding stages and rounding mode.
6. Leftover allocation algorithm.
7. Tie-breaker and canonical ordering.
8. Tax exemptions, shipping, and fees.
9. Data snapshot/revision and deployed algorithm.

Comparing grand totals alone cannot tell whether the mismatch stems from **inputs**, **policy**, **rounding**, or **mutated data reads**.

## 26. Worked Practice Exercises

The following exercises progress from recognizing invariants to designing an invoice variant. For tax/discount questions, follow the **case study's rules**, not external tax laws.

### Exercise 1 — Representing a Price as Money

A product costs 42,000 VND. Express it using the lesson's value objects.

**Solution:**

~~~java
var vnd = new ImmutableInvoicePractice.CurrencyCode("VND");
var price = ImmutableInvoicePractice.Money.of(42_000, vnd);
~~~

The stored value is **42,000 VND minor units**, not a currencyless floating-point `42000.0`.

### Exercise 2 — Comparing Values, Not Identity

Two `Money` objects have `minorUnits=5000` and currency VND, but are two distinct instances. Are they equal?

**Solution:** Equal under `record.equals`. Do not use `==` to compare monetary meaning, as `==` checks reference identity.

### Exercise 3 — Mixing Currencies

Should `Money(VND,1000).plus(Money(USD,1000))` return `Money(2000,...)` or fail?

**Solution:** Throws `IllegalArgumentException` due to currency mismatch. To convert, you need an **exchange rate snapshot and conversion policy**; never directly add two currencies.

### Exercise 4 — Invalid Quantity

Why is `OrderLine("L1","JAVA",0,price)` rejected?

**Solution:** The purchase line contract requires `quantity > 0`. Zero-quantity lines may need to be filtered in an adapter or modeled as a distinct domain action; do not let zero-quantity lines enter the pipeline unintentionally.

### Exercise 5 — Pre-Discount Subtotal

Two lines: 3 × 20,000 VND and 2 × 15,000 VND. What is the subtotal?

**Solution:**

~~~text
3 × 20,000 = 60,000
2 × 15,000 = 30,000
Subtotal   = 90,000 VND
~~~

### Exercise 6 — Applying Discount and Tax

Subtotal = 100,000 VND; discount = 10%; VAT = 8% **on post-discount net**. Calculate the grand total.

**Solution:** Discount = 10,000; net = 90,000; VAT = 7,200; total = **97,200 VND**.

### Exercise 7 — Rounding Half a Unit

Amount = 1 unit, rate = 5000 bps. Under HALF_UP, what is the result?

**Solution:** \(1\times5000/10000=0.5\); HALF_UP yields **1 unit**. Integer division that truncates fractions would be wrong.

### Exercise 8 — Rounding Below Half

Amount = 1 unit, rate = 4999 bps.

**Solution:** 0.4999 → **0** units under HALF_UP. This pairs with Exercise 7 as a boundary test.

### Exercise 9 — Invoice Discount vs. Line Discounts Mismatch

Three 1-unit lines, rate 3333 bps. Compute the **invoice-level** discount and compare against line-by-line rounding.

**Solution:** Invoice-level discount is **1**; line-by-line rounding gives **0+0+0=0**. An allocation rule for the 1 leftover unit is mandatory to preserve invariants.

### Exercise 10 — Tie-Breaking During Allocation

Three lines with IDs `B`, `C`, `A`, each gross 1 unit. Total discount is 1 unit, and all remainders are tied. Which line gets 1?

**Solution:** Line `A`, because the tie-breaker is **ascending `lineId`**. The result does not depend on the input order `B,C,A`.

### Exercise 11 — Line Reconciliation

A line has gross 1000, discount 250, net 760. Is it valid?

**Solution:** No. `1000 - 250 = 750`, not 760. The `InvoiceLine` constructor must reject it per the invariant `net = gross − discount`.

### Exercise 12 — Invoice Reconciliation

Subtotal 5000, discount 1000, net 4000, VAT 320, total 4319. Is it valid?

**Solution:** No. `net+VAT=4320`, so total 4319 is invalid. The `Invoice` constructor must reject it even if all lines are valid.

### Exercise 13 — Immutability When Caller Mutates List

An `ArrayList<OrderLine>` is passed to `InvoiceDraft`. Then the caller invokes `clear()` on the list. What must happen?

**Solution:** `InvoiceDraft.lines()` preserves the original snapshot via `List.copyOf`, because `OrderLine` contains immutable components. Computed invoices remain unchanged too.

### Exercise 14 — Is a `record` Containing a List Automatically Deeply Immutable?

~~~java
record PriceBook(List<MutablePrice> prices) {}
~~~

**Solution:** No. The record holds a reference; both the `List` and `MutablePrice` can change. You must snapshot each value into an immutable record and copy the `List` structure, or enforce separate ownership.

### Exercise 15 — Values Exceeding `long`

Unit price is \(10^{30}\) units and quantity is `Long.MAX_VALUE`. Should you multiply using `long`?

**Solution:** No, the product overflows `long`. Use `BigInteger.valueOf(quantity).multiply(unitPriceMinorUnits)` and enforce memory/business limits if needed.

### Exercise 16 — VAT on Free Goods

Two lines with unit price 0; discount 25%, VAT 8%. Totals?

**Solution:** Subtotal 0, discount 0, net 0, VAT 0, total 0. The allocation algorithm **must not divide by subtotal 0**.

### Exercise 17 — Coupon Application Order

Subtotal 1000; compare fixed 100 off then 10% off against 10% off then fixed 100 off.

**Solution:**

~~~text
Fixed then percent: (1000 - 100) × 0.9 = 810
Percent then fixed: (1000 × 0.9) - 100 = 800
~~~

Composing two pure rules does not mean they commute.

### Exercise 18 — Different Tax Bases

Subtotal 100, discount 10%, VAT 8%; compare computing VAT on subtotal vs. on net.

**Solution:** Using whole-unit HALF_UP:

~~~text
VAT on subtotal: tax=8, post-discount total + tax = 98
VAT on net:      tax=7, total=97
~~~

The case study chooses **VAT on net**. Changing the tax basis alters the contract.

### Exercise 19 — Choosing Property Tests

Name four properties independent of specific invoice amounts.

**Solution:** `sum(gross)=subtotal`; `sum(discount)=discount`; `sum(net)=net`; `net+tax=total`. You can also include matching currency, line discounts within `0..gross`, unique IDs, and output sorted by ID.

### Exercise 20 — Permuting Cart Order

Reverse the input lines while keeping the same line IDs, prices, quantities, and policy. Does `createInvoice` change its output in this lesson?

**Solution:** No: output is sorted by `lineId`, allocation tie-breaking uses `lineId`, and addition uses associative `BigInteger`. If the business required preserving input order, the specification would differ.

### Exercise 21 — Can a Pure Function Have a Local `ArrayList`?

`allocateDiscount` uses a mutable List to sort remainders. Does that make `createInvoice` impure?

**Solution:** Not automatically. Both the list and array are **local**, leak no references, do not mutate inputs, and results never depend on call history. What matters is **observable behavior**, not banning every assignment.

### Exercise 22 — Why Not Call the Database Inside `map`?

Another implementation computes `line.unitPrice = repository.currentPrice(sku)` while mapping each line. What is the problem?

**Solution:** Prices can change between lines, making results depend on external state and timing. The shell must capture a **catalog snapshot/price quote** first, and the core calculates over consistent values.

### Exercise 23 — Retries and Idempotency

A client retries the same request due to a timeout. If the server generates a new invoice ID and saves again, what is the risk?

**Solution:** Two invoices or payments could be created for one request. You need an idempotency key, storage-level uniqueness/transactions, and request/snapshot/policy pinning per transaction. A pure core does not automatically guarantee exactly-once execution.

### Exercise 24 — Per-Line Refunds

A line received 1 extra unit of discount via largest remainder. When refunding that line, should you recompute the invoice-wide discount **after removing the line**?

**Solution:** Not by default. Refunds must rely on the **values recorded on the issued invoice** and adjustment rules; otherwise fresh rounding could alter the refunded amount. Use a `CreditNote` domain type or adjustment record.

### Exercise 25 — Serializing `BigInteger`

An invoice has `minorUnits = 99999999999999999999999`. Why shouldn't you assume every JavaScript client reads this JSON number accurately?

**Solution:** JavaScript `Number` only represents all integers accurately up to `2^53-1`; larger numbers lose precision. Use an explicit schema, such as serializing minor units as **decimal strings** and validating on the client.

### Exercise 26 — Per-Line Tax Calculation

Why does `InvoiceLine` in the case study have no `tax` field?

**Solution:** The lesson's policy only computes VAT at the **invoice level on post-discount net**. To add per-line tax, you must specify **tax categories, rates, rounding, and tax allocation** so line sums reconcile with the invoice. Never calculate per-line and assume it always equals invoice-level calculation.

### Exercise 27 — Policy Versioning

Next year the company switches discount allocation from largest remainder to line-level rounding. Can old invoices be recomputed under the new policy and treated as the originals?

**Solution:** No. The new algorithm can alter line discounts or totals. You must persist the **policy/algorithm version of issued invoices**, and create traced/versioned records when adjustments are needed.

### Exercise 28 — Testing Constructor Against Forged Values

Why test constructing an `Invoice` directly with `total=1` even when all other fields are valid?

**Solution:** To prove invariants are enforced directly in the **constructor**, not merely achieved accidentally by `createInvoice`. This prevents another adapter or test from building unreconciled domain data.

### Exercise 29 — Requirement Variant

Design a `ShippingCharge` of 15,000 VND added **after discount** and **before VAT**, assuming shipping is also subject to VAT.

**Suggested solution:**

~~~text
subtotalOfGoods = S
goodsDiscount   = D
goodsNet        = S - D
shipping        = 15,000
taxBasis        = goodsNet + shipping
VAT             = roundHalfUp(taxBasis × taxRate)
total           = taxBasis + VAT
~~~

Model `ShippingCharge` as a separate value object rather than stuffing it into a fake `OrderLine` SKU. Update `Invoice` invariants and total tests, especially if shipping carries a separate tax rate or is non-discountable.

### Exercise 30 — Architecture Variant

A service needs to export an invoice PDF and send an email. Which steps belong in the core, and which belong in the shell?

**Solution:** The core constructs the immutable `Invoice` and presentation values; the shell fetches current data/policy, assigns IDs, saves in a transaction, renders the PDF, sends emails or writes to an outbox, and manages retries/idempotency. **Do not perform I/O in `createInvoice`**. Formatting helpers can use pure functions, while reading fonts/files, writing PDFs, and emailing remain effects.

## 27. Exercise Completion Checklist

Before applying this model in a real system, verify:

1. **Do all monetary amounts have explicit currency and minor units?**
2. **Are `double` values avoided for monetary decisions?**
3. **Is `CurrencyCode` validated against supported currencies?**
4. **Are quantities, SKUs, line IDs, and unit prices validated at creation?**
5. **Are mixed currencies rejected within an invoice?**
6. **Are inputs left unmutated inside `createInvoice`?**
7. **Do `InvoiceDraft` and `Invoice` defensively copy Lists?**
8. **Are all List elements genuinely immutable, including nested components?**
9. **Are zero-price/zero-subtotal cases handled without division by 0?**
10. **Are rounding mode, rate basis, and rounding stages specified?**
11. **Is discount computed at invoice or line level per policy?**
12. **When allocating discount, does `sum(lineDiscount)` equal total D?**
13. **Is remainder tie-breaking deterministic and tested?**
14. **Does `lineNet = lineGross − lineDiscount` hold for every line?**
15. **Does `sum(lineGross) = subtotal`?**
16. **Does `sum(lineNet) = net`?**
17. **Does `subtotal − discount = net`?**
18. **Does `net + tax = total`?**
19. **Are VAT basis and rate verified?**
20. **Are 0, 1, 2, 3 unit values and half-unit boundaries tested?**
21. **Are huge `BigInteger` values tested to prevent `long` overflow?**
22. **Are duplicate IDs, quantity=0, and out-of-bounds rates tested?**
23. **Does line permutation preserve results when canonical order is required?**
24. **Are input preservation and output unmodifiability tested?**
25. **Are mutable sources captured consistently under concurrent writers?**
26. **Are exchange rates, unit prices, and policy versions captured before calculation?**
27. **Does the core avoid clocks, databases, random generators, and external I/O?**
28. **Do ID generation, persistence, payment, and auditing live in the shell?**
29. **Are idempotency, transactions, and retries handled on issuance?**
30. **Are policy/algorithm versions persisted for audits and refunds?**
31. **Is there an exact JSON schema for `BigInteger` and currency/scale?**
32. **Are per-line refunds based on issued values rather than arbitrary recomputation?**
33. **Are benchmarks, input size limits, and resource monitoring in place?**
34. **Are example tests written independently of the implementation?**
35. **Are property-based and metamorphic tests checking reconciliation laws?**

## 28. Summary: An Invoice Is a Value Proven by Invariants

An invoice should not be an object full of arbitrarily mutable fields. It is **the result of a chain of rules**, with explicit **currency units**, **rounding stages**, **allocation rules**, **policy application order**, and **reconciliation equations**.

~~~text
           CONSISTENTLY CAPTURED INPUT
            +--------------------+
            | InvoiceDraft       |
            | Currency + Lines   |
            | PricingPolicy      |
            +--------------------+
                       |
                       v
              PURE FUNCTIONAL CORE
           +-------------------------+
           | Money / Rate            |
           | gross -> subtotal       |
           | discount -> allocation  |
           | net -> tax -> total     |
           | invariant verification  |
           +-------------------------+
                       |
                       v
               IMMUTABLE INVOICE
           +-------------------------+
           | sum(gross) = subtotal   |
           | sum(discount) = D       |
           | sum(net) = net          |
           | subtotal - D = net      |
           | net + tax = total       |
           +-------------------------+
                       |
                       v
                IMPERATIVE SHELL
           Persist / Audit / Payment
~~~

When designing with Functional Programming, we **do not need to eliminate every mutable variable**: local arrays and accumulator lists inside the allocation algorithm are still fine, provided they **do not mutate source data and leak no mutable references**. What matters is that every call to `createInvoice(draft, policy)` with **identical input values** produces **identical value outputs**, easy to test and replay.

At the same time, purity alone does not solve accounting, legal compliance, concurrency, or distributed transactions. Side effects such as reading prices, assigning invoice IDs, saving to a database, charging payments, rendering PDFs, and sending emails need **explicit boundaries and protocols**, with data versioning and idempotency where required.
