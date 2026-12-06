# Reading statements with multiple hypotheses and constraints

In mathematics, a statement can simultaneously specify a variable's domain, multiple hypotheses, side conditions, and a conclusion. If we overlook a hypothesis or misunderstand the relationship between conditions, we may end up proving something different from what the problem asks. Therefore, reading the structure of a statement accurately is a foundational skill for learning logic, sets, relations, functions, and proofs in computer science.

This lesson shows how to decompose a statement into domain of discourse, hypotheses, constraints, and conclusion; interpret logical connectives and quantifiers; determine the scope of each condition; and represent the set of satisfying cases. Those skills are also used when reading program specifications, input conditions, and output requirements.

## 1. Statements, propositions, and conditions

A **proposition** is a declarative sentence that has a truth value of true or false. For example:

- “The number 8 is even” is a true proposition.
- “The number 9 is divisible by 2” is a false proposition.

A sentence containing an unspecified variable usually does not yet have a concrete truth value. For instance, “\(n\) is even” depends on the value of \(n\). We call this an **open statement** (or proposition with a variable) or a predicate, which can be denoted \(Even(n)\).

To read a statement with multiple conditions, first identify:

1. **Domain of discourse:** which set the variable is drawn from, such as \(\mathbb{Z}\), \(\mathbb{N}\), or a finite set.
2. **Hypotheses:** the conditions given as true within the scope of the statement.
3. **Constraints:** additional restrictions on the values or objects under consideration.
4. **Conclusion or requirement:** what needs to be proved, found, or checked.

Not every sentence states all four parts separately. Sometimes the domain is implicit from context; sometimes a problem only asks to find values satisfying a group of constraints without a theorem-style conclusion.

Example:

> Let \(n\) be a positive integer divisible by 4. Prove that \(n\) is even.

We separate:

- Domain of discourse: \(n\in\mathbb{Z}\).
- Sign constraint: \(n>0\).
- Divisibility hypothesis: \(4\mid n\).
- Conclusion: \(2\mid n\).

The statement can be written concisely in symbols:

\[
\forall n\in\mathbb{Z},\quad
((n>0)\land(4\mid n))\Rightarrow(2\mid n)
\]

The notation \(4\mid n\) means 4 divides \(n\). The two conditions \(n>0\) and \(4\mid n\) are joined by \(\land\), meaning they **must hold simultaneously**. The symbol \(\Rightarrow\) connects the entire hypothesis to the conclusion.

## 2. Distinguishing hypotheses and conclusions

A statement of the form “if ... then ...” usually has the structure:

\[
P\Rightarrow Q
\]

where \(P\) is the hypothesis and \(Q\) is the conclusion. If \(P\) consists of multiple conditions, one must read the entire group of conditions before the word “then”.

Example:

> If \(n\) is an integer, \(n>0\), and \(n\) is divisible by 4, then \(n\) is even.

We can set:

\[
P(n)=(n\in\mathbb{Z})\land(n>0)\land(4\mid n)
\]

\[
Q(n)=(2\mid n)
\]

The statement is \(P(n)\Rightarrow Q(n)\). That means: for all \(n\) in the domain of discourse, if all conditions in \(P(n)\) are true, then \(Q(n)\) must be true.

### Do not automatically reverse an implication

From \(P\Rightarrow Q\) one cannot automatically deduce \(Q\Rightarrow P\). The reversed statement is a separate assertion and may be false.

Example:

- True: if an integer is divisible by 4, then it is even.
- False: if an integer is even, then it is divisible by 4.

The number 6 is even but not divisible by 4, so \(n=6\) is a counterexample to the second statement.

Closely related phrasings must be distinguished:

| Phrasing | Notation | Meaning |
|---|---|---|
| If \(P\) then \(Q\) | \(P\Rightarrow Q\) | \(P\) is sufficient to deduce \(Q\) |
| \(P\) only if \(Q\) | \(P\Rightarrow Q\) | \(Q\) is a necessary condition for \(P\) |
| \(P\) if \(Q\) | \(Q\Rightarrow P\) | \(Q\) is a sufficient condition for \(P\) |
| \(P\) if and only if \(Q\) | \(P\Leftrightarrow Q\) | Both directions hold |

For example, “an integer is divisible by 4 only if it is even” asserts the direction from divisibility by 4 to evenness. Meanwhile, “an integer is divisible by 4 if and only if it is even” asserts both directions and is a false statement.

## 3. Reading logical connectives

When a statement contains multiple hypotheses, words such as “and”, “or”, “not”, “if ... then ...” determine how the conditions combine.

| Connective | Notation | Reading |
|---|---|---|
| And | \(P\land Q\) | Both \(P\) and \(Q\) are true |
| Or | \(P\lor Q\) | At least one of \(P,Q\) is true |
| Not | \(\neg P\) | \(P\) is false |
| If ... then ... | \(P\Rightarrow Q\) | When \(P\) is true, \(Q\) must be true |
| If and only if | \(P\Leftrightarrow Q\) | \(P,Q\) have the same truth value |

In mathematical logic, “or” is usually **inclusive or**: both conditions being true simultaneously is still accepted. If a problem requires exactly one of the two conditions, it must explicitly say “one of the two, but not both simultaneously”.

For example, with \(x\in\mathbb{Z}\):

\[
(x<0)\lor(x>10)
\]

accepts every integer less than 0 or greater than 10. Meanwhile:

\[
(x<0)\land(x>10)
\]

has no solution, because no integer is simultaneously less than 0 and greater than 10.

### Negation of compound conditions

Negation must be applied to the entire structure, not arbitrarily to a single part. Two commonly used De Morgan rules are:

\[
\neg(P\land Q)\Leftrightarrow(\neg P)\lor(\neg Q)
\]

\[
\neg(P\lor Q)\Leftrightarrow(\neg P)\land(\neg Q)
\]

For example, the negation of “\(x\ge 0\) and \(x<5\)” is “\(x<0\) or \(x\ge 5\)”. This negation describes all values outside the interval \([0,5)\).

## 4. Quantifiers: “for all” and “there exists”

Words such as “for all”, “for each”, “there is at least one”, and “there exists” specify how many elements in the domain the statement applies to.

- **Universal quantifier** \(\forall x\in A,\ P(x)\): every element \(x\) of the set \(A\) must satisfy \(P(x)\).
- **Existential quantifier** \(\exists x\in A,\ P(x)\): there is at least one element \(x\) in \(A\) satisfying \(P(x)\).

Example:

\[
\forall n\in\mathbb{Z},\quad n+n\text{ is even}
\]

This statement says that for every integer \(n\), the sum \(n+n\) is even.

\[
\exists n\in\mathbb{Z},\quad n^2=9
\]

This statement is true because there exist integers \(n=3\) and \(n=-3\) satisfying the condition.

### Quantifier order changes meaning

When there are multiple quantifiers, their order is critical. The following two statements are not equivalent:

\[
\forall x\in\mathbb{R},\ \exists y\in\mathbb{R}: y>x
\]

\[
\exists y\in\mathbb{R},\ \forall x\in\mathbb{R}: y>x
\]

The first statement is true: for each real number \(x\), we can choose \(y=x+1\). The value \(y\) is allowed to vary with \(x\).

The second statement is false: there does not exist a single fixed real number greater than all real numbers.

Therefore, when reading a sentence with multiple quantifiers, determine which element is chosen first, which element may depend on the preceding choice, and which domain each quantifier applies over.

### Negation of quantifiers

The negation of a quantified statement transforms as follows:

\[
\neg(\forall x\in A,\ P(x))
\Leftrightarrow
\exists x\in A,\ \neg P(x)
\]

\[
\neg(\exists x\in A,\ P(x))
\Leftrightarrow
\forall x\in A,\ \neg P(x)
\]

In other words:

- “Not every element satisfies \(P\)” means “there is at least one element that does not satisfy \(P\)”.
- “There exists no element satisfying \(P\)” means “every element fails to satisfy \(P\)”.

To refute a statement of the form “every element satisfies”, one only needs to find one counterexample. To prove a statement of the form “there exists”, one must exhibit at least one specific element satisfying the condition.

## 5. Combining multiple constraints into a solution set

When a variable must satisfy multiple constraints simultaneously, the valid domain is the intersection of the corresponding value sets. If the conditions are joined by “or”, the valid domain is the union of those sets.

For example, find the integers \(n\) satisfying:

\[
n>0,\qquad n\le 10,\qquad 3\mid n
\]

Step by step:

- \(n\in\mathbb{Z}\): the initial domain is the integers.
- \(n>0\) and \(n\le 10\): only the numbers \(1,2,\ldots,10\) remain.
- \(3\mid n\): keep only multiples of 3.

Hence the solution set is:

\[
\{3,6,9\}
\]

Combining conditions can be expressed using set intersection:

\[
\{n\in\mathbb{Z}\mid n>0\}
\cap\{n\in\mathbb{Z}\mid n\le 10\}
\cap\{n\in\mathbb{Z}\mid 3\mid n\}
=\{3,6,9\}
\]

If the last condition is replaced by “\(3\mid n\) or \(4\mid n\)”, we take the union of the multiples of 3 and multiples of 4 in the range from 1 to 10, obtaining \(\{3,4,6,8,9\}\).

### Checking consistency

Not every group of constraints has a solution. Example:

\[
x\in\mathbb{Z},\quad x>5,\quad x<3
\]

No integer is simultaneously greater than 5 and less than 3. The solution set is the empty set \(\varnothing\). This is a valid outcome of a constraint problem, not a reason to arbitrarily drop a condition.

When multiple variables are present, pay attention to which condition applies to which variable. For instance, \(x>y\), \(y\ge 0\), and \(x\le 10\) are relations coupling two variables; one cannot process each variable independently while ignoring the relation \(x>y\).

## 6. Procedure for analyzing a multi-condition statement

One can use the following procedure to avoid omitting or reversing conditions:

1. **Bracket the domain of discourse.** State clearly which set each variable belongs to. If the domain is not explicitly stated, check whether context specifies it.
2. **Separate each condition.** Write out the hypotheses, bounds, relations between variables, and target requirements individually.
3. **Mark the connectives.** Identify whether conditions are combined with “and”, “or”, “not”, “if ... then ...”, or “if and only if”.
4. **Determine the scope.** Check which variable each condition belongs to, which quantifier governs it, and which parts parentheses group together.
5. **Rewrite in symbols.** Use \(\land,\lor,\neg,\Rightarrow,\Leftrightarrow,\forall,\exists\) to make the logical structure explicit.
6. **Check the satisfying domain.** Take intersections or unions of conditions and check whether they conflict.
7. **Match the conclusion.** If a proof is needed, use only the given hypotheses to derive the exact conclusion; do not arbitrarily use the converse or unstated assumptions.

## 7. Connection to program specification and verification

In computer science, a software requirement often has multiple input conditions and multiple output properties. Reading mathematical statements helps turn natural-language requirements into checkable conditions.

For example, a function takes an integer \(n\) and returns the integer floor square root of \(n\). A specification may include:

**Precondition:**

\[
n\in\mathbb{Z}\land n\ge 0
\]

**Postcondition:**

\[
r\in\mathbb{Z}\land r\ge 0
\land r^2\le n
\land n<(r+1)^2
\]

The precondition restricts the input. The postcondition consists of multiple constraints that the result \(r\) must satisfy simultaneously. Checking only \(r^2\le n\) is insufficient, because many values smaller than the square root also satisfy that condition; the inequality \(n<(r+1)^2\) uniquely determines the greatest integer whose square does not exceed \(n\).

In source code, conditions often appear in if statements, loops, data validation, and result verification. Example:

~~~text
if (n >= 0 && n <= 100 && n % 2 == 0) {
    // n là số nguyên chẵn trong đoạn từ 0 đến 100
}
~~~

The three conditions are combined with AND (&&), so the branch runs only when all three are true. If && is changed to ||, the branch can run on values that fail the other two conditions. Reading the combining operators accurately is an important requirement when verifying program correctness.

Specifications can also use quantifiers. For example, “every element of the array is non-negative” can be written:

\[
\forall i\in\mathbb{Z},\quad 0\le i<length(A)\Rightarrow A[i]\ge 0
\]

This statement applies to all valid indices of the array. If only searching for one non-negative element, the quantifier must be existential; those two requirements have very different meanings.

## 8. Common mistakes when reading statements

- **Omitting the domain of discourse:** failing to distinguish whether a variable is a real number, an integer, or an element of a finite set.
- **Reading “and” as “or”:** accepting a case that satisfies only one of several conditions even when the problem requires all of them.
- **Reversing implication:** assuming \(P\Rightarrow Q\) is synonymous with \(Q\Rightarrow P\).
- **Confusing necessary and sufficient conditions:** failing to determine the correct direction of “only if” and “if”.
- **Ignoring quantifier scope:** not knowing whether a condition applies to every element or requires only one element.
- **Swapping quantifier order:** assuming an existential value can vary with each variable when the problem requires a single fixed shared value.
- **Checking constraints only individually:** forgetting that conditions must hold simultaneously and may conflict when combined.
- **Using assumptions outside the problem:** adding a convenient condition that was neither stated nor proved.

## 9. Self-check

**Exercise 1.** Write in symbolic notation the statement: “For every integer \(n\), if \(n\) is divisible by 6 then \(n\) is divisible by 2 and 3”.

One way to write it is:

\[
\forall n\in\mathbb{Z},\quad
(6\mid n)\Rightarrow((2\mid n)\land(3\mid n))
\]

**Exercise 2.** Negate the statement “Every integer \(n\) is non-negative”.

The negation is “There exists a negative integer \(n\)”, which can be written:

\[
\exists n\in\mathbb{Z},\quad n<0
\]

**Exercise 3.** Which integers \(x\) satisfy \(x\ge -2\), \(x<3\), and \(x\) is odd?

The integers in the range \([-2,3)\) are \(-2,-1,0,1,2\). Filtering for odd numbers yields the solution set \(\{-1,1\}\).

**Exercise 4.** Does the statement “If an integer is divisible by 4, then it is even” permit the converse conclusion?

No. The converse direction must be proved separately and is false; for example, 6 is even but not divisible by 4.

Reading statements with multiple hypotheses and constraints accurately helps determine the exact domain of objects, the scope of each condition, and the relationship between hypotheses and conclusion. This is the basis for logical reasoning, correctness proofs, and turning requirements into verifiable specifications in computer systems.
