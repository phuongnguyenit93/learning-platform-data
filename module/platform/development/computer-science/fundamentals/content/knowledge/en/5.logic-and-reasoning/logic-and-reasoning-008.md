# Direct Proof, Proof by Contradiction, and Proof by Contrapositive

In computer science, a program running without crashing is not enough to conclude that it **always returns the right result**. A search algorithm can pass hundreds of test datasets yet fail on a single edge case; an authorization condition that looks reasonable can still allow unauthorized access. Alongside testing, we need **structured arguments** to know which conclusions follow from which assumptions.

Three fundamental techniques are **direct proof**, **proof by contrapositive**, and **proof by contradiction**. All three rest on logic, yet differ in their starting point and how they reach the conclusion. Understanding their differences helps interpret specifications, prove algorithm correctness, identify preconditions, and catch invalid reasoning steps.

## 1. Foundations: Propositions, Implication, and Conditions

A **proposition** is a statement that has a true or false truth value under a defined interpretation. For example:

- \(P\): "Integer \(n\) is divisible by 6".
- \(Q\): "Integer \(n\) is divisible by 3".
- \(P\Rightarrow Q\): "If \(n\) is divisible by 6, then \(n\) is divisible by 3".

For an arbitrary integer, \(P\) and \(Q\) may be true or false depending on \(n\). The implication \(P\Rightarrow Q\) states that **there is no case where \(P\) is true yet \(Q\) is false**.

### 1.1. Truth Table of Implication

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \(\neg Q\Rightarrow\neg P\) |
| --- | --- | --- | --- |
| True | True | True | True |
| True | False | **False** | **False** |
| False | True | True | True |
| False | False | True | True |

The symbol \(\neg P\) means "not \(P\)". The table shows:

\[
\boxed{P\Rightarrow Q\ \equiv\ \neg Q\Rightarrow\neg P}
\]

The two propositions have **the same truth value in every case**. The second proposition is called the **contrapositive** of the first. This is the foundation of proof by contrapositive.

Another equivalent formulation:

\[
P\Rightarrow Q\ \equiv\ \neg(P\land\neg Q).
\]

In other words, to prove "if \(P\) then \(Q\)", we can prove that the situation **\(P\) true and \(Q\) false is impossible**. This leads directly into proof by contradiction.

### 1.2. Distinguishing Converse, Contrapositive, and Negation

For the original statement \(P\Rightarrow Q\):

| Name | Logical Form | Equivalent to original statement? |
| --- | --- | --- |
| Original | \(P\Rightarrow Q\) | Itself |
| **Converse** | \(Q\Rightarrow P\) | **Not necessarily** |
| **Contrapositive** | \(\neg Q\Rightarrow\neg P\) | **Yes** |
| Negation of implication | \(P\land\neg Q\) | **No**; this is the condition making the original statement false |

Example: "If a number is divisible by 6, it is divisible by 3" is true. The **converse** "If divisible by 3, it is divisible by 6" is false because \(9\) is a counterexample. The **contrapositive** "If not divisible by 3, it is not divisible by 6" is true.

In programming, the reasoning fallacy "\(P\Rightarrow Q\), observe \(Q\), therefore conclude \(P\)" is called **affirming the consequent**. It is an invalid inference.

### 1.3. Necessary and Sufficient Conditions

If \(P\Rightarrow Q\), then:

- \(P\) is a **sufficient condition** for \(Q\).
- \(Q\) is a **necessary condition** for \(P\).

Example: "divisible by 6" **suffices** for "divisible by 3"; "divisible by 3" is **necessary** for "divisible by 6". Yet divisibility by 3 is **not sufficient** for divisibility by 6.

If both directions \(P\Rightarrow Q\) and \(Q\Rightarrow P\) hold, we write \(P\Leftrightarrow Q\), read "\(P\) if and only if \(Q\)". This is a stronger claim than a single implication.

## 2. Before Proving: State Precisely What Needs to Be Proven

A rigorous argument depends on the **domain under consideration** and **assumptions**.

For example, "If \(n^2\) is even then \(n\) is even" requires specifying that \(n\) is an **integer**. Without specifying the domain, "even/odd" steps lose meaning in other number sets.

To start a proof, write down:

1. **Objects:** integers, sorted arrays, finite trees, or system states?
2. **Premises/hypotheses:** what is taken as true prior to reasoning?
3. **Conclusion:** what precisely must be proven?
4. **Scope:** true for all objects, or only needing existence of one object?

### 2.1. Quantifiers "For All" and "There Exists"

Two very different statement types:

\[
\forall n\in\mathbb Z:\ P(n)\Rightarrow Q(n)
\]

means "for **every** integer \(n\), if \(P(n)\) then \(Q(n)\)", whereas:

\[
\exists n\in\mathbb Z:\ P(n)
\]

means "**there exists** at least one integer \(n\) having property \(P(n)\)".

To **refute** a "for all" claim, it suffices to find **one valid counterexample**. To prove a "there exists" claim, one can usually exhibit **one concrete witness**. Checking only a few passing examples is insufficient to prove a statement for all inputs.

For instance, the statement "all prime numbers are odd" is false because \(2\) is an even prime. One counterexample suffices to refute this universal proposition.

### 2.2. Counterexample Differs from Proof by Contradiction

A **counterexample** is a concrete object making a universal statement false. **Proof by contradiction** is a **proof method** that temporarily assumes the negation of what is to be proven and derives a contradiction.

One cannot call "finding a counterexample" a "proof by contradiction" without constructing an argument from an assumption to a contradiction.

## 3. Direct Proof: Start from Hypotheses, Proceed to Conclusion

For the goal \(P\Rightarrow Q\), a **direct proof** begins by assuming \(P\) is true, then uses definitions, transformations, and known results to deduce \(Q\).

Argument template:

~~~text
Goal: P => Q

Assume P is true.
From P, deduce R1.
From R1 and a known definition/theorem, deduce R2.
...
Deduce Q.
Hence P => Q.
~~~

Every step must be justified. Never use the conclusion \(Q\) as an assumption when it is precisely what must be proven.

### 3.1. Example: The Square of an Even Number Is Even

**Proposition:** For every integer \(n\), if \(n\) is even then \(n^2\) is even.

**Direct proof:**

Assume \(n\) is even. By definition, there exists an integer \(k\) such that \(n=2k\). Then:

\[
n^2=(2k)^2=4k^2=2(2k^2).
\]

Since \(2k^2\) is an integer, \(n^2\) has the form \(2m\) with integer \(m\). Therefore \(n^2\) is even. Q.E.D.

The takeaway from this example is **choosing the right definition**: "even" is not merely a verbal description, but provides the representation \(n=2k\) for algebraic manipulation.

### 3.2. Example: The Sum of Two Odd Numbers Is Even

**Proposition:** If \(a,b\) are two odd integers, then \(a+b\) is even.

Assume \(a=2r+1\) and \(b=2s+1\), with \(r,s\in\mathbb Z\). We have:

\[
a+b=(2r+1)+(2s+1)=2(r+s+1).
\]

Since \(r+s+1\) is an integer, the sum has the form \(2m\), so it is even.

### 3.3. Example: Divisible by 12 Implies Divisible by 3

Assume \(12\mid n\), meaning there exists \(k\in\mathbb Z\) such that \(n=12k\). Write \(n=3(4k)\), hence \(3\mid n\). We do not need to test individual values of \(n\): reasoning with variable \(k\) covers every integer satisfying the premise.

### 3.4. When to Choose Direct Proof?

The direct method is often convenient when:

- Hypotheses provide a representation ready for **immediate transformation**, such as "divisible", "even/odd", or "subset".
- The conclusion is a **property constructible from the hypotheses**.
- An algorithm has an **invariant** maintained across an explicit operation.

Example in programming: if a counter starts non-negative and a function adds only non-negative values, we can deduce directly that the counter is non-decreasing. However, check **numeric type bounds** too: with overflowing integers, an actual counter may fail to preserve mathematical conclusions without suitable preconditions.

## 4. Proof by Contrapositive: Proving the Equivalent Form

To prove:

\[
P\Rightarrow Q,
\]

we can instead prove:

\[
\neg Q\Rightarrow\neg P.
\]

These two statements are logically equivalent. By starting from \(\neg Q\), we sometimes obtain a condition **much easier to work with** than starting from \(P\).

Template:

~~~text
Goal: P => Q

Consider the contrapositive: (NOT Q) => (NOT P).
Assume NOT Q.
Through valid inference steps, deduce NOT P.
Thus the contrapositive holds.
Hence P => Q.
~~~

Key point: **the contrapositive is not the converse**. We must swap positions **and simultaneously negate both sides**.

### 4.1. Classic Example: If \(n^2\) Is Even Then \(n\) Is Even

**Proposition to prove:** For \(n\in\mathbb Z\), if \(n^2\) is even then \(n\) is even.

Let:

- \(P\): "\(n^2\) is even".
- \(Q\): "\(n\) is even".

The contrapositive is: **"If \(n\) is not even, then \(n^2\) is not even"**. For integers, "not even" is equivalent to "odd", so we prove:

> If \(n\) is odd, then \(n^2\) is odd.

Assume \(n=2k+1\) with \(k\in\mathbb Z\). Then:

\[
\begin{aligned}
n^2&=(2k+1)^2\\
&=4k^2+4k+1\\
&=2(2k^2+2k)+1.
\end{aligned}
\]

Since \(2k^2+2k\) is an integer, \(n^2\) is odd. The contrapositive holds, so the original proposition holds.

Here, the hypothesis "\(n^2\) is even" does not directly give a convenient form for \(n\). Starting from "\(n\) is odd" immediately gives the representation \(2k+1\).

### 4.2. Example: Odd Product Implies Both Factors Are Odd

**Proposition:** For \(a,b\in\mathbb Z\), if \(ab\) is odd, then **both \(a\) and \(b\) are odd**.

To prove by contrapositive, the negation of "both \(a\) and \(b\) are odd" is:

\[
\neg(\text{\(a\) odd}\land\text{\(b\) odd})
=\text{\(a\) even}\lor\text{\(b\) even}.
\]

Assume at least one factor is even. If \(a=2k\) then \(ab=2(kb)\), which is even. If \(b=2k\) then \(ab=2(ak)\), also even. Thus whenever a factor is even, the product is even, meaning **if not both are odd, then the product is not odd**. By contrapositive, if the product is odd, both factors are odd.

This example recalls De Morgan's law:

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B).
\]

When negating a compound conclusion, negate **the entire logical structure**, not just a few words.

### 4.3. Connection to Programming: Access Control Conditions

Suppose a function satisfies the rule:

\[
\text{allowAccess}\Rightarrow
(\text{authenticated}\land\text{authorized}).
\]

Equivalent contrapositive:

\[
(\neg\text{authenticated}\lor\neg\text{authorized})
\Rightarrow\neg\text{allowAccess}.
\]

This rule helps design test cases: unauthenticated **or** unauthorized means access must not be granted. Yet pay close attention to inference direction: from "the user is logged in and authorized" one **cannot yet conclude** the system must grant access, if there are other conditions such as a locked account or suspended resource.

Security specifications must list every relevant condition; using the contrapositive does not authorize changing business rules.

## 5. Proof by Contradiction: Assume What Is to Be Refuted and Find a Contradiction

**Proof by contradiction** (*reductio ad absurdum*) begins by **assuming the negation of what we want to prove**. From this assumption and accepted hypotheses, we derive a contradiction, denoted \(\bot\). Since the assumption leads to an impossibility, we discard it and conclude the desired statement holds.

To prove a proposition \(S\):

~~~text
Goal: S

Temporarily assume NOT S.
From NOT S and known facts, deduce R.
From there deduce something impossible, e.g., R and NOT R.
Since assuming NOT S leads to a contradiction, S holds.
~~~

If the goal is \(P\Rightarrow Q\), the assumption for contradiction is **\(P\land\neg Q\)**. We keep \(P\) because it is the antecedent of the implication, while temporarily assuming the conclusion \(Q\) is false.

Simply seeing a "strange" result is not a contradiction. A contradiction must be something **impossible to be true simultaneously** under valid assumptions, such as \(R\land\neg R\), an integer being both even and odd, or a result violating a proven definition.

### 5.1. Example: \(\sqrt{2}\) Is Irrational

**Proposition:** \(\sqrt 2\) cannot be written as a ratio of two integers with a non-zero denominator.

**Proof by contradiction:**

Assume the contrary, that \(\sqrt 2\) is rational. Then there exist integers \(a,b\) with \(b\neq0\) such that:

\[
\sqrt2=\frac ab.
\]

We may choose \(a,b\) in lowest terms so that \(\gcd(|a|,|b|)=1\). Squaring both sides:

\[
a^2=2b^2.
\]

Thus \(a^2\) is even. By the contrapositive result proven in Section 4.1, \(a\) is even. Set \(a=2k\), yielding:

\[
4k^2=2b^2\Rightarrow b^2=2k^2.
\]

Hence \(b^2\) is even and \(b\) is also even.

Thus **both \(a\) and \(b\) are divisible by 2**, contradicting the assumption that fraction \(a/b\) was in lowest terms, i.e., \(\gcd(|a|,|b|)=1\).

Therefore, the assumption that \(\sqrt2\) is rational is false. Hence \(\sqrt2\) is irrational. Q.E.D.

**Key point:** the contradiction does not arise because square roots are "tricky"; it arises because assuming rationality leads to a fraction that is simultaneously **reduced** and **has both numerator and denominator even**.

### 5.2. Example: There Are Infinitely Many Primes

**Proposition:** The set of prime numbers is infinite.

Assume the contrary, that there are only finitely many prime numbers:

\[
p_1,p_2,\ldots,p_k.
\]

Consider the integer:

\[
N=p_1p_2\cdots p_k+1.
\]

Since \(N>1\), \(N\) has at least one prime divisor \(q\). By assumption, \(q\) must be one of the \(p_i\). However, dividing \(N\) by each \(p_i\) leaves remainder 1, because \(p_i\) divides the product \(p_1p_2\cdots p_k\). Thus none of the \(p_i\) divides \(N\), contradicting the assumption that \(q\) belongs to that complete list.

Assuming only finitely many primes leads to a contradiction. Therefore, there are infinitely many primes.

**Note:** \(N\) is not necessarily prime itself. All we need is that **\(N\) has at least one prime divisor**, and that divisor is not in the supposedly complete list.

### 5.3. Contradiction Is Not Equivalent to "Constructing an Opposite Answer"

Proof by contradiction can establish that an object **must exist** without directly constructing that object. The prime-number example above refutes "only finitely many", rather than listing all primes. In algorithm design, distinguish:

- **Proving a solution exists**.
- **Constructing an algorithm to find that solution**.
- **Proving the algorithm terminates and returns the right result**.

These three goals are related yet distinct.

## 6. Contradiction and Contrapositive Are Related, Not Identical Techniques

Both can prove \(P\Rightarrow Q\), and in classical logic they yield arguments of equivalent logical strength for this problem. However, their **proof structures** differ:

| Criterion | Direct | Contrapositive | Contradiction |
| --- | --- | --- | --- |
| Goal | \(P\Rightarrow Q\) | \(P\Rightarrow Q\) | \(S\), possibly \(P\Rightarrow Q\) |
| Start | Assume \(P\) | Assume \(\neg Q\) | Assume \(\neg S\); if \(S=P\Rightarrow Q\), assume \(P\land\neg Q\) |
| Target | Deduce \(Q\) | Deduce \(\neg P\) | Deduce contradiction \(\bot\) |
| Strength | Clear path from condition to result | Convenient when negating conclusion is easier to manipulate | Useful when opposite assumption yields an impossibility |
| Common error | Using \(Q\) itself as a hypothesis | Confusing with \(Q\Rightarrow P\) | Failing to show a genuine contradiction, or negating wrongly |

### 6.1. Same Conclusion, Two Presentations

Goal: **if \(n^2\) is even then \(n\) is even**, with \(n\in\mathbb Z\).

**Contrapositive:** assume \(n\) is odd; compute \(n^2\) and prove \(n^2\) is odd; conclude via contrapositive.

**Contradiction:** assume \(n^2\) is even **yet** \(n\) is odd. From \(n=2k+1\) deduce \(n^2=2(2k^2+2k)+1\), i.e., \(n^2\) is odd, contradicting the assumption that \(n^2\) is even.

Both proofs use the same algebraic property; in the contrapositive proof the final result is \(\neg P\), while in contradiction we combine \(P\) with \(\neg P\) to obtain a contradiction.

### 6.2. Should One Method Always Be Preferred?

There is no fixed priority. Choose the approach that makes **why the conclusion must hold** clearest:

- If hypotheses immediately open a chain of transformations: prefer **direct**.
- If negating the conclusion gives a simpler representation: try **contrapositive**.
- If negating what you want to prove entails an absurd bound or definitional conflict: try **contradiction**.

A good proof does not overcomplicate steps just to "include all three methods". You can switch proof techniques when stuck, provided you keep the same logical target.

## 7. Connection to Mathematical Induction

**Mathematical induction** is not another name for proof by contradiction or contrapositive. It is a technique for proving a proposition \(P(n)\) for every integer in a specified starting domain via:

1. **Base case:** prove \(P(n_0)\).
2. **Inductive step:** assume \(P(k)\), then prove \(P(k+1)\) for \(k\ge n_0\).

The inductive step is often **a direct proof of the implication** \(P(k)\Rightarrow P(k+1)\), though other forms of reasoning can also be used.

Proof example:

\[
1+3+5+\cdots+(2n-1)=n^2\quad\text{for all }n\ge1.
\]

**Base case:** \(n=1\), left-hand side equals 1, right-hand side \(1^2=1\).

**Inductive step:** assume the sum of the first \(n\) odd numbers equals \(n^2\). The sum of the first \(n+1\) odd numbers equals:

\[
n^2+[2(n+1)-1]
=n^2+2n+1
=(n+1)^2.
\]

Thus the proposition holds for \(n+1\). By the principle of induction, it holds for all integers \(n\ge1\).

Recursion in programs is also commonly verified by induction on problem size; **base cases** and **reducing to smaller subproblems** mirror the proof structure. However, correctness of the result still needs to be separated from **program termination**.

## 8. Application: Proving Correctness of Binary Search

Consider the requirement: given a non-decreasing sorted array `a` and a value `target`, find the first index where `a[i] >= target`; if none exists, return the array length.

This is the **lower bound** problem. Proving correctness verifies that the algorithm handles empty arrays, duplicate elements, and targets larger than every element.

~~~python
def lower_bound(a, target):
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 7) == 0
assert lower_bound([2, 4, 4, 9], 4) == 1
assert lower_bound([2, 4, 4, 9], 5) == 3
assert lower_bound([2, 4, 4, 9], 12) == 4
~~~

### 8.1. Specification, Precondition, and Postcondition

Let \(n=\operatorname{len}(a)\). **Precondition**: \(a\) is an array of finite length \(n\), sorted non-decreasingly, whose elements are comparable to `target` under a consistent ordering.

**Postcondition:** the function returns \(r\) satisfying:

\[
0\le r\le n,\qquad
\forall i<r:\ a[i]<target,\qquad
\forall i\ge r:\ a[i]\ge target.
\]

If \(r=n\), the last condition holds over an empty index range; this means all elements are less than target. If \(r<n\), \(r\) is the first index containing an element greater than or equal to target.

### 8.2. Direct Proof via Loop Invariant

We maintain an invariant throughout the loop:

1. \(0\le lo\le hi\le n\).
2. Every position before \(lo\) has value less than `target`.
3. Every position from \(hi\) onward has value greater than or equal to `target`.

**Initialization:** \(lo=0,\ hi=n\); both classified regions are empty, so the invariant holds.

**Maintenance:** when \(lo<hi\), `mid` lies in \([lo,hi)\).

- If `a[mid] < target`, since the array is sorted non-decreasingly, elements from \(lo\) through `mid` are also less than `target`. Setting `lo = mid + 1` preserves the invariant.
- If `a[mid] >= target`, since the array is sorted non-decreasingly, elements from `mid` through \(hi-1\) are also greater than or equal to `target`. Setting `hi = mid` preserves the invariant.

**Termination:** the loop stops only when \(lo=hi\). Then the two classified regions cover the entire array. Returning `lo` satisfies the postcondition.

This is a **direct** proof of result correctness: we move from precondition, show the invariant is maintained, and deduce the postcondition.

### 8.3. Proof of Termination

Choose the progress measure:

\[
V=hi-lo.
\]

Inside the loop \(V>0\). After either branch, \(V\) **strictly decreases** and remains a non-negative integer. Because non-negative integers cannot strictly decrease infinitely, the loop must terminate.

The invariant and termination proofs address two distinct requirements: **if it stops, it returns the right answer** and **it definitely stops**.

### 8.4. Connection to Complexity

The unclassified region shrinks by roughly half at each step, so the number of iterations grows as \(O(\log n)\) for \(n\ge1\). For an empty list, the loop executes 0 times. Since `lo`, `hi`, and `mid` use constant auxiliary memory, auxiliary space of the iterative version is \(O(1)\).

Yet the entire argument depends on the hypothesis **that the array is sorted**. Applying it verbatim to an unsorted sequence breaks the justification for "discarding half the interval".

## 9. Contrapositive and Contradiction in Program Specifications

In software design, a requirement is often an implication:

\[
\text{Precondition}\Rightarrow\text{Postcondition}.
\]

For example, a function's specification might state: "If the input is a sorted list, the result must be the exact lower-bound index". If the input violates the precondition, this specification **does not say** what the function must return; to handle invalid inputs, additional rules must be documented.

### 9.1. Do Not Infer the Converse from the Output

Suppose we have proven:

> If the array is sorted, `lower_bound` returns the right index.

This **does not** allow concluding:

> If `lower_bound` happens to return the right index, then the array must have been sorted.

That is the fallacy of affirming the consequent. An unsorted array can still yield the right index for a specific target. Observing one right output does not prove the precondition held.

### 9.2. Negating a Universal Requirement

Suppose a requirement states:

\[
\forall x\in D:\ \operatorname{Output}(x)=\operatorname{Expected}(x).
\]

Its logical negation is:

\[
\exists x\in D:\ \operatorname{Output}(x)\neq\operatorname{Expected}(x).
\]

Therefore, **one counterexample dataset** suffices to refute a claim of correctness across all inputs. Conversely, passing a finite test suite usually **does not prove** a universal requirement over a very large or infinite domain.

Testing provides useful empirical evidence; proof provides general reasoning within the stated assumption model. In practice, the two methods complement each other.

### 9.3. Do Not Confuse a Logical Proposition with Operational Mechanisms

Consider a class registration system requirement:

> "If a registration is confirmed as successful, then the valid registrant count does not exceed capacity."

We can write:

\[
\text{ConfirmedSuccess}\Rightarrow(B\le C).
\]

The contrapositive is:

\[
B>C\Rightarrow\neg\text{ConfirmedSuccess}.
\]

This is a logical relation of **the specification** at an observed state; it does not automatically create database locks or transactions. To protect the requirement when multiple processes update concurrently, the design must include proper concurrency controls and define clearly what counts as a committed state.

Arguing that "each individual request checked \(B<C\), so every interleaving is safe" is an unsupported inference step. One must prove that an atomic update or other coordination mechanisms actually maintain the invariant under concurrency.

## 10. Proving Impossibility and System Limits

Proof by contradiction is especially helpful when showing that **a set of assumptions cannot all be true simultaneously**.

### 10.1. Capacity Constraint Example

Suppose a program wants to store **every \((n+1)\)-bit binary string** as **an \(n\)-bit binary string** losslessly so that every input string decodes back accurately.

The number of input strings is \(2^{n+1}\), whereas the number of output strings is only \(2^n\). Since \(2^{n+1}>2^n\), by the **pigeonhole principle**, there cannot be a one-to-one mapping from all inputs to all outputs.

Proof by contradiction: suppose such an encoding exists. Accurately decoding every string requires that two different inputs never share the same output code (if they collided, the decoder could not know which string to return). Yet there are fewer output codes than inputs, so at least two inputs must share one code, contradicting injectivity.

Thus one cannot **always** losslessly compress **every** string of length \(n+1\) down to a fixed \(n\) bits. This **does not deny** that compression algorithms shrink sizes very effectively on structured or non-uniform probability data sources; it refutes only an impossible universal claim.

### 10.2. Example of Three Contradictory Requirements

An offline learning app is required to satisfy:

1. While completely disconnected, every registration action must return **"confirmed by central server"** immediately.
2. It may report "confirmed by central server" only if the server has actually recorded it.
3. While disconnected, the device has no way to transmit information to the central server.

If the action is not yet known to the server, these three requirements cannot hold simultaneously. One can argue by contradiction: assume all three hold during a new offline action. By (1), confirmation must be returned; by (2), the server recorded it; yet by (3), in this situation the server cannot receive information about the new action. Contradiction with the state assumption.

The solution is not finding a "smarter" library, but **redefining the business states**, for example distinguishing "saved locally, pending sync" from "confirmed by server".

Here the limit is proven **under the stated assumptions**; one cannot generalize from this to conclude that offline-capable systems cannot work at all.

## 11. Common Reasoning Fallacies

| Fallacy | Example | Why Is It Wrong? | How to Fix |
| --- | --- | --- | --- |
| **Affirming the consequent** | "If divisible by 6 then divisible by 3; 9 is divisible by 3, so divisible by 6." | Used \(Q\Rightarrow P\) when only \(P\Rightarrow Q\) holds. | Check implication direction. |
| **Denying the antecedent** | "If n is divisible by 6 then n is divisible by 3; n is not divisible by 6, so not divisible by 3." | \(\neg P\) does not entail \(\neg Q\). | Use only the contrapositive \(\neg Q\Rightarrow\neg P\). |
| **Wrong compound negation** | Negating "A and B" as "not A and not B". | Must be \(\neg A\lor\neg B\). | Apply De Morgan's laws. |
| **Taking a few examples as proof for all cases** | "Tested 10 lists and all passed, so the algorithm always works." | The data domain may still have untested cases. | Prove generally or state scope of evidence. |
| **Using the conclusion inside a reasoning step** | "Since Q is true, P leads to Q." | No independent justification deriving Q from P. | Check which hypothesis each step relies on. |
| **Missing domain specification** | "If n² is even then n is even", without stating n is an integer. | Even/odd concepts must be tied to integers. | Explicitly state objects and preconditions. |
| **Contradiction proof without an actual contradiction** | "Assume the opposite, got an unexpected result so false." | Unexpected is not necessarily a logical impossibility. | Show \(R\land\neg R\) or a clash with a definition/theorem. |
| **Conflating output correctness with termination** | "If the function returns a result it's right, so it always finishes." | It could fall into an infinite loop. | Prove a progress measure separately. |
| **Ignoring system assumptions** | "Incrementing a non-negative variable means it can never go negative on any machine." | Integer overflow, race conditions, I/O errors can occur. | Document data type, execution, and concurrency models. |

### 11.1. Vacuously True Propositions

In classical propositional logic, \(P\Rightarrow Q\) is true when \(P\) is false. This is sometimes called **vacuous truth**.

For example, the statement "every integer that is both even and odd is divisible by 7" is true as an implication, because no integer is both even and odd. It **does not** prove such an integer exists.

When reviewing software specifications, avoid treating "no input ever satisfies the condition" as evidence that a feature works usefully. Proving correctness under a precondition and confirming that the precondition **can actually be satisfied in practice** are two separate tasks.

### 11.2. Distinguishing Mathematical Correctness from Implementation Deviations

Algebraic steps usually assume unbounded integers. In computers, fixed-width integers can overflow; floating-point arithmetic rounds; in-memory data can be mutated concurrently.

If you prove "\(a+b\ge a\) for \(b\ge0\)" over **mathematical integers**, that conclusion transfers directly to a program only if addition does not overflow or the value domain is modeled properly. A valid proof about a **wrong model** can still yield buggy software.

## 12. Process for Choosing and Writing a Proof

When facing a problem, follow these steps:

**Step 1 — Normalize the problem:** Identify variable domains, hypotheses, conclusion, and quantifiers. If the problem says "only if", "if and only if", or "unless", translate carefully into logical expressions.

**Step 2 — Try the direct path:** Assume \(P\), expand definitions, and see if \(Q\) follows through a finite chain of steps.

**Step 3 — If stuck, write the full contrapositive:** Write \(\neg Q\Rightarrow\neg P\). Negate AND/OR and quantifiers accurately. If assuming \(\neg Q\) is easier to manipulate, prove the contrapositive.

**Step 4 — If suitable, use contradiction:** Assume \(\neg S\), or \(P\land\neg Q\) when proving \(P\Rightarrow Q\). Identify the expected contradiction ahead of time: parity/divisibility, counting bounds, invariant, or mutually exclusive conditions.

**Step 5 — Check each step:** Every deduction must have a reason. Do not smuggle in unstated assumptions or cite what is being proven.

**Step 6 — Cross-check reality:** If the conclusion applies to a program, check whether assumptions on sortedness, arithmetic, memory, concurrency, and error handling hold in the system.

**Step 7 — Separate required results:** Proving **existence of a solution**, **correctness of the solution**, and **algorithmic complexity** are three distinct tasks. Each may need a separate proof.

A concise presentation template:

~~~text
Proposition:
  For all [objects in domain D], if P then Q.

Method:
  Direct / contrapositive / contradiction.

Assumptions used:
  ...

Steps:
  1. ...
  2. ...
  3. ...

Decisive point:
  Which Q / NOT P / contradiction was derived?

Conclusion:
  The original proposition holds under the stated assumptions.
~~~

## 13. Worked Exercises

### Exercise 1 — Direct: Multiples of 10

**Problem:** Prove that for every integer \(n\), if \(10\mid n\) then \(5\mid n\).

**Solution:** Assume \(n=10k\) with \(k\in\mathbb Z\). Then \(n=5(2k)\), where \(2k\in\mathbb Z\). Hence \(5\mid n\). This is a direct proof.

### Exercise 2 — Contrapositive: Odd Squares

**Problem:** Prove: if \(n^2\) is odd then \(n\) is odd, for \(n\in\mathbb Z\).

**Solution:** The contrapositive is "if \(n\) is even then \(n^2\) is even". Assume \(n=2k\), yielding \(n^2=2(2k^2)\), so \(n^2\) is even. Since the contrapositive holds, the original proposition holds.

### Exercise 3 — Distinguishing the Converse

**Problem:** "If \(n\) is divisible by 8 then \(n\) is even" is true. Is the converse true? What is the contrapositive?

**Solution:** The converse "if \(n\) is even then \(n\) is divisible by 8" is **false**: \(n=2\) is a counterexample. The contrapositive is "if \(n\) is odd then \(n\) is not divisible by 8", and the contrapositive is **true**.

### Exercise 4 — Negating Quantifiers

**Problem:** Negate the statement "every element in the list is non-negative".

**Solution:** Write the original proposition as:

\[
\forall i\in\{0,\ldots,n-1\}: a[i]\ge0.
\]

Its negation is:

\[
\exists i\in\{0,\ldots,n-1\}: a[i]<0.
\]

This means **there exists at least one negative element**. The negation is not "every element is negative". For an empty list, "every element is non-negative" is vacuously true and its negation "there exists a negative element" is false.

### Exercise 5 — Contradiction: Smallest Number with a Property

**Problem:** Prove there does not exist a smallest positive integer.

**Solution and remark:** The prompt is **false**: the smallest positive integer is 1. This is a trap to remind us never to "prove" a false statement merely by formal manipulation. First verify the domain and try counterexamples for universal claims.

If the prompt is changed to "there does not exist a **greatest integer**", we can prove it by contradiction: assume there exists a greatest integer \(M\). Yet \(M+1\) is an integer and \(M+1>M\), contradicting maximality. Thus no greatest integer exists.

### Exercise 6 — Direct Proof of a Program Invariant

**Problem:** Given a sequence of non-negative integers \(a_0,\ldots,a_{n-1}\). Prove that in a loop accumulating elements into `total`, the value of `total` does not decrease, assuming mathematical integer addition without overflow.

**Solution:** Initially `total = 0`. In each iteration, the new value is:

\[
total_{\text{new}}=total_{\text{old}}+a_i.
\]

Since \(a_i\ge0\), it follows that \(total_{\text{new}}\ge total_{\text{old}}\). Thus the value does not decrease across every step. If using fixed-width integer types, one must add a no-overflow condition or choose an appropriate numeric type/check mechanism.

### Exercise 7 — Contrapositive of a Security Requirement

**Problem:** "If a resource is displayed to the user, then the user has been granted view permission for that resource." Write the contrapositive and point out what **may not** be inferred.

**Solution:** Contrapositive: "If the user has **not** been granted view permission for the resource, then that resource **is not displayed** to the user." One may not infer "if granted permission, then the resource is definitely displayed", because that is the converse and also depends on other conditions.

### Exercise 8 — Contradiction via Counting Principle

**Problem:** There are 13 students and only 12 birth months. Prove at least two students share the same birth month.

**Solution:** Assume the contrary, that no two people share the same birth month. Then the 13 people must correspond to 13 **distinct** birth months, yet there are only 12 months. Contradiction with the number of available groups. Hence there exist at least two students sharing a birth month. This is a proof by contradiction application of the pigeonhole principle.

### Exercise 9 — Spot the Flaw in a Proof

**Problem:** Someone writes: "If \(ab\) is odd then \(a\) is odd. Assume \(a\) is odd, deduce \(ab\) is odd. Q.E.D." Where is the error?

**Solution:** The writer proved the wrong direction: "\(a\) odd \(\Rightarrow ab\) odd" is even **false**, e.g., \(a=3, b=2\). The appropriate approach is the contrapositive of the original proposition: "if \(a\) is even then \(ab\) is even", which holds because \(a=2k\Rightarrow ab=2(kb)\). Thus if \(ab\) is odd, \(a\) is odd.

## 14. Connecting Logical Thinking to Computer Science Practice

| Concept | Application in the Field | Question to Ask Yourself |
| --- | --- | --- |
| Implication \(P\Rightarrow Q\) | Function contracts, authorization rules, postconditions | Has the premise truly been guaranteed? |
| Contrapositive \(\neg Q\Rightarrow\neg P\) | Checking rejection conditions, arithmetic proofs | Is negating the conclusion easier to analyze? |
| Contradiction | Impossibility proofs, compression bounds, requirement conflicts | What **specific** contradiction does assuming the opposite lead to? |
| Counterexample | Debugging, refuting universal requirements | Is there any valid input making the conclusion false? |
| Induction and invariants | Recursion, loops, tree/graph algorithms | Does the base case hold and does the step preserve the property? |
| Preconditions and postconditions | API design, data processing, specifications | Which conditions are assumptions and which are guarantees? |
| System model | Machine arithmetic, memory, transactions, networks | Does the paper proof still hold under execution mechanisms? |

All three proof methods cultivate one core habit: **separating what is assumed from what must be deduced, and verifying the reason at each step**. Direct proof goes from hypotheses to conclusion; proof by contrapositive switches to an equivalent implication; proof by contradiction shows that negating what is to be proven leads to an impossibility. Combining these methods with computational thinking, data structures, complexity, and understanding of execution systems enables us to explain **why** an algorithm or software rule is correct under specified conditions, rather than relying only on the fact that the program happened to produce a few right outputs.
