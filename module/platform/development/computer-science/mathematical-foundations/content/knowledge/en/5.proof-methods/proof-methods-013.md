# Spotting circular reasoning, missing assumptions, and invalid steps

A mathematical proof or an argument about a program is valid only when the conclusion is genuinely guaranteed by the stated hypotheses. An argument can sound plausible, use lots of notation, or contain individually true sentences yet still fail to prove what must be proved. Three common groups of errors are **circular reasoning**, **missing assumptions**, and **invalid steps**.

Spotting these errors helps us evaluate a proof, read specifications, find counterexamples, and check the correctness of algorithms. In computer science, a wrong conclusion can arise from applying a theorem outside its scope, ignoring data-type bounds, or inferring a property of all inputs from a few test cases.

## 1. When is an argument considered valid?

An argument consists of premises (hypotheses) and a conclusion. The argument is **logically valid** if there is no truth-value assignment that makes all premises true while making the conclusion false.

The notation:

\[
P_1,P_2,\ldots,P_n\models Q
\]

means that in every interpretation where all of `P₁, P₂, ..., Pₙ` are true, `Q` is also true. This notation expresses the relation of logical consequence between the premises and the conclusion.

For example, the inference rule:

\[
P\rightarrow Q,\quad P\quad\therefore Q
\]

is valid. If "if a number is divisible by 4 then it is divisible by 2" and "that number is divisible by 4" are both true, we are permitted to conclude that the number is divisible by 2. This is the rule of *modus ponens*.

A **sound** argument must satisfy both conditions:

- The form of inference is valid.
- All premises are actually true in the domain and context under consideration.

An inference form can be valid yet, when applied to false premises, fail to produce a reliable conclusion. Conversely, an accidentally true conclusion does not make an invalid inference method valid.

## 2. What is circular reasoning?

Circular reasoning (also called begging the question) occurs when the reasoner uses the very conclusion to be proved, or a statement equivalent to the conclusion, as the basis for the argument without independently proving that statement.

Example:

> This algorithm is correct because it always returns the right result.

If "always returns the right result" is precisely what needs to be proved, the sentence above merely repeats the conclusion in the guise of a reason. It provides no invariant, step-by-step argument, or theorem guaranteeing correctness.

A more formal example:

```text
Điều cần chứng minh: Q

Giả thiết được dùng: Q đúng
Suy ra: Q đúng
```

The conclusion is not deduced from an independent basis; it was assumed right from the start.

### How can circularity be disguised?

This error does not always repeat the conclusion verbatim. It can appear when:

- Using a theorem that holds only if the conclusion under consideration already holds, without proving that condition.
- Using two propositions to justify each other in a closed loop without an established starting point.
- Defining an algorithm as "an algorithm that returns the right answer", then using that definition to assert the algorithm is correct.
- Using the very property to be proved as an invariant, without proving the invariant holds at initialization and is preserved across each step.

Example of a loop invariant: we want to prove that after the loop, the variable `sum` equals the sum of the traversed elements. If we only say "the invariant holds because after each iteration it still holds", we have proved nothing. One must check separately:

1. **Initialization:** the invariant holds before the first iteration.
2. **Maintenance:** if the invariant holds before an iteration and the loop condition allows continuing, the loop body keeps the invariant true after that iteration.
3. **Termination:** when the loop stops, the invariant combined with the stopping condition implies the postcondition to be proved.

These three steps establish an independent basis for the conclusion, avoiding using the conclusion as a premise.

## 3. Distinguishing circular reasoning from valid reasoning using intermediate conclusions

Not every repetition of a proposition is circular reasoning. In a long proof, we can prove a lemma and then use that lemma in a later step. What matters is that the lemma must be proved using hypotheses or already grounded results.

Valid example:

1. From the definition of an even number, if `n = 2k` then `n` is divisible by 2.
2. We prove `n² = 2(2k²)` when `n = 2k`.
3. Since `2k²` is an integer, `n²` is divisible by 2.

The conclusion is built from definitions and algebraic manipulations. This is not circular because what needs to be proved was not assumed beforehand.

Conversely, if a proof writes "`n²` is even because `n` is even" while the goal is to prove "if `n²` is even then `n` is even", then it has used the converse of the goal without explaining why that holds. The statement "if `n` is even then `n²` is even" is a different direction of implication and cannot automatically replace the direction needing to be proved.

## 4. Missing assumptions and hidden assumptions

A mathematical proposition is always stated within a specific scope. Hypotheses may specify the domain of variables, properties of objects, or applicability conditions of a theorem. If an important condition is omitted, the conclusion may no longer hold.

Example:

> If `n² = 4` then `n = 2`.

This statement is false if `n` is an arbitrary integer, because `n = -2` also satisfies `n² = 4`. To conclude `n = 2`, one must add the assumption `n ≥ 0`:

\[
n\in\mathbb{Z},\quad n\ge 0,\quad n^2=4\quad\Rightarrow\quad n=2.
\]

The assumption `n ≥ 0` is not a minor detail. It rules out the negative solution and ensures the conclusion is guaranteed.

### Types of assumptions commonly omitted

| Type of assumption | Example of condition to state | Consequence if omitted |
|---|---|---|
| Domain | `n` is an integer | A parity property may be meaningless on real numbers |
| Sign or order | `x ≥ 0` | May pick the wrong solution or misapply an inequality |
| Nonzero | `b ≠ 0` when dividing by `b` | Undefined division occurs |
| Finiteness | Set or sequence has finitely many elements | Sums, loops, or induction may not apply as intended |
| Independence/uniqueness | Each key maps to exactly one value | May draw wrong inferences about functions or mappings |
| Theorem conditions | Invertible matrix, connected graph, prime number... | Applying a result outside the scope of the theorem |
| Representation bounds | No overflow, values within type domain | Proof in ideal arithmetic does not match the program |

When reading a proof, mark every division, square root, inequality manipulation, quantifier-order change, and theorem application. Each operation may demand its own condition.

## 5. Example of missing assumptions in algebraic manipulation

Consider the argument:

\[
ab=ac\quad\Rightarrow\quad b=c.
\]

This argument is not valid without the assumption `a ≠ 0`. If `a = 0`, both sides equal 0 for all `b` and `c`. For instance, `a = 0`, `b = 2`, `c = 5` gives `ab = ac` yet `b ≠ c`.

The accurate statement is:

\[
ab=ac\quad\land\quad a\ne 0\quad\Rightarrow\quad b=c.
\]

From `ab = ac`, moving terms gives `a(b-c)=0`. Since a product equals 0 in real numbers or integers, `a = 0` or `b-c = 0`. When we additionally have `a ≠ 0`, we eliminate the first case and deduce `b = c`.

This is a classic example of a seemingly familiar manipulation that actually requires an assumption. "Dividing both sides by `a`" is valid only when `a` is nonzero.

## 6. Invalid inference: an argument form that does not guarantee the conclusion

Invalid inference occurs when the conclusion is not guaranteed by the premises. Invalidity can be checked by finding a counterexample: an assignment or situation in which all premises are true yet the conclusion is false.

### Affirming the consequent

Invalid form:

\[
P\rightarrow Q,\quad Q\quad\therefore P.
\]

Knowing `P` leads to `Q` and `Q` has occurred does not prove `P` is the cause or condition that occurred. There may be another path making `Q` true.

Example:

- If it rains, the road is wet.
- The road is wet.
- Conclusion: it rained.

The conclusion is not guaranteed; the road could be wet because it was watered.

### Denying the antecedent

Invalid form:

\[
P\rightarrow Q,\quad \neg P\quad\therefore\neg Q.
\]

`P` not occurring does not exclude the possibility that `Q` is true for another reason. For example, it is not raining, yet the road can still be wet due to an automatic sprinkler system.

### Reversing the implication

From `P → Q`, one cannot automatically infer `Q → P`. For example, if an integer is divisible by 4 then it is divisible by 2; the converse is false because 6 is divisible by 2 yet not divisible by 4.

### Generalizing from too few cases

Observing a few true examples does not prove a proposition holds for every object. If the statement is `∀x P(x)`, only one counterexample is needed to refute it, yet a general proof is needed to confirm it.

For example, testing `n = 1, 2, 3, 4` all shows `n² ≥ n`, yet from these four cases one cannot conclude the inequality holds for all real numbers. In fact, for `n = 0.5`, we have `n² = 0.25 < 0.5`.

### Confusing correlation with causation

Two quantities changing together does not by itself prove one causes the other. There may exist a third factor affecting both. This is a causal-reasoning error, different from proving a formal implication. To argue for causation, an appropriate model and evidence are required, not merely a table of correlated data.

## 7. Using counterexamples to test reasoning

To refute an argument, find a situation satisfying all premises yet making the conclusion false. For Boolean formulas, a truth table can be listed.

Example with affirming the consequent `P → Q, Q ∴ P`:

| `P` | `Q` | `P → Q` | Premise `Q` | Conclusion `P` |
|---|---|---|---|---|
| False | True | True | True | False |

In this row, both premises are true yet the conclusion is false. Therefore the inference form is invalid.

For universal propositions on a domain, the counterexample must lie within that exact domain. If the hypothesis says `x` is a positive integer, one cannot use `x = -1` to refute the conclusion. Conversely, if the stated domain is all integers, `x = -1` can perfectly well be a valid counterexample.

An effective process for finding a counterexample:

1. Rewrite the premises and conclusion using clear notation.
2. Identify the conditions for each premise to be true.
3. Identify the condition making the conclusion false.
4. Find a value or state satisfying all those conditions simultaneously.
5. Check whether the value lies in the domain and satisfies all initial hypotheses.

Failing to find a counterexample does not by itself prove the argument valid, unless we already have a general proof or have examined the entire finite domain.

## 8. Reasoning errors in algorithm proofs

Logical errors often appear when reasoning about programs. Both mathematical assumptions and execution conditions must be checked.

### Inferring correctness from a few test cases

Suppose a sorting algorithm runs correctly on ten test arrays. That only shows those ten runs produced right results. It does not prove the algorithm is correct for all lengths, all values, and all data patterns.

To prove a sorting algorithm, one usually needs to establish at least two properties:

- **Order:** the output array is non-decreasing, e.g., `a[i] ≤ a[i+1]` for all valid adjacent indices.
- **Element preservation:** the output contains the exact input elements, including the multiplicity of each value.

Proving order alone is not enough: an algorithm returning an empty array has non-decreasing order yet lost all the data. Proving element preservation alone is also not enough: keeping the input array unchanged preserves elements yet may leave it unsorted.

### Using an invariant without proving it

A loop invariant must be proved across three stages: initialization, maintenance, and termination. If initialization is omitted or one merely asserts the loop body "maintains the invariant" without analyzing the update, the proof is incomplete.

For example, when computing the prefix sum of an array, one can choose the invariant: after processing the first `i` elements, `sum` equals the sum of `a[0]` through `a[i-1]`. One must prove:

- Initially `i = 0`, `sum = 0`, matching the empty sum by convention.
- Each step adds `a[i]` and increments `i` by 1, so the invariant continues to hold.
- When `i = n`, the invariant tells us `sum` equals the sum of the entire array.

If the program uses bounded numeric types, one also must ensure intermediate sums do not overflow or have suitable arithmetic rules.

### Ignoring function preconditions

A binary search function can rely on the order of the array only if the array is already sorted according to the same comparison rule. If this precondition is ignored, the deduction that elements in the discarded half cannot contain the target key is no longer guaranteed.

A specification should state clearly:

- Precondition: what properties does the input data have?
- Postcondition: what must hold after the function terminates?
- Termination condition: why does the algorithm stop?
- Data domain: which numeric types, sizes, and special values are permitted?

## 9. Distinguishing logic errors from data/representation errors

A program can fail because the algorithm reasoning is invalid, or because mathematical assumptions do not match how data is represented.

For example, a proof on the set of integers `ℤ` may use the property that every positive integer has a successor integer. When implemented with a bounded integer type, incrementing the maximum value can overflow. The mathematical argument still holds on `ℤ`, yet the program did not execute the same operation on the same domain.

Similarly, `double` represents only finitely many floating-point values. Comparing two computed results directly with `==` may not reflect equality on exact real numbers. If the proof relies on real arithmetic, one must state how error is handled or choose an appropriate exact representation.

When reviewing a conclusion about a program, separate three questions:

1. **Is the reasoning valid?** Does the conclusion truly follow from the premises?
2. **Are the premises true?** Do the hypotheses reflect real inputs and states?
3. **Does the representation preserve the model?** Do the data types and operations preserve the properties used in the proof?

## 10. Process for reviewing a proof

When reading or writing a proof, the following process can be used:

1. **Separate the goal:** write clearly what needs to be proved, the premises, and the domain.
2. **Mark assumptions:** record all conditions such as nonzero, non-negative, finite, connected, sorted, or invertible.
3. **Check each step:** identify the inference rule or theorem used at every transition.
4. **Look for circularity:** check whether any step assumed the conclusion or used an unproved lemma equivalent to the conclusion.
5. **Look for counterexamples:** try constructing a case where all premises hold yet the conclusion is false.
6. **Check applicability conditions:** match the domain and hypotheses of theorems against the situation under consideration.
7. **Check implementation:** if the conclusion applies to a program, examine data types, state, exceptions, and termination conditions.
8. **Rewrite missing parts:** add valid assumptions if they are genuine conditions of the problem; if they cannot be added, revise or refute the conclusion.

One must not invent assumptions merely to make the desired conclusion become true without stating it clearly. If a condition is not in the problem or software contract, point out that the current conclusion has not been proved.

## 11. Self-check

1. Someone says: "The algorithm is correct because it implements the specification correctly; the specification is correct because the algorithm implements it." What is wrong with this argument?
2. Which assumption is missing from the statement "if `x² = 9` then `x = 3`" if `x` is a real number?
3. Why can we not always deduce `b = c` from `ab = ac`?
4. Given `P → Q` and `Q`. Can we conclude `P`? Give a counterexample assignment.
5. Given `P → Q` and `¬P`. Can we conclude `¬Q`? Why?
6. A sorting algorithm returns an ascending array yet all elements have been deleted. Which property holds and which property fails?
7. Why does testing many inputs not automatically prove an algorithm is correct for all inputs?
8. When using binary search, which assumption about the input is essential?

**Suggested answers:**

1. This is circular reasoning: the algorithm and the specification are used to validate each other without an independent basis proving either one.
2. One must add `x ≥ 0`; otherwise, `x = -3` also satisfies `x² = 9`.
3. `a ≠ 0` is needed. If `a = 0`, the equality holds for all `b`, `c`.
4. No. Choose `P = false`, `Q = true`; then `P → Q` and `Q` are true yet `P` is false.
5. No. When `P` is false, `Q` can still be true; this is the fallacy of denying the antecedent.
6. Non-decreasing order may hold vacuously, yet the element-preservation property fails.
7. Testing examines only finitely many cases; the input domain can be large or infinite with many untested states remaining.
8. The array must be sorted according to the same order and comparison rule that the search algorithm uses.

## Conclusion

A reliable argument must start from clearly stated hypotheses and use valid reasoning steps to reach the conclusion. Circular reasoning assumes what needs to be proved; missing assumptions make the conclusion extend beyond the guaranteed scope; invalid inference uses invalid forms or overgeneralizes. When reviewing, identify the domain, check the applicability conditions of each transformation, search for counterexamples, and compare mathematical assumptions against actual data. These habits make proofs more rigorous and reduce errors when designing and analyzing algorithms.
