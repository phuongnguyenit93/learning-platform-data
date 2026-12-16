# Real-Number Operations and the Limits of Relying on Associativity

In **Functional Programming**, algebraic laws help us understand why we can regroup operations, split data into chunks, compose functions, and optimize `fold`, `reduce`, and `scan`. One of the most heavily used laws is **associativity**. However, when values are represented as machine **floating-point numbers**, addition and multiplication can **violate associativity**, even though the corresponding operations on mathematical real numbers satisfy it.

JavaScript/TypeScript example:

~~~typescript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
~~~

The exact same three operands. Merely changing **parenthesization** shifts the result from **1** to **0**. This is not a bug in `reduce` or asynchronous execution; it stems from finite number representation and rounding at **every computation step**.

This lesson belongs to the **Algebra and Laws** chapter in the **FUNCTIONAL_PROGRAMMING** module. We will use runnable examples, algebraic reasoning, and data aggregation problems to see when FP transformations are valid, when numerical limits apply, and how to balance accuracy, performance, and reproducibility.

After this lesson, you will be able to:

- Distinguish **mathematical real numbers** from **finite-precision floating-point numbers**; explain why `0.1 + 0.2` and regrouped sums can behave surprisingly.
- Give counterexamples to the **non-associativity** of floating-point addition and multiplication, and analyze rounding error and cancellation.
- Identify algebraic assumptions required when **splitting or parallelizing `fold`/`reduce`/`scan`**.
- Formulate engineering choices to reduce error: summation order, **pairwise summation**, **compensated summation**, smallest-unit integers, and appropriate-precision decimals.
- Design numeric tests, handle `NaN`/`Infinity`, and distinguish **approximate results** from **bitwise reproducibility**.

## 1. What Does the Associativity Law Actually State?

A binary operation \(\circ\) on a set \(S\) is called **associative** if:

\[
\forall a,b,c\in S:\quad (a\circ b)\circ c=a\circ(b\circ c).
\]

This law allows **changing parenthesization while keeping element order unchanged**. It differs from **commutativity**:

\[
a\circ b=b\circ a.
\]

For example, string concatenation is associative yet not commutative:

~~~text
("ab" + "c") = ("a" + "bc") = "abc"
"ab" + "c"  ≠  "c" + "ab"
~~~

For addition and multiplication on **exact real numbers** \(\mathbb{R}\):

\[
(a+b)+c=a+(b+c),\qquad (ab)c=a(bc).
\]

These two operations are also commutative. Conversely, subtraction and division are generally **not associative** even in exact mathematics:

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

The programming difference is that **`number`, `float`, or `double` types cannot store every real number**, so machine operators do not behave identically to operations on \(\mathbb{R}\).

| Concept | Question | Why does it matter for FP? |
| --- | --- | --- |
| **Associativity** | Can parentheses be moved? | Enables reduction trees and merging partial chunk results |
| **Commutativity** | Can the order of two operands be swapped? | Needed if elements are permuted arbitrarily |
| **Identity element** | Is there a value \(e\) such that \(e\circ x=x\circ e=x\)? | Provides a seed for folds and the result for empty collections |
| **Closure** | Does the result stay in the chosen set? | Needed to define an algebraic structure consistently |

## 2. Why Can't Computers Represent Every Real Number Exactly?

Most languages use binary floating-point numbers following the **IEEE 754** standard family. **binary64** (commonly called *double*) has finite precision: about **53 significant bits** (including the implicit leading bit for normalized numbers). JavaScript uses binary64 for its standard `number` type; `float` in many systems is binary32.

In a simplified model, a machine stores a number in the form:

\[
(-1)^{s}\times m\times 2^e,
\]

where \(m\) has a finite number of significant bits, \(e\) is the exponent, and \(s\) is the sign. Fractions such as **1/2**, **1/4**, and **3/8** have finite binary expansions, whereas most familiar decimal fractions do **not** have finite binary expansions.

Example:

~~~typescript
console.log(0.1 + 0.2);         // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3); // false
console.log(0.5 + 0.25 === 0.75); // true
~~~

The decimal values `0.1` and `0.2` are **rounded when converted to binary64**. Then the sum is rounded again to a representable value. This does not mean every real-number calculation has a huge error; it means **precision is finite and must be included in our reasoning model**.

### 2.1. Rounding After Every Operation

Let \(\operatorname{fl}(x)\) denote rounding a real number \(x\) to the floating-point format in use. Without exceptions and under standard rounding mode, we can model:

\[
a\oplus b=\operatorname{fl}(a+b),
\qquad
a\otimes b=\operatorname{fl}(ab).
\]

When regrouping, we are comparing:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\quad\text{with}\quad
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

**The two roundings happen on different intermediate values.** Thus, even though exact addition is associative, the two machine-computed results need not be equal.

The symbol \(\oplus\) denotes floating-point addition to avoid confusion with exact addition \(+\). Depending on language, compiler, hardware, and configuration, additional details such as rounding modes, extended intermediate precision, or arithmetic optimizations may apply.

## 3. Counterexample: Floating-Point Addition Is Not Associative

Consider:

\[
a=10^{16},\quad b=-10^{16},\quad c=1.
\]

The numbers \(10^{16}\), \(-10^{16}\), and \(1\) are all exactly representable in binary64. Yet at magnitude \(10^{16}\), the **spacing between adjacent binary64 numbers** is larger than 1; when adding 1, the result can round back to the original value.

### Left Grouping

\[
(a\oplus b)\oplus c
=\operatorname{fl}(\operatorname{fl}(10^{16}-10^{16})+1)
=1.
\]

The two large numbers cancel out to exact 0, and 1 is added afterward.

### Right Grouping

\[
a\oplus(b\oplus c)
=\operatorname{fl}(10^{16}+\operatorname{fl}(-10^{16}+1))
=0.
\]

In the step \(-10^{16}+1\), the change of **1** is too small relative to the representable spacing at that magnitude, so the rounded result stays \(-10^{16}\). The two large numbers then cancel and the small contribution is **completely lost**.

~~~typescript
const a = 10_000_000_000_000_000;
const b = -10_000_000_000_000_000;
const c = 1;

const left = (a + b) + c;
const right = a + (b + c);

console.log({ left, right });        // { left: 1, right: 0 }
console.log(left === right);         // false
console.log(1e16 + 1 === 1e16);     // true
~~~

The conclusion must be stated precisely: **binary64 addition is not associative across its entire value domain**. Not every addition changes when regrouped; just **one counterexample** suffices to refute a universal algebraic law.

## 4. Why Does Floating-Point Multiplication Also Have Issues?

Exact real multiplication is associative too, yet **rounding, overflow, or underflow** can break associativity for floating-point multiplication.

Example in binary64:

~~~typescript
const x = 1e308;
const y = 1e308;
const z = 1e-308;

console.log((x * y) * z); // Infinity
console.log(x * (y * z)); // a finite number near 1e308
~~~

Explanation:

- Left grouping computes **`x * y` first**, which is \(10^{616}\) mathematically, exceeding binary64's finite range and becoming **`Infinity`**; multiplying by a non-zero positive number remains `Infinity`.
- Right grouping computes **`y * z` first**, yielding roughly 1, then multiplies by `x`; the result stays finite, close to \(10^{308}\).

This example exposes **overflow**. Another grouping can expose **underflow** (a result too small, rounded to a subnormal number or 0). Even without overflow or underflow, **intermediate rounding** can still produce discrepancies.

Therefore, neither floating-point addition nor floating-point multiplication provides unconditional associativity as in exact real arithmetic.

## 5. Rounding, Loss of Low-Order Digits, and Cancellation

Three related but distinct phenomena:

| Phenomenon | What happens | Example / significance |
| --- | --- | --- |
| **Representation error** | Input number cannot be represented exactly in the type used | `0.1` in binary64 |
| **Operation rounding error** | Each computation step may round intermediate values | `1e16 + 1` becomes `1e16` |
| **Catastrophic cancellation** (*cancellation*) | Subtracting two nearly equal values makes the relative precision of the difference highly sensitive | Subtracting two large nearly equal sums |

A notable point: **subtracting two nearly equal numbers is not necessarily the step with the worst rounding**; it can be exact in floating-point arithmetic, yet **exposes** rounding error already accumulated while computing the two large numbers earlier. In \((a+b)+c\), cancelling `a+b` first preserved 1; in the other grouping, 1 was already lost before cancellation.

A business example: total revenue consisting of large transactions and small adjustments. Grouping figures by day, department, or parallel worker groups can cause the **final digits** of the totals to differ; when large sums cancel, the **relative error compared to a small net difference** can be substantial.

### 5.1. Machine Epsilon Is Not a Universal Tolerance

In JavaScript:

~~~typescript
console.log(Number.EPSILON);          // 2.220446049250313e-16
console.log(Number.MAX_SAFE_INTEGER); // 9007199254740991
~~~

`Number.EPSILON` is the gap from **1** to the next larger representable binary64 number, **not** the maximum absolute error for every operation. Spacing between representable numbers depends on **magnitude**; at very large scales, absolute rounding error can also be large.

`MAX_SAFE_INTEGER` marks another boundary: beyond the safe integer range, binary64 cannot represent every consecutive integer exactly. This matters if `number` is used to count items or sum smallest-unit monetary amounts.

## 6. How Does Associativity Govern Folding and Merging Data?

In FP, **fold** turns many elements into a single result using an accumulator function. For example:

~~~typescript
const values = [1e16, -1e16, 1];

const sumLeft = values.reduce(
  (acc, value) => acc + value,
  0
);

console.log(sumLeft); // 1
~~~

`Array.prototype.reduce` processes this array left-to-right starting from seed 0. Yet if replaced with a **tree reduction** or partitioned into chunks, intermediate additions can differ.

~~~text
Preserve order, left grouping:
((1e16 + -1e16) + 1) = 1

Preserve order, right grouping:
(1e16 + (-1e16 + 1)) = 0
~~~

Neither **reorders elements**. They only change parentheses, which would be valid if the operation were truly associative. This is why floating-point addition needs special consideration when optimizing folds.

### 6.1. Splitting `reduce` into Chunks

For an associative operator \(\circ\) and identity element \(e\), we would like:

\[
\operatorname{fold}(xs\mathbin{+\!\!+}ys)
=\operatorname{fold}(xs)\circ\operatorname{fold}(ys).
\]

Here \(+\!\!+\) denotes sequence concatenation. This formula rests on explicit algebraic assumptions (and preserving element order if the operator is non-commutative).

With floating-point `number`, the two results **may only be approximate**:

~~~typescript
const all = [1e16, -1e16, 1];
const sequential = all.reduce((a, b) => a + b, 0);

const leftBlock = [1e16].reduce((a, b) => a + b, 0);
const rightBlock = [-1e16, 1].reduce((a, b) => a + b, 0);
const chunked = leftBlock + rightBlock;

console.log(sequential); // 1
console.log(chunked);    // 0
~~~

These are **two algorithms with different grouping orders**, despite using the same `a + b` callback. They must not be treated as **bitwise-identical** replacements across all floating-point inputs.

### 6.2. Scan and Prefix Results

**Scan** retains intermediate accumulated results after each step:

~~~text
scanl (+) 0 [1e16, -1e16, 1]
  → [0, 1e16, 0, 1]  (sequential binary64 addition model)
~~~

With **parallel prefix scan**, the algorithm typically combines chunks via a tree. For exact real numbers and addition, regrouping is safe. For floating-point numbers, **accuracy and even each returned prefix value** can depend on the tree topology.

Distinguish two contracts:

1. **Sequential fixed-order scan**: results reflect the exact chosen evaluation sequence.
2. **Scan using an associative combine**: to optimize/parallelize, one must prove the operator satisfies the required laws, or accept an appropriate error contract.

## 7. Monoid: When Algebraic Assumptions Become an API Contract

A **Monoid** on a set \(S\) consists of an **associative** binary operation \(\circ:S\times S\to S\) and an identity element \(e\):

\[
(a\circ b)\circ c=a\circ(b\circ c),
\qquad
e\circ a=a\circ e=a.
\]

This is a foundational structure for many data-aggregation APIs, because chunk results can be combined under any parenthesization while **preserving order**.

Examples of structures with clean laws:

- **Lists with concatenation**, identity is the empty list: associative, not commutative.
- **Strings with concatenation**, identity is the empty string: associative, not commutative.
- **Exact integers with addition**, identity 0: associative and commutative.
- **Exact integers with multiplication**, identity 1: associative and commutative.

For fixed-width integer types, associativity also depends on **overflow semantics**: addition **modulo \(2^w\)** remains associative in modular arithmetic, whereas addition that **throws on overflow** requires further analysis of how and in what order errors are observed.

### 7.1. Why Isn't `float` an Unconditional Additive Monoid?

Using `float/double/number` and ordinary machine addition, associativity fails across the whole domain. Furthermore, whether the value domain includes **NaN, infinities, and signed zero** raises questions about identity elements and equality relations.

Hence, calling `Sum<Float>` a "monoid" in an API **can be a convenient abstraction** if the system tolerates rounding error, assumes valid inputs, and defines observable equivalence clearly. Yet if the definition requires **strict lawfulness under exact equality** for every floating-point value, we **cannot** simply claim `float` addition is a Monoid.

Distinguish carefully:

| Case | Can regroup arbitrarily while preserving exact value? |
| --- | --- |
| Mathematical integer addition | Yes |
| String/list concatenation | Yes, if order is preserved |
| Standard binary64 addition | Not guaranteed |
| Standard binary64 multiplication | Not guaranteed |
| Real subtraction/division | No, not even in exact arithmetic |

**Functor** and **Monad** also have their own algebraic laws for transforming and chaining computations in context. Even when an expression using `map`, `flatMap`, or `bind` looks pure, associativity of the **underlying arithmetic operators** does not appear automatically. Purity and associativity are **two separate properties**.

## 8. Parallelization: Benefits and Limits on Reproducibility

When a large dataset is split across multiple workers:

~~~text
Input: [a, b, c, d, e, f]
          |        |
       chunk 1  chunk 2
          |        |
        sum1     sum2
           \      /
            merge
              |
            total
~~~

If the merging operation is genuinely associative, chunking and reduction tree shape can vary without affecting the mathematical result. With floating-point addition, results can depend on:

- Chunk boundaries, batch sizes, and thread/worker counts.
- Reduction tree shape and result arrival order in distributed systems.
- Rounding modes, intermediate precision, and permitted arithmetic optimizations.
- Overflow, underflow, `NaN`, or infinity scenarios.

Here two goals must be kept distinct:

**Numerical accuracy:** how close is the result to the idealized mathematical value?

**Reproducibility:** does rerunning with the same data and execution contract yield the **exact same result bits**?

One algorithm can be **more accurate** yet vary slightly under different chunking; another fixed-order algorithm can be **reproducible** yet incur large error on unbalanced datasets. Defining the criterion up front is therefore the first step before optimizing performance.

### 8.1. Fixing the Merge Order

If an application requires **bitwise-identical results across runs in the same environment**, one can prescribe a fixed element order and fixed addition tree, preventing worker completion timing from dictating the merge order. Fixing a tree is a **reproducibility measure**, not a guarantee of maximum accuracy.

If reproducibility is needed **across different platforms, compilers, and devices**, one must additionally fix types, rounding modes, permitted operations, special-value handling, and aggregation algorithms; fixing order in source code alone may not suffice.

### 8.2. Compilers and Optimization Flags

Compilers/vectorizers can be configured to allow **reassociation** and faster arithmetic transformations, often tied to options like `-ffast-math` in some C/C++ compilers. Such transformations can alter trailing bits or special-case behavior.

One should not conclude that **every JavaScript engine arbitrarily re-parenthesizes** `number` additions: in ordinary JavaScript evaluation, evaluation order and operator results are constrained by language semantics. The difference in the `reduce` example comes from **the algorithm we chose for grouping operations**.

## 9. Techniques for Reducing Error When Summing Many Numbers

No single general summation method is simultaneously fastest, uses the least memory, and guarantees exact results for every floating-point case. Several techniques improve result quality depending on data and requirements.

### 9.1. Use Integers for Discrete Quantities Such as Money

When a currency has a well-defined smallest unit, instead of using `number` to store 10.25 currency units, store **1025 minor units** and sum integers:

~~~typescript
type MoneyMinorUnits = bigint;

const prices: readonly MoneyMinorUnits[] = [
  1025n, // 10.25 currency units if 1 unit = 100 minor units
  299n,  // 2.99
  100n   // 1.00
];

const totalMinor = prices.reduce((acc, value) => acc + value, 0n);
console.log(totalMinor); // 1424n
~~~

`bigint` supports exact integers with no binary64 rounding issues during addition. In return, one needs rules for **units, tax/discount rounding, division, and currency conversion**, because monetary business logic is more than integer addition.

If using `number` for smallest-unit integers, ensure every input and every intermediate sum stays within the **safe integer range**—not just individual elements.

### 9.2. Balanced Pairwise Accumulation (*Pairwise Summation*)

Instead of folding all elements left-to-right, combine elements in a relatively balanced tree:

~~~typescript
function pairwiseSum(values: readonly number[]): number {
  function sumRange(start: number, end: number): number {
    const length = end - start;
    if (length === 0) return 0;
    if (length === 1) return values[start];

    const mid = start + Math.floor(length / 2);
    return sumRange(start, mid) + sumRange(mid, end);
  }

  return sumRange(0, values.length);
}
~~~

On many datasets, **pairwise summation** reduces error accumulation depth compared to naive sequential summation and suits parallel implementation. However, it **cannot return the exact same bits as sequential fold for every input** nor guarantee absolute accuracy. A deterministically defined tree can support reproducibility within a controlled execution environment.

### 9.3. Compensated Summation: Tracking What Was Left Behind

Techniques like **Kahan summation** or **Neumaier summation** maintain a compensation term to track small amounts lost to rounding. Example of the Neumaier variant:

~~~typescript
function neumaierSum(values: readonly number[]): number {
  let sum = 0;
  let correction = 0;

  for (const x of values) {
    const next = sum + x;

    if (Math.abs(sum) >= Math.abs(x)) {
      correction += (sum - next) + x;
    } else {
      correction += (x - next) + sum;
    }

    sum = next;
  }

  return sum + correction;
}

const amounts = [1e16, 1, -1e16];

console.log(amounts.reduce((a, b) => a + b, 0)); // 0
console.log(neumaierSum(amounts));                // 1
~~~

Here `amounts` is summed left-to-right: **1 is lost** when computing `1e16 + 1`, while Neumaier's compensation variable records the lost portion and adds it back at the end. For this example, compensated summation recovers the exact mathematical sum **1**.

**Limitations:** compensated summation does not cure every case, especially when intermediate operations overflow to infinity or data already lost precision **before** entering the function. On real datasets, specify rules for `NaN`/`Infinity` and verify results against representative test data.

### 9.4. Decimals and Arbitrary Precision

In accounting or calculations needing decimal rounding rules, one can use:

- **Fixed-unit integers**, when value ranges and granularity fit.
- **Decimal types** designed for business domains with explicit precision and rounding configuration.
- **Rational numbers or arbitrary-precision integers**, if exact calculations are needed and resource costs are acceptable.

Do not assume **finite-precision decimals make addition universally associative**. If each decimal step still rounds to a limited number of digits, regrouping can still change the result. Choosing decimal provides an **appropriate representation model and rounding rules**, without automatically creating all exact arithmetic laws.

## 10. Numeric Testing: Exact Equality or Approximate Equality?

A numeric test must specify the **result contract**. If an algorithm requires bitwise preservation, exact equality assertions fit. If an algorithm permits floating-point error, use a justified approximate criterion.

~~~typescript
function approximatelyEqual(
  a: number,
  b: number,
  absoluteTolerance: number,
  relativeTolerance: number
): boolean {
  if (a === b) return true;
  if (!Number.isFinite(a) || !Number.isFinite(b)) return false;
  return Math.abs(a - b) <=
    absoluteTolerance +
    relativeTolerance * Math.max(Math.abs(a), Math.abs(b));
}

console.log(approximatelyEqual(0.1 + 0.2, 0.3, 1e-12, 1e-12));
// true
~~~

In this example, `absoluteTolerance` is useful near **0**, while `relativeTolerance` scales error to value **magnitude**. Concrete thresholds must tie to measurement units, data scale, and acceptable business error. Do not use `Number.EPSILON` as a blanket threshold for every problem.

"Approximately equal" within a tolerance is usually **not transitive**; do not use it as a mathematical equivalence relation to substitute for full Monoid laws in proofs.

### 10.1. Special Cases That Must Be Explicitly Stated

~~~typescript
console.log(Number.NaN === Number.NaN); // false
console.log(Infinity === Infinity);     // true
console.log(Object.is(+0, -0));         // false
console.log(1 / +0);                    // Infinity
console.log(1 / -0);                    // -Infinity
~~~

**NaN**, **Infinity**, **-Infinity**, and **signed zero** can cause checks, sort orders, and aggregations to deviate from intuition on finite real numbers. For example, `+0` and `-0` are considered equal by `===`, yet can be distinguished via `Object.is` or reciprocal division.

For floating-point addition, treating `0` as a **two-sided identity** also depends on the exact equality relation and permitted special values. Adding `+0` can change the sign of `-0` under standard rounding, so it does not preserve every observable property if the sign of zero is considered significant.

A testing policy may require rejecting non-finite values, checking `Number.isFinite`, specifying `-0` handling, or explicitly documenting behavior for each category. Avoid letting these cases slip past algebraic assumptions unnoticed.

### 10.2. Property-Based Testing

For a **genuinely associative** operation, a common property is:

~~~typescript
// For all a,b,c in the valid domain:
// op(op(a,b),c) === op(a,op(b,c))
~~~

Testing this on `number` and `+` produces counterexamples. Instead of "patching" the test with an arbitrary tolerance and claiming strict associativity, state the **intended property**:

1. **Exact algebra** for data types and operations satisfying the laws.
2. **Bounded error** for approximate numeric algorithms, given domain and arithmetic preconditions.
3. **Reproducibility** for aggregation algorithms with fixed grouping order.

Tests should cover widely varying magnitudes, nearly cancelling pairs, empty sets, very small/very large values, and inputs containing special numbers if allowed by the API contract.

## 11. Practical Problem: Computing Revenue for a Distributed Report

Suppose a system has many transactions, returns, and adjustments. Workers compute daily or regional revenue totals and merge them into a report. Requirements typically fall into one of three categories:

| Product requirement | Suitable design | Reason |
| --- | --- | --- |
| **Amounts must be exact to the smallest unit and rounding policy** | Use exact integers or business-appropriate decimals | Preserves addition within the defined domain |
| **Measurement statistics need a total close to true value with small error** | Pairwise or compensated summation; set error bounds | Prioritizes numerical stability for data characteristics |
| **Must reproduce the exact same bits on a controlled platform** | Fix source order and reduction tree; fix numeric environment | Eliminates dependence on worker completion schedules |

Choosing `number` to sum revenue and implicitly assuming `merge(merge(A,B),C)` equals `merge(A,merge(B,C))` for all inputs can make reporting logic unstable on extreme cases. This is especially hard to spot if testing only small, positive numbers of similar magnitude.

Beyond precision, one must define **units**, **per-line vs. end-of-period rounding**, **negative refunds**, **transaction deduplication**, and **update ordering**. Those rules are business concerns independent of floating-point arithmetic; changing number representation alone does not resolve them.

### 11.1. When Speed Matters More Than Bitwise Exactness

In scientific simulation, graphics processing, machine learning, or telemetry aggregation, accepting bounded error can be a reasonable trade-off to leverage GPUs, vectorization, and parallel processing. Even then, one must:

- Specify **acceptable error bounds** and how to measure them on representative data.
- Monitor **overflow/underflow** and non-finite values.
- Distinguish **algorithmic bugs**, **rounding error**, and **valid grouping-order differences**.
- Record calculation methods and execution environments to explain slight non-identical outcomes.

Conversely, when results directly determine payments, fund allocation, or reconciliation, choose a numeric representation and rounding policy that are **auditable**, rather than relying on an assumption that floating-point addition is associative.

## 12. Connection to Functional Programming Principles

Machine real-number limits **do not invalidate** pure functions or functional programming. They remind us that **algebraic reasoning is valid only when the concrete operation satisfies the specific laws being invoked**.

**Pure functions:** Adding two `number` inputs can still be a pure function within a defined semantics and execution environment. Same inputs yield the same output with no side effects. Yet **purity does not imply associativity**; `(a+b)+c` and `a+(b+c)` are two distinct expressions.

**Immutable data:** A `readonly number[]` list is not mutated silently, keeping input order and values clear. However, immutability **does not prevent precision loss from rounding**.

**Higher-order functions and composition:** `map`, `fold`, and `reduce` accept handler functions, allowing us to swap aggregation algorithms while keeping the data-processing interface. Yet if **replacing a sequential fold with a parallel merge**, verify the reducer's assumptions.

**Recursion and lazy evaluation:** Folding a list via recursion or laziness does not alter binary64 arithmetic rules. Lazy folding can change **when** computations run and how many intermediate results are retained, without making addition exact.

**Functor/Monad:** These structures provide laws for transforming and composing computations in context; they do not "fix" floating-point addition into being associative. If values inside `Maybe`, `Result`, or `IO` undergo rounding addition, arithmetic limits still apply.

**Side effects:** Keeping reducers pure makes experimenting with computation structure safer at the *effect* level, whereas algebraic lawfulness is a separate requirement at the *value* level. A pure reducer can still produce different outputs when regrouped.

## 13. Misconceptions That Easily Lead to Bugs

| Claim | Accurate understanding |
| --- | --- |
| "Real addition is associative, so `number` is too." | Laws on exact real numbers do not transfer unchanged to rounded machine addition. |
| "If a reducer is pure, any reduction tree yields the same result." | Purity and associativity are two independent properties. |
| "If element order doesn't change, the result is definitely identical." | Changing parentheses alone can alter floating-point sums. |
| "`0.1 + 0.2` differing from `0.3` means JavaScript miscalculates." | It is a consequence of finite representation and binary rounding; pick appropriate types or tolerances. |
| "`Number.EPSILON` is the maximum absolute error." | It is the gap between 1 and the next representable number, not a bound at every scale. |
| "Using decimal makes operations strictly associative." | Fixed-precision decimals still round intermediate steps. |
| "Kahan/Neumaier gives exact totals for every input." | They can improve accuracy yet do not solve overflow, pre-lost input precision, or special values. |
| "Fixing merge order makes the sum most accurate." | Fixing order yields reproducibility; accuracy must be evaluated separately. |
| "Using tolerance in every property test proves associativity." | Approximate agreement is not exact equality; state the error contract explicitly. |
| "Parallelizing float sums is always wrong." | Parallelization remains useful if the system accepts bounded error and controls reproducibility appropriately. |

## 14. Practice with Solutions

### Exercise 1 — Find a Counterexample to Associativity

Given `a = 1e16`, `b = -1e16`, `c = 1`, compute both expressions:

~~~typescript
const left = (a + b) + c;
const right = a + (b + c);
~~~

**Solution:** `left = 1`, `right = 0`. In the right grouping, **`b + c` loses the 1 due to rounding** before adding to `a`. The inequality between the two results proves binary64 addition does not satisfy universal associativity.

### Exercise 2 — Is Changing Parentheses Reordering?

Compare `(a + b) + c` and `a + (b + c)`. Do they swap elements? Which law is needed to turn `a + b` into `b + a`?

**Solution:** both expressions **keep the order a, b, c**, changing only grouping; **associativity** is required to claim equivalence. Turning `a + b` into `b + a` requires **commutativity**.

### Exercise 3 — Chunking and Reduction Results

Data `[1e16, -1e16, 1]`. Approach A sums sequentially left-to-right; approach B sums `[-1e16, 1]` first, then adds the result to `1e16`. Give the results and explain the potential impact of worker count.

**Solution:** A yields **1**, B yields **0**. Worker count, chunk boundaries, and reduction trees alter parenthesization; for float reducers, that can alter results. Design ordering/reproducibility and error bounds per requirements.

### Exercise 4 — Choosing a Type for Currency

An order has 3 lines: 10.25, 2.99, 1.00 (same currency, two decimal places). How can we sum accurately if the smallest unit is one hundredth of a currency unit?

**Solution:** convert to **1025, 299, 100** minor units, sum integers to get **1424**, equivalent to **14.24** currency units. Use `bigint` if large exact integers are needed; define explicit rules when division, percentages, or taxes arise.

### Exercise 5 — Evaluating a Test

A team writes:

~~~typescript
const associative = (a: number, b: number, c: number) =>
  (a + b) + c === a + (b + c);
~~~

Why cannot this test always return `true` for type `number`? Should `===` be replaced with approximate comparison to **prove** addition is associative?

**Solution:** binary64 values undergo intermediate rounding, giving counterexamples like `1e16, -1e16, 1`. Replacing with tolerance only tests an **approximate contract** over the stated input domain, not exact associativity. Define the domain, magnitudes, error bounds, and special values.

### Exercise 6 — Optimizing Statistical Sums

A service sums millions of `number` measurements, tolerating small error yet needing speed. Propose two improvements over naive sequential summation, along with trade-offs.

**Suggested solution:** **pairwise summation** can improve numerical stability and suits chunking; **compensated summation** like Neumaier preserves rounding losses. Both have different overheads and do not guarantee absolute exactness; test on datasets with wide magnitude gaps, cancellation, overflow, and against a high-precision reference.

### Exercise 7 — A True Law That Still Needs Conditions

Why can string concatenation be reduced in a tree and still produce the right string, yet branches must not be reordered arbitrarily?

**Solution:** string concatenation is **associative**, so `("ab" + "c")` equals `("a" + "bc")`; yet it is not commutative, so `"a" + "b"` differs from `"b" + "a"`. Associativity preserves results when changing **parentheses**, without granting permission to **permute elements**.

## 15. Checklist Before Relying on Algebraic Laws

Before choosing a reducer for fold, scan, pipeline, or distributed processing, ask:

1. **What is the actual value type?** Exact integers, binary64 `number`, bounded-precision decimal, or overflow-checked numeric type?
2. **Is the operation associative on this exact domain?** Have extreme magnitudes, cancellation, and special values been checked?
3. **Is commutativity required?** Does the algorithm only regroup parentheses, or does it also reorder elements?
4. **Is the seed a genuine identity under the equality relation in use?** Are there exceptions with `-0`, `NaN`, or invalid inputs?
5. **Is the contract exact, approximate, or bitwise reproducible?** Have tolerance bounds and execution environment been documented?
6. **Can a better aggregation algorithm be chosen?** Smallest-unit integer addition, pairwise, compensated, decimal, or high-precision reference?
7. **Is parallelization allowed to change tree topology?** If so, have errors been measured and policies established to explain run-to-run variances?
8. **Is the reducer pure and data immutable?** This protects effect reasoning, yet does not replace checking algebraic laws.

**Associativity is a powerful assumption, not an automatic property of every operator sharing a name.** On mathematical real numbers, addition and multiplication are associative; on finite-precision floating-point numbers, step-by-step rounding can change results when regrouping. Understanding this boundary lets us apply Functional Programming more accurately: using `fold` and `scan` within contract, parallelizing with control, selecting suitable numeric representations, and testing properties the system truly guarantees.