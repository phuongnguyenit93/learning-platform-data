# Karnaugh maps and Boolean minimization

A Boolean function can be described by a truth table, an algebraic expression, or a logic circuit. The same function often has many equivalent expressions, yet the number of variables and operations in those expressions can differ greatly. A **Karnaugh map** (K-map) is a way of arranging truth table values so that input cases differing in only one variable lie adjacent to each other. Through this, we recognize groups of inputs that can be merged, eliminating variables that do not affect the outcome within the group.

K-maps help simplify Boolean functions so combinational circuits require fewer gates, fewer inputs, or have a structure that is easier to implement. This tool is especially useful for functions with about two to four variables; five- or six-variable maps can still be used but are harder to inspect visually. For larger numbers of variables, algorithmic methods are usually more suitable.

## 1. Goal of Boolean function minimization

### 1.1. Boolean functions

A Boolean function \(F\) takes binary variables and returns a value in \(\{0,1\}\):

\[
F:\{0,1\}^n\rightarrow\{0,1\}.
\]

With \(n\) input variables, there are \(2^n\) input combinations. A truth table lists the output value for all those combinations.

For example, with three variables \(A,B,C\), a Boolean function has eight input rows:

| \(A\) | \(B\) | \(C\) | \(F\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

### 1.2. Why minimize?

An expression written directly from a truth table can contain many terms. When implemented as a circuit, each term may require multiple AND, OR, and NOT gates. If a shorter equivalent expression is found, we can:

- Reduce the number of terms or literals (variables or negated variables) in the expression.
- Reduce gate count or gate inputs in a two-level implementation.
- Reduce logic diagram complexity and make verification easier.
- Enable optimizations in area, power, or delay.

However, the expression with the fewest literals does not necessarily yield the fastest circuit in every technology. K-maps primarily support algebraic minimization, typically in sum-of-products or product-of-sums form. Physical design also depends on the gate library, fan-out/load, delay, and other constraints.

### 1.3. Two standard expression forms

**Sum of Products (SOP)** is an OR of AND terms:

\[
F=A'B+AC'+BC.
\]

**Product of Sums (POS)** is an AND of OR terms:

\[
F=(A+B')(A'+C)(B+C').
\]

In Boolean notation:

- \(+\) denotes OR.
- Multiplication or juxtaposition denotes AND.
- An apostrophe on a variable, such as \(A'\), denotes NOT.

A function can be simplified in SOP by grouping cells with value 1, or in POS by grouping cells with value 0.

## 2. Minterms, maxterms, and cell indices

### 2.1. Minterms

A **minterm** of \(n\) variables is an AND containing each variable exactly once, in unnegated or negated form. A minterm has value 1 at exactly one input combination.

With three variables \(A,B,C\):

| Combination \(ABC\) | Minterm |
|---|---|
| 000 | \(A'B'C'\) |
| 001 | \(A'B'C\) |
| 010 | \(A'BC'\) |
| 011 | \(A'BC\) |
| 100 | \(AB'C'\) |
| 101 | \(AB'C\) |
| 110 | \(ABC'\) |
| 111 | \(ABC\) |

Treating \(ABC\) as a binary number with \(A\) as the most significant bit, the minterms are indexed from 0 to 7. For example, combination 101 has index \(5\), so the corresponding minterm is \(m_5=AB'C\).

The notation:

\[
F(A,B,C)=\Sigma m(1,3,5)
\]

means the function equals 1 at minterms 1, 3, and 5; the remaining combinations evaluate to 0 if there are no don't-care states.

### 2.2. Maxterms

A **maxterm** is an OR containing each variable exactly once, in unnegated or negated form. A maxterm has value 0 at exactly one input combination.

For example, with combination \(A B C=010\), the maxterm equal to 0 at that combination is:

\[
M_2=(A+B'+C).
\]

The sign rule in maxterms is opposite to minterms:

- Bit 0 is written as an unnegated variable in a maxterm.
- Bit 1 is written as a negated variable in a maxterm.

The notation:

\[
F(A,B,C)=\Pi M(0,2,4)
\]

indicates the maxterms where the function equals 0.

### 2.3. Choosing a consistent variable order

Minterm and maxterm indices depend on the chosen variable order. If the convention is \(A,B,C\), then \(A\) is the most significant bit and \(C\) is the least significant bit. If the order is changed to \(C,B,A\), the indices will change.

When filling in a K-map, the same variable order must be maintained from the truth table to row labels, column labels, and minterm/maxterm lists.

## 3. Structure of a Karnaugh map

### 3.1. Gray code ordering principle

A K-map orders input combinations according to **Gray code**: two consecutive labels differ in exactly one bit. For two bits, the standard order is:

\[
00,\quad 01,\quad 11,\quad 10.
\]

This order differs from standard binary order \(00,01,10,11\). Using Gray code guarantees that two adjacent cells correspond to two combinations differing in only one variable.

### 3.2. Two-variable map

With two variables \(A,B\), the K-map has two rows and two columns, each dimension consisting of values 0 and 1:

| \(A\backslash B\) | 0 | 1 |
|---|---:|---:|
| 0 | \(m_0\) | \(m_1\) |
| 1 | \(m_2\) | \(m_3\) |

Each cell represents an input combination. We fill in 0 or 1 according to the truth table.

### 3.3. Three-variable map

With three variables, a common layout places \(A\) on the rows and \(BC\) on the columns. Column labels follow Gray code:

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 1 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |

Columns 00 and 10 are considered adjacent because their labels differ only in bit \(B\). Therefore, the left edge and right edge of the map are also adjacent.

### 3.4. Four-variable map

With four variables, \(AB\) is usually placed on the rows and \(CD\) on the columns, both following Gray code:

| \(AB\backslash CD\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 01 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |
| 11 | \(m_{12}\) | \(m_{13}\) | \(m_{15}\) | \(m_{14}\) |
| 10 | \(m_8\) | \(m_9\) | \(m_{11}\) | \(m_{10}\) |

The row order is \(00,01,11,10\), and the column order is the same. The top and bottom rows are adjacent; the leftmost and rightmost columns are also adjacent.

### 3.5. Adjacent edges

Two cells are considered adjacent if their input labels differ in exactly one variable. On a K-map:

- Two horizontally neighboring cells are adjacent.
- Two vertically neighboring cells are adjacent.
- Opposite edges are also adjacent due to the wrap-around rule.
- Two cells touching only at a corner are not considered adjacent.

In a four-variable map, the four corners can form a group of four cells because opposite edges are connected. Imagine the map wrapped in both directions into a periodic surface (torus).

## 4. Grouping rules

### 4.1. Valid group sizes

When minimizing SOP, we group cells with 1s. Each group must have a number of cells equal to a power of 2:

\[
1,\quad 2,\quad 4,\quad 8,\quad 16,\ldots
\]

Groups usually form rectangles on the map, possibly wrapping across edges. A group must not contain any 0 cell; don't-care cells may be used if they help expand the group.

For POS, we group cells with 0s using the same sizes.

### 4.2. Why must group sizes be powers of 2?

A group of \(2^k\) cells is formed by letting \(k\) variables vary across all combinations while keeping the remaining variables constant. The varying variables are eliminated from the simplified term.

For example:

- A 1-cell group in a four-variable map keeps all four variables.
- A 2-cell group eliminates one variable, leaving three literals.
- A 4-cell group eliminates two variables, leaving two literals.
- An 8-cell group eliminates three variables, leaving one literal.
- A 16-cell group eliminates all four variables; the function is identically 1.

Larger groups generally yield shorter terms.

### 4.3. Overlapping groups are allowed

Groups are allowed to share 1 cells. Overlapping may be necessary to form larger groups or to cover all 1 cells with fewer terms.

The goal is not to partition all 1 cells into disjoint groups. The goal is to choose groups so that every 1 cell is covered at least once and the resulting expression has an appropriate cost.

### 4.4. Do not blindly pick only the largest group at every step

Larger groups usually reduce the number of literals, but group selection also depends on covering the remaining 1 cells. A large group might not replace multiple smaller groups if it leaves certain cells awkward to cover.

Therefore, find valid large groups, identify essential groups, and then choose a set of groups covering all 1 cells with a low number of terms and literals. For small K-maps, candidate covers can be compared directly.

### 4.5. Single-cell groups and redundant groups

An isolated 1 cell can form a single-cell group if it cannot be paired with another 1 cell or a don't-care cell. A single-cell group retains all variables of the minterm.

Conversely, a group may be valid yet unnecessary if all of its cells are already covered by other groups and removing it leaves no 1 cell uncovered. Redundant groups can make the expression longer.

## 5. SOP simplification by grouping 1 cells

### 5.1. How to read a group

For each group of 1 cells:

1. Compare the input labels of all cells in the group.
2. Keep the variables that have the same value in every cell.
3. Drop the variables that change between cells.
4. If a constant variable equals 1, write it unnegated.
5. If a constant variable equals 0, write it negated.
6. Combine the remaining literals with AND to form a product.

The products of the groups are joined with OR to form the SOP expression.

For example, if a group has combinations with \(A=1\), \(B\) varying, and \(C=0\), the term for the group is:

\[
AC'.
\]

Variable \(B\) is dropped because the group includes both \(B=0\) and \(B=1\).

### 5.2. Adjacent minterms eliminate one variable

Two minterms differing in only one variable can be merged using the law:

\[
XY+XY'=X.
\]

Example:

\[
AB'C+ABC=C(B'+B)A=AC.
\]

Variable \(B\) appears in both forms and is eliminated. A K-map visually represents repeatedly applying this law to groups of 2, 4, 8, or more cells.

### 5.3. Four-cell groups

With four variables \(A,B,C,D\), suppose a group of four cells has:

- \(A=1\) in all four cells.
- \(D=0\) in all four cells.
- \(B\) and \(C\) varying.

The simplified term is:

\[
AD'.
\]

The two variables \(B,C\) are eliminated. A four-cell group corresponds to four minterms sharing the same two fixed variables.

## 6. Complete three-variable example

Consider the function:

\[
F(A,B,C)=\Sigma m(0,2,5,7).
\]

The function equals 1 at combinations 000, 010, 101, and 111; all remaining combinations equal 0.

### 6.1. Filling the K-map

Using rows \(A\) and columns \(BC\) in Gray order \(00,01,11,10\):

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 1 | 0 |

### 6.2. Finding the first group

Two cells in row \(A=0\), columns \(BC=00\) and \(BC=10\), are both 1. These two columns lie on opposite edges but are still adjacent because Gray codes 00 and 10 differ only in bit \(B\).

In this group:

- \(A=0\) is fixed, giving \(A'\).
- \(C=0\) is fixed, giving \(C'\).
- \(B\) varies, so it is dropped.

First term:

\[
A'C'.
\]

### 6.3. Finding the second group

Two cells in row \(A=1\), columns \(BC=01\) and \(BC=11\), are both 1 and adjacent.

In this group:

- \(A=1\) is fixed, giving \(A\).
- \(C=1\) is fixed, giving \(C\).
- \(B\) varies, so it is dropped.

Second term:

\[
AC.
\]

### 6.4. Simplified expression

Combining the two groups:

\[
\boxed{F=A'C'+AC.}
\]

Variable \(B\) does not appear in the simplified expression because the output does not depend on the value of \(B\) for each paired group of inputs.

This expression is logical equivalence (XNOR) between \(A\) and \(C\): the output equals 1 when the two variables have the same value.

### 6.5. Double-checking

We check the combinations:

| \(A\) | \(C\) | \(A'C'+AC\) |
|---:|---:|---:|
| 0 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Each value of \(B\) yields the same result when \(A,C\) are fixed. The result matches the four original minterms.

## 7. Four-variable example with wrap-around groups

Consider:

\[
F(A,B,C,D)=\Sigma m(0,2,5,7,8,10,13,15).
\]

Fill the values into the K-map in Gray order \(AB=00,01,11,10\) and \(CD=00,01,11,10\):

| \(AB\backslash CD\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | 1 | 0 | 0 | 1 |
| 01 | 0 | 1 | 1 | 0 |
| 11 | 0 | 1 | 1 | 0 |
| 10 | 1 | 0 | 0 | 1 |

### 7.1. Four-cell group at the four corners

The four corner cells have indices \(m_0,m_2,m_8,m_{10}\). They form a group of four cells because the top row is adjacent to the bottom row and the first column is adjacent to the last column.

In these four cells:

- \(B=0\) is always fixed.
- \(D=0\) is always fixed.
- \(A\) and \(C\) vary.

The resulting term:

\[
B'D'.
\]

### 7.2. Four-cell group in the center

The four cells in rows \(AB=01,11\) and columns \(CD=01,11\) have indices \(m_5,m_7,m_{13},m_{15}\).

In this group:

- \(B=1\) is fixed.
- \(D=1\) is fixed.
- \(A\) and \(C\) vary.

The resulting term:

\[
BD.
\]

### 7.3. Result

The two groups cover all 1 cells:

\[
\boxed{F=B'D'+BD.}
\]

The result does not depend on \(A\) and \(C\). This is an example showing that a group can wrap across both pairs of opposite edges of the map.

## 8. POS simplification by grouping 0 cells

### 8.1. Rule for forming maxterms

If grouping 0 cells to form POS, we keep the variables that are constant within the group and form a sum (OR) using literals so that the sum equals 0 at every cell in the group.

Sign rules:

- A variable fixed at 0 is written unnegated.
- A variable fixed at 1 is written negated.
- Varying variables are dropped.

For example, if in a 0-cell group we have \(A=0\), \(B=1\), and \(C\) varying, the corresponding maxterm is:

\[
(A+B').
\]

When \(A=0,B=1\), both \(A\) and \(B'\) equal 0, so the sum equals 0.

### 8.2. Combining groups

Each 0-group produces one maxterm. The maxterms are joined with AND:

\[
F=(\text{maxterm}_1)(\text{maxterm}_2)\cdots.
\]

Grouping 0 cells is often useful when there are fewer 0 cells than 1 cells, or when POS form is better suited to NAND/NOR gates and the circuit structure in use.

### 8.3. Choosing SOP or POS

A function can be minimized in both forms. Compare:

- The number of terms in SOP and the number of maxterms in POS.
- The number of literals in each expression.
- Available gate structures or implementation requirements.

There is no rule that SOP is always shorter than POS or vice versa.

## 9. Prime implicants and essential groups

### 9.1. Implicant

A product of literals is an **implicant** of function \(F\) if every input combination making that product equal 1 also makes \(F=1\). On an SOP K-map, an implicant corresponds to a valid group of 1 cells, possibly including don't-care cells.

### 9.2. Prime implicant

A **prime implicant** is an implicant that cannot be expanded into a larger group while still containing only 1 cells or don't-care cells. In other words, no further literal can be removed from the product while ensuring it covers only combinations permitted to have value 1.

Maximal large groups on a K-map correspond to prime implicants.

### 9.3. Essential prime implicant

A prime implicant is **essential** if it covers at least one 1 cell that no other prime implicant covers.

Every minimal SOP expression must select all essential prime implicants, because omitting such a group leaves its unique 1 cell uncovered.

After selecting the essential groups, continue covering the remaining 1 cells with a suitable set of groups. If multiple covers exist, term count and total literal count can be compared.

### 9.4. Minimal cover

The group selection problem is a minterm covering problem:

1. List all prime implicants.
2. Identify which minterms are covered by each prime implicant.
3. Select every essential prime implicant.
4. Cover the remaining minterms with the fewest groups or lowest cost according to the chosen criterion.

For K-maps with few variables, we usually solve by visual inspection. When there are many groups and choices, a covering table or Boolean minimization algorithm can be used.

## 10. Don't-care cells

### 10.1. Meaning

In some systems, certain input combinations never occur, or the output at those combinations is not required to be specified. These cases are called **don't-care conditions**, commonly denoted \(X\), \(d\), or listed separately in function notation.

Example:

\[
F(A,B,C)=\Sigma m(1,3,7),\qquad
d(A,B,C)=\Sigma m(5).
\]

Cells \(m_1,m_3,m_7\) must equal 1; cell \(m_5\) can be treated as 0 or 1 depending on the simplification.

### 10.2. How to use them

When grouping SOP:

- 1 cells must be covered.
- 0 cells must not be included in a group.
- \(X\) cells may be included in a group if doing so helps form a larger group.
- It is not necessary to include every \(X\) cell in a group.

When grouping POS, the same rule applies to 0 cells; \(X\) cells can be treated as 0 if they help expand a 0-group.

### 10.3. Example using don't-cares

For the function above, using a three-variable K-map:

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 0 |
| 1 | 0 | \(X\) | 1 | 0 |

The three 1 cells lie at \(m_1,m_3,m_7\), and cell \(m_5\) is don't-care. We can group all four cells with \(C=1\): \(m_1,m_3,m_5,m_7\).

In the group, \(A\) and \(B\) vary, while \(C=1\) is fixed. Therefore:

\[
\boxed{F=C.}
\]

Without using the don't-care cell, the function would require more literals. Cell \(X\) is used only in a way that keeps the expression equivalent for all specified output cases.

### 10.4. Caution with invalid inputs

Don't-cares may be declared only when the specification genuinely permits an arbitrary output at those combinations. If a combination can actually occur in the system, it must not be arbitrarily treated as a don't-care just to simplify the expression.

## 11. Procedure for minimization using K-maps

Follow these steps:

1. **Identify variables and variable order:** clearly state the bit order used to index minterms.
2. **Build the truth table or minterm/maxterm list:** accurately determine the combinations yielding output 1 and 0.
3. **Draw the K-map:** arrange row and column labels in Gray code order.
4. **Fill in values:** place 1, 0, and \(X\) into the correct cells.
5. **Choose the form to minimize:** group 1 cells for SOP or group 0 cells for POS.
6. **Form valid groups:** cell count is a power of 2, cells are adjacent across edges or via wrap-around, and no opposite value is included in a group.
7. **Find large and essential groups:** prioritize larger groups, identify prime implicants and cells covered by only one group.
8. **Cover all required cells:** every 1 cell must be covered in SOP; every 0 cell must be covered in POS.
9. **Write the expression:** keep constant variables, drop varying variables, and combine literals with the right polarity.
10. **Verify:** check the expression against the truth table or substitute representative combinations into the expression.

Do not begin grouping before confirming the exact Gray ordering and minterm positions. A single misplaced cell will make the entire minimization incorrect.

## 12. Limitations and tool selection

### 12.1. Number of variables

K-maps are generally easy to read for two, three, or four variables. Five-variable maps can be represented by two four-variable maps; six-variable maps can use four maps. As the number of variables increases, tracking overlapping groups and adjacency becomes harder.

For many variables, methods such as Quine–McCluskey or logic minimization tools can systematize finding implicants and covering minterms. Some tools use heuristic algorithms such as Espresso to handle large functions.

### 12.2. Expression minimization and circuit optimization are related but distinct goals

K-maps help find a minimal expression according to an algebraic criterion, such as term count or literal count in SOP/POS. Real circuits may also need to optimize:

- Number of logic levels.
- Critical path delay.
- Switching power.
- Gate count and available gate types.
- Output load and drive capability.

Therefore, after algebraic minimization, circuit design still needs to be evaluated against hardware constraints.

### 12.3. Hazard phenomena

In real circuits, signal paths have different delays. When an input changes, the output can exhibit a brief unintended glitch even though the Boolean expression is correct in steady state. This phenomenon is called a **hazard**.

A minimal SOP expression may omit a redundant group that helps maintain overlapping coverage between adjacent states. In some asynchronous circuits, designers may add redundant groups to eliminate static hazards. Therefore, absolute literal reduction is not always the sole objective.

## 13. Common mistakes

- **Using binary order instead of Gray order:** cells placed next to each other may differ in more than one variable, causing incorrect grouping.
- **Forgetting that opposite edges are adjacent:** the first and last columns or first and last rows can belong to the same group.
- **Diagonal grouping:** two cells touching only at a corner are not adjacent in a K-map.
- **Creating groups whose size is not a power of 2:** groups of three or six cells are invalid.
- **Missing a 1 cell:** in SOP, every 1 cell must be covered at least once.
- **Including a 0 cell in an SOP group:** an SOP group contains only 1 cells and optionally don't-care cells.
- **Failing to drop varying variables:** a group of two, four, or eight cells must eliminate the variables that vary inside the group.
- **Writing the wrong literal polarity:** for 1-groups, a variable fixed at 1 is written unnegated and fixed at 0 is written negated; for 0-groups to form POS, the sign rule reverses.
- **Forbidding overlapping groups:** groups are allowed to share cells if doing so helps achieve a minimal cover.
- **Using all don't-care cells:** only use an \(X\) cell when it helps simplify.
- **Confusing prime implicants with essential prime implicants:** not every maximal group must be selected.
- **Believing the expression with the fewest literals always gives the best circuit:** delay, power, gate types, and hazards must also be considered.

## 14. Self-check

1. On what principle does a K-map arrange its cells?
2. Why is the column order for three variables usually 00, 01, 11, 10?
3. Can two cells on opposite edges be adjacent?
4. Why must a valid group have a number of cells that is a power of 2?
5. When simplifying SOP, how is a variable fixed at 0 written?
6. When simplifying POS by grouping 0 cells, how is a variable fixed at 0 written?
7. What characterizes an essential prime implicant?
8. Is a don't-care cell required to be covered?
9. Can two cells touching only at a corner be grouped?
10. Why does associativity of operations relate to data aggregation, while K-maps relate to function simplification?
11. Why might a minimal SOP expression still need extra groups when designing an asynchronous circuit?

**Suggested answers:**

1. By Gray code, so that adjacent labels differ in exactly one bit.
2. Because consecutive pairs differ in one bit; in particular, 00 and 10 are also adjacent across the wrap-around edge.
3. Yes. The map is treated as wrapping around along rows and columns.
4. Because a group of \(2^k\) cells represents \(k\) varying variables that can be eliminated consistently.
5. Written as a negated variable, e.g. \(A'\).
6. Written as an unnegated variable, e.g. \(A\), so the sum equals 0 at cells with \(A=0\).
7. It covers at least one 1 cell not covered by any other prime implicant.
8. No. It can be used if it helps expand a group, but it is not required.
9. No. Only cells adjacent across an edge or wrapping around edges may be grouped.
10. Associativity allows changing parenthesization when combining multiple values; K-maps exploit inputs differing in one variable to eliminate literals from Boolean expressions.
11. Redundant groups can maintain overlap between transitioning states and eliminate certain static hazards caused by differing delays.

## 15. Connections to subsequent topics

Karnaugh maps turn truth tables into a geometric layout based on Gray code. Adjacent cells differ in only one variable, so they can be merged to eliminate that variable from the expression. Grouping 1 cells produces SOP; grouping 0 cells produces POS; large groups, prime implicants, and essential prime implicants help find compact covers.

This technique connects Boolean algebra to digital circuit design: an equivalent expression can lead to a simpler logic implementation. When applying it, verify variable order, wrap-around rules, group sizes, don't-care conditions, and the truth table after simplification. Algebraic results form the basis for design, while physical circuits still need to be examined for delay, power, and signal phenomena.
