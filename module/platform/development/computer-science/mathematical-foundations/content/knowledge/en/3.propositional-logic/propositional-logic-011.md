# Counterexamples via truth-value assignments

In propositional logic, a universal conclusion must be checked across every assignment of true or false values to the component propositions. To refute an assertion such as “this formula is always true” or “this argument is valid”, we do not need to enumerate every case if we have already found one case contrary to the assertion. Such a case is called a **counterexample**.

A counterexample in propositional logic is usually a **truth-value assignment** that makes the formula under test evaluate to false, or makes all premises of an argument true while making the conclusion false. Just one such assignment is enough to prove that a formula is not a tautology or that an argument is invalid.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where learners build the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After the lesson, learners can:

- Explain truth-value assignments and how to evaluate a formula under an assignment.
- Use a single assignment to refute the assertion that a formula is a tautology.
- Find a counterexample for an argument by making the premises true and the conclusion false.
- Distinguish a counterexample from an ordinary illustrative example.
- Present a procedure for finding and checking counterexamples in logic problems and software specifications.

## 1. Truth-value assignments

In propositional logic, the letters \(p,q,r,\ldots\) represent simple propositions. A **truth-value assignment** (or valuation) is an assignment to each simple proposition of one of two values:

\[
T=\text{true},\qquad F=\text{false}.
\]

For example, with two simple propositions \(p\) and \(q\), an assignment can be:

\[
v(p)=T,\qquad v(q)=F.
\]

The symbol \(v\) denotes the assignment under consideration. Once the values of the simple propositions are known, we compute the value of a compound formula using the rules of the logical connectives.

An assignment must be consistent: within the same assignment, \(p\) cannot be both true and false. If a formula contains \(p\) in multiple positions, every occurrence of \(p\) uses the same value \(v(p)\).

### 1.1. Evaluating a formula under an assignment

Commonly used logical connectives have the following truth-value rules:

| \(p\) | \(q\) | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\to q\) | \(p\leftrightarrow q\) |
|---|---|---|---|---|---|---|
| T | T | F | T | T | T | T |
| T | F | F | F | T | F | F |
| F | T | T | F | T | T | F |
| F | F | T | F | F | T | T |

Where:

- \(\neg p\) is the negation of \(p\).
- \(p\land q\) is true when both \(p\) and \(q\) are true.
- \(p\lor q\) is true when at least one of the two propositions is true.
- \(p\to q\) is false solely when \(p\) is true and \(q\) is false.
- \(p\leftrightarrow q\) is true when \(p\) and \(q\) have the same truth value.

For example, with the assignment \(v(p)=F\), \(v(q)=T\):

\[
\begin{aligned}
v(p\to q)&=T,\\
v(p\lor q)&=T,\\
v(p\land q)&=F,\\
v(\neg p)&=T.
\end{aligned}
\]

We evaluate each formula under the same assignment. One must not arbitrarily change the value of \(p\) or \(q\) between steps.

### 1.2. Assignments and truth tables

If a formula has \(n\) distinct simple propositions, the number of possible truth-value assignments is:

\[
2^n.
\]

Examples:

- One simple proposition has \(2\) assignments.
- Two simple propositions have \(2^2=4\) assignments.
- Three simple propositions have \(2^3=8\) assignments.
- Four simple propositions have \(2^4=16\) assignments.

A truth table lists all assignments. However, when we only need to refute a universal assertion, we can stop immediately once we find an assignment that satisfies the counterexample condition.

## 2. Counterexamples for the assertion that a formula is always true

A formula is a **tautology** if it receives the value true under every assignment for the simple propositions appearing in the formula.

Therefore, to refute the assertion “formula \(A\) is a tautology”, it suffices to find an assignment \(v\) such that:

\[
v(A)=F.
\]

This assignment is a counterexample to the tautology property of \(A\).

### 2.1. Example: refuting a tautology claim

Consider the formula:

\[
p\to q.
\]

Suppose someone asserts that this formula is always true. We try the assignment:

\[
v(p)=T,\qquad v(q)=F.
\]

From the truth table of implication:

\[
v(p\to q)=F.
\]

Thus \(p\to q\) is not a tautology. One row in the truth table is enough to refute the “always true” assertion.

Note that the formula \(p\to q\) is still true in the remaining three assignments. That does not save the tautology claim, because this claim requires the formula to be true under **all** assignments.

### 2.2. Example: a formula that can be true in some cases yet is not a tautology

Consider:

\[
p\lor q.
\]

If \(v(p)=T\), \(v(q)=F\), the formula is true. This is only one case where the formula is true, not yet proving that the formula is a tautology.

We look for another assignment:

\[
v(p)=F,\qquad v(q)=F.
\]

Then:

\[
v(p\lor q)=F.
\]

Therefore, \(p\lor q\) is not a tautology. The second assignment is a counterexample to the claim that the formula is always true.

This example shows that a case where a formula is true is only an illustrative example; it is not enough to prove a universal proposition about all assignments.

## 3. Counterexamples for an invalid argument

An argument has the form:

\[
P_1,\ P_2,\ \ldots,\ P_n\ \therefore C
\]

where \(P_1,\ldots,P_n\) are the premises and \(C\) is the conclusion.

The argument is **valid** if there exists no assignment that makes all premises true and the conclusion false. In other words, every assignment that makes all premises true must make the conclusion true.

Therefore, a counterexample to an argument is an assignment \(v\) that simultaneously satisfies:

\[
v(P_1)=T,\quad \ldots,\quad v(P_n)=T
\]

and:

\[
v(C)=F.
\]

Finding just one such assignment is sufficient to conclude that the argument is invalid.

### 3.1. Example: fallacy of affirming the consequent

Consider the argument:

\[
p\to q,\quad q\quad \therefore p.
\]

It can be expressed in words:

- If the login credentials are valid then the system allows continuing.
- The system allows continuing.
- Therefore the login credentials are valid.

The conclusion is not necessarily true: the system could allow continuing for another reason. We find the assignment:

\[
v(p)=F,\qquad v(q)=T.
\]

Evaluate each component:

| Formula | Value | Reason |
|---|---|---|
| \(p\to q\) | T | Implication premise is true when \(p\) is false |
| \(q\) | T | By the assignment |
| \(p\) | F | By the assignment |

Both premises are true, yet the conclusion is false. Therefore, the assignment \(p=F,q=T\) is a counterexample and the argument is invalid.

This is the reasoning error commonly called **affirming the consequent**. From \(p\to q\) and \(q\) being true, one cannot infer \(p\) is true.

### 3.2. Truth table to find counterexamples

For the argument above, the truth table shows all cases:

| \(p\) | \(q\) | \(p\to q\) | Premise \(q\) | Conclusion \(p\) |
|---|---|---|---|---|
| T | T | T | T | T |
| T | F | F | F | T |
| F | T | T | T | F |
| F | F | T | F | F |

The third row is the only row that makes both premises true and the conclusion false. This row alone suffices to prove the argument invalid.

There is no need to require every row to make the conclusion false. The condition for a counterexample is that **all premises are true simultaneously and the conclusion is false in the same row**.

## 4. When no counterexample can be found

If all assignments have been checked and no assignment makes the premises true and the conclusion false, the argument is valid according to the semantics of classical propositional logic.

Consider the argument:

\[
p\lor q,\quad \neg p\quad \therefore q.
\]

We check directly:

1. Premise \(\neg p\) is true so \(p=F\).
2. Premise \(p\lor q\) must be true.
3. Since \(p=F\), for \(p\lor q\) to be true, \(q=T\).
4. Conclusion \(q\) must therefore be true.

There is no assignment that makes both premises true while the conclusion is false. Therefore, the argument is valid.

This can be confirmed with a truth table:

| \(p\) | \(q\) | \(p\lor q\) | \(\neg p\) | Conclusion \(q\) |
|---|---|---|---|---|
| T | T | T | F | T |
| T | F | T | F | F |
| F | T | T | T | T |
| F | F | F | T | F |

There is no row that has both premises equal to T and the conclusion equal to F.

Points to distinguish:

- Finding one counterexample is enough to prove an argument invalid.
- Not finding a counterexample in a few tried assignments is not enough to prove an argument valid.
- To conclude validity by the truth table method, one must check all assignments or provide an equivalence argument proving no counterexample can exist.

## 5. How to find counterexamples systematically

Instead of trying random values, turn the counterexample requirement into conditions that must be satisfied.

### 5.1. For the claim that a formula is a tautology

If you need to refute “\(A\) is a tautology”:

1. List the simple propositions appearing in \(A\).
2. Find an assignment that makes \(A\) false.
3. Recompute the values of the subformulas under that assignment.
4. If \(A=F\), record the assignment together with the result as a counterexample.

For the formula \(p\to q\), to make the formula false it is mandatory that:

\[
p=T,\qquad q=F.
\]

We immediately obtain a counterexample without needing to try all four rows.

### 5.2. For an argument whose validity needs checking

If an argument has premises \(P_1,\ldots,P_n\) and conclusion \(C\), look for an assignment satisfying:

\[
P_1\land P_2\land\cdots\land P_n\land\neg C.
\]

The expression above is true precisely when all premises are true and the conclusion is false. Therefore:

- If an assignment making the expression true is found, it is a counterexample to the argument.
- If no assignment makes the expression true, the argument is valid.

For example, with the argument \(p\to q,\ q\therefore p\), the condition to satisfy is:

\[
(p\to q)\land q\land\neg p.
\]

We choose \(q=T\) and \(p=F\), under which all three components are true. This assignment confirms the argument is invalid.

### 5.3. Narrowing down choices by forcing values

One can leverage the structure of the formula to deduce forced values:

- To make \(\neg p\) false, \(p\) must be true.
- To make \(p\land q\) false, at least one of the two propositions must be false.
- To make \(p\lor q\) false, both \(p\) and \(q\) are false.
- To make \(p\to q\) false, \(p\) is true and \(q\) is false.
- To make \(p\leftrightarrow q\) false, the two propositions have different values.

Start from the condition that the conclusion must be false, then consider conditions for the premises to be true. This approach often reduces the number of cases to try substantially.

## 6. Counterexamples for the claim that two formulas are equivalent

Two formulas \(A\) and \(B\) are logically equivalent if they have the same truth value under every assignment:

\[
A\equiv B.
\]

To refute an equivalence claim, it suffices to find one assignment such that:

\[
v(A)\ne v(B).
\]

For example, someone claims that:

\[
p\to q\equiv q\to p.
\]

Choose the assignment:

\[
v(p)=F,\qquad v(q)=T.
\]

Then:

\[
v(p\to q)=T,\qquad v(q\to p)=F.
\]

The two formulas take different values, so they are not logically equivalent. This is also how counterexamples are used to refute a claim about two logical expressions.

## 7. Connections to computer science

Truth-value assignments can be used to check software conditions, find bugs in specifications, and detect cases where a rule does not guarantee the desired result.

### 7.1. Checking access control rules

Suppose a system has two conditions:

- \(p\): “The user has the admin role.”
- \(q\): “The user is allowed to access admin features.”

A specification states the rule \(p\to q\): if a user is an admin then they are allowed to access.

If a tester wants to refute the claim “merely being allowed access guarantees the user is an admin”, the assignment:

\[
p=F,\qquad q=T
\]

is a counterexample. It describes the case where a user does not have the admin role yet is still allowed access, perhaps due to another role or an individually granted permission.

A counterexample helps pinpoint exactly which assumption is insufficient to deduce the conclusion. It does not by itself assert the system has a bug; one must check against the actual permission policy.

### 7.2. Checking data protection conditions

Suppose a program is allowed to write data only when the user is authenticated and the request has permission:

- \(a\): “The user is authenticated.”
- \(b\): “The request has write permission.”
- \(w\): “The write operation is executed.”

A safety requirement can be modeled as:

\[
w\to(a\land b).
\]

To refute the claim that the write operation always obeys the condition, one needs to find a state in which \(w\) is true while \(a\land b\) is false. For instance:

\[
w=T,\qquad a=T,\qquad b=F.
\]

Then the write operation takes place even though the request lacks write permission. This assignment is a counterexample to the safety property under consideration.

When using a logical model for a real system, the states and observation times must be defined precisely. An assignment is meaningful only when the simple propositions reflect actual conditions.

### 7.3. Checking conditions in programs

For example, a function requires accepting only users who are authenticated and have write permission:

~~~java
boolean canWrite = authenticated && hasWritePermission;
if (canWrite) {
    saveData();
}
~~~

We can construct the assignments:

| authenticated | hasWritePermission | canWrite |
|---|---|---|
| true | true | true |
| true | false | false |
| false | true | false |
| false | false | false |

If the requirement is “the write operation occurs only when both conditions are true”, then any execution path that calls saveData() when canWrite is false will be a counterexample to that property.

The value table only describes the logic of the conditional expression. To prove the entire program safe, one must also inspect other call paths, shared state, concurrent threads, and conditions that may change between the time of checking and the time of writing.

### 7.4. Counterexample-guided testing

In property-based testing, testers state a property that must hold and then generate many inputs to search for violating cases. An input that causes the property to fail serves as an empirical counterexample.

For example, properties of a sorting function can be:

- The result has the same number of elements as the input.
- The result contains the exact same elements as the input.
- The result is sorted in non-decreasing order.

A concrete array that makes one of the properties fail is a counterexample to the claim that the function always satisfies that property over the considered input domain. Testing can find counterexamples, but finding no errors after a number of runs does not automatically prove the property holds for all inputs.

## 8. Common mistakes when using counterexamples

**Only making the conclusion false while forgetting the premises.** For an argument, an assignment whose conclusion is false while a premise is also false is not a counterexample. All premises must be made true simultaneously.

**Changing values between formulas.** A counterexample is a single assignment. One must not use \(p=T\) when evaluating a premise and then switch to \(p=F\) when evaluating the conclusion.

**Thinking one true case proves a formula is always true.** A formula can be true under many assignments and still not be a tautology if there is one assignment that makes it false.

**Stopping too early when no counterexample has been found yet.** Not finding one in a few test cases does not prove the argument valid. One must inspect all assignments or prove that the counterexample condition is impossible.

**Confusing a logical counterexample with a complete real-world scenario.** An assignment is an abstract model. When applying it to a system, one must check whether those values can actually occur according to the specification and real environment.

**Failing to state clearly which formula or conclusion is being refuted.** An assignment is a counterexample only when it is specified which claim it refutes: tautology, equivalence, or the validity of an argument.

## 9. Self-check exercises

For each exercise, find a suitable assignment or explain why no counterexample exists.

**Exercise 1 — Refuting tautology.** Someone claims \(p\lor q\) is always true. Find an assignment that makes the formula false.

**Exercise 2 — Refuting tautology.** Consider the formula \(p\to(q\to p)\). Determine whether a counterexample exists.

**Exercise 3 — Checking an argument.** Consider the argument:

\[
p\to q,\quad p\quad\therefore q.
\]

Is there any assignment that makes both premises true while the conclusion is false?

**Exercise 4 — Finding a counterexample.** Consider the argument:

\[
p\lor q,\quad q\quad\therefore p.
\]

Find an assignment that makes both premises true and the conclusion false.

**Exercise 5 — Comparing equivalence.** Someone claims \(p\to q\) is equivalent to \(q\to p\). Find an assignment that gives the two formulas different values.

**Exercise 6 — Application.** A system has two propositions \(a\): “the user is authenticated”, \(b\): “the user has write permission”. The safety property is \(w\to(a\land b)\), where \(w\) denotes “the system performs a write”. Find an assignment that violates the property.

**Suggested answers:**

1. Choose \(p=F,q=F\). Then \(p\lor q=F\), so the formula is not a tautology.
2. There is no counterexample. If \(p=T\), the proposition \(q\to p\) is true and \(p\to(q\to p)\) is true. If \(p=F\), the entire outer implication is also true. The formula is a tautology.
3. There is no counterexample. Both premises \(p\to q\) and \(p\) being true forces \(q\) to be true. This is the rule of inference modus ponens.
4. Choose \(p=F,q=T\). Then \(p\lor q=T\), \(q=T\), yet the conclusion \(p=F\). The argument is invalid.
5. Choose \(p=F,q=T\). Then \(p\to q=T\), whereas \(q\to p=F\). The two formulas are not equivalent.
6. Choose \(w=T,a=T,b=F\). Then \(a\land b=F\) and \(w\to(a\land b)=F\), so the property is violated.

## 10. Learning conclusion

Counterexamples via truth-value assignments are a concise and rigorous way to refute universal claims in propositional logic. A formula is not a tautology if there is at least one assignment that makes it false. An argument is invalid if there is at least one assignment that makes all premises true and the conclusion false.

When searching for a counterexample, keep a single consistent assignment across the entire formula, precisely identify the conditions to be satisfied, and verify each component. In computer science, this approach supports analyzing specifications, access conditions, safety properties, and test results. It helps pinpoint the concrete case where a claim fails, thereby clarifying the limits of the reasoning or model being used.
