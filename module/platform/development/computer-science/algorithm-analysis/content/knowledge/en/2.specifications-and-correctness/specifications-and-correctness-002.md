# Preconditions, postconditions, and the relationship between them

## 1. Why specify before analyzing an algorithm?

An algorithm receives input data, performs computations, and produces a result. To determine whether an algorithm is correct, we need to state two things clearly: which inputs are allowed into the algorithm and which results are considered correct.

Those two requirements are expressed by **preconditions** and **postconditions**:

- A **precondition** describes what must be true before the algorithm starts.
- A **postcondition** describes what the algorithm commits to being true after completion.

This pair of conditions forms a specification that can be used to design, verify, and compare algorithms. In algorithm analysis, specifications also help identify the input domain to consider when evaluating time and memory. A conclusion about complexity is meaningful only when input size and data assumptions are clearly defined.

This lesson belongs to the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, focusing on analyzing correctness, time, and memory of algorithms. We will use propositional logic, the relationship between states before and after executing statements, and Hoare triple notation to express and prove the contract of a program fragment.

After the lesson, learners will be able to:

- Distinguish preconditions, postconditions, and invariant conditions.
- Write specifications for an operation or function using checkable propositions.
- Interpret Hoare triples and the conditions for a triple to be valid.
- Verify the relationship between precondition, program, and postcondition.
- Compute the weakest precondition for assignments and several basic control structures.
- Recognize specifications that are too strong, too weak, or insufficient to guarantee correctness.
- Distinguish partial correctness from total correctness, including the termination requirement.

## 2. Program state and logical propositions

To talk about what is true before and after running a program, we need the concept of **state**. A state is the set of current values of variables and data that the program can observe or modify.

For example, with two integer variables x and y, a state can be:

\[
\sigma = \{x \mapsto 4,\ y \mapsto 7\}
\]

A **proposition** is a statement that evaluates to true or false on a state. For example:

\[
P(x,y): x \ge 0 \land y \ge 0
\]

Proposition P is true in the state just given. The proposition:

\[
Q(x,y): x > y
\]

is false because 4 is not greater than 7.

Propositions can state:

- Input values and domains, such as n being a non-negative integer.
- Relationships among multiple variables, such as left <= right.
- Properties of data structures, such as an array being sorted in ascending order.
- Relationships between data before and after execution, such as the result equaling the sum of input elements.

Common logical symbols:

| Symbol | Meaning |
|---|---|
| \(P \land Q\) | Both P and Q are true |
| \(P \lor Q\) | At least one of P or Q is true |
| \(\neg P\) | Negation of P |
| \(P \Rightarrow Q\) | If P is true then Q is true |
| \(\forall x\) | For all values x in the domain under consideration |
| \(\exists x\) | There exists at least one value x in the domain under consideration |

When writing a specification, value domains must be stated clearly. For instance, n being a non-negative integer differs from n being a non-negative real number. Array index conditions also depend on the indexing convention and array size.

## 3. Preconditions

A precondition, commonly denoted P, is a proposition that must be true before executing an operation or program. It defines the domain of input states that the specification commits to handling.

For example, an operation that retrieves the element at position i of array A may require:

\[
P: 0 \le i < \operatorname{length}(A)
\]

The precondition guarantees that position i exists. If the algorithm also requires the array to be sorted in ascending order, we add that property:

\[
P:
0 \le i < \operatorname{length}(A)
\land
\forall j,\ 0 \le j < \operatorname{length}(A)-1
\Rightarrow A[j] \le A[j+1]
\]

A good precondition needs to meet three requirements:

1. **Sufficiently clear:** the caller knows what data must be supplied.
2. **Checkable or provable:** the condition is expressed using definite properties, avoiding vague terms like “valid data” if valid has not been defined.
3. **Not overly restrictive:** only requires what the algorithm actually needs to guarantee its commitment.

For example, a function finding the maximum element in an array may require a non-empty array:

\[
P: n = \operatorname{length}(A) \land n > 0
\]

If the algorithm is designed to also handle empty arrays by returning a special status value, the precondition can be widened. The choice depends on the contract the designer wants to provide.

A precondition does not necessarily have to be checked with an if statement at the start of the function. In a contract, it can be the caller's responsibility. However, at system boundaries where data needs protection, programs often check important conditions to report errors early and make diagnosis easier.

## 4. Postconditions

A postcondition, commonly denoted Q, is a proposition that must be true after the program finishes normally, assuming the precondition has been satisfied.

For example, a function summing the elements of array A can have the postcondition:

\[
Q: result = \sum_{i=0}^{n-1} A[i]
\]

A postcondition should describe the result in terms of the problem's meaning, rather than merely repeating how it is implemented. Merely writing “result has been assigned” does not tell whether the result is accurate.

Some examples:

| Operation | Meaningful postcondition |
|---|---|
| Increment x by 1 | The new value of x equals the old value plus 1 |
| Find the maximum element | The result is an element of the array and is not smaller than any element |
| Sort an array | The output array is non-decreasing and contains the exact elements of the input |
| Search for value v | If reported found, the returned position contains v; if reported not found, no valid position contains v |

For operations that modify data, postconditions often need to relate the before state and after state. We can use a separate name for the old value, such as \(x_0\), to avoid confusion:

\[
Q: x_{\text{new}} = x_0 + 1
\]

Writing only \(x = x + 1\) without distinguishing old and new values can make the expression ambiguous in specification logic.

A postcondition can also be a relation between input and output. For example, for an integer square root function, if the input is a non-negative integer n and the output is r, we may require:

\[
Q: r \ge 0
\land r^2 \le n
\land n < (r+1)^2
\]

This condition defines r as the integer part of the square root of n without depending on how the algorithm computes r.

## 5. Relationship between precondition, program, and postcondition

Preconditions and postconditions are not two independent propositions. They are linked through the behavior of the program.

Let:

- P be the precondition.
- C be the program fragment or operation.
- Q be the postcondition.

We write the **Hoare triple**:

\[
\{P\}\ C\ \{Q\}
\]

This triple expresses the statement: if program C begins in a state satisfying P and C terminates normally, then the state after running satisfies Q.

This is the meaning of partial correctness. We will distinguish the termination requirement in a later section.

Example:

\[
\{x \ge 0\}\quad x := x+1 \quad \{x \ge 1\}
\]

If x is initially non-negative, after the assignment x increases by one unit so the new x is at least 1. The triple is valid.

Another example:

\[
\{a \le b\}\quad m := b \quad \{m \ge a \land m=b\}
\]

After the assignment, m equals b. Since the precondition ensures a is not greater than b, the postcondition is satisfied.

### 5.1. Logical condition for a triple to be valid

For a deterministic program that terminates normally, the relationship above can be understood as: every initial state satisfying P, when running C, must produce a final state satisfying Q.

If we denote \(C(\sigma)\) as the state after running C from initial state \(\sigma\), then:

\[
\forall \sigma,\quad
P(\sigma) \land C\text{ terminates}
\Rightarrow Q(C(\sigma))
\]

In a model with multiple possible outcomes, the requirement applies to every outcome that the program is allowed to produce. This prevents proving correctness by merely picking one favorable execution path.

### 5.2. Sufficient and necessary preconditions

A contract's precondition is usually a **sufficient** condition to guarantee the postcondition. It is not necessarily the weakest condition or the only condition that can be used.

For example, with the statement:

    x = x + 1

and postcondition x >= 1, the precondition x >= 0 is sufficient. Yet x >= 5 is also sufficient, although it restricts inputs more than necessary. The precondition x >= 0 is more useful because it allows more valid inputs.

Conversely, if the precondition is too weak, the triple can be false. With the same statement above, the precondition true does not guarantee postcondition x >= 1 because input x = -4 yields x = -3.

## 6. Verifying a specification by examples

A good practice is choosing boundary states to check the relationship among P, C, and Q. Examples do not replace a general proof, but they help uncover flaws in a specification.

Consider the program fragment:

    if (a >= b) {
        m = a;
    } else {
        m = b;
    }

We want m to be the maximum of the two numbers a and b. We can write:

\[
P: a,b \in \mathbb{Z}
\]

\[
Q: (m \ge a) \land (m \ge b)
\land (m=a \lor m=b)
\]

To check, consider two cases:

- If a >= b, the program assigns m = a. Then m >= a is true, m >= b is true, and m = a is true.
- If a < b, the program assigns m = b. Then m >= a is true, m >= b is true, and m = b is true.

The two branches cover all order relations between a and b, so the postcondition is satisfied.

If only the postcondition m >= a and m >= b were used, a program could return a huge number that is neither a nor b and still satisfy it. The clause m = a or m = b tightens the specification and ensures the result is one of the two inputs.

A refuting example:

    x = x - 1

Intended specification:

\[
\{x \ge 0\}\quad x := x-1 \quad \{x \ge 0\}
\]

Choose input x = 0. After the statement, x = -1, making the postcondition false. A single counterexample is enough to refute the triple.

It can be fixed in two ways, depending on the problem requirements:

- If a non-negative result is desired, require precondition x >= 1.
- If input 0 is allowed, revise the postcondition to x >= -1.

The fix must be based on the business meaning of the operation, not merely to make the proof easier.

## 7. Weakest precondition

Given a program C and a postcondition Q, we can ask: what is the weakest input condition that still guarantees Q after running C?

That condition is called the **weakest precondition**, denoted:

\[
wp(C,Q)
\]

It is a condition weak enough that every initial state satisfying it leads to a final state satisfying Q, under the semantics being considered. If a state satisfies the weakest precondition, that state is accepted; weakening it any further can lose the guarantee of Q.

### 7.1. Assignment

For a simple assignment:

    x = E

the weakest precondition for postcondition Q is computed by replacing every occurrence of x in Q with expression E:

\[
wp(x := E,Q)=Q[E/x]
\]

Example:

    x = x + 2

Desired postcondition:

\[
Q: x \ge 10
\]

Substitute the new x with the old x plus 2:

\[
wp(x := x+2,\ x \ge 10)
\equiv x+2 \ge 10
\]

Simplify:

\[
wp \equiv x \ge 8
\]

Thus, if x is initially at least 8, after the assignment x = x + 2 the new x is at least 10.

An example with two variables:

    y = x * 3

If the postcondition is y > 12, the weakest precondition is:

\[
3x > 12
\]

If x is an integer, the condition is equivalent to x >= 5. If x is a real number, the condition is equivalent to x > 4. The data type domain affects the simplification step.

When an expression can be undefined, such as division by 0 or out-of-bounds indexing, the precondition must include the condition for the expression to be defined. For instance, for assignment y = a / b, b must be non-zero; if bounded integers are used, overflow cases must also be considered according to the language.

### 7.2. Two consecutive assignments

Consider the program:

    x = x + 1
    y = 2 * x

To achieve the final postcondition y >= 10, we compute backward from the last statement:

\[
wp(y := 2x,\ y \ge 10)
\equiv 2x \ge 10
\equiv x \ge 5
\]

Then compute backward through the first statement:

\[
wp(x := x+1,\ x \ge 5)
\equiv x+1 \ge 5
\equiv x \ge 4
\]

Thus the weakest precondition for the whole sequence is:

\[
wp(C,\ y \ge 10) \equiv x \ge 4
\]

If x is initially 4, after the first statement x is 5, and after the second statement y is 10. The postcondition is satisfied.

### 7.3. Conditional statement

For the statement:

    if B:
        C1
    else:
        C2

the weakest precondition is:

\[
wp(C,Q)=
(B \Rightarrow wp(C_1,Q))
\land
(\neg B \Rightarrow wp(C_2,Q))
\]

Meaning: if condition B is true then the first branch must guarantee Q; if B is false then the second branch must guarantee Q.

For example, consider choosing the maximum from the previous section. The postcondition requires m >= a and m >= b, as well as m equaling one of the two inputs. With branch B being a >= b:

- The branch assigning m = a satisfies Q when a >= b.
- The other branch assigning m = b satisfies Q when a < b.

Therefore, for integer inputs, the precondition can be true: every pair a, b is handled.

### 7.4. Sequential composition

For two code fragments C1 followed by C2:

\[
wp(C_1;C_2,Q)
=
wp(C_1,wp(C_2,Q))
\]

We compute from the end of the program to the beginning. First find the condition needed before C2 for Q to hold; then find the condition needed before C1 for that intermediate condition to hold.

This backward calculation is useful when designing programs from output requirements. It helps determine what the input must satisfy before writing code.

## 8. Distinguishing partial correctness and total correctness

The basic Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

usually expresses **partial correctness**: if C terminates, the final state satisfies Q. This statement does not by itself prove that C surely terminates.

Example:

    while (x >= 0):
        x = x + 1

With precondition x >= 0, the loop does not terminate in unbounded integer arithmetic. A statement merely saying “if the loop terminates then Q holds” can be vacuously true when no run ever terminates. That is not enough to call an algorithm correct for practical requirements.

**Total correctness** consists of two obligations:

1. If the input satisfies P, the program must terminate in finitely many steps.
2. Upon termination, the state must satisfy Q.

Therefore, when specifying an algorithm that must return a result, we usually need to prove both correctness of the result and termination.

A common tool for proving loop termination is a **variant function** (variant): a quantity defined on loop states, taking values in a well-ordered set, and strictly decreasing on each iteration. Because it cannot strictly decrease infinitely many times in a set such as the non-negative integers, the loop must terminate.

Example:

    while (i < n):
        i = i + 1

With precondition i <= n and i an integer, we can choose the variant:

\[
V = n-i
\]

In each iteration, i increases by 1 so V decreases by 1. When i reaches n, the condition becomes false and the loop stops. If i is initially greater than n, the loop also stops immediately; in that case the precondition domain or variant choice needs adjustment if a more general statement is to be proved.

## 9. Specifications for functions and data structures

In software development, preconditions and postconditions are often written as function contracts. A good contract states clearly the conditions for calling the function and the result the function commits to returning.

For example, a function finding the maximum element:

**Precondition:**

\[
P: n = \operatorname{length}(A) \land n > 0
\]

**Postcondition:**

\[
Q:
0 \le result < n
\land
\forall j,\ 0 \le j < n
\Rightarrow A[result] \ge A[j]
\]

This contract requires the function to return the index of a maximum element. If multiple elements achieve the maximum, any of those indices is acceptable. If the smallest index among the maximum positions is required, we must add the condition:

\[
\forall j,\ 0 \le j < result
\Rightarrow A[j] < A[result]
\]

For a sorting function, requiring only that the output is non-decreasing is not enough. An algorithm could erase all data and return an all-zeros array and still satisfy non-decreasingness. The postcondition must simultaneously guarantee:

1. Order: for every valid i, A[i] <= A[i+1].
2. Element preservation: the output contains the exact multiset of elements of the input.

The second property can be expressed by multiset equality:

\[
\operatorname{multiset}(A_{\text{out}})
=
\operatorname{multiset}(A_{\text{in}})
\]

This example shows that a postcondition must reflect the full meaning of the result, not just one easy-to-check property.

## 10. Specification quality and common mistakes

A specification can be logically valid yet still of little value if it does not describe requirements adequately. Watch out for the following mistakes:

1. **Precondition too strong:** rejects many inputs that the algorithm can handle. For instance, requiring a sorted array when the algorithm only needs a non-empty array.
2. **Precondition too weak:** permits states that cause the program to fail or prevent guaranteeing the result, such as allowing out-of-bounds indices.
3. **Postcondition too weak:** only requires that a result exists without describing whether the result has the right meaning.
4. **Postcondition lacking relation to the input:** states that the result is a non-negative number without ensuring it was computed from the input data.
5. **Omitting edge cases:** empty array, single element, duplicate values, equal bounds, or smallest valid size.
6. **Ignoring runtime errors:** division by 0, overflow, out-of-bounds memory access, or I/O errors can prevent the program from reaching the postcondition.
7. **Confusing partial correctness with total correctness:** proving the result upon termination while overlooking the possibility that a loop runs forever.

To evaluate a specification, ask yourself:

- What must the caller guarantee before calling?
- What does the function promise after returning normally?
- Is the result accurately linked to the input data?
- Have edge cases been described?
- Is the algorithm required to terminate for all valid inputs?
- Are assumptions about data types, sizes, and data structures clearly stated?

## 11. From specification to time and memory analysis

A specification defines the input domain and result conditions; complexity analysis determines the resources needed on that domain. These two tasks complement each other.

Suppose a sorting function takes array A of n elements. The precondition may require n to be non-negative and elements to be integers. The postcondition requires the output to be sorted and preserve the multiset of elements. Only after specifying clearly do we analyze the number of comparisons, number of writes, and auxiliary memory in terms of n.

If the precondition also stipulates that elements lie in the range from 0 to k, an algorithm can exploit that value range. Complexity may then depend simultaneously on n and k. Ignoring the value-range condition can cause the analysis model to miss an important input variable.

Some questions to ask when connecting specification to resource analysis:

- Is input size measured in number of elements, number of bits, number of characters, or another parameter?
- Does the precondition restrict value ranges or data structures?
- Does the postcondition require creating a copy, preserving the original data, or maintaining an auxiliary structure?
- Does memory cost include both output and auxiliary workspace?
- Must the algorithm handle all inputs satisfying the precondition or only a specific input distribution?

For example, an algorithm may run in O(n) time if the input is already sorted by the precondition. If the input is arbitrary, the algorithm may need O(n log n). Both conclusions can be true, yet they apply to two different input domains. The specification indicates precisely which domain is being analyzed.

## 12. Self-check exercises

### Exercise 1: Identifying the precondition

An operation reads A[i] from an array A of n elements, 0-indexed. What is the minimal condition on the index?

**Answer:**

\[
0 \le i < n
\]

If n can be 0 then there is no valid index; the precondition above automatically excludes that case when the element-read operation is called.

### Exercise 2: Checking a Hoare triple

Consider:

    x = x * 2

Is the following triple valid?

\[
\{x \ge 3\}\quad x := 2x \quad \{x \ge 6\}
\]

**Answer:** Yes. With x initially at least 3, after the assignment the new x equals 2 times the old value so it is at least 6, assuming multiplication does not overflow and arithmetic behaves as in the chosen model.

### Exercise 3: Finding the weakest precondition

Program:

    y = x - 4

The postcondition requires y > 0. Find the weakest precondition over integers.

**Answer:**

\[
wp(y := x-4,\ y>0)
\equiv x-4>0
\]

Because x is an integer, the condition is equivalent to:

\[
x \ge 5
\]

### Exercise 4: Finding flaws in a specification

Program:

    if (x >= 0):
        y = x
    else:
        y = -x

The specification has precondition true and postcondition y >= 0. Is the specification correct?

**Answer:** Yes, assuming arithmetic does not overflow and negation of x is defined. If x is non-negative then y = x >= 0; if x is negative then y = -x > 0. The postcondition holds for both branches. If one wants to specify the full meaning of absolute value, the postcondition should be written y = |x|, or described in two cases as above.

### Exercise 5: Distinguishing partial and total correctness

Consider the loop:

    while (x > 0):
        x = x + 1

With precondition x > 0, does the loop have total correctness?

**Answer:** No. x increases after each iteration so the condition x > 0 is always true and the loop does not terminate. An argument that only considers the postcondition after termination does not prove total correctness.

## 13. Process for writing and verifying specifications

When designing a function or algorithm, you can follow this sequence:

1. Describe the problem in words: what is the input, and what must the output mean?
2. Determine the valid input domain and write precondition P.
3. Write postcondition Q using checkable relations between input and output.
4. Check edge cases and look for counterexamples that could make Q false.
5. Prove that each branch or step of the program maintains the relation needed to achieve Q.
6. If the algorithm has loops, add a loop invariant to prove intermediate states and a variant function to prove termination.
7. After correctness is established, analyze time and memory in terms of input size within domain P.

A good specification is a bridge between problem requirements and source code. The precondition clarifies what the algorithm is allowed to assume; the postcondition clarifies what the result must guarantee; the relationship between them enables proving that the program fulfills its commitment. When specifications are written accurately, comparing algorithms in correctness and resources becomes more transparent.
