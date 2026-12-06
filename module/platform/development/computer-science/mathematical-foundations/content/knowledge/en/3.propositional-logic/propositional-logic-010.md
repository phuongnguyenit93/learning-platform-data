# Rules of inference and argument validity

Propositional logic provides a language for representing assertions and how to combine them. Once hypotheses are given, we need a reliable method to draw conclusions. **Rules of inference** describe which reasoning steps are permitted; **argument validity** tells whether the conclusion is genuinely guaranteed by the hypotheses.

This is the foundation for proving program correctness, checking specifications, analyzing conditions, and building logic solvers. This lesson focuses on how to identify premises and conclusions, apply common rules of inference, check validity semantically, and detect common reasoning fallacies.

## 1. Arguments consisting of premises and a conclusion

An **argument** is a sequence of reasoning in which one or more assertions are offered as the basis for accepting another assertion.

- **Premises** are the assertions that are assumed or already established.
- **Conclusion** is the assertion inferred from the premises.
- **Rule of inference** specifies whether a form of transition from premises to a conclusion preserves truth.

Example:

1. If an integer is divisible by 4 then that number is even.
2. Integer \(n\) is divisible by 4.
3. Therefore, \(n\) is even.

Let \(P\): “\(n\) is divisible by 4” and \(Q\): “\(n\) is even”. The argument has the form:

\[
P\Rightarrow Q,\quad P\quad\therefore Q
\]

The symbol \(\therefore\) is read as “therefore”. The conclusion line is derived by applying an appropriate rule of inference to the premises.

An argument can have many premises and many intermediate steps. To analyze it clearly, name each simple proposition, rewrite the premises symbolically, and state the conclusion to be proved.

## 2. Semantic validity

An argument is **valid** when there is no assignment of true or false values that makes all premises true while making the conclusion false.

In other words, a valid argument guarantees that whenever all premises are true simultaneously, the conclusion must also be true. Validity depends on the structure of the inference, not on whether an individual example looks plausible or the conclusion happens to be true by coincidence.

With premises \(P_1,P_2,\ldots,P_n\) and conclusion \(C\), the argument:

\[
P_1,P_2,\ldots,P_n\quad\therefore C
\]

is valid when the following proposition is a tautology:

\[
(P_1\land P_2\land\cdots\land P_n)\Rightarrow C
\]

An equivalent checking method is to look for whether there is any row in the truth table where all premises are true while the conclusion is false. If so, that row is a **counterexample** to the validity of the argument. If there is no such row, the argument is valid.

### Example check using a truth table

Consider the argument form:

\[
P\Rightarrow Q,\quad P\quad\therefore Q
\]

Truth table for the two propositions \(P,Q\) and the implication \(P\Rightarrow Q\):

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | All premises true? | Conclusion \(Q\) |
|---|---|---|---|---|
| True | True | True | Yes | True |
| True | False | False | No | False |
| False | True | True | No | True |
| False | False | True | No | False |

The only row where both premises \(P\Rightarrow Q\) and \(P\) are true together is the first row; there \(Q\) is also true. Therefore there is no case where the premises are all true while the conclusion is false. This argument is valid.

### Valid, true, and sound

Three concepts must be distinguished:

- A **true proposition** is a proposition that has the value true in the interpretation under consideration.
- A **valid argument** is an argument whose structure guarantees the conclusion whenever all premises are true.
- A **sound argument** is an argument that is valid and all of whose premises are actually true.

A valid argument can begin from a false premise. In that case, structural validity is still preserved, but the argument is unsound. Conversely, a conclusion that happens to be true does not prove that the argument used was valid.

For example, “If 2 is odd then 2 is greater than 100; 2 is odd; therefore 2 is greater than 100” has the form of modus ponens, so it is formally valid. However, the premise “2 is odd” is false, so the argument is unsound.

## 3. Basic rules of inference

Each rule below is a template. The letters \(P,Q,R\) represent arbitrary propositions. They can be replaced by specific statements as long as the structure is preserved.

### Modus ponens — affirming the antecedent

\[
\frac{P\Rightarrow Q\qquad P}{Q}
\]

If \(P\) implies \(Q\), and \(P\) is true, we conclude \(Q\) is true.

Example:

- If the user is authenticated then they are allowed to view the profile page.
- The user is authenticated.
- Therefore the user is allowed to view the profile page.

This is a rule commonly encountered when applying a known condition to deduce its consequence.

### Modus tollens — denying the consequent

\[
\frac{P\Rightarrow Q\qquad \neg Q}{\neg P}
\]

If \(P\) implies \(Q\), yet \(Q\) is false, then \(P\) cannot be true.

Example:

- If the save operation succeeds then the system displays a completion notice.
- The system does not display a completion notice.
- From the two premises above, the save operation did not succeed.

The conclusion here relies on accepting the implication premise. In a real system, if a notice could be lost due to an independent cause, the initial premise needs to be modeled more completely.

### Hypothetical syllogism

\[
\frac{P\Rightarrow Q\qquad Q\Rightarrow R}{P\Rightarrow R}
\]

If \(P\) implies \(Q\), and \(Q\) implies \(R\), then \(P\) implies \(R\).

Example: if a request is authenticated then it is authorized; if a request is authorized then it is processed; therefore, if a request is authenticated then it is processed.

### Disjunctive syllogism

\[
\frac{P\lor Q\qquad \neg P}{Q}
\]

If at least one of \(P,Q\) is true and \(P\) is false, then \(Q\) must be true.

Example: a task is processed by worker A or worker B; worker A did not process the task; therefore worker B processed the task, under the initial assumption that those two possibilities exhaust the options.

### Conjunction rule

\[
\frac{P\qquad Q}{P\land Q}
\]

Once we have both \(P\) and \(Q\), we can combine them into \(P\land Q\).

### Simplification rule

\[
\frac{P\land Q}{P}
\qquad
\frac{P\land Q}{Q}
\]

From a conjunction proposition, each component can be extracted. If we know the account is active and the user is authenticated, we can separately conclude that the account is active or that the user is authenticated.

### Addition rule

\[
\frac{P}{P\lor Q}
\]

If \(P\) is true then \(P\lor Q\) is true, regardless of the value of \(Q\). This rule does not allow concluding \(Q\) separately.

### Resolution rule

\[
\frac{P\lor Q\qquad \neg P\lor R}{Q\lor R}
\]

If \(P\) is true then the second premise forces \(R\) to be true; if \(P\) is false then the first premise forces \(Q\) to be true. In both cases, \(Q\lor R\) is true. The resolution rule is the foundation of many algorithms for solving the propositional satisfiability problem (SAT).

## 4. Combining multiple inference steps

A proof often requires multiple rules in sequence. Each new line must be derived from the premises or previously proved lines.

For example, given the premises:

\[
P\Rightarrow Q,\quad Q\Rightarrow R,\quad P
\]

We can present the proof line by line:

| Line | Proposition | Justification |
|---|---|---|
| 1 | \(P\Rightarrow Q\) | Premise |
| 2 | \(Q\Rightarrow R\) | Premise |
| 3 | \(P\) | Premise |
| 4 | \(Q\) | Modus ponens from lines 1 and 3 |
| 5 | \(R\) | Modus ponens from lines 2 and 4 |

Therefore, \(R\) is inferred from the three premises. Explicitly stating the justification on each line helps the reader check the entire chain of reasoning.

Another way is to combine the two implication premises via hypothetical syllogism to get \(P\Rightarrow R\), and then use modus ponens with \(P\). Both presentations are valid.

### Example with multiple conditions

Suppose a program has the rules:

- If the input is valid then the handler is invoked: \(P\Rightarrow Q\).
- If the handler is invoked then the output is produced: \(Q\Rightarrow R\).
- The input is valid: \(P\).

From \(P\Rightarrow Q\) and \(P\), deduce \(Q\). From \(Q\Rightarrow R\) and \(Q\), deduce \(R\). The conclusion is that the output is produced.

If the premise \(P\) is dropped, we can still conclude that condition \(P\) is sufficient to produce \(R\), namely \(P\Rightarrow R\), but we cannot yet conclude that \(R\) occurred in a specific run.

## 5. Invalid forms of inference

A common mistake is using a template that looks like a valid rule but swaps the positions of premises or negations incorrectly.

### Affirming the consequent

Invalid form:

\[
\frac{P\Rightarrow Q\qquad Q}{P}
\]

From \(Q\) being true, one cannot conclude \(P\) is true, because \(Q\) could be true due to another cause.

Counterexample:

- If it rains then the road surface is wet.
- The road surface is wet.
- Conclusion: it is raining.

The road surface could be wet because it was watered. Therefore, the two premises do not guarantee the conclusion.

### Denying the antecedent

Invalid form:

\[
\frac{P\Rightarrow Q\qquad \neg P}{\neg Q}
\]

The fact that \(P\) does not occur does not mean \(Q\) does not occur either. \(Q\) could be produced by another condition.

Counterexample:

- If the user logs in with a password then they are authenticated.
- The user does not log in with a password.
- Conclusion: the user is not authenticated.

The user can still be authenticated using a security key or another method. Therefore the conclusion is not guaranteed.

### Using a counterexample to test

To refute an inference template, one only needs to find a value assignment such that all premises are true while the conclusion is false.

For affirming the consequent, choose \(P=\text{False}\), \(Q=\text{True}\):

- \(P\Rightarrow Q\) is true.
- \(Q\) is true.
- \(P\) is false.

For denying the antecedent, also choose \(P=\text{False}\), \(Q=\text{True}\):

- \(P\Rightarrow Q\) is true.
- \(\neg P\) is true.
- \(\neg Q\) is false.

Just one counterexample row suffices to prove the inference form invalid.

## 6. Methods for checking validity

There are several ways to check an argument. One should choose a method suited to the number of propositions and the proof goal.

### Using a truth table

List all True/False assignments for the simple propositions, then check the premises and conclusion in each row. With \(n\) simple propositions, the full table has \(2^n\) rows.

The argument is valid when there is no row in which all premises are true and the conclusion is false. This method is intuitive and suitable for a small number of propositions; the number of rows grows exponentially as the number of propositions increases.

### Using a counterexample

If you suspect an argument is invalid, look for a value assignment that makes all premises true and the conclusion false. There is no need to list the entire truth table once such a row is found.

For example, with \(P\Rightarrow Q,Q\therefore P\), the assignment \(P=\text{False},Q=\text{True}\) is an immediate counterexample.

### Using equivalence transformations

One can transform the proposition:

\[
(P_1\land\cdots\land P_n)\Rightarrow C
\]

using logical equivalence laws. If it simplifies to a tautology, the argument is valid. If the expression can be false, an assignment making it false shows the argument is invalid.

For example, with modus ponens:

\[
((P\Rightarrow Q)\land P)\Rightarrow Q
\]

We use \(P\Rightarrow Q\equiv\neg P\lor Q\):

\[
((\neg P\lor Q)\land P)\Rightarrow Q
\]

When \(P\) is true, the left side of the implication requires \(Q\) to be true; when \(P\) is false, the combined premise is false so the implication is still true. The expression is a tautology.

### Using a chain of inference rules

If the premises are already in a convenient form, one can show step-by-step applications of modus ponens, modus tollens, or other rules. This is often a concise presentation for proofs with a clear structure.

## 7. Distinguishing logical equivalence and inference

Two propositions \(P,Q\) are **logically equivalent** when they have the same truth value under every assignment:

\[
P\Leftrightarrow Q
\]

A valid rule of inference only requires that the conclusion is guaranteed when the premises are true. Therefore, one should not confuse an equivalence transformation of a proposition with inferring a weaker or stronger proposition from hypotheses.

Some commonly used equivalences:

\[
P\Rightarrow Q\equiv\neg P\lor Q
\]

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q
\]

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q
\]

\[
P\Rightarrow Q\equiv\neg Q\Rightarrow\neg P
\]

The last expression states that an implication proposition is equivalent to its contrapositive. This explains why modus tollens is a valid rule.

## 8. Applications in computer science

### Conditions in programs

A condition in a branching statement can be viewed as a logical proposition. If the program checks \(P\) and that branch executes only when \(P\) is true, conclusions inside the branch can rely on \(P\) together with known rules.

For example, suppose:

- \(P\): n is divisible by 4.
- \(Q\): n is divisible by 2.
- We already know for integers that \(P\Rightarrow Q\).

When the program checks \(P\) successfully, it can infer \(Q\). This is modus ponens. This reasoning helps prove a property of data inside the handling branch.

### Preconditions and postconditions

When describing a function, the precondition states what must be true before calling the function; the postcondition states what the function guarantees after successful execution. Valid reasoning helps connect the precondition, processing steps, and postcondition.

For example, if the precondition is \(P\), and we prove \(P\Rightarrow Q\), then \(Q\) is guaranteed after the corresponding step. Every step in the proof must rely on hypotheses or already established results.

### Control flow analysis

When a program has multiple branches, each branch adds hypotheses about the checked conditions. If the else branch executes after condition \(P\) is false, we gain \(\neg P\) within the scope of that branch. This information can be used to rule out impossible states.

However, conclusions are valid only when conditions and program semantics are modeled completely. External side effects, concurrency bugs, changing data, or exceptions can invalidate the initial assumptions.

### SAT and the resolution rule

In the SAT problem, we ask whether there exists a True/False assignment making a propositional logic formula true. Many solvers convert the formula into conjunctive normal form (CNF): the entire formula is a conjunction of clauses, and each clause is a disjunction of literals (simple propositions or negations of simple propositions).

The resolution rule allows combining:

\[
(P\lor Q),\quad(\neg P\lor R)
\quad\therefore\quad(Q\lor R)
\]

Repeating resolution can help detect contradictions or narrow down options. If the empty clause is derived, the constraint system is unsatisfiable. This is an important idea in logic solvers and model checking.

## 9. Procedure for evaluating an argument

When encountering an argument in a problem or specification, perform the following steps:

1. **Identify simple propositions.** Assign symbols to each assertion to avoid confusing sentences with similar content.
2. **Separate premises and conclusion.** Write down precisely what is given and what needs to be inferred.
3. **Standardize structure.** Use the symbols \(\neg,\land,\lor,\Rightarrow,\Leftrightarrow\) and parentheses to show grouping order.
4. **Choose a verification method.** Use rules of inference, a truth table, equivalence transformations, or search for a counterexample.
5. **Check each step.** Every intermediate conclusion must have a clear justification and rely solely on premises or already proved lines.
6. **Evaluate the premises.** After confirming validity, check whether the premises are true in the actual situation to determine whether the argument is sound.

## 10. Self-check

**Exercise 1.** From \(P\Rightarrow Q\) and \(P\), by which rule is \(Q\) inferred?

Answer: modus ponens.

**Exercise 2.** From \(P\Rightarrow Q\) and \(\neg Q\), what can be inferred?

Answer: \(\neg P\), by modus tollens.

**Exercise 3.** Is the argument “If the server is running then the API responds. The API responds. Therefore the server is running” valid?

No. This is the fallacy of affirming the consequent. The API could respond from another server or a cache. One can assign \(P=\text{False},Q=\text{True}\), under which both premises are true while the conclusion is false.

**Exercise 4.** Given \(P\Rightarrow Q\), \(Q\Rightarrow R\), and \(P\). Deduce \(R\).

Applying modus ponens to the first two premises and \(P\), deduce \(Q\). Then apply modus ponens to \(Q\Rightarrow R\) and \(Q\), deduce \(R\).

**Exercise 5.** Is a valid argument necessarily a sound argument?

No. A sound argument must be both valid and have all true premises. A valid argument can contain false premises.

Rules of inference provide checkable reasoning steps; validity guarantees that the conclusion is logically supported by the premises. When one can distinguish valid structure from the truth of premises, one can construct clear proofs and reliably evaluate conditions in computer programs.
