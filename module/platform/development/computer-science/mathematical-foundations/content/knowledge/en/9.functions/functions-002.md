# Total functions and partial functions

In mathematics and computer science, a function describes how outputs are assigned to inputs. When modeling a computation or an operation in a program, it is necessary to determine clearly which inputs are accepted, which set the outputs belong to, and which cases do not produce a value. From this arise two important concepts: **total functions** and **partial functions**.

A total function has a defined output for every element in its declared domain. A partial function is defined only on part of the input set; for the remaining elements, the value of the function is undefined. Distinguishing the two kinds of functions helps specify operations accurately, check input conditions, and reason about program correctness.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, where learners use mathematical notation and structures to model data, relations, and algorithms. We will view a function as a special relation, define the conditions for being total and partial, and then relate them to computations and programs.

## 1. A function as a relation with uniqueness

Given two sets \(A\) and \(B\), a function from \(A\) to \(B\), denoted:

\[
f:A\to B
\]

is a rule that assigns to each element \(a\in A\) exactly one element \(b\in B\). We write \(b=f(a)\).

There are two independent requirements:

1. **Existence of output:** for each \(a\in A\), there must be at least one \(b\in B\) such that \(f(a)=b\).
2. **Unique output:** for each \(a\in A\), two different outputs cannot both be assigned to \(a\).

A function can be represented by a set of ordered pairs:

\[
G_f=\{(a,f(a))\mid a\in A\}\subseteq A\times B
\]

The set \(G_f\) is called the graph of the function. In this context, the "graph of a function" is the set of input-output pairs, not necessarily a curve drawn on a coordinate plane.

Viewed as a relation, a set \(G\subseteq A\times B\) is the graph of a total function from \(A\) to \(B\) when:

- Each element \(a\in A\) appears in the first position of at least one pair.
- If \((a,b_1)\in G\) and \((a,b_2)\in G\), then \(b_1=b_2\).

The first condition ensures every input has a result; the second condition ensures the result is unambiguous.

For example, with \(A=\{1,2,3\}\), \(B=\{a,b,c\}\), the set:

\[
G=\{(1,a),(2,b),(3,b)\}
\]

is the graph of a total function from \(A\) to \(B\). Having both inputs 2 and 3 give output \(b\) is still valid; a function requires each input to have exactly one output, not that the outputs must be distinct.

Conversely:

\[
G'=\{(1,a),(1,b),(2,c)\}
\]

is not the graph of a function because input 1 has two different outputs and input 3 has no output.

## 2. Total functions

A function \(f:A\to B\) is **total** (total function) when it is defined for every element of \(A\). In other words, the domain of the function equals the entire source set:

\[
\operatorname{dom}(f)=A
\]

Each input in \(A\) has exactly one output value in \(B\).

For example, the function:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=2n+1
\]

is total because for every integer \(n\), the expression \(2n+1\) is defined and is an integer.

Another example:

\[
g:\mathbb{R}\to\mathbb{R},\qquad g(x)=x^2
\]

is also total. Every real number has a square that is a real number.

### 2.1. Source set and target set must be clearly declared

The notation \(f:A\to B\) does not just give a computation formula. It also asserts that every element of \(A\) is accepted as an input and every returned value belongs to \(B\).

For instance:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=n^2
\]

is total. If we change the target set to the set of negative integers:

\[
f:\mathbb{Z}\to\mathbb{Z}_{<0},\qquad f(n)=n^2
\]

then this declaration does not define a function from \(\mathbb{Z}\) to \(\mathbb{Z}_{<0}\), because a square does not belong to the set of negative integers.

Therefore, when checking a total function, one must verify both:

- Is the formula defined for every input in \(A\)?
- Does the resulting value always belong to the target set \(B\)?

A formula may be computable yet fail to be a function from the declared source set to the declared target set if its result falls outside the target set.

### 2.2. Being total does not mean covering the entire target set

A total function requires every input to have an output. It does not require every element of the target set to be reached.

With:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=n^2
\]

the function is defined for every integer, yet has no negative outputs. The image of the function is:

\[
\operatorname{Im}(f)=\{0,1,4,9,16,\ldots\}
\]

This is only a subset of \(\mathbb{Z}\). A total function may not be surjective; totality and surjectivity are two different properties.

One must also distinguish totality from injectivity. The function \(f(n)=n^2\) on \(\mathbb{Z}\) is not injective because \(f(2)=f(-2)=4\), yet it is still a total function.

## 3. Partial functions

A **partial function** from \(A\) to \(B\) is defined only on a subset \(D\subseteq A\). We often denote it by:

\[
f:A\rightharpoonup B
\]

The set \(D\) is called the domain of definition of the partial function and is denoted by \(D_f\). Specifically:

\[
D_f=\{a\in A\mid \exists b\in B,\ (a,b)\in G_f\}\subseteq A
\]

For every \(a\in D_f\), the function assigns exactly one value \(f(a)\in B\). For \(a\in A\setminus D_f\), the value \(f(a)\) is undefined.

The graph of a partial function is still a set of pairs:

\[
G_f=\{(a,b)\in A\times B\mid b=f(a)\text{ is defined}\}
\]

The uniqueness condition must still be preserved: one input cannot have two different outputs. The difference from a total function is that there can be inputs in \(A\) that do not appear in any pair of the graph.

For example, consider the rule:

\[
f:\mathbb{R}\rightharpoonup\mathbb{R},\qquad f(x)=\frac{1}{x}
\]

This rule is undefined at \(x=0\), so its domain of definition is:

\[
D_f=\mathbb{R}\setminus\{0\}
\]

For every \(x\ne0\), there is exactly one value \(1/x\). Hence this is a partial function from \(\mathbb{R}\) to \(\mathbb{R}\).

If we declare the source set from the outset as \(\mathbb{R}\setminus\{0\}\), we can write:

\[
f:\mathbb{R}\setminus\{0\}\to\mathbb{R},\qquad f(x)=\frac{1}{x}
\]

Then the same computation rule becomes a total function on the narrowed source domain. Whether a function is total or partial depends on the declared source set, not only on the form of the formula.

### 3.1. Square root example

The rule for taking the real square root in the real numbers:

\[
s:\mathbb{R}\rightharpoonup\mathbb{R},\qquad s(x)=\sqrt{x}
\]

is defined only for \(x\ge0\). Therefore:

\[
D_s=[0,+\infty)
\]

If we choose the source set as \([0,+\infty)\) and the target set also as \([0,+\infty)\), we can write:

\[
s:[0,+\infty)\to[0,+\infty)
\]

and \(s(x)=\sqrt{x}\) is a total function under the new declaration.

The same computation rule can be described as a partial function on a wider source set or as a total function on a suitably restricted source set.

### 3.2. Integer division example

Given two integer inputs \(a,b\), the rule:

\[
q(a,b)=\frac{a}{b}
\]

is undefined in ordinary arithmetic when \(b=0\). If we want to model division, we can choose the domain:

\[
D_q=\{(a,b)\in\mathbb{Z}\times\mathbb{Z}\mid b\ne0\}
\]

If the target set is \(\mathbb{Q}\), the division:

\[
q:D_q\to\mathbb{Q},\qquad q(a,b)=\frac{a}{b}
\]

is total on \(D_q\). If the source set is taken to be all of \(\mathbb{Z}\times\mathbb{Z}\), the rule of dividing by 0 produces a partial function.

This example shows the need to clearly separate the source set of an operation from the condition under which the formula makes sense.

## 4. Comparing total functions and partial functions

| Criterion | Total function \(f:A\to B\) | Partial function \(f:A\rightharpoonup B\) |
|---|---|---|
| Domain | Equals all of \(A\) | Is a subset \(D_f\subseteq A\) |
| Output for each element in the domain | Has exactly one output | Has exactly one output |
| Inputs outside the domain | None, because the domain equals \(A\) | The function is undefined there |
| Relation graph | Each \(a\in A\) appears exactly once in the first position | Each \(a\in D_f\) appears exactly once; elements outside \(D_f\) do not appear |
| Example | \(f(n)=2n+1\) on \(\mathbb{Z}\) | \(g(x)=1/x\) on \(\mathbb{R}\) |

Important commonality: both have uniqueness of output. A relation that allows the same input to be associated with multiple different outputs is not a function, though it may be called a binary relation.

## 5. Domain, codomain, and image of a function

These three concepts need to be distinguished:

- **Source set** \(A\): the input set declared in the function's type.
- **Target set** \(B\): the set to which every output value must belong.
- **Image** \(\operatorname{Im}(f)\): the set of values actually produced by the function.

For a total function \(f:A\to B\):

\[
\operatorname{Im}(f)=\{f(a)\mid a\in A\}\subseteq B
\]

For a partial function with domain \(D_f\subseteq A\):

\[
\operatorname{Im}(f)=\{f(a)\mid a\in D_f\}\subseteq B
\]

For example, the total function \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(n)=2n\) has as its image the set of even integers. The target set is all of \(\mathbb{Z}\), but the image does not include odd integers.

For the partial function \(g:\mathbb{R}\rightharpoonup\mathbb{R}\), \(g(x)=1/x\), the domain is \(\mathbb{R}\setminus\{0\}\). The image of the function is also \(\mathbb{R}\setminus\{0\}\), because every nonzero real number can be written as \(1/x\) for some \(x\ne0\).

One should not use the term "range" without specifying whether one is referring to the target set (codomain) or the image, as these two sets can be different.

## 6. Checking whether a relation is a function

Given \(R\subseteq A\times B\), to determine whether \(R\) is the graph of a total function from \(A\) to \(B\), one must check:

\[
\forall a\in A,\ \exists!b\in B:\ (a,b)\in R
\]

The notation \(\exists!b\) means there exists a unique \(b\) satisfying the condition.

For \(R\) to be the graph of a partial function from \(A\) to \(B\), one must check:

\[
\forall a\in A,\quad
\text{there is at most one }b\in B\text{ such that }(a,b)\in R
\]

The actual domain of definition is the set of \(a\in A\) that have at least one pair in \(R\).

For example, let:

\[
A=\{1,2,3\},\qquad B=\{a,b,c\}
\]

and:

\[
R=\{(1,a),(2,b)\}
\]

This is the graph of a partial function with domain \(\{1,2\}\). It is not a total function from \(A\) to \(B\), because input 3 does not yet have an output.

If we add \((3,c)\), we obtain a total function. If instead we use:

\[
R'=\{(1,a),(1,b),(2,c)\}
\]

then \(R'\) is not the graph of a partial function, because input 1 has two different outputs.

The verification procedure should separate two questions: whether there is an output, and whether there is more than one output. A total function must satisfy both for every input; a partial function only requires uniqueness for inputs in its domain of definition.

## 7. Turning a partial function into a total function

There are two common approaches, depending on the modeling goal.

### 7.1. Narrowing the source set

If a rule only makes sense on a subset \(D\subseteq A\), we can declare the function with source set \(D\) itself:

\[
f:D\to B
\]

If the rule is defined at every element of \(D\), it is a total function on the narrowed domain.

For example, \(f(x)=1/x\) is a total function:

\[
f:\mathbb{R}\setminus\{0\}\to\mathbb{R}
\]

This approach is appropriate when invalid inputs lie outside the scope permitted by the application.

### 7.2. Expanding the target set to represent the no-result case

In programming, sometimes we want an operation to always return a value, even when the computation yields no result. The target set can be expanded with a type that represents the missing-result case.

For example, instead of describing a partial lookup:

\[
lookup:Key\rightharpoonup Value
\]

we can define a total function:

\[
lookupOption:Key\to Option(Value)
\]

Where:

- \(Some(v)\) represents finding value \(v\).
- \(None\) represents having no result.

Illustration:

~~~text
function lookup(key):
    if key exists:
        return Some(value)
    else:
        return None
~~~

With this design, every key receives a result of type Option, where that result can be Some or None. Not finding an item is represented as an explicit value rather than leaving the function undefined.

The same approach appears with Optional, Maybe, Option types, Result outcome types, or data types representing success and failure. A function returning Result<Value, Error> can still be a total function if every input produces exactly one Result value, even when that value describes an error.

One must distinguish a partial mathematical function from a program function that may throw an exception or fail to terminate. Exceptions, errors, and non-termination are execution behaviors; to model them accurately, one needs to specify the result type and the semantics of the program.

## 8. Domain restriction and function extension

Given a function \(f:A\to B\) and a subset \(C\subseteq A\), the **restriction** of \(f\) to \(C\), denoted \(f|_C\), is the function that keeps only inputs belonging to \(C\):

\[
f|_C:C\to B,\qquad f|_C(x)=f(x)
\]

If \(f\) is a total function on \(A\), then \(f|_C\) is a total function on \(C\). If \(f\) is a partial function on \(A\) with domain \(D_f\), then the domain of the restriction is \(C\cap D_f\).

For example, the function \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(n)=n^2\) can be restricted to the set of positive integers:

\[
f|_{\mathbb{Z}_{>0}}:\mathbb{Z}_{>0}\to\mathbb{Z}_{\ge0}
\]

A function \(g:C\to B\) is called an extension of \(f:D\to B\) when \(D\subseteq C\) and \(g(x)=f(x)\) for all \(x\in D\). An extended function must preserve the values on the old domain; new values may only be added for inputs outside the old domain.

For example, the rule \(1/x\) on \(\mathbb{R}\setminus\{0\}\) cannot be extended into a function \(\mathbb{R}\to\mathbb{R}\) simply by choosing an arbitrary value at 0 while still preserving the usual meaning of multiplicative inversion. If a total function is needed, one must change the model or the target set, such as using a result type that represents the undefined case.

## 9. Composition of partial functions

For two total functions:

\[
f:A\to B,\qquad g:B\to C
\]

the composition \(g\circ f:A\to C\) is defined by:

\[
(g\circ f)(x)=g(f(x))
\]

Because \(f\) always returns an element of \(B\), and \(g\) is defined on all of \(B\), the composition is also total on \(A\).

For partial functions, one must additionally check the domains. Suppose:

\[
f:A\rightharpoonup B,\qquad
g:B\rightharpoonup C
\]

have domains \(D_f\subseteq A\) and \(D_g\subseteq B\). The composition is defined only at those \(x\) where:

1. \(f(x)\) is defined, i.e. \(x\in D_f\).
2. The value \(f(x)\) belongs to the domain of \(g\), i.e. \(f(x)\in D_g\).

Therefore:

\[
D_{g\circ f}=
\{x\in D_f\mid f(x)\in D_g\}
\]

For example, set:

\[
f:\mathbb{R}\to\mathbb{R},\quad f(x)=x-2
\]

and:

\[
g:\mathbb{R}\rightharpoonup\mathbb{R},\quad g(y)=\frac{1}{y}
\]

Function \(f\) is total on \(\mathbb{R}\), while \(g\) is undefined at 0. Therefore:

\[
(g\circ f)(x)=\frac{1}{x-2}
\]

is defined only when \(x\ne2\). The domain of the composition is \(\mathbb{R}\setminus\{2\}\).

A common mistake is checking only whether \(f(x)\) is defined while forgetting to check whether that output lies in the domain of \(g\).

## 10. Total and partial functions in programs

A program function can be viewed as a mathematical model, but one must distinguish the input contract, the result, and the execution behavior.

### 10.1. Computations with input conditions

Consider the function computing the average:

\[
avg(S)=\frac{\sum_{x\in S}x}{|S|}
\]

If \(S\) is a finite set of real numbers, the formula is undefined when \(S=\varnothing\) because the denominator is 0. It can be modeled in two ways:

- Allow only nonempty finite sets as inputs. Then the average function is total on the restricted input domain.
- Allow all finite sets, but define a partial function whose domain is nonempty sets.

In a program, another option is to return None when the set is empty. Then the operation can be modeled as a total function returning an optional type.

### 10.2. Array element lookup

An operation accessing an array element by index usually has the condition:

\[
0\le i<n
\]

if the array has \(n\) elements and indexing starts from 0. If we model the element read operation as:

\[
read:Array\times\mathbb{Z}\rightharpoonup Element
\]

then the partial function is defined only on valid array-index pairs.

An API can replace this with an explicit result:

~~~text
read(array, index) -> Option<Element>
~~~

Then every input pair receives an Option value: Some(element) if the index is valid, None if the index is invalid.

### 10.3. Termination and partial functions in computability theory

In computability theory, a program can be viewed as computing a partial function if it returns a value on some inputs and does not return a value on other inputs. The case of not returning may be due to the program failing to terminate.

This differs from a partial function in an abstract mathematical model, where one simply specifies the set of inputs for which the function has a value. When designing software, one must clearly describe whether out-of-domain inputs are rejected, produce an error, return a missing-value indicator, or may fail to terminate. These behaviors should not be lumped together into a vague concept.

## 11. Obligations when specifying and proving a function

When determining whether a rule is a function from \(A\) to \(B\), one can separate the following obligations:

**Obligation 1 — Output belongs to the target set.** For every valid input, the returned value must belong to \(B\).

**Obligation 2 — Uniqueness.** For the same input, there cannot be two different outputs.

**Obligation 3 — Totality (if required).** For every \(a\in A\), an output must exist. If this can only be proved on \(D\subseteq A\), we have a partial function on \(A\), or a total function when choosing \(D\) as the source set.

**Obligation 4 — Clear domain of definition.** If the function is partial, the exact condition for \(f(a)\) to make sense must be stated.

For example, with the rule \(f(x)=\sqrt{x}\):

- If the source set is \(\mathbb{R}\), one must indicate the domain is \(x\ge0\); the rule is partial on \(\mathbb{R}\).
- If the source set is \([0,+\infty)\) and the target set is \([0,+\infty)\), the rule is a total function.
- If the target set is declared as \(\mathbb{Z}\) while the input is any non-negative real number, the result does not always belong to the target set; that declaration is invalid.

Separating the obligations helps detect specification errors before implementation.

## 12. Common misconceptions

1. **Confusing total with surjective:** totality says every input has a result; surjectivity says every element of the target set is reached.
2. **Confusing total with injective:** outputs of different inputs can coincide while the function remains total.
3. **Looking only at the formula and forgetting the source set:** \(1/x\) is partial on \(\mathbb{R}\), but total on \(\mathbb{R}\setminus\{0\}\).
4. **Forgetting the target set:** a formula may be defined for every input yet return values outside the declared target set.
5. **Assuming a partial function can have multiple outputs:** a partial function must still satisfy uniqueness at every input in its domain of definition.
6. **Confusing target set with image:** the image consists only of values actually produced, which can be smaller than the target set.
7. **Treating program errors and undefined values as the same:** exceptions, error results, non-termination, and an undefined mathematical domain need to be modeled separately.
8. **Composing without checking domains:** the output of the first function must belong to the domain of definition of the second function.
9. **Not stating input conditions clearly:** API users do not know when an operation is valid and which cases they must handle.

## 13. Workflow for modeling a computation as a function

When designing or analyzing a computation, follow this sequence:

1. **Determine the source set:** which domain can inputs belong to?
2. **Determine the target set:** which type or set must results belong to?
3. **Write the mapping rule:** which input is assigned to which output?
4. **Check uniqueness:** can one input produce two different valid results?
5. **Check totality:** does every input in the source set produce a result?
6. **If partial, describe the domain of definition:** write the input condition that makes the computation meaningful.
7. **Distinguish target set and image:** determine which values can actually be produced.
8. **Determine how out-of-domain cases are represented:** reject the input, return an optional value, report an error, or another behavior.
9. **For composition, check the domain of each step:** the output of the previous step must lie in the domain of definition of the next step.

## Conclusion

A total function from \(A\) to \(B\) assigns exactly one output in \(B\) to every element of \(A\). A partial function still guarantees uniqueness, but is defined only on a subset of \(A\). Therefore, totality depends on the declared source set and the definedness condition of the rule, not only on the computation expression.

In computer science, distinguishing the two kinds of functions helps describe division, square roots, array lookup, APIs, and computations with input preconditions. When specifying a function, one must clearly state the source set, target set, domain of definition, and image; when composing partial functions, one must check the domain of each step. These practices establish a foundation for building programs with clear input-output contracts and sound reasoning about their behavior.
