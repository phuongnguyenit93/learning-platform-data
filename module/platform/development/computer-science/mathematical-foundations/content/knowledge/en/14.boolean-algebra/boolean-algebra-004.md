# Boolean functions and truth tables

In computer science, many decisions are represented by two states: true or false, on or off, yes or no. Boolean algebra describes these states using two values \(0\) and \(1\), together with operations such as AND, OR, and NOT. A **Boolean function** takes one or more Boolean variables as input and returns a Boolean value. A **truth table** lists the output of the function for every possible input combination.

Boolean functions and truth tables are the foundation for describing conditions in programs, designing logic circuits, verifying expressions, and minimizing digital circuits. In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects propositional logic with how discrete computations are modeled and analyzed.

## 1. Boolean values and Boolean variables

A Boolean variable takes only one of two values:

- \(0\): false, off, or condition not satisfied.
- \(1\): true, on, or condition satisfied.

We commonly use letters \(A,B,C,\ldots\) to name Boolean variables. An assignment such as \(A=1\), \(B=0\) specifies the state of the variables in one evaluation of an expression.

In mathematics, \(0\) and \(1\) are the two values of the set:

\[
\mathbb B=\{0,1\}.
\]

In programs, Booleans are usually represented by a logical type or by bits. The representation may differ between programming languages and hardware, but the mathematical model still has only two values.

## 2. Definition of a Boolean function

A **Boolean function of \(n\) variables** is a mapping:

\[
f:\mathbb B^n\rightarrow\mathbb B.
\]

That is, the function takes a tuple of \(n\) Boolean values:

\[
(x_1,x_2,\ldots,x_n)
\]

and returns exactly one value \(f(x_1,\ldots,x_n)\in\mathbb B\).

For example, the two-variable AND function:

\[
f(A,B)=A\land B
\]

returns 1 only when both \(A\) and \(B\) equal 1.

The two-variable OR function:

\[
g(A,B)=A\lor B
\]

returns 1 when at least one of the two inputs equals 1.

The one-variable NOT function:

\[
h(A)=\neg A
\]

inverts the input value: 0 becomes 1 and 1 becomes 0.

An important aspect of the definition of a function is that each input tuple has exactly one output. A rule where an input sometimes yields 0 and sometimes yields 1 without a distinguishing condition does not define a Boolean function.

## 3. Truth tables

A **truth table** lists all input combinations and the corresponding outputs of a Boolean function. Each variable has two possibilities, so with \(n\) variables there are:

\[
2^n
\]

input combinations. Therefore, a complete truth table of an \(n\)-variable function has \(2^n\) data rows, not counting the header row.

### 3.1. Truth table of NOT

| \(A\) | \(\neg A\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

### 3.2. Truth table of AND, OR, and XOR

The XOR (exclusive OR) operation returns 1 when the two inputs differ.

| \(A\) | \(B\) | \(A\land B\) | \(A\lor B\) | \(A\oplus B\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

From this table, we can read directly:

- AND is true only when both inputs are true.
- OR is true when at least one input is true.
- XOR is true when the two inputs differ.

### 3.3. NAND and NOR operations

NAND is the negation of AND, and NOR is the negation of OR:

\[
A\operatorname{NAND}B=\neg(A\land B),
\]

\[
A\operatorname{NOR}B=\neg(A\lor B).
\]

| \(A\) | \(B\) | NAND | NOR |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 0 |

NAND and NOR are called universal gates because any finite Boolean function can be constructed from NAND alone or NOR alone.

## 4. How to construct a truth table for multiple variables

With \(n\) variables, all \(2^n\) input tuples must be listed. A systematic way is to view each tuple as the binary representation of a number from 0 to \(2^n-1\), in lexicographical order.

With three variables \(A,B,C\), the standard order is:

| Row | \(A\) | \(B\) | \(C\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 |
| 2 | 0 | 1 | 0 |
| 3 | 0 | 1 | 1 |
| 4 | 1 | 0 | 0 |
| 5 | 1 | 0 | 1 |
| 6 | 1 | 1 | 0 |
| 7 | 1 | 1 | 1 |

When constructing a table for an expression:

1. Write the input columns in a fixed order.
2. List all input combinations without omitting any row.
3. Create intermediate columns for subexpressions if needed.
4. Evaluate operations according to precedence or parentheses.
5. Record the final output column.
6. Recheck special rows such as all inputs equal to 0 or all equal to 1.

For example, consider:

\[
f(A,B,C)=(A\land B)\lor\neg C.
\]

We obtain the table:

| \(A\) | \(B\) | \(C\) | \(A\land B\) | \(\neg C\) | \(f\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

In each row, the \(f\) column is the OR of the two intermediate columns. For example, at \(A=1,B=1,C=0\), we have \(A\land B=1\), \(\neg C=1\), so \(f=1\).

## 5. Number of Boolean functions

With \(n\) variables, there are \(2^n\) input tuples. At each tuple, the output can be chosen independently as 0 or 1. Therefore the number of distinct Boolean functions of \(n\) variables is:

\[
2^{2^n}.
\]

Examples:

| Number of variables \(n\) | Number of input tuples | Number of Boolean functions |
|---:|---:|---:|
| 0 | 1 | 2 |
| 1 | 2 | 4 |
| 2 | 4 | 16 |
| 3 | 8 | 256 |
| 4 | 16 | 65,536 |

The count grows very rapidly. With four variables there are already 65,536 distinct functions. This is one reason truth tables are suitable for functions with few variables, whereas for functions with many variables we usually need more compact representations using expressions, diagrams, or data structures.

## 6. Common Boolean functions

### 6.1. Constant functions

The two constant functions are:

\[
f_0(x_1,\ldots,x_n)=0,\qquad
f_1(x_1,\ldots,x_n)=1.
\]

The output does not depend on the input variables.

### 6.2. Projection functions

A projection function takes one input variable as the output:

\[
f(A,B,C)=B.
\]

This function ignores variables \(A,C\).

### 6.3. XOR and parity functions

With two variables:

\[
A\oplus B=1
\]

if and only if exactly one of the two variables equals 1.

With multiple variables, repeated XOR:

\[
f(x_1,\ldots,x_n)=x_1\oplus\cdots\oplus x_n
\]

returns 1 when the number of inputs equal to 1 is odd. This function is called the odd parity function. If the number of inputs equal to 1 is even, the result equals 0.

### 6.4. Majority function

The three-variable majority function returns 1 when at least two of the three inputs equal 1:

\[
Maj(A,B,C)=1
\]

when at least two variables among \(A,B,C\) have value 1.

| \(A\) | \(B\) | \(C\) | \(Maj(A,B,C)\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 0 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 |
| 1 | 1 | 1 | 1 |

This function has the expression:

\[
Maj(A,B,C)=(A\land B)\lor(A\land C)\lor(B\land C).
\]

Each product represents a pair of inputs that are both 1. If at least two inputs are 1, then at least one of the three products is 1.

## 7. Representing Boolean functions with minterms

A **minterm** of \(n\) variables is an AND containing each variable exactly once, in unnegated or negated form. A minterm equals 1 at exactly one input tuple and 0 at all remaining tuples.

Examples with three variables:

\[
m_0=\neg A\land\neg B\land\neg C,
\]

\[
m_5=A\land\neg B\land C.
\]

The minterm index is determined by treating the corresponding input tuple as a binary number in the chosen variable order. With the order \(A,B,C\), the tuple \(101\) has index 5.

### 7.1. Sum of minterms form

For any Boolean function, we can take all rows where the output equals 1, form the corresponding minterm, and OR them together. This form is called **sum of minterms** or canonical sum of products:

\[
f=\sum m(i),
\]

where \(i\) runs over the indices of rows with output 1. The summation symbol here denotes OR, not arithmetic addition.

For the majority function in the previous section, the output equals 1 at rows \(011,101,110,111\), so:

\[
\begin{aligned}
Maj(A,B,C)={}&
(\neg A\land B\land C)\\
&\lor(A\land\neg B\land C)\\
&\lor(A\land B\land\neg C)\\
&\lor(A\land B\land C).
\end{aligned}
\]

Simplifying this expression using Boolean algebra laws yields:

\[
Maj(A,B,C)=(A\land B)\lor(A\land C)\lor(B\land C).
\]

The canonical minterm form is useful when converting directly from a truth table to a logical expression.

## 8. Representing Boolean functions with maxterms

A **maxterm** of \(n\) variables is an OR containing each variable exactly once, in unnegated or negated form. A maxterm equals 0 at exactly one input tuple and 1 at all remaining tuples.

For an input row, the maxterm is constructed so that every literal equals 0 at that row:

- If a variable has value 0 in the row, use the variable in unnegated form.
- If a variable has value 1 in the row, use the variable in negated form.

For example, the row \(A=0,B=1,C=0\) gives the maxterm:

\[
M_2=A\lor\neg B\lor C.
\]

### 8.1. Product of maxterms form

Take all rows where the function equals 0, form the corresponding maxterms, and AND them together. This form is called **product of maxterms** or canonical product of sums:

\[
f=\prod M(i),
\]

where \(i\) runs over the rows with output 0. The product symbol here denotes AND.

For the majority function, the output equals 0 at rows \(000,001,010,100\), therefore:

\[
\begin{aligned}
Maj(A,B,C)={}&
(A\lor B\lor C)\\
&\land(A\lor B\lor\neg C)\\
&\land(A\lor\neg B\lor C)\\
&\land(\neg A\lor B\lor C).
\end{aligned}
\]

The maxterm form is another canonical representation derived directly from the rows with output 0.

## 9. From expression to table and from table to expression

There are two common conversion directions:

**Expression to truth table**

1. Identify the variables appearing in the expression.
2. List all input combinations.
3. Evaluate subexpressions sequentially.
4. Compute the final output for each row.

**Truth table to expression**

1. Read the rows with output equal to 1.
2. Create the corresponding minterm for each row.
3. OR the minterms to obtain the canonical sum form.
4. Or read the rows with output equal to 0, create maxterms, and AND them to obtain the canonical product form.
5. Simplify the expression if the goal is a circuit with fewer gates.

If two expressions have the same output column across all input tuples, they represent the same Boolean function. This is a very direct way to test logical equivalence.

## 10. Equivalence of Boolean functions

Two Boolean expressions \(f\) and \(g\) are equivalent if:

\[
\forall x\in\mathbb B^n,\quad f(x)=g(x).
\]

Common notation:

\[
f\equiv g.
\]

Equivalence can be checked by constructing truth tables for both expressions and comparing the two result columns.

For example, De Morgan's laws:

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B),
\]

\[
\neg(A\lor B)\equiv(\neg A)\land(\neg B).
\]

The truth tables of both sides of each identity will match in every row.

Another way is to prove using Boolean algebra laws. Truth tables are suitable for few variables; algebraic proofs or minimization algorithms are more suitable when expressions have many variables.

## 11. Applications in computer science

### 11.1. Conditions in programs

A condition such as:

~~~text
isAllowed = isAuthenticated AND hasPermission
~~~

can be modeled by the function:

\[
Allowed(A,P)=A\land P.
\]

Only when the user is authenticated and has permission is the result 1. Truth tables help check every scenario of the two conditions.

### 11.2. Data selector (multiplexer)

A two-input selector has control variable \(S\), two data inputs \(D_0,D_1\), and output:

\[
Y=(\neg S\land D_0)\lor(S\land D_1).
\]

When \(S=0\), the output is \(D_0\); when \(S=1\), the output is \(D_1\). The Boolean function accurately describes the data selection behavior of the circuit.

### 11.3. Digital circuits

Each logic gate implements a basic Boolean function. Combining multiple gates forms a combinational circuit, in which the output at a given time depends only on the current inputs. The circuit's truth table defines the behavior of the entire circuit for all input combinations.

Sequential circuits also have stored state, so both the current state and inputs must be modeled to determine the next state. Boolean functions are still used for the output and state-transition equations.

### 11.4. Condition testing

If a decision function has few variables, a truth table provides a complete test suite. For example, a permission-check function with two variables has four combinations, so all cases can be tested.

As the number of variables increases, the number of cases grows as \(2^n\). Exhaustive testing may become infeasible, but truth tables remain a tool for precise definition and reasoning about functions.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Omitting input combinations | The table no longer describes the entire function | Count all \(2^n\) rows |
| Confusing OR with XOR | OR is also 1 when both inputs are 1, whereas XOR is 0 | Check the \(A=B=1\) row |
| Misreading variable order when indexing minterms | Binary index depends on column order | State the variable order clearly before indexing |
| Constructing maxterms like minterms | A minterm is 1 at one row, a maxterm is 0 at one row | Check unnegated and negated literals against row values |
| Treating summation notation as arithmetic addition | In sum-of-minterms form, summation denotes OR | Clearly indicate Boolean operations |
| Concluding two expressions are equivalent from a few examples | Must hold across all input tuples | Compare the full table or give an algebraic proof |
| Forgetting parentheses or operator precedence | May change the function being described | Use parentheses and intermediate columns |
| Assuming truth tables are always practical for many variables | Row count grows exponentially | Switch to simplified expressions or circuit structures |

## 13. Self-check exercises

**Question 1.** Define an \(n\)-variable Boolean function and state the number of data rows in a complete truth table.

**Question 2.** Construct the truth table for \(f(A,B)=\neg A\lor B\).

**Question 3.** With three variables, how many distinct Boolean functions exist? Explain the formula.

**Question 4.** Write the minterm expression of the three-variable majority function from the rows with output 1.

**Question 5.** State the difference between a minterm and a maxterm at an input row.

**Question 6.** Prove that the two expressions \(\neg(A\land B)\) and \((\neg A)\lor(\neg B)\) are equivalent using a truth table.

**Question 7.** Write the Boolean function describing a two-input data selector with control variable \(S\).

### Suggested answers

1. \(f:\mathbb B^n\rightarrow\mathbb B\); the table has \(2^n\) data rows.
2. The table in order \(00,01,10,11\) has outputs \(1,1,0,1\) respectively.
3. There are \(2^3=8\) input tuples, each with two independent output choices, so there are \(2^8=256\) functions.
4. \(f=(\neg A\land B\land C)\lor(A\land\neg B\land C)\lor(A\land B\land\neg C)\lor(A\land B\land C)\).
5. A minterm is the AND of literals and equals 1 at the exact row considered; a maxterm is the OR of literals and equals 0 at that row.
6. The tables of both sides have the same values: for rows \(00,01,10,11\), both yield \(1,1,1,0\).
7. \(Y=(\neg S\land D_0)\lor(S\land D_1)\).

## Conclusion

A Boolean function is a mapping from tuples of 0/1 values to a single 0/1 value. A truth table completely describes a function by listing all \(2^n\) input combinations. From the table, we can read the behavior of AND, OR, XOR, NAND, and NOR, construct the sum-of-minterms or product-of-maxterms form, and test whether two expressions are equivalent. This is a fundamental tool for modeling program conditions, designing digital circuits, and analyzing logical decisions in computer science.
