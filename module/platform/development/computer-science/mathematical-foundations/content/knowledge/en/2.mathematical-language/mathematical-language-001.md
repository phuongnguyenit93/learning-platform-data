# Variables, constants, parameters, and domains

In computer science, we often describe a general object before knowing its specific value: an arbitrary integer, the length of a sequence, the number of vertices of a graph, or the input size of an algorithm. Mathematical language uses **variables**, **constants**, **parameters**, and **domains** to express those situations precisely.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds the mathematical foundation for logic, sets, relations, functions, proofs, induction, and discrete mathematics. Mastering how to use these symbols helps us state propositions with the right scope, define functions clearly, reason about correctness, and model input size when analyzing algorithms.

## 1. Variables: symbols representing a value

A **variable** is a symbol representing a value that can be chosen from a defined set. The letters \(x,y,z,n,i\) are often used as variable names, but the letter itself does not determine its nature. What matters is what value the variable represents and which values it is allowed to take.

For example, the statement “\(n\) is a non-negative integer” can be written:

\[
n \in \mathbb{N}_0 = \{0,1,2,3,\ldots\}.
\]

Here, \(n\) is the variable and \(\mathbb{N}_0\) is the domain specified for that variable. If the domain is not stated, the reader may not know whether \(n\) is allowed to be a natural number, an integer, a real number, or an element of another set.

A variable can represent:

- **An unknown value** in a problem, such as finding \(x\) such that \(x+5=12\).
- **An arbitrary value** in a general statement, such as for every integer \(n\), \(n(n+1)\) is even.
- **A value that varies with the input** of a function or algorithm, such as \(n\) being the number of elements of an array.

A variable should not be equated with a memory cell in a program. In mathematics, a variable is a symbol whose meaning is given by its definition and the scope under consideration. In a program, a variable is often tied to a state that can be updated at runtime. The two uses are related, but the mathematical context determines the meaning of a symbol in an expression or proof.

### Example: a variable in a proposition

Consider the predicate:

\[
P(n): n \bmod 2 = 0, \qquad n \in \mathbb{Z}.
\]

Here, \(P(n)\) expresses the property “\(n\) is even”. For \(n=8\), the proposition \(P(8)\) is true; for \(n=5\), the proposition \(P(5)\) is false. When no specific value has been assigned and \(n\) has not been quantified, \(P(n)\) is only a predicate containing a variable, not yet a proposition with a definite truth value.

## 2. Constants: fixed values within the scope under consideration

A **constant** is a symbol representing a value kept fixed within the scope of discussion. For example:

- \(0\), \(1\), \(2\) are fixed numerical values.
- \(\pi\) is the mathematical constant representing the ratio between the circumference and the diameter of a Euclidean circle.
- In a specific model, \(|V|=5\) may be used to indicate a fixed value.

Consider the formula for the area of a circle:

\[
A(r)=\pi r^2, \qquad r \geq 0.
\]

In this formula, \(r\) is the input variable, \(A(r)\) is the corresponding area, and \(\pi\) is a constant. When \(r\) changes, the area changes accordingly, whereas the value of \(\pi\) does not change.

The constancy of a constant is always understood relative to a scope. A symbol may be fixed in one problem but chosen differently when moving to another model. For instance, the number of vertices \(|V|\) of a specific graph is fixed when we analyze that graph; when considering a family of graphs of different sizes, the number of vertices may become a variable or a parameter.

## 3. Parameters: values fixed when analyzing a single case

A **parameter** is a value kept fixed during a single analysis, but which may take different values when moving to another case or model. Parameters allow an entire family of problems to be described by a common expression.

Consider the family of functions:

\[
f_a(x)=ax+1.
\]

If we are studying how the output changes with respect to \(x\), we treat \(x\) as a variable and \(a\) as a parameter. When fixing \(a=2\), we have the function \(f_2(x)=2x+1\). When choosing \(a=5\), we have the function \(f_5(x)=5x+1\). Each value of \(a\) determines one function in the same family of functions.

Another example appears when describing algorithms. Suppose an algorithm processes a graph with \(n\) vertices and \(m\) edges. When analyzing a specific graph, \(n\) and \(m\) are fixed input values. When analyzing complexity across many graphs, they are treated as input-size variables. The terminology depends on the question being asked.

### Distinguishing variables and parameters

Variables and parameters are not two formally distinct kinds of symbols. The same symbol can be called a variable or a parameter depending on its role in the argument.

| Criterion | Variable | Parameter |
|---|---|---|
| Common role | Represents a value being studied or varying within an expression | Selects one case from a family of expressions or models |
| In \(f_a(x)=ax+1\) | \(x\) varies when examining the input | \(a\) is fixed when examining a specific function |
| Can it change in another context? | Yes | Yes |

The core distinction is **the role in the current question**. If we examine the dependence of \(f_a(x)\) on \(a\) while holding \(x\) fixed, then \(a\) is the variable being studied and \(x\) plays the role of a parameter. Therefore, one should not classify a symbol solely based on the letter used.

## 4. Domains: what values is a variable allowed to take?

The **domain of a variable** is the set of all values that the variable is allowed to take in a statement or model. A domain is usually represented by a set and written after the membership symbol \(\in\).

For example:

\[
x \in \mathbb{R}, \qquad n \in \mathbb{N}_0, \qquad v \in V.
\]

The three expressions above state respectively that \(x\) is a real number, \(n\) is a non-negative integer, and \(v\) is an element of the set \(V\). In discrete mathematics, a domain is not necessarily a set of numbers. It can be the vertex set of a graph, the set of binary strings of fixed length, a set of states, or a set of subsets.

A domain can be:

- **Finite**, for example \(B=\{0,1\}\) is the domain of a Boolean variable.
- **Infinite**, for example \(\mathbb{Z}\) is the set of integers.
- **A subset restricted by a condition**, for example \(D=\{n\in\mathbb{N}_0\mid n\leq 10\}\).

Declaring the domain eliminates unintended interpretations. For instance, the equation \(x^2=9\) has solutions \(x=-3\) and \(x=3\) if the domain is \(\mathbb{Z}\) or \(\mathbb{R}\). If the domain is \(\mathbb{N}_0\), the unique solution is \(x=3\). The equation does not change, but the solution set depends on the domain under consideration.

## 5. Domain, codomain, and image of a function

When working with functions, it is necessary to distinguish three concepts that are often confused:

1. **Domain** is the set of inputs on which the function is defined.
2. **Codomain** is the set declared as the target containing the outputs.
3. **Image** (or range) is the set of outputs actually attained from inputs in the domain.

If we write:

\[
f:D\rightarrow C, \qquad f(x)=x^2,
\]

then \(D\) is the domain and \(C\) is the codomain. The image is:

\[
f(D)=\{f(x)\mid x\in D\}\subseteq C.
\]

For example, with \(f:\mathbb{Z}\rightarrow\mathbb{N}_0\), \(f(x)=x^2\), the domain is \(\mathbb{Z}\), the codomain is \(\mathbb{N}_0\), and the image is the set of non-negative perfect squares:

\[
f(\mathbb{Z})=\{0,1,4,9,16,\ldots\}.
\]

In some texts, the phrase “value domain” (or “range”) is used to refer to the output set or the image of a function. To avoid ambiguity, this lesson uses “domain of a variable” for the valid set of values of a variable, “domain” for the inputs of a function, “codomain” for the codomain, and “image” for the outputs actually attained.

## 6. The domain of an expression can be restricted by operations

Not every expression makes sense for all real numbers. The domain must obey the conditions of the operations appearing in the expression.

| Expression over \(\mathbb{R}\) | Validity condition | Domain |
|---|---|---|
| \(\frac{1}{x-2}\) | Denominator nonzero | \(\mathbb{R}\setminus\{2\}\) |
| \(\sqrt{x}\) | Expression under the radical non-negative | \([0,+\infty)\) |
| \(\log x\) | Positive argument | \((0,+\infty)\) |
| \(\frac{\sqrt{x-1}}{x-3}\) | \(x-1\geq 0\) and \(x-3\neq 0\) | \([1,+\infty)\setminus\{3\}\) |

When combining multiple conditions, the valid domain is the intersection of the sets satisfying each condition. For the last expression in the table, the condition under the radical gives \(x\geq 1\), while the denominator excludes \(x=3\). Thus the domain is \([1,+\infty)\setminus\{3\}\).

The domain of an expression also depends on its coefficients and structure. For instance, with parameter \(a\in\mathbb{R}\):

\[
g_a(x)=\frac{1}{x-a},
\]

the domain with respect to \(x\), when \(a\) is fixed, is \(\mathbb{R}\setminus\{a\}\). Changing the parameter \(a\) changes the point excluded from the domain.

## 7. Free variables, bound variables, and quantifiers

In logic and proofs, we need to know which variables are being quantified. A variable is called **bound** when its scope is determined by a quantifier or a binding construct; a variable not yet bound in the expression under consideration is called **free**.

For example:

\[
\forall n\in\mathbb{Z},\quad n^2\geq 0.
\]

The quantifier \(\forall n\in\mathbb{Z}\) states that \(n\) ranges over all integers. The variable \(n\) is bound by this quantifier. The sentence above is a proposition with a definite truth value.

Conversely, the expression:

\[
P(n): n^2\geq 0
\]

still contains the free variable \(n\). It describes a predicate; to obtain a concrete proposition, we can assign a value to \(n\) or quantify that variable.

An example with multiple variables:

\[
\forall x\in\mathbb{Z},\ \exists y\in\mathbb{Z}: y>x.
\]

Both \(x\) and \(y\) are quantified. The order of quantifiers also matters: for each \(x\), we can choose a \(y\) greater than \(x\). When stating a theorem, it is necessary to check that all variables have been quantified or have had their domain and value specified as intended.

## 8. How to identify variables, constants, parameters, and domains in a problem

When reading or writing a mathematical expression, one can follow this sequence:

1. **Identify the object under study.** Is it a number, a set element, a function input, a data size, or another structure?
2. **List the symbols.** State clearly which symbols represent varying values, which are held fixed, and which select a case from a family of models.
3. **Declare the domains.** State the set from which each variable is allowed to take values. If a domain depends on parameters, state that condition clearly.
4. **Check operation conditions.** See whether division, radicals, logarithms, or other operations exclude any values from the domain.
5. **Check quantifiers and scope.** Ensure every variable in a proposition has been assigned, quantified, or given a clearly specified scope.
6. **Distinguish function inputs and outputs.** Record the domain, codomain, and image when analyzing properties of a function.

### Combined example: describing even numbers and the squaring function

We want to state that the square of every integer is non-negative, and then describe the squaring function on the integers:

\[
\forall n\in\mathbb{Z},\quad n^2\geq 0.
\]

In this statement, \(n\) is the variable, \(\mathbb{Z}\) is the domain, the number \(0\) is a constant, and the quantifier \(\forall\) binds \(n\). Next, define:

\[
q:\mathbb{Z}\rightarrow\mathbb{N}_0,\qquad q(n)=n^2.
\]

The domain is \(\mathbb{Z}\), the codomain is \(\mathbb{N}_0\), and the image is the set of non-negative perfect squares. The same symbol \(n\) can be used in both expressions, but each expression has its own scope; reusing a variable name does not change the definition of the function.

## 9. Common confusions

- **Omitting the variable's domain:** writing “\(n\) is even” without specifying which set \(n\) belongs to can make the scope of the statement unclear. Write, for instance, \(n\in\mathbb{Z}\).
- **Treating a parameter as always being an absolute constant:** a parameter is only held fixed during the current analysis; when considering a family of models, it can vary.
- **Assuming the codomain always equals the image:** the function \(f:\mathbb{Z}\to\mathbb{N}_0\), \(f(x)=x^2\) has all non-negative integers as its codomain, but attains only perfect squares.
- **Ignoring operation conditions:** the expression \(1/(x-2)\) is undefined at \(x=2\), even though \(2\) is a real number.
- **Failing to quantify free variables:** \(P(x)\) does not assert anything for all \(x\) without a specific value or a quantifier.
- **Classifying symbols solely by name:** the letter \(n\) is not automatically a size variable and the letter \(a\) is not automatically a parameter. Roles are determined by the question and the scope of the argument.

## 10. Self-check exercises

**Exercise 1.** Consider \(h_a(x)=x^2+a\), with \(x\in\mathbb{R}\) and \(a\in\mathbb{R}\). When studying \(h_a\) as a function of \(x\) for a chosen \(a\), which is the variable and which is the parameter?

**Exercise 2.** Find the domain over \(\mathbb{R}\) of the expression \(p(x)=\frac{\sqrt{x+2}}{x-1}\).

**Exercise 3.** For the function \(f:\mathbb{Z}\to\mathbb{N}_0\), \(f(n)=n^2\), state the domain, codomain, and image.

**Exercise 4.** In the statement \(\forall n\in\mathbb{N}_0,\ n+1>n\), which variable is quantified and what is its domain?

### Suggested answers

1. \(x\) is the variable under study; \(a\) is the parameter held fixed for each specific function. If studying variation with respect to \(a\), the roles can be reversed.
2. The condition under the radical is \(x+2\geq 0\), i.e., \(x\geq -2\); the denominator requires \(x\neq 1\). The domain is \([-2,+\infty)\setminus\{1\}\).
3. The domain is \(\mathbb{Z}\); the codomain is \(\mathbb{N}_0\); the image is \(\{0,1,4,9,16,\ldots\}\).
4. \(n\) is quantified by \(\forall\), and its domain is \(\mathbb{N}_0\). The statement asserts that every non-negative integer plus \(1\) is greater than itself.

## Conclusion

Variables make it possible to express varying or unknown values; constants represent values fixed within the scope under consideration; parameters select one case from a family of models; domains specify the valid values a variable may take. When working with functions, we must further distinguish domain, codomain, and image. Stating these elements explicitly lays the foundation for precise logical statements, rigorous definitions of functions and relations, and proofs and algorithm analysis in computer science.
