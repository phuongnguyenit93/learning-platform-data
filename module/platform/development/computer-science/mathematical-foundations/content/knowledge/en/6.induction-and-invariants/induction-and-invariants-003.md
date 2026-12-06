# Strong induction and equivalence to weak induction

Mathematical induction proves that a statement holds for an entire sequence of integers by verifying the starting case and proving that truth is transmitted to subsequent cases. In ordinary induction, the transmission step usually uses only the immediately preceding case. However, many problems with recursive structure need to rely on multiple smaller cases, or even pick an arbitrary smaller case. In such situations, **strong induction** is a more natural way to present the proof.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, induction helps reason about the correctness of formulas, data structures, and algorithms. This lesson belongs to the **Induction and Invariants** chapter, focusing on the statement of strong induction, its equivalence to weak induction, how to choose the inductive hypothesis, and applications to problems related to multiple smaller cases.

After this lesson, you will be able to:

- Correctly write the strong inductive hypothesis and step on a specified starting integer domain.
- Distinguish strong induction from ordinary induction and understand why the two principles are equivalent.
- Choose base cases suitable for the recurrence rule or problem structure.
- Use strong induction to prove a result that depends on multiple smaller sizes.
- Recognize how strong induction is used in recursive algorithms and correctness arguments.

## 1. Review of ordinary induction

Suppose `P(n)` is a statement defined for integers `n ≥ n₀`. The ordinary principle of mathematical induction has two parts:

1. **Base case:** prove `P(n₀)` is true.
2. **Inductive step:** for an arbitrary integer `k ≥ n₀`, assume `P(k)` is true and prove `P(k+1)` is true.

When both parts are proved, we conclude:

\[
\forall n\ge n_0,\quad P(n).
\]

Assuming `P(k)` in the inductive step is called the **inductive hypothesis**. We may only use it to prove `P(k+1)` after explicitly stating that it is the temporary assumption of the inductive step.

### Familiar example

Prove the sum of the first n positive integers:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},\qquad n\ge1.
\]

Let `P(n)` be the equality above.

- **Base case:** for `n=1`, both sides equal 1, so `P(1)` is true.
- **Inductive step:** assume `P(k)` is true, i.e., the sum up to k equals `k(k+1)/2`. Then:

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

This is the formula to be proved at `k+1`. By ordinary induction, the equality holds for all `n≥1`.

In this example, knowing only the sum at step k is enough to compute the sum at the next step. However, not every problem has this property.

## 2. Statement of strong induction

**Strong induction**, also called complete induction, replaces the assumption "`P(k)` is true" with the stronger assumption: "every statement from the starting case up to `P(k)` is true".

For a statement `P(n)` over integers `n≥n₀`, we prove:

1. **Base case:** prove `P(n₀)` is true.
2. **Strong inductive step:** for an arbitrary integer `k≥n₀`, assume:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

are all true, and then prove `P(k+1)` is true.

The conclusion remains:

\[
\forall n\ge n_0,\quad P(n).
\]

The hypothesis of the strong inductive step can be written concisely as follows:

\[
\left(\forall j\in\mathbb{Z},\;n_0\le j\le k\Rightarrow P(j)\right)
\;\Longrightarrow\;P(k+1).
\]

The difference lies in the scope of the hypothesis. At step k, we can use any `P(j)` with `n₀≤j≤k`, as long as the argument only uses cases already within the scope of the hypothesis. One must not use `P(k+1)` or a larger case because that is precisely what needs to be proved or has not yet been established.

### Comparison of the two forms of induction

| Component | Ordinary induction | Strong induction |
|---|---|---|
| Base case | Prove `P(n₀)` | Prove `P(n₀)` |
| Hypothesis at step k | Only `P(k)` | All of `P(n₀),...,P(k)` |
| Goal at step k | `P(k+1)` | `P(k+1)` |
| When suitable | The new case depends directly on the previous case | The new case may depend on multiple smaller cases |

Strong induction does not change the domain to be proved. It merely provides a broader inductive hypothesis, convenient when the problem has a complex recurrence relation.

## 3. Why are strong induction and ordinary induction equivalent?

The two principles have different statements but have equivalent logical power over consecutive integers. Each principle can be derived from the other.

### From ordinary induction to strong induction

Suppose we have:

- `P(n₀)` is true.
- For all `k≥n₀`, if `P(n₀),P(n₀+1),...,P(k)` are all true then `P(k+1)` is true.

We want to prove every `P(n)` is true using ordinary induction. Define a new statement:

\[
Q(n):\quad P(n_0)\land P(n_0+1)\land\cdots\land P(n).
\]

In other words, `Q(n)` asserts that all cases from n₀ to n are true.

**Base case:** `Q(n₀)` is simply `P(n₀)`, so it is true.

**Inductive step:** assume `Q(k)` is true. By definition, we know all of `P(n₀),...,P(k)` are true. Using the strong inductive step, we deduce `P(k+1)` is true. Combining with the previous statements, we have `Q(k+1)` is true.

By ordinary induction, `Q(n)` holds for all `n≥n₀`. Since `Q(n)` implies `P(n)`, it follows that `P(n)` holds for all n in the domain under consideration.

### From strong induction to ordinary induction

Suppose we have the base case `P(n₀)` and the ordinary inductive step:

\[
P(k)\Rightarrow P(k+1),\qquad k\ge n_0.
\]

To apply the principle of strong induction, assume all of `P(n₀),...,P(k)` are true. Among those statements is `P(k)`. By the ordinary inductive step, `P(k+1)` is true. Thus the condition of the strong inductive step is satisfied, and the principle of strong induction gives us `P(n)` true for all `n≥n₀`.

Deriving each from the other proves that strong induction and ordinary induction are equivalent in proving power. Choosing strong induction does not change what results can be proved; it makes the inductive hypothesis better suited to the structure of certain problems.

## 4. Main example: every integer greater than 1 has a prime divisor

We prove that every integer `n≥2` is divisible by at least one prime number. This problem suits strong induction because if n is composite, we may need to inspect a divisor smaller than n, not necessarily `n-1`.

**Proposition:** For every integer `n≥2`, there exists a prime number p such that `p` divides n.

Let `P(n)` be the statement above.

**Base case:** for `n=2`, the number 2 is prime and 2 divides 2. Thus `P(2)` is true.

**Strong inductive step:** consider an integer `k≥2`. Assume `P(2),P(3),...,P(k)` are all true. We prove `P(k+1)`.

- If `k+1` is prime, choose `p=k+1`; then p divides `k+1`.
- If `k+1` is composite, by definition of a composite number there exist integers a, b such that:

\[
k+1=ab,\qquad 2\le a\le k,\qquad 2\le b\le k.
\]

Because `a≤k` and `a≥2`, the strong inductive hypothesis tells us that a has a prime divisor p. Since p divides a and a divides `k+1`, p also divides `k+1`. Thus `P(k+1)` is true.

In both cases, `P(k+1)` is true. By strong induction, every integer `n≥2` has at least one prime divisor. `□`

This example shows why the strong hypothesis is useful: when `k+1` is composite, we use the property of the factor a, and a can be much smaller than k. Assuming only `P(k)` would not directly provide information about a.

From this result, we can further prove that every integer greater than 1 can be factored into a product of prime numbers. To prove the existence of such a factorization, we can use strong induction itself:

- If n is prime, n is already a product consisting of one prime factor.
- If n is composite, write `n=ab` with `2≤a,b<n`. By the strong inductive hypothesis, both a and b can be factored into products of primes; combining the two factorizations gives a factorization of n.

This argument only proves the existence of a factorization. Uniqueness of prime factorization is a separate result that requires an additional proof.

## 5. When are multiple base cases needed?

Strong induction does not require having only one base case. The number of base cases must be enough to start the reasoning process, especially when a recurrence formula or recursive structure needs multiple prior values.

Suppose we want to prove `P(n)` for `n≥n₀`, and the inductive step at n needs to use r previous cases:

\[
P(n),P(n+1),\ldots,P(n+r-1)
\quad\text{to deduce}\quad P(n+r).
\]

In that situation, we usually prove the base cases:

\[
P(n_0),P(n_0+1),\ldots,P(n_0+r-1),
\]

and then prove the inductive step for all appropriate n. Strong induction allows using all cases already proved earlier.

### Example: Fibonacci sequence

Consider the sequence defined by:

\[
F_0=0,\qquad F_1=1,\qquad F_{n+2}=F_{n+1}+F_n\quad(n\ge0).
\]

To prove a property of `F_n`, we need two initial values because each new value depends on the two preceding values. For example, prove:

\[
F_n\le 2^n,\qquad n\ge0.
\]

**Base cases:** `F₀=0≤1=2⁰` and `F₁=1≤2=2¹`.

**Strong inductive step:** assume `F_j≤2^j` for all `0≤j≤k`, where `k≥1`. We have:

\[
\begin{aligned}
F_{k+1}&=F_k+F_{k-1}\\
&\le 2^k+2^{k-1}\\
&\le 2^k+2^k=2^{k+1}.
\end{aligned}
\]

Thus the inequality holds at step k+1. By strong induction, `F_n≤2^n` for all `n≥0`.

In this example, we need two base cases so the recurrence step has sufficient data. The strong hypothesis supplies both `F_k` and `F_{k-1}`; in fact, a weaker hypothesis consisting only of those two statements could be used, but the strong induction statement remains valid.

## 6. Method of the least element

Another view of strong induction is the **method of the least element** (well-ordering / least counterexample method). The set of non-negative integers has the well-ordering property: every nonempty subset has a least element.

To prove `P(n)` holds for all `n≥n₀`, we can assume there exists at least one counterexample, i.e., an n that does not satisfy P(n). Because the set of counterexamples is a nonempty subset of the integers from n₀ onward, it has a least element m.

Since m is the smallest counterexample:

- Every integer k with `n₀≤k<m` satisfies P(k).
- If from the cases smaller than m we can deduce P(m), we obtain a contradiction with m being a counterexample.

Therefore there cannot be any counterexample and P(n) holds for all n in the domain under consideration.

### Argument diagram

```mermaid
flowchart TD
    A[Giả sử có phản ví dụ] --> B[Chọn phản ví dụ nhỏ nhất m]
    B --> C[Mọi trường hợp từ n0 đến m-1 đều đúng]
    C --> D[Dùng các trường hợp nhỏ hơn để suy ra P(m)]
    D --> E[Mâu thuẫn: m vừa đúng vừa là phản ví dụ]
    E --> F[Không có phản ví dụ]
```

This method is particularly natural when objects are defined in terms of smaller objects, or when we need to prove that a size-decreasing process cannot continue forever without reaching a base case.

## 7. Application in recursive algorithms

A recursive algorithm usually solves a problem of size n by calling itself on one or more smaller subproblems. To prove the algorithm is correct, we usually prove that correct solutions for smaller sizes lead to a correct solution for the current size. This is precisely the structure of strong induction.

### Example: finding a prime divisor by decomposition

Consider a conceptual procedure:

```text
findPrimeDivisor(n):
    if n is prime:
        return n
    find a divisor d with 1 < d < n
    return findPrimeDivisor(d)
```

For n≥2, if n is not prime then n is composite and has a divisor d satisfying `1<d<n`. Each recursive call moves to an integer smaller than n yet still greater than 1. Strong induction can prove that the call on every smaller input returns a prime divisor; from that it follows that the current call also returns a prime divisor of n.

To prove the procedure actually terminates, we also need a progress argument: each call decreases a positive integer quantity (here n), so there cannot be an infinite decreasing chain. Correctness and termination are two related properties, both of which must be proved explicitly.

### Analyzing an algorithm that splits a problem into smaller parts

Suppose an algorithm solves size n by splitting into sizes `a(n)` and `b(n)`, both of which are smaller than n. A strong induction proof can use the hypothesis that the algorithm is already correct for all sizes smaller than n to deduce the result at size n.

The steps are usually:

1. Identify the smallest size(s) for which the algorithm does not need recursive calls and prove those cases are correct.
2. Assume the algorithm is correct for all valid sizes smaller than n.
3. Use the hypothesis to confirm that the recursive calls all return correct answers.
4. Prove that combining the sub-results produces a correct solution for size n.
5. Prove that the sizes of the subcalls strictly decrease to ensure the inductive argument applies.

Merely having recursive calls does not automatically yield a valid proof. One must explicitly state the base cases, decreasing size, and why combining sub-results preserves the specification.

## 8. How to choose between ordinary induction and strong induction

The two methods are equivalent, so choose the one that makes the inductive hypothesis easiest to use.

**Use ordinary induction when:**

- The n+1 case is deduced directly from the n case.
- An inequality or formula can be transformed by replacing n with n+1 and using just one hypothesis `P(n)`.
- The problem has a sequential progression where each step depends only on the immediately preceding step.

**Use strong induction when:**

- Case n may depend on multiple cases smaller than n.
- An object can be decomposed into parts of varying sizes.
- The problem has a recursive structure or recurrence with multiple branches.
- The argument is more convenient when knowing all smaller cases are already true.

The prime factorization example is more natural with strong induction because a composite number can be factored into smaller factors that are not necessarily n-1. The Fibonacci sequence can be proved with ordinary induction if the hypothesis is extended to include two consecutive cases; strong induction expresses directly that both previous cases are permitted to be used.

## 9. Common mistakes

- **Stating only "assume previous cases are true" without specifying the range:** explicitly write `n₀≤j≤k`.
- **Forgetting base cases:** the inductive hypothesis cannot prove the starting case by itself.
- **Missing base cases for multi-step recurrences:** if the proof step needs two previous values, enough initial cases must be initialized.
- **Using an unproved case:** do not use `P(k+1)` to prove `P(k+1)` itself or use indices greater than k in the strong hypothesis.
- **Choosing the wrong domain:** clearly specify whether n starts at 0, 1, or another value.
- **Confusing "all previous cases" with "some previous cases":** the strong hypothesis covers the entire range from n₀ to k, even if in a specific step only a few elements are used.
- **Not proving size decrease in recursive algorithms:** if subcalls are not smaller than the current problem, the inductive hypothesis may not apply and the algorithm may not terminate.
- **Claiming the two principles differ in power:** strong induction and ordinary induction are equivalent; the difference is mainly how the hypothesis is organized.

## 10. Procedure for writing a strong induction proof

When presenting a proof, the following template can be used:

```text
Đặt P(n) là mệnh đề cần chứng minh với n >= n0.

Cơ sở quy nạp:
Kiểm tra P(n0) (và các trường hợp cơ sở bổ sung nếu cần).

Bước quy nạp mạnh:
Cho k >= n0. Giả sử P(j) đúng với mọi j từ n0 đến k.
Từ giả thiết đó, chứng minh P(k+1).

Kết luận:
Theo nguyên lý quy nạp mạnh, P(n) đúng với mọi n >= n0.
```

Before finishing, check yourself:

1. Is the statement P(n) defined for the entire domain to be proved?
2. Are the base cases sufficient to start the inductive step?
3. Does the strong hypothesis cover exactly the indices less than or equal to k?
4. Does every use of the inductive hypothesis specify which index is being used and why it is less than k+1?
5. Does the conclusion cover the entire domain from n₀ onward?

## 11. Self-check exercises

**Exercise 1 – Stating the principle.** Write the statement of strong induction for a predicate `P(n)` with `n≥3`. Clearly state the base case and the range of the inductive hypothesis in the step proving `P(k+1)`.

**Exercise 2 – Comparing the two principles.** Explain why ordinary induction is a special case of strong induction. Then present the idea of using `Q(n)=P(n₀)∧...∧P(n)` to derive strong induction from ordinary induction.

**Exercise 3 – Prime divisor.** Complete the strong induction proof that every integer `n≥2` has at least one prime divisor. Why does the composite case need the hypothesis for numbers smaller than n?

**Exercise 4 – Factorization into primes.** Use strong induction to prove that every integer `n≥2` can be written as a product of one or more prime numbers. Distinguish this existence result from the uniqueness of the factorization.

**Exercise 5 – Multi-step recurrence.** Given the sequence `a₀=1`, `a₁=2`, and `aₙ₊₂=aₙ₊₁+aₙ` for n≥0. To prove a property of every element of the sequence, which base cases are needed? Write the skeleton of the strong inductive step.

**Exercise 6 – Least counterexample.** Explain why if the set of counterexamples to a statement over integers from n₀ onward is nonempty, one can pick a least counterexample. How does the strong inductive hypothesis create a contradiction with that minimality?

**Synthesis exercise:** An algorithm processes an input of size n by splitting it into two subproblems of sizes smaller than n, then combining the results. Write the skeleton of a strong induction proof for the correctness of the algorithm. State the base case, inductive hypothesis, condition on subproblem sizes, and proof obligation in the combine step.

Strong induction is the natural choice when a case needs to be built from multiple smaller cases. Clearly identify the domain, the base cases, and all indices allowed in the hypothesis; then the argument will show why truth propagates to all cases to be proved.
