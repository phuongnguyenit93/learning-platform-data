# Base case, inductive hypothesis, and inductive step

In the **Computer Science Mathematical Foundations** module, mathematical induction is a method for proving that a statement holds for every integer in a consecutive domain, usually all natural numbers starting from an initial value. This method has three tightly connected components: the base case, the inductive hypothesis, and the inductive step. Understanding the role of each part properly helps us prove summation formulas, divisibility properties, as well as the correctness of recursive algorithms and loops.

## 1. Principle of mathematical induction

Suppose `P(n)` is a statement depending on an integer `n`, and we want to prove `P(n)` holds for all `n ≥ n₀`, where `n₀` is the starting integer of the domain under consideration. The principle of induction states that if two conditions hold:

1. **Base case:** `P(n₀)` is true.
2. **Inductive step:** for every integer `k ≥ n₀`, if `P(k)` is true then `P(k + 1)` is also true.

then we can conclude:

```text
∀n ≥ n₀, P(n)
```

The idea can be pictured like a chain of links: the base case confirms the first link; the inductive step guarantees that each true link implies the next link is also true. Therefore every link starting from `n₀` is true.

The second condition is often written:

```text
∀k ≥ n₀, P(k) ⇒ P(k + 1)
```

This is a universal statement about all `k` in the domain. We do not need to check infinitely many numbers individually; we prove a transition rule that applies to an arbitrary integer `k`.

## 2. Base case

The base case verifies that the statement holds at the first value of the domain to be proved. If the domain starts at `n₀ = 1`, we check `P(1)`. If the domain starts at `n₀ = 0`, we must check `P(0)`.

For example, to prove the formula:

```text
1 + 2 + ... + n = n(n + 1) / 2
```

for all `n ≥ 1`, the base case substitutes `n = 1`:

```text
Vế trái = 1
Vế phải = 1(1 + 1) / 2 = 1
```

Both sides are equal, so `P(1)` is true.

The base case must not be skipped. A transition rule may be valid yet fail to guarantee the statement holds if the starting point is false. For instance, the statement `P(n): n > 0` has the property "if `P(k)` then `P(k + 1)`", but if the domain starts at `n₀ = 0`, the base case `P(0)` is false. Therefore we cannot conclude `P(n)` holds for all `n ≥ 0`.

### Choosing the right starting point

The value `n₀` must match the domain required by the problem and the domain where the formula is meaningful. A few notes:

- If the problem says "for all `n ≥ 1`", check `P(1)`.
- If the problem says "for all `n ≥ 0`", check `P(0)`.
- If the formula only makes sense from a certain value onward, do not arbitrarily extend the conclusion to smaller values.
- If a recurrence relation depends on two previous values, two or more base cases may be needed.

## 3. Inductive hypothesis

In the inductive step, we pick an arbitrary integer `k` in the domain under consideration and **temporarily assume** `P(k)` is true. This assumption is called the **inductive hypothesis**.

```text
Giả thiết quy nạp: P(k) đúng
```

The inductive hypothesis is the foothold used to prove `P(k + 1)`. It is not the final conclusion, nor does it mean we are allowed to assume the statement to be proved holds for all numbers.

For example, with the summation formula:

```text
P(k): 1 + 2 + ... + k = k(k + 1) / 2
```

In the inductive step, we assume:

```text
1 + 2 + ... + k = k(k + 1) / 2
```

We must use this equality to deduce the corresponding formula when the sum includes the additional term `k + 1`.

### Distinguishing the inductive hypothesis and what is to be proved

- The inductive hypothesis speaks about `k`: `P(k)`.
- The goal of the inductive step speaks about the next number: `P(k + 1)`.
- The conclusion of the entire proof speaks about all `n ≥ n₀`.

One must not begin the inductive step by assuming `P(k + 1)` is true, because doing so assumes the very statement to be proved in that step.

## 4. Inductive step

The inductive step proves that for any integer `k` in the domain, the statement `P(k)` implies `P(k + 1)`:

```text
P(k) ⇒ P(k + 1)
```

How to carry it out usually consists of:

1. Pick an arbitrary `k ≥ n₀`.
2. Assume `P(k)` is true.
3. Explicitly write `P(k + 1)` to be proved.
4. Use the inductive hypothesis, definitions, and valid transformations to deduce the goal.
5. Conclude `P(k + 1)` is true.

Because `k` was chosen arbitrarily, we have proved the transition rule holds for all `k ≥ n₀`.

## 5. Complete example: proving the sum formula from 1 to n

We prove for all integers `n ≥ 1`:

```text
1 + 2 + ... + n = n(n + 1) / 2
```

Let:

```text
P(n): 1 + 2 + ... + n = n(n + 1) / 2
```

**Base case:**

For `n = 1`, the left-hand side equals `1`; the right-hand side equals `1(1 + 1)/2 = 1`. Thus `P(1)` is true.

**Inductive hypothesis:**

Pick an arbitrary `k ≥ 1` and assume `P(k)` is true, meaning:

```text
1 + 2 + ... + k = k(k + 1) / 2
```

**Inductive step:**

We need to prove `P(k + 1)`:

```text
1 + 2 + ... + k + (k + 1)
= (k + 1)(k + 2) / 2
```

From the inductive hypothesis:

```text
1 + 2 + ... + k + (k + 1)
= k(k + 1) / 2 + (k + 1)
= (k + 1)(k / 2 + 1)
= (k + 1)(k + 2) / 2
```

This is precisely the formula to be proved for `k + 1`. Thus `P(k) ⇒ P(k + 1)`.

**Conclusion:**

Since `P(1)` is true and `P(k) ⇒ P(k + 1)` holds for all `k ≥ 1`, by the principle of mathematical induction, the formula holds for all integers `n ≥ 1`.

## 6. Another example: sum of the first n odd numbers

We prove:

```text
1 + 3 + 5 + ... + (2n - 1) = n², với n ≥ 1
```

Let `P(n)` be the equality above.

**Base case:** for `n = 1`, the left-hand side equals `1` and the right-hand side equals `1² = 1`. Therefore `P(1)` is true.

**Inductive hypothesis:** assume for an arbitrary `k ≥ 1`:

```text
1 + 3 + ... + (2k - 1) = k²
```

**Inductive step:** the next odd term is `2(k + 1) - 1 = 2k + 1`. Adding this term to the sum:

```text
1 + 3 + ... + (2k - 1) + (2k + 1)
= k² + 2k + 1       (theo giả thiết quy nạp)
= (k + 1)²
```

Thus `P(k + 1)` is true. From the base case and inductive step, the equality holds for all `n ≥ 1`.

This example illustrates how to recognize what changes between `P(k)` and `P(k + 1)`: only one new term needs to be added.

## 7. Divisibility example

We prove `3^n - 1` is even for all integers `n ≥ 0`.

Let `P(n): 3ⁿ - 1` is divisible by `2`.

**Base case:** for `n = 0`, `3⁰ - 1 = 0`, and `0` is divisible by `2`. Thus `P(0)` is true.

**Inductive hypothesis:** assume `P(k)` is true, i.e., there exists an integer `m` such that:

```text
3^k - 1 = 2m
```

**Inductive step:**

```text
3^(k + 1) - 1
= 3 · 3^k - 1
= 3(3^k - 1) + 2
= 3 · 2m + 2
= 2(3m + 1)
```

Since `3m + 1` is an integer, `3^(k + 1) - 1` is divisible by `2`. Therefore `P(k + 1)` is true.

In conclusion, `3^n - 1` is even for all `n ≥ 0`.

## 8. Why must the three components go together?

The three components serve different functions:

| Component | Question to answer | What happens if the component is missing |
|---|---|---|
| Base case | Does the statement hold at the starting point? | No starting point to initiate the chain of reasoning |
| Inductive hypothesis | What are we allowed to temporarily assume at `k`? | No clear foothold to deduce the next case |
| Inductive step | Does `P(k)` imply `P(k + 1)`? | No guarantee that the statement continues to hold at subsequent values |

Checking only a few initial values does not prove a statement over an infinite domain. Conversely, proving only the inductive step while omitting the base case is also insufficient. An inductive conclusion is valid only when both conditions of the principle are confirmed.

## 9. Strong induction and multiple base cases

In **strong induction**, instead of assuming only `P(k)` is true, we assume all cases from the starting point up to `k` are true:

```text
P(n₀), P(n₀ + 1), ..., P(k)
```

Then we use these hypotheses to prove `P(k + 1)`. This approach is useful when the next case depends on multiple previous cases, such as proving properties of the Fibonacci sequence or certain problem-decomposition algorithms.

If the transition step requires two previous values, it may be necessary to prove two consecutive base cases, for example `P(0)` and `P(1)`, and then prove that `P(k)` and `P(k + 1)` imply `P(k + 2)`. The number of base cases must be enough to properly launch the recurrence rule.

Strong induction and simple induction have equivalent power in proving statements over natural numbers, though each form may be more convenient for a particular problem structure.

## 10. Connection to algorithms and loop invariants

Induction arises naturally when analyzing algorithms by input size or number of iterations.

**Recursive algorithms:** to prove a recursive function is correct, we usually prove the smallest case (base case), then assume calls with smaller inputs are already correct and prove the current call returns the right result. This structure parallels the base case and inductive step of induction.

For example, with a function computing factorial:

```java
long factorial(int n) {
    if (n == 0) return 1;
    return n * factorial(n - 1);
}
```

We can prove the function returns `n!` for all integers `n ≥ 0`: the case `n = 0` returns `1 = 0!`; for `n > 0`, assuming the call `factorial(n - 1)` returns `(n - 1)!`, the function returns `n × (n - 1)! = n!`. This argument requires the additional assumptions that the input is valid and the recursive calls terminate.

**Loops:** a loop invariant is a statement that must hold before and after each iteration. We usually prove:

1. The invariant holds before the first iteration (initialization).
2. If the invariant holds before an iteration and the loop condition allows the loop body to execute, it still holds after that iteration (maintenance).
3. When the loop terminates, combining the invariant with the termination condition implies the desired result.

This is an induction-style argument on the number of iterations. The initialization step corresponds to the base case; the maintenance step corresponds to the inductive step. One must distinguish the invariant from the termination condition: the invariant describes what always stays true, whereas the termination condition tells when the loop stops.

## 11. Common mistakes

1. **Choosing the wrong starting point:** proving `P(1)` yet concluding for all `n ≥ 0`.
2. **Forgetting the base case:** having a valid inductive step is still not enough to conclude the whole sequence of statements is true.
3. **Assuming what needs to be proved:** in the inductive step, assume `P(k)`, not `P(k + 1)`.
4. **Not stating the inductive hypothesis clearly:** one must write the exact expression `P(k)` being assumed.
5. **Failing to prove the general inductive step:** checking `k = 1`, `2`, `3` does not replace a proof for an arbitrary `k`.
6. **Transforming the next term incorrectly:** when going from `P(k)` to `P(k + 1)`, one must identify accurately which part is newly added or changed.
7. **Ignoring domain conditions:** if `k ≥ n₀`, every division, root, or operation in the proof must be valid on that domain.
8. **Missing base cases for multi-step recurrences:** if `P(k + 2)` depends on both `P(k)` and `P(k + 1)`, a single base case is usually insufficient.

## 12. Procedure for writing an inductive proof

Before writing, clearly determine:

- What is the statement `P(n)` to be proved?
- From what value does the domain of `n` start?
- How does the formula or algorithm change when moving from `k` to `k + 1`?
- Which inductive hypothesis does the inductive step need?
- Are multiple base cases or strong induction required?

When presenting, a consistent structure should be used:

```text
Đặt P(n) là ... với n ≥ n₀.

Bước cơ sở:
Kiểm tra P(n₀).

Giả thiết quy nạp:
Giả sử P(k) đúng với k ≥ n₀.

Bước chuyển:
Từ giả thiết quy nạp, chứng minh P(k + 1).

Kết luận:
Theo nguyên lý quy nạp, P(n) đúng với mọi n ≥ n₀.
```

## 13. Self-check

1. To prove `P(n)` holds for all `n ≥ 1`, which case must the base case check? Answer: `P(1)`.
2. In the inductive step, what do we assume? Answer: `P(k)` is true for an arbitrary `k` in the domain, and then we prove `P(k + 1)`.
3. Why must we not assume `P(k + 1)` from the start? Because that is the very statement to be proved in the inductive step.
4. Is proving the inductive step while omitting the base case sufficient? No, because no initial case has been verified.
5. If a recurrence sequence needs two previous values to compute the next value, what must be noted? Two base cases and a sufficiently strong inductive hypothesis may be needed.
6. How does a loop invariant relate to induction? Initialization corresponds to the base case; maintenance corresponds to the inductive step across each iteration.

Mathematical induction is a rigorous proof pattern: verify the first case, assume an arbitrary case is true, and prove the next case is also true. When all three components — base case, inductive hypothesis, and inductive step — are written completely and accurately, we can deduce that the statement holds over the entire specified consecutive integer domain.
