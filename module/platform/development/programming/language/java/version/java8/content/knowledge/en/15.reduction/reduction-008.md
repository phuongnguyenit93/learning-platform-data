# Integer Overflow and Floating-Point Rounding Error in Reduction

**Topic:** Java 8 → Reduction → Integer overflow and floating-point rounding error.

In Java Stream, **reduction** combines multiple elements into a single result, such as a sum, product, average, or maximum value. A calculation that looks mathematically sound can produce the wrong result when represented with **int**, **long**, **float**, or **double**. Two distinct categories of issues must be recognized:

- **Integer overflow:** the mathematical value exceeds the range representable by a fixed-width integer type; ordinary integer addition/multiplication does not automatically throw an error and can wrap around to a different value.
- **Floating-point rounding error:** a decimal number or intermediate result cannot be represented exactly in binary, so operations round and evaluation order affects the result.

These remain issues in modern Java. The Stream methods and numeric libraries presented here remain supported. Standalone examples run on **Java 17+**.

## 1. How Does a Summing Reduction Work?

The three approaches below share the same intent of summing the elements of an **int** Stream:

~~~java
int a = java.util.stream.IntStream.of(2, 3, 5).sum();
int b = java.util.stream.IntStream.of(2, 3, 5)
        .reduce(0, Integer::sum);
int c = java.util.stream.IntStream.of(2, 3, 5)
        .reduce(0, (left, right) -> left + right);
~~~

These are illustrative snippets (not three standalone programs); all three variables equal **10**. **sum()** is a specialized terminal operation, whereas **reduce(identity, accumulator)** is the general variant:

~~~text
Source → intermediate operations → terminal reduction
2, 3, 5                           → ((0 + 2) + 3) + 5 = 10
        identity = 0                 accumulator = add two values
~~~

For integer types, **0** is the identity for addition, and **1** is the identity for multiplication. With **Stream.reduce(...)** used in parallel, the combining operation must be **associative**, **stateless** (independent of external state), and **non-interfering** (not modifying the source). The system can split data into multiple branches and merge intermediate results in groupings different from the order visible in code.

Key point to remember: **reduce does not automatically make operations safe from numeric range limits or more accurate against rounding error.** Results are governed by the data type and the actual addition operation used.

## 2. Integer Overflow: Results Exceeding int/long Range

| Java type | Bits | Range |
|---|---:|---|
| **int** | 32 | -2,147,483,648 to 2,147,483,647 |
| **long** | 64 | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

For example, the mathematical operation **2,147,483,647 + 1 = 2,147,483,648** no longer fits in the **int** range. Java uses two's complement integers: in ordinary integer addition, bits beyond the range are discarded, so the **int** result becomes **-2,147,483,648**.

~~~java
int wrapped = Integer.MAX_VALUE + 1;
// wrapped == Integer.MIN_VALUE (-2147483648)
~~~

This behavior also occurs in reductions using ordinary integer addition:

~~~java
int wrong = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .sum();
// wrong == -2147483648
~~~

**IntStream.sum()**, **IntStream.reduce(0, Integer::sum)**, and **Collectors.summingInt(...)** have no built-in overflow checking for integer sums. **LongStream.sum()** and ordinary **long** addition also risk overflow if the sum is genuinely too large for **long**. Switching from **int** to **long** widens the range, but does not provide arbitrary-precision integers.

The danger is that the program **keeps running**, usually without an exception. The corrupted value can flow onward into statistics, budget limits, or business rules.

### 2.1. Widen the Type Before Computing

If the inputs are **int**, yet you know the resulting sum may exceed **int** while still fitting in **long**, convert elements to **long before adding**:

~~~java
long total = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum();
// total == 2147483648L
~~~

With a list of objects, you can use **mapToLong(...)** to establish the summation type:

~~~java
// Assume quantities has type List<Integer>
long total = quantities.stream()
        .mapToLong(Integer::longValue)
        .sum();
~~~

The snippet above is an illustration depending on the variable **quantities** declared at the call site.

**Be careful when casting during intermediate calculations:**

~~~java
int x = 1_500_000_000;
int y = 2;

// Wrong intent: int multiplication already overflowed before casting to long.
long tooLate = (long) (x * y);

// Correct: perform the multiplication in long.
long widened = (long) x * y;
// widened == 3000000000L
~~~

General rule: **cast to a sufficiently wide type before any operation at risk of overflow**, including inside **map**, **filter**, **reduce**, or per-line monetary expressions. If the sum itself may exceed **long**, choose **BigInteger** or redesign the data domain.

### 2.2. Detecting Overflow with Math.*Exact

The **Math** library provides range-checking methods, such as:

- **Math.addExact(int, int)** and **Math.addExact(long, long)**.
- **Math.subtractExact(...)**, **Math.multiplyExact(...)**.
- **Math.toIntExact(long)** when narrowing a **long** to **int**.

When out of range, these methods throw **ArithmeticException**. For integer sums, use:

~~~java
int checked = java.util.stream.IntStream
        .of(1_000_000_000, 1_000_000_000)
        .reduce(0, Math::addExact);
// checked == 2000000000
~~~

If **1,000,000,000** is added again, the reduction can throw **ArithmeticException** rather than returning an unexpected negative sum. This is appropriate when **overflow must be treated as an error**, to be surfaced or handled explicitly at the business layer.

**Important limitation:** **Math.addExact** checks **every intermediate addition**, not only the final sum. Given the sequence **[Integer.MAX_VALUE, 1, -1]**, the final mathematical sum equals **Integer.MAX_VALUE** and fits within **int**. Yet a sequential left-to-right reduction will throw an exception right at the step **MAX_VALUE + 1**. When running in parallel, different grouping can also change where the error appears. Therefore, do not use **Math.addExact** as the sole check for whether the *final sum* fits in range if intermediate sums can exceed bounds; compute in a sufficiently wide type or **BigInteger** and check when converting back to the target type.

### 2.3. BigInteger for Large or Unbounded Integer Sums

**BigInteger** is an arbitrary-precision integer, limited in practice only by system resources. For data capable of exceeding **long**:

~~~java
java.math.BigInteger total = java.util.stream.Stream
        .of("9223372036854775807", "1")
        .map(java.math.BigInteger::new)
        .reduce(java.math.BigInteger.ZERO,
                java.math.BigInteger::add);
// total.toString() == "9223372036854775808"
~~~

**BigInteger.ZERO** is the identity; **BigInteger::add** adds integers accurately without fixed-width overflow. **BigInteger** is immutable, making it well suited to pure functional reductions, including when partitioned for parallel processing.

If you need to narrow the result back to **int** or **long**, use **intValueExact()** or **longValueExact()** to verify range. **intValue()** and **longValue()** can silently drop high-order bits; avoid them when data must remain exact.

Use **BigInteger** only when truly needed: objects and arbitrary-precision arithmetic have higher memory/CPU costs than primitive types.

## 3. Floating-Point Error: Why 0.1 + 0.2 Does Not Exactly Equal 0.3

**float** and **double** use IEEE 754 binary floating-point representation. **double** has 53 bits of significand precision (approximately 15–17 significant decimal digits), yet **cannot store every decimal fraction exactly**, such as **0.1** and **0.2**.

~~~java
double result = 0.1 + 0.2;
System.out.println(result);
// 0.30000000000000004
~~~

This value is not a Stream-specific bug; it appears in ordinary addition. A reduction summing many numbers can **accumulate rounding error**. This matters when computing scientific figures, ratios, measured totals, or monetary amounts.

Properties to distinguish:

1. **Integer overflow:** the result wraps to another value within the integer type's range due to discarding high bits.
2. **Floating-point rounding error:** the result may still be finite yet differ from the mathematical result due to rounding.
3. **Floating-point overflow:** the result can become **Infinity** or **-Infinity** when magnitude exceeds representable range.
4. **NaN:** the special "Not a Number" value can propagate during computation (e.g., **Infinity + -Infinity**).

**double** does not wrap around like **int** when exceeding bounds. **Math.addExact** also has no **double** overload to turn floating-point addition into exact decimal addition.

### 3.1. Addition Is No Longer Strictly Associative with double

In real mathematics, addition is associative:

~~~text
(a + b) + c = a + (b + c)
~~~

However, with **double** operations rounded after each step, two groupings can differ:

~~~java
double firstOrder = java.util.stream.DoubleStream
        .of(1e16, 1.0, -1e16)
        .reduce(0.0, Double::sum);

double secondOrder = java.util.stream.DoubleStream
        .of(1e16, -1e16, 1.0)
        .reduce(0.0, Double::sum);

// firstOrder == 0.0
// secondOrder == 1.0
~~~

In the first order, when adding **1e16 + 1.0**, the number **1.0** is too small relative to the unit in the last place near **1e16** and is lost. Subtracting **1e16** afterwards yields **0.0**. In the second order, the two large numbers cancel first, so **1.0** remains.

Because floating-point addition is not strictly associative, **reduce(0.0, Double::sum)** does not completely satisfy the mathematical condition of an associative reducer. On parallel streams, partitioning and merging can alter rounding steps. Therefore, **never promise bitwise invariance for double reductions simply because the inputs are identical**.

### 3.2. DoubleStream.sum() Differs from reduce(0.0, Double::sum)

**DoubleStream.sum()** is a specialized operation for summing **double** elements. Per the Java API, the summation execution **is not bound to a fixed order**. Java may use **compensated summation** or other algorithms to reduce error compared to naive sequential **double** addition.

Thus, in ordinary code wanting to sum **double** values, **prefer DoubleStream.sum()** so the library has the opportunity to use accuracy-improving algorithms:

~~~java
double estimate = java.util.stream.DoubleStream
        .of(0.1, 0.2, 0.3)
        .sum();
~~~

Do not claim **estimate** has an exact decimal representation of **0.6** in every implementation, nor claim it equals the result of **reduce(0.0, Double::sum)**. **DoubleStream.sum()** can return different results if summation order or execution algorithm changes, even for identical inputs.

If a sum of very large finite numbers overflows, the result or intermediate sums can become infinite; if the input contains **NaN**, the sum returns **NaN**. When summing opposite-signed infinities, the result can become **NaN**. Check the input domain and the business meaning of non-finite values, rather than treating every **double** as an ordinary measurement.

### 3.3. Difference Between Accuracy and Reproducibility

- **Numerical accuracy:** how close the result is to the true mathematical sum.
- **Reproducibility:** whether re-running with the same data produces the exact same result bits.
- **Business correctness:** whether the error is acceptable under the domain's units, tolerance, or regulations.

One algorithm may have lower error yet not guarantee the same summation order; a sequential reduction with a fixed order may be more reproducible yet still have significant error. If you need decimal values **exact to business units**, usually choose **BigDecimal** or integers representing the smallest unit instead of relying on a **double** summation algorithm.

## 4. BigDecimal: Exact Decimal Arithmetic Matching Input Values

**BigDecimal** is an arbitrary-precision decimal type; it can represent **0.1**, **0.2**, and their sum **0.3** exactly if constructed from decimal text:

~~~java
java.math.BigDecimal decimalTotal = java.util.stream.Stream
        .of("0.1", "0.2")
        .map(java.math.BigDecimal::new)
        .reduce(java.math.BigDecimal.ZERO,
                java.math.BigDecimal::add);
// decimalTotal.toPlainString() == "0.3"
~~~

**Choosing the right construction method is key:**

| Construction | Meaning |
|---|---|
| **new BigDecimal("0.1")** | Exact decimal number 0.1 |
| **BigDecimal.valueOf(0.1)** | Converts from the canonical string representation of double 0.1 to BigDecimal; in this case 0.1 |
| **new BigDecimal(0.1)** | Preserves the exact binary value close to 0.1 stored in double, not decimal 0.1 |
| **new BigDecimal(0.1 + 0.2)** | Preserves the previously rounded double result; does not repair the inaccurate addition |

When inputs are inherently decimal numbers from an API/database (such as invoices), convert directly from **String** or an appropriate decimal type at the source. **Converting to BigDecimal after already adding inaccurately with double cannot recover lost precision.**

With **BigDecimal::add** without passing a rounding **MathContext**, adding decimal values can be treated as exact addition suitable for reduction. However, if you apply a rounding mode on **every addition** via **add(other, mathContext)**, addition order can affect the result; design a consistent rounding rule.

**BigDecimal does not automatically decide the number of decimal places for money.** Apply **setScale(...)** or domain rounding rules at the appropriate step; decimal division without a finite expansion may require specifying **scale** and **RoundingMode**.

A note when comparing results:

~~~java
new java.math.BigDecimal("0.30")
        .compareTo(new java.math.BigDecimal("0.3")) == 0; // true

new java.math.BigDecimal("0.30")
        .equals(new java.math.BigDecimal("0.3")); // false
~~~

**equals** distinguishes scale, whereas **compareTo** compares numerical value. Do not use **equals** for two decimals of different scales if business logic only cares about numeric value.

## 5. Complete Runnable Example: Identifying, Detecting, and Fixing Bugs

Save the full code as **ReductionPitfalls.java**:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ReductionPitfalls {
    public static void main(String[] args) {
        int wrapped = IntStream.of(Integer.MAX_VALUE, 1).sum();
        System.out.println("int sum = " + wrapped);

        try {
            int checked = IntStream.of(Integer.MAX_VALUE, 1)
                    .reduce(0, Math::addExact);
            System.out.println(checked);
        } catch (ArithmeticException exception) {
            System.out.println("checked overflow");
        }

        long widened = IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream()
                .sum();
        System.out.println("long sum = " + widened);

        BigInteger bigTotal = IntStream.of(Integer.MAX_VALUE, 1)
                .mapToObj(value -> BigInteger.valueOf(value))
                .reduce(BigInteger.ZERO, BigInteger::add);
        System.out.println("big sum = " + bigTotal);

        System.out.println("0.1 + 0.2 = " + (0.1 + 0.2));

        double orderA = DoubleStream.of(1e16, 1.0, -1e16)
                .reduce(0.0, Double::sum);
        double orderB = DoubleStream.of(1e16, -1e16, 1.0)
                .reduce(0.0, Double::sum);
        System.out.println("order A = " + orderA);
        System.out.println("order B = " + orderB);

        BigDecimal decimal = Stream.of("0.1", "0.2")
                .map(BigDecimal::new)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println("decimal = " + decimal.toPlainString());
    }
}
~~~

In the directory containing the file:

~~~bash
javac -encoding UTF-8 ReductionPitfalls.java
java ReductionPitfalls
~~~

**Deterministic stdout:**

~~~text
int sum = -2147483648
checked overflow
long sum = 2147483648
big sum = 2147483648
0.1 + 0.2 = 0.30000000000000004
order A = 0.0
order B = 1.0
decimal = 0.3
~~~

Breakdown of the points in the output:

1. **int sum** overflowed, turning negative even though both inputs were positive.
2. **checked overflow** appeared because **Math.addExact** caught the out-of-range addition.
3. **long sum** and **big sum** both accurately represent the mathematical value **2,147,483,648**.
4. **0.1 + 0.2** illustrates binary representation error.
5. **order A/B** shows how addition order in a floating-point reduction can lose or retain a small number.
6. **decimal** represents decimal addition accurately because inputs were constructed directly from strings.

Each test creates **a new Stream**. A Stream that has already run a terminal operation like **sum()** or **reduce()** cannot be consumed a second time.

## 6. Business Example: Monetary Total in Smallest Units

An effective approach when business units have a fixed number of decimal places is to use **long** representing **the smallest unit** (e.g., cents), compute and check for overflow, and only format when displaying. Java 17+ example, saved as **MoneyReductionExample.java**:

~~~java
import java.math.BigDecimal;
import java.util.List;

public class MoneyReductionExample {
    record Line(long unitPriceCents, int quantity) {}

    public static void main(String[] args) {
        List<Line> lines = List.of(
                new Line(1999, 2),
                new Line(450, 1)
        );

        long totalCents = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceCents(), (long) line.quantity()))
                .reduce(0L, Math::addExact);

        BigDecimal amount = BigDecimal.valueOf(totalCents, 2);
        System.out.println("cents = " + totalCents);
        System.out.println("amount = " + amount.toPlainString());
    }
}
~~~

~~~bash
javac -encoding UTF-8 MoneyReductionExample.java
java MoneyReductionExample
~~~

~~~text
cents = 4448
amount = 44.48
~~~

- **Math.multiplyExact** guards multiplying unit price by quantity.
- **Math.addExact** guards accumulating the running total.
- **BigDecimal.valueOf(totalCents, 2)** represents the value with two decimal places, bypassing **double**.
- **record** in the example is Java 16+ syntax; choosing smallest-unit integers and overflow-checking methods remains relevant in modern Java.

This approach works well when the unit system is clearly defined and the value domain fits in **long**. If there are exchange rates, taxes, interest, fractions smaller than the stored unit, or complex rounding rules, you need a **BigDecimal** model with scale and **RoundingMode** per business requirements. If quantities or intermediate amounts may exceed **long**, use arbitrary-precision numbers or handle separately.

## 7. Choosing Numeric Types and Reduction Strategies

| Need | Option to consider | Conditions/warnings |
|---|---|---|
| **int** sum guaranteed within range | **IntStream.sum()** | Must have trustworthy input bounds; does not detect overflow |
| Sum of **int**s that may exceed int but fit in long | **asLongStream().sum()**, **mapToLong(...).sum()** | Widen type before operation; sum must still fit in long |
| Detect overflow on addition/multiplication | **Math.addExact**, **Math.multiplyExact** | Catches intermediate overflow too; may throw even if final sum fits in range |
| Integer sum exceeding even long | **BigInteger::add** | Exact, higher resource cost |
| Measured floats, tolerance acceptable | **DoubleStream.sum()** | Not exact; order/algorithm may change result |
| Monetary or decimal values requiring exactness | **BigDecimal** from decimal source or smallest-unit **long** | Establish scale, rounding, and data limits |
| Check if sum is within an arithmetic range | **long/BigInteger/BigDecimal** per domain | Do not check on an already overflowed or heavily rounded sum |

**No single type is optimal for every problem.** First determine units, input bounds, element count, precision, tolerance, and rounding rules. Only then choose **sum()**, **reduce()**, **BigInteger**, or **BigDecimal**.

## 8. Common Mistakes in Stream and Reduction

### Mistake 1: Assuming sum() Automatically Checks for Overflow

~~~java
int total = records.stream().mapToInt(Record::amount).sum();
~~~

The snippet above is illustrative assuming a **Record** type and corresponding **records** list. If a partial sum exceeds the **int** range, the sum can be wrong with no exception. Constrain the data domain or switch to a wider type, and use **Math.*Exact** if checking is required.

### Mistake 2: Summing in int Before Assigning to long

~~~java
long total = quantities.stream()
        .mapToInt(Integer::intValue)
        .sum(); // sum() returns int; assigning to long afterwards does not fix overflow
~~~

Replace with **mapToLong(Integer::longValue).sum()** or **mapToInt(...).asLongStream().sum()** to sum directly in **long**.

### Mistake 3: Assuming Parallel Streams Always Produce the Same double Sum

~~~java
double total = values.parallelStream()
        .mapToDouble(Double::doubleValue)
        .reduce(0.0, Double::sum);
~~~

This snippet is illustrative when **values** has type **List<Double>**. **double** addition is not strictly associative; regrouping operations can alter result bits. Do not write tests relying solely on **==** against an expected decimal value unless bit-exactness is guaranteed and required.

### Mistake 4: Comparing double with == for Decimal Expectations

~~~java
double actual = 0.1 + 0.2;
boolean exactMatch = (actual == 0.3); // false
~~~

If a measurement is acceptable within error bounds, use a business-defined **tolerance**, accounting for magnitude and checking **Double.isFinite(...)** when needed. Simple example with finite numbers of moderate magnitude:

~~~java
double expected = 0.3;
double tolerance = 1e-12;
boolean approximatelyEqual =
        Math.abs(actual - expected) <= tolerance; // true
~~~

The value **1e-12** is purely illustrative, not a universal tolerance for finance, metrology, and all magnitudes. For money requiring exact matching, use **BigDecimal** or smallest units.

### Mistake 5: Using BigDecimal(double) to Fix Rounding Error

~~~java
java.math.BigDecimal unexpected = new java.math.BigDecimal(0.1);
java.math.BigDecimal intended = new java.math.BigDecimal("0.1");
~~~

These two values are not identical: **unexpected** holds the exact value of the **double** close to 0.1, whereas **intended** holds the exact decimal 0.1. Choose the constructor according to the data source; do not assume type conversion can undo errors that have already occurred.

### Mistake 6: Using Arbitrary Mutable Containers in reduce

~~~java
// Do not use a List/array/shared mutable object as the identity of
// reduce() and mutate it inside accumulator during parallel computation.
~~~

**reduce** is for combining via operations satisfying identity/associativity laws. For mutable accumulation objects, use **collect()** with appropriate supplier, accumulator, and combiner; do not use an external total variable and add inside parallel **forEach** without synchronization. Even when race conditions are avoided, **double** rounding error can still occur.

### Mistake 7: Forgetting the Result on an Empty Source

With **IntStream.sum()**, the sum of an empty stream is **0**. With **IntStream.reduce(0, Integer::sum)** it is also **0**, whereas **IntStream.reduce(Integer::sum)** (no identity) returns **OptionalInt.empty()** if the source is empty.

~~~java
int emptySum = java.util.stream.IntStream.empty().sum(); // 0
java.util.OptionalInt emptyReduction =
        java.util.stream.IntStream.empty().reduce(Integer::sum);
// emptyReduction.isEmpty() == true (Java 11+)
~~~

Distinguish **"sum equals 0"** from **"no elements to compute"** if business logic needs to know whether the source contained data.

## 9. Self-Check Questions

**Question 1.** Two values of **1,600,000,000** are added with **IntStream.sum()**. Is the sum accurately **3,200,000,000**?

**Question 2.** Why does **long total = intStream.sum()** fail to prevent overflow? How do you fix it when the sum still fits in **long**?

**Question 3.** The mathematical sum of **Integer.MAX_VALUE, 1, -1** fits in the **int** range. Why can sequential **reduce(0, Math::addExact)** still throw an exception?

**Question 4.** Does **DoubleStream.sum()** guarantee exactness or bitwise-identical results across all runs?

**Question 5.** For monetary decimal values **"0.10", "0.20", "0.30"**, how should **BigDecimal** instances be created and which reduction should be used?

**Answers:**

1. **No.** The sum exceeds **Integer.MAX_VALUE** and **int** overflows. Use a wider type before adding.
2. **sum() already performed the addition in int**; casting the result to long happens too late. Use **intStream.asLongStream().sum()** or **mapToLong(...).sum()**.
3. The intermediate addition **MAX_VALUE + 1** exceeds the limit even though later numbers bring the sum back within range. **Math.addExact** checks at every step.
4. **No.** The API permits varying summation order and techniques to optimize accuracy/performance; **double** inherently rounds.
5. Construct from strings with **new BigDecimal("0.10")** (and similarly for the other two), then use **reduce(BigDecimal.ZERO, BigDecimal::add)**; apply rounding per domain policy if needed.

## 10. Takeaways and Official Documentation

- Determine **numeric domain bounds before reduction**. If an integer sum risks exceeding **int**, widen the type before adding; if it exceeds **long**, use **BigInteger**.
- Use **Math.addExact/multiplyExact** when intermediate operation overflow must be detected; do not use them as the sole test for whether the final mathematical sum fits in range.
- **double** is suited to approximate calculations with tolerance, **not exact decimals**. **DoubleStream.sum()** can reduce error without guaranteeing exactness or fixed order.
- Use **BigDecimal** or smallest-unit integers when decimal values must be exact; define **rounding** according to business rules.
- For parallel reduction, understand **associativity** and combination order; never use shared mutable state in the accumulator.

References (current Java APIs):

- [Stream.reduce and combining contract — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [IntStream.sum and reduce — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [DoubleStream.sum and floating-point accuracy — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html)
- [Math.addExact, multiplyExact — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
- [BigInteger — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html)
- [BigDecimal — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html)