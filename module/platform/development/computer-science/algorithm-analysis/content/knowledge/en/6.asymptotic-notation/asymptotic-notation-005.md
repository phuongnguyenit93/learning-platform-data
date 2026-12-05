# Direct proofs from asymptotic definitions

When saying a time function is O(n²), we are asserting that from a sufficiently large input size onward, that function does not grow faster than a constant times n². This is a mathematical statement with specific quantifiers and conditions. To prove it, we must find a constant and a threshold such that the inequality holds for all sizes beyond that threshold.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, asymptotic notation is used to compare the growth rates of time, memory, and resources as a function of input scale. This lesson focuses on how to construct direct proofs from the definitions: choosing constants, choosing thresholds, manipulating inequalities, and explaining why the result holds for all sufficiently large inputs. This skill helps classify a bound accurately, check complexity claims, and avoid relying on intuition or a few trial values.

After this lesson, you will be able to:

- State the definitions of Big O, Big Ω, and Big Θ using quantifiers and inequalities.
- Construct direct proofs by choosing appropriate constants and thresholds.
- Prove polynomial functions are bounded by their highest-degree term.
- Prove bounds for loop sums and expressions containing logarithms.
- Refute an invalid bound by contradiction or by choosing a sufficiently large input.
- Distinguish an asymptotic proof from testing on a finite number of sizes.

## 1. Meaning of an asymptotic proof

Asymptotic notation describes growth relationships as the input size approaches infinity. We do not need the two functions to have equal values, nor do we require the bounding relation to hold for all small sizes. We only care that the relationship holds from a finite threshold onward.

For example, consider:

    f(n) = 3n² + 5n + 2

When n is large, the n² component dominates the growth rate. We anticipate f(n) has the same order as n². However, to prove Θ(n²), one must confirm there exist two positive constants c₁, c₂ and a threshold n₀ such that:

    c₁n² ≤ 3n² + 5n + 2 ≤ c₂n²

for all n ≥ n₀.

A direct proof is the process of finding those constants and showing that the inequalities are valid. This is the foundation for analyzing algorithms in a verifiable and reproducible way.

### 1.1. Why does it not need to hold for all n?

Some expressions behave differently at small sizes. For instance, log₂(n) is only defined for positive n, and log₂(1) equals 0. When comparing n with log₂(n), an inequality may require a threshold greater than 1 to hold in the desired direction.

The asymptotic definition allows ignoring a finite number of initial cases. However, they must not be ignored arbitrarily when writing an algorithm or specifying the input domain. The definition only says the bound must hold for all n from n₀ onward; behavior at small sizes still needs to be handled correctly in the program.

### 1.2. Conditions on functions

In complexity analysis, f(n) is usually a non-negative function representing the number of operations, time, or memory. When stating the definition, we assume f and g are non-negative from some threshold onward.

If a function can be negative infinitely many times or change sign repeatedly, the way the bound is stated must be examined carefully. For algorithmic costs, the non-negativity assumption is usually natural because operation counts and memory amounts are non-negative.

In this lesson, n is usually a positive integer. Similar definitions apply to a real variable if the domain and manner of approaching infinity are clearly stated.

## 2. Definitions of Big O, Big Ω, and Big Θ

Let f(n) and g(n) be two functions that are non-negative from a threshold onward.

### 2.1. Definition of Big O

We say:

    f(n) = O(g(n))

if there exist constants c > 0 and n₀ such that:

    0 ≤ f(n) ≤ c·g(n)

for all n ≥ n₀.

Meaning: g(n), after being multiplied by an appropriate constant, is an asymptotic upper bound of f(n).

When proving Big O, the task is to find c and n₀. It is not necessary to find the smallest constants. Any valid pair of constants suffices.

### 2.2. Definition of Big Ω

We say:

    f(n) = Ω(g(n))

if there exist constants c > 0 and n₀ such that:

    0 ≤ c·g(n) ≤ f(n)

for all n ≥ n₀.

Meaning: f(n) is not smaller than a constant times g(n) when n is sufficiently large. This is an asymptotic lower bound.

When proving Big Ω, we need to show that f(n) is sufficiently large compared to g(n), not merely find one example where f(n) is larger than g(n).

### 2.3. Definition of Big Θ

We say:

    f(n) = Θ(g(n))

if there exist constants c₁ > 0, c₂ > 0, and n₀ such that:

    0 ≤ c₁·g(n) ≤ f(n) ≤ c₂·g(n)

for all n ≥ n₀.

Meaning: f(n) has both an upper bound and a lower bound of the same order as g(n). The two functions have the same asymptotic growth rate, differing at most by constant factors on both sides.

One way to prove Θ is usually to prove O and Ω separately with the same function g. The two proofs may use different constants and thresholds; we can always choose a common threshold equal to the larger of the two thresholds.

### 2.4. Summary table

| Notation | Inequality to prove | Role |
|---|---|---|
| O(g(n)) | f(n) ≤ c·g(n) | Upper bound |
| Ω(g(n)) | f(n) ≥ c·g(n) | Lower bound |
| Θ(g(n)) | c₁·g(n) ≤ f(n) ≤ c₂·g(n) | Same growth order |

Here c, c₁, c₂ must be positive constants, independent of n. The threshold n₀ is also a fixed constant and must not be changed for each n.

## 3. Direct proof template

A direct proof from the definition usually has four parts:

1. Rewrite what needs to be proved according to the definition.
2. Choose a threshold n₀ so that auxiliary inequalities become true.
3. Choose the constant c or c₁, c₂.
4. Manipulate to show that the required inequality holds for all n ≥ n₀.

The following template can be used.

**Proving f(n) = O(g(n)):**

- Choose c > 0 and n₀.
- Consider an arbitrary n satisfying n ≥ n₀.
- Use properties of n to prove f(n) ≤ c·g(n).
- Conclude according to the definition of Big O.

**Proving f(n) = Ω(g(n)):**

- Choose c > 0 and n₀.
- Consider an arbitrary n satisfying n ≥ n₀.
- Prove f(n) ≥ c·g(n).
- Conclude according to the definition of Big Ω.

**Proving f(n) = Θ(g(n)):**

- Prove the upper bound f(n) ≤ c₂·g(n).
- Prove the lower bound f(n) ≥ c₁·g(n).
- Choose a sufficiently large common threshold and conclude according to the definition of Big Θ.

The key phrase is "for all n ≥ n₀". Proving only for a specific n or a few trial values does not satisfy this quantifier.

## 4. Example 1: Prove 3n² + 5n + 2 = O(n²)

We need to find c > 0 and n₀ such that:

    3n² + 5n + 2 ≤ c·n²

for all n ≥ n₀.

For n ≥ 1, we have:

    n ≤ n²
    1 ≤ n²

Therefore:

    3n² + 5n + 2
      ≤ 3n² + 5n² + 2n²
      = 10n²

Choose c = 10 and n₀ = 1. These two constants satisfy the definition, because the inequality holds for all integers n ≥ 1.

Thus:

    3n² + 5n + 2 = O(n²)

We do not need to find the smallest c. Choosing c = 11 or c = 100 is also valid, as long as the inequality holds from a fixed threshold onward.

### 4.1. Writing a complete proof

A concise presentation:

For all n ≥ 1, n ≤ n² and 1 ≤ n². Hence:

    3n² + 5n + 2 ≤ 10n²

Choose c = 10 and n₀ = 1. By the definition of Big O, we have:

    3n² + 5n + 2 = O(n²)

This proof directly states the constant, the threshold, and the reason why the inequality holds.

## 5. Example 2: Prove 3n² + 5n + 2 = Ω(n²)

By the definition of Big Ω, we need to find c > 0 and n₀ such that:

    3n² + 5n + 2 ≥ c·n²

For n ≥ 1, the terms 5n and 2 are both non-negative. Therefore:

    3n² + 5n + 2 ≥ 3n²

Choose c = 3 and n₀ = 1.

Therefore:

    3n² + 5n + 2 = Ω(n²)

Combined with the O proof above, we have:

    3n² + 5n + 2 = Θ(n²)

This is a common way to prove that a polynomial has the same order as its highest-degree term when the coefficient of that term is positive and the remaining terms do not invalidate the lower bound.

## 6. Proving a polynomial has the order of its largest exponent

Consider the polynomial:

    p(n) = a_kn^k + a_(k-1)n^(k-1) + ... + a_1n + a_0

Assume k is a non-negative integer, a_k > 0, and all coefficients are non-negative. We want to prove:

    p(n) = Θ(n^k)

### 6.1. Lower bound

Since all terms are non-negative:

    p(n) ≥ a_kn^k

Choose c₁ = a_k. The inequality holds for all n ≥ 1.

### 6.2. Upper bound

For n ≥ 1 and every j ≤ k:

    n^j ≤ n^k

Therefore:

    p(n)
      ≤ (a_k + a_(k-1) + ... + a_0)n^k

Let:

    c₂ = a_k + a_(k-1) + ... + a_0

Since a_k > 0 and the coefficients are non-negative, c₂ is a positive constant.

### 6.3. Conclusion

Choose c₁ = a_k, c₂ equal to the sum of the coefficients, and n₀ = 1. Then:

    c₁n^k ≤ p(n) ≤ c₂n^k

for all n ≥ 1. Thus:

    p(n) = Θ(n^k)

If the polynomial has negative coefficients, the lower-bound argument by keeping only the leading term is no longer automatically valid. We may need to choose n₀ sufficiently large so that the highest-degree term dominates the sum of the remaining terms.

## 7. Example 3: Handling negative coefficients

Consider:

    f(n) = 5n³ - 4n² + 7n - 9

We want to prove f(n) = Θ(n³).

### 7.1. Upper bound

For n ≥ 1:

    f(n) ≤ 5n³ + 7n

Since n ≤ n³:

    f(n) ≤ 12n³

Thus we can choose c₂ = 12 and n₀ ≥ 1 for the upper bound.

### 7.2. Lower bound

We need to handle the two negative terms. For n ≥ 4:

    4n² ≤ n³

Therefore:

    5n³ - 4n² + 7n - 9
      ≥ 5n³ - 4n² - 9
      ≥ 4n³ - 9

For n ≥ 2, we have n³ ≥ 8 so 9 ≤ 2n³. Hence:

    4n³ - 9 ≥ 2n³

Choose c₁ = 2 and n₀ = 4. Then:

    2n³ ≤ f(n) ≤ 12n³

for all n ≥ 4.

Thus:

    5n³ - 4n² + 7n - 9 = Θ(n³)

This example shows that n₀ can be greater than 1 when needed to make the highest-degree term dominate the remaining terms.

## 8. Proving bounds with logarithms

Logarithmic functions often appear in binary search, balanced trees, and divide-and-conquer algorithms. When proving directly, it is necessary to be consistent about the base and domain.

For two bases a, b > 1:

    log_a(n) = log_b(n) / log_b(a)

The factor 1/log_b(a) is a positive constant. Therefore, logarithms with fixed bases greater than 1 have the same asymptotic order.

### 8.1. Proving log₂(n) = O(n)

For n ≥ 1, we have:

    2^n ≥ n

Taking log₂ of both sides:

    n ≥ log₂(n)

Choose c = 1 and n₀ = 1. Therefore:

    log₂(n) = O(n)

Here we use the familiar inequality 2^n ≥ n for positive integers n.

### 8.2. Proving n = O(n log₂(n))

For n ≥ 2:

    log₂(n) ≥ 1

Multiplying both sides by non-negative n:

    n ≤ n log₂(n)

Choose c = 1 and n₀ = 2. Therefore:

    n = O(n log₂(n))

### 8.3. Proving n log₂(n) = O(n²)

For n ≥ 1, we have log₂(n) ≤ n. Multiplying by n:

    n log₂(n) ≤ n²

Choose c = 1 and n₀ = 1. Thus:

    n log₂(n) = O(n²)

### 8.4. Proving n log₂(n) is not O(n)

Suppose for contradiction that there exist c > 0 and n₀ such that:

    n log₂(n) ≤ c n

for all n ≥ n₀.

Since n is positive, divide both sides by n:

    log₂(n) ≤ c

But log₂(n) grows without bound. Choose an integer n greater than both n₀ and 2^c. Then log₂(n) > c, a contradiction.

Thus:

    n log₂(n) does not belong to O(n)

This proof by contradiction is useful when needing to refute a proposed upper bound.

## 9. Proving bounds for loop sums

Loop analysis often produces a sum of operation counts. We can use simple inequalities to prove bounds directly.

### 9.1. Nested loop with a linear inner sum

Consider:

    count = 0
    for i = 1 to n:
        for j = 1 to i:
            count = count + 1

The number of times the inner body executes is:

    T(n) = Σ(i = 1..n) i
         = n(n + 1)/2

For n ≥ 1:

    n²/2 ≤ n(n + 1)/2 ≤ n²

The lower bound holds because n + 1 ≥ n. The upper bound holds because n + 1 ≤ 2n when n ≥ 1.

Choose c₁ = 1/2, c₂ = 1, and n₀ = 1. Therefore:

    T(n) = Θ(n²)

This is a direct proof covering both sides.

### 9.2. Sum with an added constant cost per iteration

Consider the number of operations:

    T(n) = Σ(i = 1..n) (2i + 3)

We have:

    T(n) = 2Σ(i = 1..n) i + 3n
         = n(n + 1) + 3n
         = n² + 4n

For n ≥ 1:

    n² ≤ n² + 4n ≤ 5n²

Thus T(n) = Θ(n²), with c₁ = 1, c₂ = 5, and n₀ = 1.

### 9.3. Halving loop

Consider:

    i = n
    while i > 1:
        i = i // 2

After each iteration, i decreases by a factor of one-half. The number of iterations is around log₂(n). To prove an upper bound, we can use the inequality: after k iterations, the value does not exceed n/2^k under integer floor division. Choose k = ceil(log₂ n), then n/2^k ≤ 1 so the loop has stopped.

Therefore the number of iterations is O(log n). To prove Ω(log n) for this version, we can consider the case where n is a power of 2. When n = 2^m, each iteration halves exactly once and takes m iterations to reach 1. Since m = log₂(n), the number of iterations is Θ(log n) on those sizes; if a lower bound for all sufficiently large n is desired, use the exact iteration count floor(log₂ n) or ceil(log₂ n) depending on the update rule and stopping condition.

This example shows that it is necessary to check the exact rounding and stopping condition before stating an iteration-count formula.

## 10. Choosing constants and thresholds systematically

There is no single unique way to choose c and n₀. The goal is to choose values that are easy to prove.

### 10.1. Prefer simple inequalities

For n ≥ 1 and 0 ≤ j ≤ k:

    n^j ≤ n^k

For n ≥ 2:

    log₂(n) ≥ 1

For n ≥ 1:

    1 ≤ n

These inequalities help replace lower-order terms with higher-order terms.

### 10.2. Choosing a threshold to handle negative terms

If the expression has negative terms, find n₀ such that the highest-order term is larger than the sum of the magnitudes of the negative terms.

For example, with:

    f(n) = n² - 10n

To prove f(n) ≥ (1/2)n², we need:

    n² - 10n ≥ (1/2)n²

Equivalent to:

    (1/2)n² ≥ 10n

For positive n, this holds when n ≥ 20. Choose c = 1/2 and n₀ = 20.

Therefore:

    n² - 10n = Ω(n²)

### 10.3. No need to optimize constants

If a proof yields c = 10 and n₀ = 1, there is no need to continue searching for c = 3.5 or the smallest threshold. The definition only requires the existence of a valid pair of constants.

However, a constant that is too small or an unproven threshold will make the argument false. Prefer values that are easy to verify and clearly state the reason.

### 10.4. The threshold must be independent of n

One must not choose c = n or n₀ = n to make the inequality hold on a per-case basis. c and n₀ must be fixed constants, chosen once for all sufficiently large n.

For example, saying f(n) ≤ n·g(n) does not prove f(n) = O(g(n)), because the factor n is not a constant.

## 11. Rules derived from the definitions

Many commonly used rules can be proved directly by combining constants.

### 11.1. Dropping constant factors

If f(n) = O(g(n)) and a > 0 is a constant, then:

    a·f(n) = O(g(n))

Since f(n) ≤ c·g(n), multiply both sides by a:

    a·f(n) ≤ (a·c)g(n)

Choose the new constant c' = a·c and keep n₀ unchanged.

Similarly, multiplying g(n) by a positive constant does not change the Θ class.

### 11.2. Adding two upper bounds

If:

    f(n) ≤ c₁g(n)
    h(n) ≤ c₂g(n)

for sufficiently large n, then:

    f(n) + h(n) ≤ (c₁ + c₂)g(n)

Choose the common threshold equal to the larger of the two original thresholds. Therefore:

    f(n) + h(n) = O(g(n))

This is why we usually keep the fastest-growing term when adding a finite number of non-negative functions.

### 11.3. Transitivity relation

If f(n) = O(g(n)) and g(n) = O(h(n)), then there exist c₁, c₂ and corresponding thresholds such that:

    f(n) ≤ c₁g(n)
    g(n) ≤ c₂h(n)

For n greater than both thresholds:

    f(n) ≤ c₁c₂h(n)

Since c₁c₂ is a positive constant, it follows that:

    f(n) = O(h(n))

Similar reasoning applies to Ω and Θ when combining appropriate bounds.

### 11.4. Product of bounds

If f(n) = O(g(n)) and h(n) = O(k(n)), with functions non-negative from a threshold onward, then:

    f(n)h(n) = O(g(n)k(n))

Indeed, multiplying the two upper-bound inequalities:

    f(n)h(n) ≤ c₁c₂g(n)k(n)

for sufficiently large n. The new constant is c₁c₂.

These rules help shorten proofs, but each rule relies on assumptions about signs and thresholds. If functions can be negative, one cannot multiply inequalities without checking the direction of the inequalities.

## 12. Contradiction and how to refute a false bound

To refute the statement f(n) = O(g(n)), one must prove there exist no c > 0 and n₀ satisfying the definition. A common approach is to assume c and n₀ exist and then choose a sufficiently large n that makes the inequality fail.

For example, prove n² does not belong to O(n):

Suppose there exist c > 0 and n₀ such that:

    n² ≤ cn

for all n ≥ n₀.

For positive n, divide by n:

    n ≤ c

Choose n to be an integer greater than both c and n₀. Then n > c, a contradiction. Thus n² does not belong to O(n).

Similarly, to refute f(n) = Ω(g(n)), one can assume there exist c > 0 and n₀ such that f(n) ≥ c·g(n), and then find a sufficiently large sequence of inputs where the ratio f(n)/g(n) approaches 0.

### 12.1. Using the ratio as a guiding tool

Consider the ratio:

    f(n) / g(n)

If the ratio is bounded above by a positive constant from a threshold onward, that is a sign to prove f(n) = O(g(n)). If the ratio is bounded below by a positive constant, that is a sign for Ω. If the ratio approaches a finite positive constant, Θ can usually be deduced.

However, the ratio is only a supporting tool. When a problem requires a direct proof from the definition, convert the observation about the ratio into inequalities with specific constants and a threshold.

Example:

    lim(n→∞) (3n² + 5n + 2)/n² = 3

A limit of 3 suggests the function has the same order as n². A direct proof can still use c₁ = 3, c₂ = 10, and n₀ = 1 as in the earlier examples.

## 13. Common mistakes in proofs

**Not stating the constant.** Writing "lower-order terms are negligible" is only intuition. A specific c must be shown or how c is chosen must be explained.

**Not stating the threshold.** An inequality may only hold when n is sufficiently large. Write n₀ and prove all n ≥ n₀ satisfy it.

**Choosing a constant dependent on n.** c = n is not a constant in the definition. The factor must be fixed as n varies.

**Proving one side and concluding Θ.** O only gives an upper bound, Ω only gives a lower bound. Concluding Θ requires both.

**Using a few test values.** An inequality holding at n = 10, 100, or 1000 does not prove it holds for all sufficiently large n.

**Omitting the non-negativity condition.** Multiplying or dividing an inequality by a negative expression can reverse its direction. Determine signs before manipulating.

**Confusing a tight bound with an upper bound.** If f(n) = Θ(n²), then it is also true that f(n) = O(n³). O(n³) is not wrong, but it is weaker than the tight bound Θ(n²).

**Using limit rules without checking conditions.** The ratio may be undefined, oscillate, or have an infinite limit. In those cases, a different argument is needed.

## 14. Procedure for writing a complete proof

When asked to prove an asymptotic bound, follow this order:

1. **Identify the notation to prove.** Is it O, Ω, or Θ?
2. **Write the exact definition.** State the inequality, positive constant(s), and threshold.
3. **Identify the domain of n.** Usually positive integers; state clearly if there are other conditions.
4. **Analyze the expression.** Find the dominant term or simple inequalities that can be used.
5. **Choose n₀.** Set the threshold so auxiliary inequalities hold, especially when there are logarithms or negative terms.
6. **Choose constants.** Pick values easy to prove, without needing to optimize them.
7. **Prove for an arbitrary sufficiently large n.** Start with "For all n ≥ n₀..." and transform step by step.
8. **Conclude according to the definition.** Explicitly state the chosen constants and threshold.
9. **If Θ is needed, prove both sides.** Do not infer the lower bound solely from the upper bound.

A good proof allows the reader to verify every step without having to guess the writer's intent.

## 15. Self-check exercises

### Exercise 1: Polynomial upper bound

Prove:

    7n² + 4n + 9 = O(n²)

**Reference answer:** For n ≥ 1, n ≤ n² and 1 ≤ n². Therefore:

    7n² + 4n + 9 ≤ 7n² + 4n² + 9n² = 20n²

Choose c = 20 and n₀ = 1.

### Exercise 2: Polynomial lower bound

Prove:

    7n² + 4n + 9 = Ω(n²)

**Reference answer:** For n ≥ 1, the terms 4n and 9 are non-negative, so:

    7n² + 4n + 9 ≥ 7n²

Choose c = 7 and n₀ = 1.

### Exercise 3: Concluding Θ

Use the two exercises above to prove:

    7n² + 4n + 9 = Θ(n²)

**Reference answer:** The lower bound uses c₁ = 7; the upper bound uses c₂ = 20; choose n₀ = 1. Both inequalities hold simultaneously for all n ≥ 1.

### Exercise 4: Refuting an upper bound

Prove n³ does not belong to O(n²).

**Reference answer:** Suppose n³ ≤ cn² for all n ≥ n₀. Dividing by positive n², we get n ≤ c. Choosing an integer n greater than c and n₀ yields a contradiction.

### Exercise 5: Proving a relation with logarithms

Prove n = O(n log₂ n) on the domain n ≥ 2.

**Reference answer:** For n ≥ 2, log₂ n ≥ 1. Multiplying by positive n, we get n ≤ n log₂ n. Choose c = 1 and n₀ = 2.

### Exercise 6: Total loop iterations

An algorithm has T(n) = 4n² + 6n + 1 operations. Prove T(n) = Θ(n²).

**Reference answer:** For n ≥ 1, n ≤ n² and 1 ≤ n²:

    T(n) ≤ 4n² + 6n² + n² = 11n²

On the other hand T(n) ≥ 4n². Choose c₁ = 4, c₂ = 11, and n₀ = 1.

### Exercise 7: Choosing a threshold for a negative coefficient

Find c and n₀ to prove:

    n² - 12n + 5 = Ω(n²)

**Reference answer:** For n ≥ 24, 12n ≤ n²/2. Therefore:

    n² - 12n + 5 ≥ n²/2

One can choose c = 1/2 and n₀ = 24.

## 16. Connection to algorithm analysis

When analyzing an algorithm, we often count operations to obtain a function T(n), and then prove that function belongs to an asymptotic class. Counting operations and proving the bound are two separate tasks:

- The algorithm model tells us which operations make up T(n).
- Mathematical analysis turns the operation count into a sum or expression.
- Direct proof confirms the expression is bounded by an asymptotic function with appropriate constants.

For example, if an algorithm has two nested loops and the total iteration count is n(n + 1)/2, we do not just say "there are two loops so it is O(n²)". We can write the formula, then prove:

    n²/2 ≤ n(n + 1)/2 ≤ n²

for all n ≥ 1. From there we conclude Θ(n²).

It is also worth remembering that an asymptotic bound is not actual time in seconds. Two algorithms sharing Θ(n log n) can still differ in constants, memory access, I/O, and communication costs. Asymptotic proofs determine the growth trend; empirical measurement and resource modeling supplement information to choose a solution in a specific environment.

## 17. Key takeaways

A direct proof from asymptotic definitions consists of finding constants and a threshold to establish an inequality for all sufficiently large sizes. Big O needs an upper bound, Big Ω needs a lower bound, and Big Θ needs both. Constants and thresholds must be fixed, independent of n.

When solving problems, start with the definition, choose a threshold to handle lower-order terms or negative coefficients, and then use simple inequalities to bound the expression. If needing to refute a bound, one can assume the constants exist and choose n sufficiently large to create a contradiction. Finally, connect the proved function to the actual operation count of the algorithm to draw a well-founded complexity conclusion.
