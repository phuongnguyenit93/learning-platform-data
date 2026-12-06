# Presenting arguments with explicit scope and assumptions

In the **Computer Science Mathematical Foundations** module, a mathematical conclusion is meaningful only when the reader knows which assumptions it is derived from, which objects it applies to, and where its validity stops. A good argument must clarify the proposition to be proved, the definitions being used, the domain under consideration, the inference steps, and the boundary conditions. The presentation also needs to state what the conclusion does **not** guarantee. This lesson trains how to construct a verifiable proof, detect unsupported inference steps, and bound the application of results to real-world models or programs.

## 1. What does a mathematical argument consist of?

A mathematical argument usually has four components:

1. **Proposition under consideration:** states precisely what is to be proved or disproved.
2. **Assumptions:** conditions permitted to be used, including definitions, given facts, and previously proved results.
3. **Rules of inference:** the steps connecting the assumptions to the conclusion.
4. **Conclusion:** what is proved within the exact scope stated.

The general structure can be represented as:

```text
Giả thiết A₁, A₂, ..., Aₖ
             │
             ▼
      Quy tắc suy luận hợp lệ
             │
             ▼
       Kết luận C
```

A proof is not merely a sequence of symbolic manipulations. Every step must be justified by a definition, axiom, assumption, or known theorem. If a step requires an additional condition, that condition must be stated explicitly.

For example, from `n` being divisible by `4`, we can conclude `n` is even. But from `n` being even, we cannot conclude `n` is divisible by `4`. One valid direction of implication does not automatically make the converse direction valid.

## 2. Stating propositions with an explicit domain

The domain specifies which values a variable is permitted to take. The same expression can be true on one domain and false on another.

Consider the statement:

```text
x² ≥ x
```

This statement is not true for all real numbers. For instance, `x=1/2` gives `1/4 < 1/2`. However, it is true for every integer `n`, because:

```text
n² - n = n(n-1) ≥ 0
```

For integers, two consecutive numbers `n` and `n−1` are either both non-negative or both non-positive; their product is non-negative. Therefore:

```text
n² ≥ n với mọi n ∈ ℤ
```

This example shows that the phrase "for all numbers" is insufficient without specifying which set the numbers belong to. In writing and in code, it is necessary to specify the data type and valid domain: integers, real numbers, natural numbers, finite sets, strings, or graphs.

### 2.1. Universal and existential quantifiers

Two common quantifiers:

- `∀x∈D, P(x)`: for all `x` in domain `D`, property `P(x)` holds.
- `∃x∈D: P(x)`: there exists at least one `x` in `D` such that `P(x)` holds.

The negations of these two statements are:

```text
¬(∀x∈D, P(x))  ⇔  ∃x∈D: ¬P(x)
¬(∃x∈D, P(x))  ⇔  ∀x∈D: ¬P(x)
```

To disprove a universal proposition, it suffices to provide one counterexample belonging to the right domain. To disprove an existential proposition, one must prove that every element in the domain fails to satisfy the property.

### 2.2. Quantifier order changes meaning

Consider two statements:

```text
∀x∈A, ∃y∈B: R(x,y)
∃y∈B, ∀x∈A: R(x,y)
```

The first statement allows each `x` to have a different `y`. The second statement requires a single `y` to be chosen that relates to every `x`. The two statements are not equivalent.

For example, with `A=B=ℝ` and `R(x,y)` meaning `y>x`: for each `x` we can choose `y=x+1`, so the first statement is true. But there does not exist a single real number `y` greater than every real number `x`, so the second statement is false.

When presenting a conclusion, preserve the correct quantifier order and state clearly which variables the chosen element depends on.

## 3. Implication, converse, and contrapositive

An implication has the form:

```text
P ⇒ Q
```

Read as "if `P` is true then `Q` is true". `P` is a sufficient condition for `Q`; `Q` is a necessary condition for `P`.

Three related statements must be distinguished:

| Form | Notation | Meaning |
|---|---|---|
| Original statement | `P⇒Q` | If `P` then `Q` |
| Converse | `Q⇒P` | If `Q` then `P` |
| Contrapositive | `¬Q⇒¬P` | If not `Q` then not `P` |

The original statement is logically equivalent to its contrapositive, but not necessarily equivalent to its converse.

### 3.1. Example of sufficient and necessary conditions

For an integer `n`:

```text
4 | n  ⇒  2 | n
```

If `n` is divisible by `4`, then there exists an integer `k` such that `n=4k=2(2k)`, so `n` is divisible by `2`.

The converse direction is false: `n=2` is divisible by `2` but not divisible by `4`. Therefore, divisibility by `4` is a sufficient condition for being even; divisibility by `2` is a necessary condition for divisibility by `4`.

### 3.2. When can equivalence be used?

To write `P⇔Q`, both directions must be proved:

```text
P ⇒ Q
Q ⇒ P
```

For example, for an integer `n`, `n` is even if and only if there exists `k∈ℤ` such that `n=2k`. This is an equivalence definition, not merely a one-way implication.

Do not use the phrases "if", "only if", and "if and only if" interchangeably at will:

- "`P` if `Q`" usually expresses `Q⇒P`.
- "`P` only if `Q`" expresses `P⇒Q`.
- "`P` if and only if `Q`" expresses both directions.

## 4. Choosing an appropriate proof method

There is no single proof method for all propositions. The form of the conclusion often suggests how to proceed.

### 4.1. Direct proof

To prove `P⇒Q`, assume `P` is true and deduce `Q` using valid definitions and rules.

**Example:** If `a` and `b` are even numbers, then `a+b` is even.

Since `a=2m`, `b=2n` with `m,n∈ℤ`, we have:

```text
a+b = 2m+2n = 2(m+n)
```

Because `m+n∈ℤ`, the sum `a+b` is divisible by `2`, and thus is an even number.

### 4.2. Proof by contrapositive

Instead of proving `P⇒Q` directly, one can prove the equivalent proposition:

```text
¬Q ⇒ ¬P
```

**Example:** If `n²` is odd then `n` is odd, for `n∈ℤ`.

Proof by contrapositive: assume `n` is even, write `n=2k`. Then `n²=4k²=2(2k²)` is an even number. Thus `n²` is not odd. Hence the original proposition is true.

### 4.3. Proof by contradiction

To prove `P`, assume `¬P` is true and derive a contradiction with the assumptions or a known result.

**Example:** Prove there is no largest integer.

Suppose there exists a largest integer `N`. But `N+1` is also an integer and `N+1>N`, contradicting the assumption that `N` is largest. Therefore no largest integer exists.

In a proof by contradiction, the specific contradiction must be pointed out. Merely saying "assume the opposite, which is absurd" without showing the point of contradiction is not yet a complete proof.

### 4.4. Proof by cases

When the domain can be partitioned into a number of cases covering all possibilities, we prove the conclusion in each case.

**Example:** For every integer `n`, the product `n(n+1)` is even.

- If `n` is even, the product has the even factor `n`.
- If `n` is odd, `n+1` is even.

In both cases, the product is even. The two cases are mutually exclusive and cover all integers.

### 4.5. Constructive existence proof

To prove `∃x∈D: P(x)`, one can exhibit a specific element `x₀` and verify `P(x₀)`.

**Example:** There exists a positive integer that is a multiple of both `6` and `8`. Choose `x₀=24`; we have `24=6·4=8·3`.

This is a constructive proof because the sought object is explicitly stated.

### 4.6. Uniqueness proof

To prove that an object satisfying a property is unique, one typically performs:

1. Assume both `x` and `y` satisfy the property.
2. Use the conditions to prove `x=y`.
3. Combine with an existence proof if the conclusion "there exists a unique" is required.

The notation `∃!x P(x)` means there exists exactly one `x` satisfying `P(x)`. It has two parts: at least one exists and at most one exists.

## 5. Counterexamples and how to refute a conclusion

A counterexample is an object belonging to the considered domain that does not satisfy the conclusion of a universal proposition.

**False proposition:** Every prime number is odd.

**Counterexample:** `2` is prime but not odd.

Just one valid counterexample is enough to refute a "for all" statement. There is no need to list all failing cases.

Sometimes a proposition can be repaired by adding an assumption:

```text
Mọi số nguyên tố lớn hơn 2 đều là số lẻ.
```

The new statement is true: a prime number greater than `2` cannot be even, because an even number greater than `2` is divisible by `2` and therefore not prime.

### 5.1. A counterexample must belong to the right domain

If a proposition speaks only about integers, a non-integer real number cannot serve as a counterexample. If an algorithm only accepts sorted arrays, an unsorted array is not a valid input to refute its correctness.

Before presenting a counterexample, check:

- Does the object belong to the stated domain?
- Are the assumptions satisfied?
- Does the object actually make the conclusion false?

### 5.2. Failing to find a counterexample is not a proof

Testing thousands of inputs can help uncover bugs, but does not prove a proposition true for all inputs if the domain is infinite. Testing is useful empirical evidence; a mathematical proof requires an argument covering the entire domain under the assumptions.

## 6. Presenting assumptions and conditional conclusions

A theorem usually has the form:

```text
Nếu A₁ và A₂ và ... và Aₖ đúng, thì C đúng.
```

It can be written compactly:

```text
(A₁ ∧ A₂ ∧ ... ∧ Aₖ) ⇒ C
```

One must not drop an important assumption when interpreting the conclusion. If the conclusion holds only when a function is continuous, a matrix is invertible, or a set is finite, that condition must be preserved.

### 6.1. Example of the invertibility assumption

For a square matrix `A`, if `A` is invertible then the system `Ax=b` has a unique solution for every `b` of matching size.

The invertibility assumption cannot be omitted. If:

```text
A = [1  1]
    [2  2]
```

then the two rows are linearly dependent. For `b=(1,2)ᵀ`, the system has infinitely many solutions; for `b=(1,3)ᵀ`, the system has no solution. Thus the statement "every square system has a unique solution" is false.

### 6.2. Example of the continuity assumption

A theorem about a continuous function on a closed interval `[a,b]` may guarantee that the function attains its maximum and minimum values. That conclusion cannot be automatically applied to a discontinuous function or an open domain.

For example, `f(x)=x` on `(0,1)` has an exact greatest lower bound of `0`, but does not attain the value `0` because `0` is not in the domain. Dropping the closed-domain condition loses the guarantee that the solution attains its lower bound.

## 7. Necessary, sufficient, and equivalent conditions

Distinguishing the three types of conditions helps avoid invalid reverse reasoning:

- `P` is a **sufficient condition** for `Q` if `P⇒Q`.
- `P` is a **necessary condition** for `Q` if `Q⇒P`.
- `P` is a **necessary and sufficient condition** for `Q` if both `P⇒Q` and `Q⇒P` hold.

For example: for an integer to be divisible by `4`, it must be even; being even is a necessary condition. Being divisible by `4` is a sufficient condition for being even. Yet being even is not sufficient for being divisible by `4`.

In reasoning about programs:

- "If the array is sorted in ascending order, binary search returns the index of the key if the key is present" is a conditional conclusion.
- The fact that the algorithm returns an index does not prove the input array was sorted.

Do not turn a sufficient condition into a necessary one, or vice versa, without proving the corresponding direction.

## 8. Limits of a conclusion: scope, assumptions, and exceptions

Every conclusion has a **scope of applicability**. That scope is determined by:

1. The domain of the variables.
2. The initial assumptions.
3. The definitions and conventions used.
4. The type of object or structure under consideration.
5. Boundary conditions and degenerate cases.

A theorem about finite graphs does not automatically apply to infinite graphs. A conclusion about square matrices does not automatically apply to rectangular matrices. An algorithm correct for integers of bounded magnitude may overflow when implemented with fixed-width numeric types.

### 8.1. Edge cases

Edge cases often expose forgotten assumptions:

- Empty set or single-element set.
- `0`, negative numbers, or the maximum value of a data type.
- Empty array, single-element array, duplicate elements.
- Graph with no edges, isolated vertices, or cycles.
- Degenerate or nearly degenerate matrices.
- Inputs lying right on the boundary of the constraint domain.

When proving, check whether edge cases are covered in the argument. When implementing, test them separately.

### 8.2. Concluding more than the premises allow

A common error is concluding more than what the assumptions permit.

For example, from "relation `R` is symmetric" one cannot deduce "`R` is an equivalence relation". An equivalence relation also requires reflexivity and transitivity.

Similarly, from "a function has derivative equal to `0` at a point" one cannot deduce that the point is a minimum. The function `f(x)=−x²` has derivative `0` at `0`, yet that point is a maximum.

## 9. Distinguishing mathematical proof, testing, and observation

Three types of evidence serve different roles:

| Checking method | What it supports | Limitations |
|---|---|---|
| Mathematical proof | Conclusion for all objects satisfying the assumptions | Depends on whether definitions and inferences are correct |
| Finite testing | Detecting bugs on executed cases | Does not cover all infinite inputs |
| Observation/experiment | Evaluating behavior under specific measurement conditions | May depend on data, environment, and measurement errors |

In computer science, testing remains very important. Correctness proofs and testing complement each other: a proof explains why an algorithm is correct under the model; testing helps catch implementation bugs, wrong environment assumptions, or mismatches between code and specification.

One should not claim "the program has been proved bug-free" just because a test suite passed. A proof usually covers only the specified property, under the stated assumptions.

## 10. Stating the limitations of a model

A mathematical model is an abstraction. It retains the features needed for the question and omits certain details. A conclusion true inside the model does not necessarily describe the real world completely.

Examples:

- A simple graph does not represent multiple parallel edges between the same pair of vertices; if a network system has multiple parallel physical links, a multigraph model or edge identifiers are needed.
- A function `user→role` is suitable only if each user has exactly one role; a multi-role system requires a relation or a function returning a set of roles.
- A shortest-path model with fixed weights ignores time-varying latency; if time affects the result, a time-dependent weight model is needed.
- An ideal real-number model does not automatically reflect representation limits and rounding in floating-point numbers.

When drawing conclusions from a model, clearly state which factors are assumed fixed, ignored, or approximated.

### 10.1. Example: concluding from a graph model

Suppose a network is modeled by an undirected graph `G=(V,E)`. If two vertices lie in the same connected component, there exists a path between them in the model.

This conclusion does not automatically guarantee that two real-world computers can successfully exchange data. The model may not have accounted for:

- Devices being powered off or faulty.
- Access permissions and firewalls.
- Bandwidth or congestion.
- Latency, packet loss, and route changes.

To turn a mathematical conclusion into an operational conclusion, one must verify the assumptions connecting the model to the real system.

## 11. Reasoning about algorithms: specification, invariants, and termination

To present the correctness of an algorithm, state:

- **Input specification:** what data does the algorithm accept and what are the preconditions?
- **Output specification:** what properties must the result satisfy?
- **Loop invariant:** what property must hold before and after each iteration?
- **Termination condition:** why does the algorithm stop?

A correctness proof usually consists of three parts:

1. **Initialization:** the invariant holds before the first iteration.
2. **Maintenance:** if the invariant holds before an iteration and that iteration executes validly, the invariant still holds after the iteration.
3. **Termination:** when the loop terminates, the invariant combined with the stopping condition suffices to deduce the postcondition.

### 11.1. Example: finding the maximum element

Given a non-empty integer array `A[0..n−1]`. Algorithm:

```text
max_value = A[0]
for i = 1 .. n-1:
    if A[i] > max_value:
        max_value = A[i]
return max_value
```

**Specification:** the input is an array with at least one element; the output must equal the maximum value in the array.

**Invariant:** after processing indices `0` through `i`, the variable `max_value` equals the maximum value in the processed segment.

- Initialization: before the loop, the processed segment consists only of `A[0]`; `max_value=A[0]`, so the invariant holds.
- Maintenance: when examining `A[i]`, if it is greater than the current value then update; otherwise, the current value remains the maximum. The invariant continues to hold for the segment extended to `i`.
- Termination: once `n−1` has been processed, the invariant states that `max_value` is the maximum value of the entire array. The algorithm returns the desired value.

**Scope of applicability:** the proof assumes the array is non-empty and comparisons on elements have an appropriate order. If the array is empty, `A[0]` does not exist; if elements are of a data type without a consistent ordering relation, the conclusion "maximum" must be redefined.

## 12. Separating correctness from complexity

An algorithm can be correct yet slow, or fast yet wrong. The two conclusions require two different arguments.

- **Correctness:** the output satisfies the specification for all valid inputs.
- **Complexity:** how the number of operations or resources grows with input size, under a chosen model of computation.

For example, the maximum-finding algorithm in the previous section is correct for non-empty arrays. It performs `n−1` comparisons, so its time is `Θ(n)` in a model where each comparison has constant cost.

If comparing two objects has a cost that varies with object size, the constant-cost model no longer fully reflects total time. The unit of operation being counted must be stated clearly.

### 12.1. Limits of complexity conclusions

When stating that an algorithm runs in `O(n log n)`, specify:

- Which input size `n` refers to.
- Whether best, average, or worst case is considered.
- Which model of computation is assumed.
- Whether auxiliary memory is counted.
- What cost the basic operations have.

Do not apply a complexity bound outside its assumptions. For example, the `Ω(n log n)` lower bound for comparison-based sorting applies in the comparison decision-tree model; it does not rule out linear-time counting algorithms when keys are integers in a small range and the algorithm is allowed to exploit key values.

## 13. Example: a conclusion true only in the chosen model

In the comparison-sorting model, each comparison answers only one of two ordering outcomes between two distinct keys. The algorithm's decision tree must distinguish at least `n!` input orderings, so the worst-case tree height is at least:

```text
⌈log₂(n!)⌉ = Ω(n log n)
```

Conclusion: every sorting algorithm based purely on comparisons requires `Ω(n log n)` comparisons in the worst case.

**Limit:** the conclusion does not say that every sorting algorithm in every model requires `Ω(n log n)` time. Counting sort can run in `O(n+k)` when keys are integers from a bounded range of size `k` and array access cost is treated as constant.

This is a typical example of how to state a theorem together with its computation model and scope of applicability.

## 14. Checking inference steps

When reading or writing a proof, ask at every line:

1. Which assumption does this step come from?
2. Which definition is being used?
3. Which rule of inference permits moving from the previous line to this line?
4. Is there a division by an expression that could be `0`?
5. Is there taking a square root, squaring, or multiplying an inequality by a number of unknown sign?
6. Is quantifier order swapped or a one-way implication turned into a two-way equivalence?
7. Are edge cases or out-of-domain elements ignored?
8. Is the conclusion stronger than what was proved?

### 14.1. Example error when dividing by a potentially zero expression

We know `x²=x`. We can rewrite:

```text
x² = x
x(x-1)=0
```

By the zero-product property, we conclude `x=0` or `x=1`.

If we divide both sides by `x`, we get `x=1` and lose the solution `x=0`. The division step is valid only when `x≠0` is already known. This is an example of a conditional algebraic transformation.

### 14.2. Example error when squaring

From `a=b` deducing `a²=b²` is valid. But from `a²=b²` one can deduce `a=b` only with an extra condition such as `a,b≥0`. Over the real numbers, `a=1`, `b=−1` give equal squares while the two numbers are different.

A transformation may preserve one direction without preserving the reverse direction. When solving equations, substitute candidate solutions back into the original equation to discard extraneous roots.

## 15. Presenting verifiable results

An easy-to-verify solution should have the structure:

1. **Statement:** write accurately what needs to be proved.
2. **Scope:** state the domain, object types, and notation.
3. **Assumptions:** list the permitted conditions.
4. **Strategy:** state briefly whether the proof is direct, contrapositive, by contradiction, or by cases.
5. **Steps:** each step has a justification and omits no conditions.
6. **Conclusion:** clearly connect the result back to the initial proposition.
7. **Limitations:** state uncovered cases or assumptions required when applying the result.

Avoid using the phrase "obviously" for a key step. If a step is important, explain why it holds or cite the theorem being applied.

## 16. A complete end-to-end presentation example

**Proposition:** For every integer `n`, if `n` is odd then `n²` is odd.

**Scope:** `n∈ℤ`.

**Assumption:** `n` is an odd number.

**Direct proof:** Since `n` is odd, there exists `k∈ℤ` such that `n=2k+1`. Then:

```text
n² = (2k+1)²
   = 4k²+4k+1
   = 2(2k²+2k)+1
```

Since `2k²+2k∈ℤ`, the final expression has the form `2m+1` with `m∈ℤ`. Therefore `n²` is odd. The proposition is proved.

**Limitations:** the conclusion is proved for integers. Do not use this even/odd definition for arbitrary real numbers. The proof also asserts only the oddness of the square; it provides no bound on the magnitude of `n²` or the performance of an algorithm computing squares.

## 17. From mathematical conclusion to practical decision

When using a theorem to make an engineering decision, separate three layers:

- **Mathematical layer:** what is proved under the exact assumptions?
- **Model layer:** by what assumptions is the real system mapped into mathematical objects?
- **Implementation layer:** do the program, hardware, and real data satisfy the model's assumptions?

For example, a proof of the binary search algorithm assumes the array is sorted and the comparison has a consistent order. If real data are unsorted, or the comparator is inconsistent, that proof does not guarantee the program's result.

To apply a conclusion, verify preconditions at call sites, maintain invariants as data change, and check data type limits.

## 18. Process for writing arguments and stating limits

1. Write the conclusion as a proposition that can be true or false.
2. Specify the domain of every variable and object.
3. Record assumptions explicitly, including non-emptiness, finiteness, differentiability, invertibility, or sortedness if needed.
4. Check quantifiers and quantifier order.
5. Distinguish the original proposition, converse, and contrapositive.
6. Choose a proof method suited to the structure of the conclusion.
7. Justify each transformation and rule of inference.
8. Check divisions, roots, squaring, inequalities, and degenerate cases.
9. If a universal proposition is false, find a counterexample belonging to the right domain.
10. If a proposition is true, ensure the proof covers all cases in the domain.
11. Separate correctness conclusions from performance or precision conclusions.
12. Explicitly state the model, assumptions, and cases not yet proved.
13. Check whether a reader can reproduce every step without having to guess the intent.

## 19. Common mistakes

1. **Not stating the domain:** the same proposition can be true on integers yet false on real numbers.
2. **Reversing implication:** deducing `Q⇒P` directly from `P⇒Q`.
3. **Confusing necessary and sufficient conditions:** a condition may be necessary without being sufficient to conclude.
4. **Dropping assumptions:** applying a theorem when continuity, invertibility, finiteness, or other conditions are missing.
5. **Swapping quantifier order:** `∀x∃y` is not equivalent to `∃y∀x`.
6. **Using an out-of-domain counterexample:** an object not satisfying the assumptions does not refute a conditional theorem.
7. **Treating finite testing as a universal proof:** executed test cases do not cover all infinite inputs.
8. **Dividing by an expression that may be `0`:** may lose solutions or create non-equivalent reasoning.
9. **Squaring without checking the reverse direction:** may introduce extraneous solutions.
10. **Ignoring boundaries and degenerate cases:** empty sets, empty arrays, singular matrices, or extreme values can break assumptions.
11. **Overclaiming:** proving one property yet interpreting it as a stronger property.
12. **Confusing correctness with performance:** a correct algorithm is not necessarily fast; a time bound does not prove output correctness.
13. **Not stating the computation model:** complexity bounds are meaningful only under a specified model and operation-counting convention.
14. **Not stating model limitations:** results in an ideal model do not automatically reflect every factor of a real system.

## 20. Self-check

1. What components must a mathematical argument state? Proposition, assumptions, rules of inference, and conclusion.
2. What is the negation of `∀x∈D, P(x)`? `∃x∈D:¬P(x)`.
3. What is the negation of `∃x∈D:P(x)`? `∀x∈D:¬P(x)`.
4. Is `P⇒Q` equivalent to `Q⇒P`? No; it is equivalent to the contrapositive `¬Q⇒¬P`.
5. What is needed to prove `P⇔Q`? Prove both `P⇒Q` and `Q⇒P`.
6. Which form of proposition does a counterexample refute? A universal proposition `∀x P(x)`.
7. To prove an existential proposition, what is the direct approach? Construct an object satisfying the property and verify it.
8. What does `∃!x P(x)` mean? There exists exactly one object satisfying `P`.
9. Does the condition `∇f(x*)=0` automatically prove `x*` is a minimum? No; that point could be a maximum or a saddle point.
10. Why can we not divide by `x` in the equation `x(x−1)=0` without knowing `x≠0`? Because it could lose the solution `x=0`.
11. Does testing many inputs prove an algorithm correct for all inputs? No, unless the domain is finite and has been exhaustively checked in a valid way.
12. In which model does the `Ω(n log n)` lower bound of comparison-based sorting apply? The algorithm model that exploits only comparison outcomes between keys.
13. What input assumptions does the correctness proof of the maximum-element algorithm require? A non-empty array and elements with an appropriate ordering relation.
14. When transferring a conclusion from a model to a real system, what must be checked? The assumptions connecting data, environment, and implementation to the mathematical model.

## 21. Checklist before publishing a conclusion

| Question | What to confirm |
|---|---|
| Is the proposition precise? | True/false conditions can be clearly determined |
| Is the domain stated? | Object types and variable ranges are specified |
| Are the assumptions complete? | No theorem condition is omitted |
| Is quantifier order right? | `∀` and `∃` are not swapped |
| Is the inference direction valid? | The converse is not used unproved |
| Are conditional transformations valid? | Divisions, roots, squaring, and inequalities are valid |
| Are edge cases examined? | Cases belonging to the domain are covered |
| Is the evidence of the right kind? | Proof, testing, and observation are distinguished |
| Does the conclusion exceed the proof? | Stated strictly within what is guaranteed |
| Are limitations stated? | Model, assumptions, and exceptions are stated |

Presenting an argument well not only helps readers see that a conclusion is true, but also helps them know when that conclusion can be used. State the domain and assumptions clearly, preserve the direction of inference, justify every step, check counterexamples and edge cases, and then state the scope of applicability. When moving from mathematics to algorithms or real systems, verify that the conditions of the proof remain satisfied.
