# Proof by contradiction

Some conclusions are difficult to prove directly because we do not yet know where to begin. In that case, we can temporarily assume the conclusion to be proved is false, and then use known hypotheses and definitions to deduce something impossible. When the negated assumption leads to a contradiction, we conclude that assumption is false and the original conclusion must be true. This style of reasoning is called **proof by contradiction**.

In the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, proof by contradiction trains how to check consistency of hypotheses, detect impossible conditions, and reason about correctness. The lesson belongs to the chapter **Proof Techniques**, focusing on the structure of a proof by contradiction, how to choose the negated assumption, arithmetic examples, and applications when analyzing models or algorithms.

After the lesson, you can:

- Write accurately the negation of the conclusion to be proved.
- Use the negated assumption together with definitions and known theorems to deduce a contradiction.
- Distinguish proof by contradiction from direct proof and proof by contrapositive.
- Apply contradiction to existential, universal, and uniqueness propositions and arithmetic problems.
- Identify circular reasoning, unsupported assumptions, and irrelevant contradictions.

## 1. Core idea

A mathematical proof starts from accepted hypotheses and must reach the conclusion through valid reasoning steps. With proof by contradiction, we add a temporary assumption: **the negation of the conclusion**. If a contradiction is deduced from the original hypotheses and the temporary assumption, then there cannot be a case where the conclusion is false.

Denote `Γ` as the set of hypotheses and `Q` as the conclusion. We want to prove `Q` from `Γ`. Proof by contradiction has the structure:

\[
\Gamma,\;\neg Q\;\vdash\;\bot
\qquad\Longrightarrow\qquad
\Gamma\;\vdash\;Q.
\]

Where:

- `¬Q` is the negation of conclusion Q.
- `⊥` is the symbol representing a contradiction, i.e., something that cannot be true in the axiom system being used.
- `⊢` indicates that the conclusion on the right is deduced by a valid chain of reasoning from the assumptions on the left.

A contradiction can appear in the form `P ∧ ¬P`, two conflicting results such as `a < b` and `a ≥ b`, a number that is both even and odd, or an impossible equality such as `0 = 1` in ordinary arithmetic.

### Steps to carry out

1. **State clearly what must be proved:** write the conclusion as a proposition Q.
2. **Negate the conclusion:** determine `¬Q` accurately, paying attention to quantifiers and conditions of the proposition.
3. **Assume the negation is true:** temporarily add `¬Q` to the given hypotheses.
4. **Reason:** use definitions, hypotheses, known theorems, and valid manipulations to derive consequences.
5. **Point out the contradiction:** state clearly two things that cannot hold simultaneously or a result that conflicts with an accepted assumption.
6. **Conclude:** the assumption `¬Q` cannot be true; therefore Q is true.

The important point is to identify a concrete contradiction. The feeling that an assumption "seems absurd" is not yet a proof.

## 2. Negating the proposition to be proved accurately

A common mistake is negating the conclusion incorrectly. Before starting a proof by contradiction, determine the logical structure of the proposition.

| Conclusion to be proved | Negation to assume |
|---|---|
| `Q` | `¬Q` |
| `P ⇒ Q` | `P ∧ ¬Q` (negation of implication) |
| `∀x∈D, P(x)` | `∃x∈D, ¬P(x)` |
| `∃x∈D, P(x)` | `∀x∈D, ¬P(x)` |
| `¬∃x∈D, P(x)` | `∃x∈D, P(x)` |
| `∃!x∈D, P(x)` | Does not exist uniquely: no solution or at least two distinct solutions |

Two quantifier negation rules are especially important:

\[
\neg\forall x\in D\;P(x)
\;\equiv\;
\exists x\in D\;\neg P(x),
\]

\[
\neg\exists x\in D\;P(x)
\;\equiv\;
\forall x\in D\;\neg P(x).
\]

For example, the negation of "every integer n satisfies `n² ≥ 0`" is "there exists an integer n such that `n² < 0`". Not "every integer n satisfies `n² < 0`".

For the conclusion "there exists a unique x satisfying P(x)", the negation has two possibilities: no object satisfies P, or at least two distinct objects both satisfy P. Therefore:

\[
\neg\exists!x\;P(x)
\;\equiv\;
\big(\forall x\;\neg P(x)\big)
\;\lor\;
\exists x\exists y\;\big(P(x)\land P(y)\land x\ne y\big).
\]

Writing the negation accurately helps us choose a meaningful temporary assumption and avoid proving a proposition different from the problem.

## 3. Simple example: there is no greatest integer

We prove there does not exist a greatest integer.

**Proposition:** For every integer `n`, there exists an integer greater than n.

\[
\forall n\in\mathbb{Z}\;\exists m\in\mathbb{Z}\;(m>n).
\]

**Proof by contradiction:** Assume the conclusion is false. Then there exists an integer `N` that is the greatest integer, meaning:

\[
\forall m\in\mathbb{Z},\quad m\le N.
\]

However, `N+1` is also an integer and `N+1>N`. This contradicts the assumption that every integer is no greater than N. We have a contradiction. Thus there is no greatest integer. `□`

This example shows how to use contradiction to prove a universal proposition via negation: we assume there is an object violating the general conclusion, then construct an object even greater than it.

## 4. Classic example: the square root of 2 is irrational

We prove `√2` is not a rational number. A rational number can be written as a fraction `p/q`, where p, q are integers, `q ≠ 0`. We can always reduce the fraction so that `p` and `q` are coprime.

**Proposition:** `√2` is irrational.

**Proof by contradiction:** Suppose to the contrary that `√2` is rational. Then there exist two integers p, q such that:

\[
\sqrt{2}=\frac{p}{q},\qquad q\ne 0,
\]

and the fraction is already reduced, i.e., `gcd(p,q)=1`. Squaring both sides:

\[
p^2=2q^2.
\]

Since `p²` equals twice an integer, `p²` is even. If p were odd, it would have the form `p=2k+1`; then:

\[
p^2=(2k+1)^2=4k^2+4k+1=2(2k^2+2k)+1,
\]

which is odd. Therefore p must be even. Set `p=2k`. Substituting into the equality above:

\[
4k^2=2q^2
\quad\Longrightarrow\quad
q^2=2k^2.
\]

A similar argument shows `q²` is even, so q is also even. Thus both p and q are divisible by 2, contradicting the condition `gcd(p,q)=1` that the fraction was reduced.

The assumption that `√2` is rational leads to a contradiction. Therefore `√2` is irrational. `□`

In this proof, the contradiction does not lie in the equality `p²=2q²` alone; that equality can perfectly well hold for some integers p, q. The contradiction appears when we simultaneously require the fraction to be in lowest terms and prove that both numerator and denominator are even.

## 5. Example: there are infinitely many prime numbers

Contradiction is also useful when proving a set cannot be finite.

**Proposition:** There are infinitely many prime numbers.

**Proof by contradiction:** Suppose there are only finitely many prime numbers. List all of them as:

\[
p_1,p_2,\ldots,p_n.
\]

Consider the integer:

\[
N=p_1p_2\cdots p_n+1.
\]

Since `N>1`, N has at least one prime divisor, call it q. By assumption, q must be in the list `p_1,...,p_n`. Therefore q divides the product `p_1p_2...p_n`.

On the other hand, q also divides N. Therefore q must divide the difference:

\[
N-p_1p_2\cdots p_n=1.
\]

No prime number divides 1. This contradiction shows that the assumption of having only finitely many prime numbers is false. Hence there are infinitely many prime numbers. `□`

Point to note: the constructed number N is not necessarily prime. We only need to know N is greater than 1 so it has a prime divisor q; that prime divisor cannot be in the list assumed to be complete.

## 6. Contradiction to prove uniqueness

To prove that an object satisfying a condition is unique, we need to prove there cannot be two different objects both satisfying the condition. Contradiction is often used by assuming there exist two distinct solutions and then deducing that they are actually equal.

Suppose we need to prove the equation:

\[
2x+3=7
\]

has at most one real solution.

**Proof:** Suppose there are two distinct real solutions x and y. Since both are solutions:

\[
2x+3=7,\qquad 2y+3=7.
\]

Subtracting the two equalities gives `2x-2y=0`, which implies `x=y`. This contradicts the assumption `x≠y`. Thus the equation has at most one solution.

To conclude that the equation has **exactly one** solution, we must also prove that a solution exists. Substituting `x=2` into the equation gives `2·2+3=7`, so x=2 is a solution. Combining existence and uniqueness, the equation has exactly one real solution.

The general reasoning template for proving uniqueness of a solution is:

1. Assume x and y both satisfy condition P.
2. Further assume `x≠y` (negation of uniqueness).
3. Use P(x), P(y), and the hypotheses to deduce `x=y`.
4. Contradicts `x≠y`, so there cannot be two distinct solutions.

## 7. How do proof by contradiction and proof by contrapositive differ?

These two methods are often confused because both use the negation of a proposition. However, their goals and reasoning structures differ.

Suppose we need to prove `P ⇒ Q`:

| Method | Starting assumptions | What must be deduced |
|---|---|---|
| Direct | P | Q |
| Contrapositive | `¬Q` | `¬P` |
| Contradiction | P and `¬Q` | Contradiction `⊥` |

**Proof by contrapositive** proves the logically equivalent proposition: `¬Q ⇒ ¬P`. It does not need to assume P simultaneously. **Proof by contradiction** assumes both P (the condition of the implication) and `¬Q` (the negation of the conclusion), and then proves those two assumptions cannot be simultaneously true.

For example, the proposition "if n² is even then n is even" can be proved by contrapositive:

- Assume n is odd, i.e., `n=2k+1`.
- Then `n²=4k²+4k+1` is odd.
- Thus if n² is even then n cannot be odd; therefore n is even.

If using contradiction, we assume `n²` is even yet n is odd, then expand n² to see it is both even by assumption and odd by calculation. Both ways are valid; choose the way that makes the argument clearest.

## 8. Using contradiction with quantifiers

Contradiction is especially useful when the negation of the conclusion produces a concrete object for us to analyze.

### Proving a universal proposition

To prove `∀x∈D P(x)`, assume the negation:

\[
\exists x\in D\;\neg P(x).
\]

Pick an element `x₀` satisfying `¬P(x₀)` and use the hypotheses to deduce a contradiction. When no counterexample can exist, proposition P holds for all x in D.

### Proving non-existence of an object

To prove `¬∃x∈D P(x)`, assume there is an `x₀∈D` satisfying P(x₀). From the properties of x₀ and the hypotheses, deduce an impossibility. Then no object satisfies P.

### Proving existence

To prove `∃x∈D P(x)` by contradiction in classical logic, assume no object satisfies P:

\[
\forall x\in D\;\neg P(x).
\]

If this assumption leads to a contradiction, we conclude there must exist at least one object satisfying P. This proof method can establish existence without directly exhibiting a concrete object. If the problem asks to construct or compute a solution, provide an explicit solution when possible.

### Proving unique existence

To prove `∃!x∈D P(x)`, usually split into two parts:

- **Existence:** find an object `x₀∈D` satisfying P(x₀), using contradiction if appropriate.
- **Uniqueness:** assume there are two objects x, y both satisfying P and `x≠y`; deduce a contradiction.

One must not prove only uniqueness and then conclude there is exactly one object, because "at most one" still allows there to be no object at all.

## 9. Applications in computer science

In computer science, many arguments take the form "there cannot be such a state," "there cannot be two different results," or "there does not exist an input violating the property." These are natural situations for using contradiction.

### Checking consistency of constraints

Suppose a system requires an account to be simultaneously active (`Active(u)`) and not active (`¬Active(u)`). To prove no account satisfies both conditions simultaneously, assume such a u exists. Then we have `Active(u) ∧ ¬Active(u)`, which is a contradiction. This shows the set of conditions cannot be satisfied simultaneously.

In data modeling, a similar approach helps prove a set of constraints has no solution. One must distinguish detecting a contradiction in a model from asserting that the entire software cannot run: the conclusion applies only to the domain and conditions put into the model.

### Reasoning about algorithm correctness

To prove an algorithm always returns a correct result, we can assume there exists a valid input for which the algorithm returns a wrong result. Then use the specification, loop invariants, data structures, and execution steps to deduce that the output must both satisfy the correctness condition by proof and violate that condition by assumption. The contradiction shows there cannot be such a counterexample input.

Example of argument structure:

1. Assume there is a valid input that causes the algorithm to return an element that is not the target element.
2. Use the invariant to prove the returned element must lie in the valid candidate set.
3. Use the termination condition to prove every other candidate has been eliminated or the returned element satisfies the specification.
4. This result contradicts the assumption that the algorithm returns a wrong element.

Contradiction does not replace constructing invariants or proving the steps of the algorithm. It is a way of organizing the argument: assume a counterexample exists and then rule out that possibility using proved properties.

### Distinguishing proof of non-existence from not yet found

A test run that finds no counterexample only shows that no failing case was detected among the tested inputs. To prove there is no counterexample, one needs an argument covering the entire input domain or a mathematically grounded verification method. Contradiction provides the structure for such an argument when we can deduce a contradiction from the assumption that a counterexample exists.

## 10. Common mistakes

- **Negating the conclusion incorrectly:** especially prone to happen with propositions containing `∀`, `∃`, or implication. Write the negation as a formula before reasoning.
- **Forgetting to keep the original hypotheses:** in contradiction, only the negation of the conclusion is a temporary assumption; the hypotheses of the problem must still be used.
- **Failing to state the contradiction clearly:** one must point out two conflicting statements or a result violating a specific definition/hypothesis.
- **Using an unproved result:** a step cannot be called "obvious" if it is precisely what needs to be proved.
- **Circular reasoning:** one must not use conclusion Q to deduce a contradiction after assuming `¬Q`, unless Q has been proved independently.
- **Adding assumptions not in the problem:** for example, assuming a fraction is in lowest terms without explaining that every rational number can be written in lowest terms.
- **Confusing contradiction with contrapositive:** check whether we are assuming `P ∧ ¬Q` or only `¬Q`.
- **Overbroad conclusion:** if the contradiction only arises under specific hypotheses, the conclusion applies only within that scope.

A good proof by contradiction clearly shows the reader: what is assumed, which results are used, where the contradiction lies, and why that contradiction forces the original conclusion to be true.

## 11. Process for writing a proof by contradiction

When presenting a solution, the following template can be used:

```text
Ta cần chứng minh: [kết luận Q].

Giả sử ngược lại rằng [phủ định của Q].
Từ giả thiết ..., theo định nghĩa/định lý ..., suy ra ...
Mặt khác, từ ..., ta có ...
Hai kết quả này mâu thuẫn vì ...
Vậy giả sử ngược lại là sai. Do đó [kết luận Q] đúng.
```

Before finishing, check:

1. Is the negation logically correct?
2. Are the variables and domain under consideration clearly defined?
3. Is each reasoning step justified?
4. Does the contradiction genuinely conflict with a hypothesis, definition, or known theorem?
5. Is the final conclusion the exact original proposition?

## 12. Self-check exercises

**Exercise 1 – No greatest integer.** Write the negation of the proposition "for every integer n, there exists an integer m greater than n". Use contradiction to prove the original proposition.

**Exercise 2 – Irrational numbers.** In the proof that `√2` is irrational, why must the fraction `p/q` be chosen in lowest terms? At which step does the contradiction appear?

**Exercise 3 – Prime numbers.** Restate the proof that there are infinitely many prime numbers. Explain why the number `N=p_1p_2...p_n+1` does not have to be prime for the argument to remain valid.

**Exercise 4 – Uniqueness.** Suppose x and y are both solutions of the equation `5x-4=11`. Use contradiction to prove the equation has at most one solution, then prove it has exactly one solution.

**Exercise 5 – Negating quantifiers.** Write the exact negation of the propositions: "every user has an email", "there is a document that is made public", and "each student has exactly one advisor".

**Exercise 6 – Contradiction or contrapositive?** For the proposition "if n² is divisible by 3 then n is divisible by 3", state how to prove it by contrapositive and how to prove it by contradiction. Point out the temporary assumption of each method.

**Synthesis exercise:** An algorithm takes a nonempty list of integers and is described as always returning a minimum element. Outline a proof by contradiction for the correctness of the result: assume the algorithm returns an element that is not minimum, use the "minimum element" specification to identify another smaller element, and then point out a contradiction with a condition the algorithm proved upon termination. Clearly state the invariant or termination condition needed for this argument to be complete.

Proof by contradiction is especially useful when the conclusion states that there is no counterexample, no two different objects satisfy a condition simultaneously, or a state cannot exist. Start with an accurate negation, derive consequences from the hypotheses, and conclude only when a concrete contradiction has been pointed out.
