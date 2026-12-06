# Factoring out lemmas and structuring proof chains

In **Computer Science Mathematical Foundations**, a proof often requires more steps than a single deduction. When the goal is complex, we should split it into intermediate results that can be proved and checked independently. An intermediate result used to support the main proof is usually called a **lemma**. Factoring out lemmas helps clarify assumptions, reduces how much must be handled at once, and creates reusable results.

This lesson presents how to decompose a goal into lemmas, identify dependency relationships among them, order the proofs, and assemble the results into a complete chain of reasoning. We also see how to recognize circular reasoning, check conditions at each step, and apply this organization when proving algorithm correctness.

## 1. Theorems, lemmas, corollaries, and subclaims

A proof often has several kinds of results with different roles:

- **Theorem:** the main result that a document or problem seeks to establish.
- **Lemma:** an intermediate result proved to support one or more other results. A lemma is still a mathematical proposition requiring a complete proof.
- **Corollary:** a result deduced relatively directly from a theorem or previously proved result.
- **Claim/subclaim:** a small step within the structure of a proof. It may be used in only one place, yet still must be proved before relying on it.

The difference among these names lies mainly in their presentation role, not in the level of rigor. A lemma is not allowed to rely on a weaker assumption without stating it clearly; a corollary must also indicate which result it follows from.

For example, when proving that a sorting algorithm returns a non-decreasing sequence, we might need lemmas about how each loop maintains the property of a processed segment, or about how a swap operation does not lose elements. The main theorem then combines the intermediate properties to conclude that the entire output is sorted and preserves the multiset of input elements.

## 2. Why factor a proof into lemmas?

A large goal often contains many different proof obligations. If everything is handled in one long block, the reader has difficulty seeing which step uses which assumption and where a conclusion is established. Factoring out lemmas brings several concrete benefits:

1. **Reduces reasoning load.** Each lemma focuses on one small property, so it can be proved with a suitable method.
2. **Clarifies dependencies.** We know which facts the main result needs and where each fact is proved from.
3. **Reusability.** A generally stated lemma can support multiple theorems or multiple parts of the same proof.
4. **Easier verification.** When an error is detected, one can isolate the faulty lemma or deduction step instead of rereading the entire proof.
5. **Separates ideas from details.** The main theorem can focus on how results combine, while lemmas hold the technical manipulations.

Not every proof needs many lemmas. If the goal is short and the steps connect directly, adding many small lemmas can make the presentation verbose. Split only when an intermediate result has a clear role, is sufficiently independent, or helps the reader follow more easily.

## 3. Decomposing a proof goal

Before writing a proof, express the goal in terms of hypotheses and conclusion. If the goal has the form:

\[
A_1\land A_2\land\cdots\land A_k\;\Rightarrow\; C,
\]

identify the information needed to deduce \(C\). If the conclusion is a conjunction, each component must be proved. If the conclusion is an existential proposition, a witness must be found. If the conclusion is a universal proposition, an arbitrary object must be considered. Different forms of conclusions suggest different proof obligations.

A practical way to decompose is to work backward from the conclusion:

1. Ask what needs to be known to deduce the final conclusion.
2. If what needs to be known is not yet in the hypotheses, state it as an intermediate goal.
3. Ask which results that intermediate goal can be deduced from.
4. Continue until the small goals can be proved directly from definitions, axioms, or known results.
5. Then reorder the steps in the proof direction: prove the foundational results first, then use them to prove higher-level results.

Backward analysis helps discover structure, but the final proof must proceed in the valid forward direction from hypotheses to conclusion. One must not write something to be proved as if it were already a fact.

### Example of decomposing a goal

Suppose we want to prove that an odd integer \(n\) has the property \(8\mid(n^2-1)\). By definition, this means there exists an integer \(m\) such that:

\[
n^2-1=8m.
\]

From the hypothesis that \(n\) is odd, we can write \(n=2k+1\) with \(k\in\mathbb{Z}\). Substituting into the expression to be proved:

\[
n^2-1=(2k+1)^2-1=4k(k+1).
\]

For the final expression to be divisible by 8, we only need to know that \(k(k+1)\) is even. Thus, the large goal is split into the lemma:

\[
\forall k\in\mathbb{Z},\quad 2\mid k(k+1).
\]

This lemma is independent of the variable \(n\) in the main theorem and can be proved separately. Once the lemma is in place, the main theorem only needs to substitute the representation of an odd number and apply the intermediate result.

## 4. Stating a good lemma

A useful lemma needs an accurate statement and sufficient conditions for reuse. When writing a lemma, check the following points:

- **Domain and object types:** which number set, structure, or data domain do the variables belong to?
- **Hypotheses:** which conditions must hold before applying the lemma?
- **Conclusion:** what exact property does the lemma assert?
- **Scope:** does the lemma hold for every object in the domain or only for a special case?
- **Level of generality:** can it be stated independently of the variable names or specific situation of the main theorem?

For example, the statement "the product of two consecutive numbers is even" can be written accurately as:

\[
\forall k\in\mathbb{Z},\quad k(k+1)\text{ is even}.
\]

This statement specifies the domain is the integers and applies to all \(k\). If one merely wrote "this product is even" without identifying \(k\) or its conditions, the reader cannot know the scope of the result.

A lemma that is too narrow may be hard to reuse; a lemma that is too broad may be false or hard to prove. Choose a scope just broad enough to support the theorem while preserving correctness.

## 5. Ordering a proof chain using dependency relations

If theorem \(T\) needs lemmas \(L_1\) and \(L_2\), while \(L_2\) needs \(L_3\), we have the dependency relations:

\[
L_3\;\longrightarrow\;L_2\;\longrightarrow\;T,
\qquad L_1\;\longrightarrow\;T.
\]

The arrow here means "the result at the tail of the arrow is used to prove the result at the head of the arrow". A dependency diagram helps determine the presentation order: prove foundational lemmas first, then lemmas depending on them, and finally the main theorem.

A valid dependency structure is usually a **directed acyclic graph** (DAG). If a lemma needs the very theorem that uses it in its own proof, we have a cycle. That cycle indicates the argument is incomplete, unless a special explicitly stated proof principle is being used, such as recursive definition, simultaneous induction, or a deductive system permitting propositions to be established together.

```mermaid
flowchart TD
    L3[Định nghĩa hoặc kết quả nền] --> L2[Bổ đề 2]
    L1[Bổ đề 1] --> T[Định lý chính]
    L2 --> T
```

In the diagram, `L1` and `L3` can be proved independently; `L2` uses `L3`; the main theorem uses both `L1` and `L2`. Therefore, a reasonable order is `L1`, `L3`, `L2`, then `T` (or `L3`, `L2`, `L1`, then `T`). Results that do not depend on each other can be presented in any convenient order.

### Dependency tracking table

In a proof with many intermediate results, the following small table helps track progress:

| Result | Which results are needed first? | Proof status |
|---|---|---|
| \(L_1\) | Definition of odd number | Proved |
| \(L_2\) | \(L_1\) | Proved |
| \(T\) | \(L_1\) and \(L_2\) | Not yet proved |

There is no need to create a table for every problem. It is especially useful when there are many lemmas, many branches, or multiple people reviewing an argument.

## 6. Complete example: proving an odd integer's square minus 1 is divisible by 8

We will organize the proof into a lemma and a theorem.

### Lemma: the product of two consecutive integers is even

**Statement.** For every \(k\in\mathbb{Z}\), the product \(k(k+1)\) is even.

**Proof.** Consider two cases according to the parity of \(k\):

- If \(k\) is even, there exists \(t\in\mathbb{Z}\) such that \(k=2t\). Then:

  \[
  k(k+1)=2t(2t+1)=2[t(2t+1)],
  \]

  so the product is divisible by 2.

- If \(k\) is odd, there exists \(t\in\mathbb{Z}\) such that \(k=2t+1\). Then:

  \[
  k(k+1)=(2t+1)(2t+2)=2[(2t+1)(t+1)],
  \]

  so the product is also divisible by 2.

The two cases cover every integer \(k\), therefore \(k(k+1)\) is always even. \(\square\)

### Theorem: if n is odd then n squared minus 1 is divisible by 8

**Statement.** For every \(n\in\mathbb{Z}\), if \(n\) is odd then:

\[
8\mid(n^2-1).
\]

**Proof.** Take an arbitrary odd integer \(n\). By the definition of an odd number, there exists \(k\in\mathbb{Z}\) such that \(n=2k+1\). We transform:

\[
\begin{aligned}
n^2-1&=(2k+1)^2-1\\
&=4k^2+4k\\
&=4k(k+1).
\end{aligned}
\]

By the lemma, \(k(k+1)\) is even. Therefore there exists \(m\in\mathbb{Z}\) such that \(k(k+1)=2m\). Substituting into the expression above:

\[
n^2-1=4\cdot 2m=8m.
\]

By the definition of divisibility, \(8\mid(n^2-1)\). Since \(n\) was chosen arbitrarily from the odd integers, the theorem holds for every odd integer. \(\square\)

### How was the proof chain assembled?

1. The definition of an odd number converts the hypothesis into the form \(n=2k+1\).
2. Algebraic expansion reduces the goal to \(4k(k+1)\).
3. The lemma supplies the information \(k(k+1)=2m\) for an integer \(m\).
4. Substituting the lemma's result into the expression yields \(n^2-1=8m\).
5. The definition of divisibility completes the conclusion.

Each step has a distinct role: definitions create representations, lemmas supply intermediate properties, manipulations connect expressions, and definitions turn algebraic results into divisibility conclusions.

## 7. Structuring formal deduction chains

A proof chain can be presented as a sequence of propositions in which every line must be justified by a hypothesis, definition, axiom, lemma, or known inference rule.

Suppose we have:

\[
A\rightarrow B,\qquad B\rightarrow C,\qquad A.
\]

We organize the chain as follows:

| Step | Proposition | Basis |
|---|---|---|
| 1 | \(A\rightarrow B\) | Hypothesis |
| 2 | \(B\rightarrow C\) | Proved lemma |
| 3 | \(A\) | Hypothesis |
| 4 | \(B\) | Modus ponens from steps 1 and 3 |
| 5 | \(C\) | Modus ponens from steps 2 and 4 |

This table makes clear that a conclusion at step 4 can become a premise for step 5. Each conclusion may be used only after it has been established.

In long proofs, several principles should be kept:

- State clearly the lemma name or step number when citing a proved result.
- State the conditions of the lemma when applying it; if the lemma holds only for non-negative integers, it cannot be applied directly to an arbitrary real number.
- If using a general theorem for a specific case, state clearly the variable substitution or chosen object.
- If there is a temporary assumption in an implication proof or contradiction proof, indicate where the assumption is discharged and the conclusion is drawn.
- Do not skip an important step with the phrase "obviously" if that step requires a definition or result not yet introduced.

## 8. Choosing among direct proof, contradiction, and proof by cases

Factoring out lemmas is a way to organize content; it can be combined with many different proof methods.

- **Direct proof:** use hypotheses and available results to go straight to the conclusion. Suitable when the deduction chain is short or has clear supporting lemmas.
- **Proof by contrapositive:** to prove \(P\rightarrow Q\), one can prove the equivalent proposition \(\neg Q\rightarrow\neg P\). This is useful when assuming the negation of the conclusion leads to something easier to analyze.
- **Proof by contradiction:** assume the negation of the conclusion along with the hypotheses, then derive a contradiction. A lemma can isolate the hardest part of the contradiction.
- **Proof by cases:** partition the domain into cases covering all possibilities, prove the conclusion in each case, and combine them.
- **Induction:** prove the base case and the inductive step. Lemmas can support algebraic manipulations or preserving an invariant in the inductive step.

One should not choose a method merely because its name is familiar. Examine the structure of the hypotheses, conclusion, and required intermediate results. For instance, the parity lemma in the previous section used proof by cases because every integer is either even or odd.

## 9. Using lemmas in algorithm proofs

In computer science, an algorithm can be proved correct by separating the required properties into lemmas about data structures, loops, or state-transition operations.

Consider an algorithm finding the maximum value in a nonempty list, assuming the elements belong to a totally ordered domain so every pair of values is comparable. One way to organize the proof is:

- Lemma 1: after processing the first \(i\) elements, the variable \(best\) equals the maximum value in the processed segment.
- Lemma 2: if the next element is added and \(best\) is updated to the larger of the current \(best\) and the new element, then the variable remains the maximum value of the processed segment after the update.
- Main theorem: after processing the entire list, \(best\) is the maximum value of the whole list.

Illustrative code:

```python
def maximum(values):
    if not values:
        raise ValueError("Danh sách phải không rỗng")

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best
```

The loop invariant can be stated as: after processing a nonempty prefix of the list, \(best\) equals the maximum value in that prefix.

- **Initialization:** after assigning \(best=values[0]\), the invariant holds for the prefix containing only the first element.
- **Maintenance:** assume the invariant holds before an iteration. If the new element is greater than \(best\), update \(best\) to the new element; otherwise, the current \(best\) remains largest. In both cases, the invariant holds for the prefix extended by one element.
- **Termination:** the loop has processed all remaining elements. The prefix is now the entire list, so \(best\) is the maximum value of the list.

The lemma for the maintenance step is the core reasoning. The main theorem uses the invariant together with the termination condition to deduce the result. One must clearly state the list is nonempty because the algorithm initializes from the first element; for an empty list, the problem condition or function behavior must be handled separately.

## 10. Avoiding circular reasoning and organizational errors

| Mistake | Why is it problematic? | How to fix |
|---|---|---|
| Using the main theorem to prove a lemma that the theorem itself needs | Circular dependency, lacks an independent foundation. | Reorder dependencies or state a valid simultaneous principle if actually used. |
| Lemma missing hypotheses | The result may be applied outside its valid scope. | Record the full domain, conditions, and quantifiers. |
| Lemma merely rephrases the main theorem | Does not help break down proof obligations. | Find an intermediate property that genuinely solves a difficult part of the goal. |
| Using an unproved result | The deduction chain has an unverified link. | Prove that result first or cite an accepted theorem. |
| Inconsistent witness or variable renaming | The reader does not know which object is being considered. | Name variables clearly and preserve their domains. |
| Cases fail to cover the entire domain | Inputs may be missed, leaving the conclusion not generally proved. | Show the cases are mutually exclusive and cover the entire domain. |
| Concluding more than the lemma allows | Invalid assembly step even if each lemma is true. | Match hypotheses and conclusions of each lemma accurately when applying it. |

A good way to detect mistakes is to try writing beside each line of the proof the answer to the question: "From where am I permitted to deduce this?". If you cannot cite a hypothesis, definition, or proved result, the reasoning chain is missing a step.

## 11. How to write a checkable proof

A common presentation structure includes:

1. **State the goal.** State the theorem, variable domains, and all hypotheses.
2. **State the strategy.** Briefly explain which lemmas or proof methods will be used.
3. **State and prove each lemma.** Each lemma has its own hypotheses, conclusion, and proof.
4. **Prove the main theorem.** Cite lemmas in valid dependency order, explaining how they lead to the conclusion.
5. **Conclude clearly.** Mark the end of the proof and avoid adding a new unproved conclusion.

When a lemma is used multiple times, give it a stable name and cite the same name. If the lemma statement changes during writing, recheck all usage sites to ensure conditions remain satisfied.

A readable proof does not need very many headings. For a short problem, one "Lemma" paragraph and one "Proof of theorem" paragraph may suffice. For a long problem, subsections and a dependency diagram help readers locate each part.

## 12. Self-check

**Question 1.** How does a lemma differ from the main theorem?

**Hint:** A lemma is an intermediate result proved to support another result; the main theorem is the central goal. Both require valid proofs.

**Question 2.** If theorem \(T\) needs \(L_1\) and \(L_2\), while \(L_2\) needs \(L_3\), in what order should they be proved?

**Hint:** Prove \(L_1\) and \(L_3\) first, then \(L_2\), then theorem \(T\). Two independent lemmas can swap order.

**Question 3.** Why can we not conclude every integer has a property solely from having proved that property for one specific integer?

**Hint:** A specific object may have been chosen for a special attribute. For a universal conclusion, one must prove for an arbitrary object or use a method covering the entire domain.

**Question 4.** In the example \(8\mid(n^2-1)\) for odd \(n\), what intermediate information does the lemma provide?

**Hint:** The lemma tells us the product of two consecutive integers \(k(k+1)\) is even, from which we can write \(k(k+1)=2m\) and deduce \(n^2-1=8m\).

**Question 5.** What does a cycle in a dependency diagram indicate?

**Hint:** At least one result is depending back on itself through other results. One must find an independent foundation or use a simultaneous principle that is explicitly stated and validly proved.

**Question 6.** When proving a loop, why separate initialization, maintenance, and termination?

**Hint:** The three parts respectively prove the invariant holds initially, continues to hold after each iteration, and is strong enough to deduce the result when the loop stops.

## 13. Connection to upcoming topics

Factoring out lemmas and structuring proof chains is a skill connecting logic, proof methods, and algorithm analysis. Definitions yield exact representations; lemmas turn needed properties into checkable results; the main theorem assembles them in a valid dependency order. In proofs by induction, contradiction, or loop invariants, this organization helps separate proof obligations and clarify the conditions for moving from one step to the next.

When facing a difficult goal, try writing down the conclusion to be reached, identifying the missing link, and stating that link as a lemma. Then prove each result from the existing foundation, arrange them into an acyclic chain, and recheck all conditions wherever they are used. This approach produces a proof that is structured, readable, and easy to verify.
