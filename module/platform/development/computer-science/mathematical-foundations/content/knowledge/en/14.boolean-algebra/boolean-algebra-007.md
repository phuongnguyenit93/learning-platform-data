# Correspondence between Boolean expressions and logic gates

A Boolean expression describes how true/false values are combined; a logic circuit performs that exact computation using electronic gates. For example, the expression `Y=(A∧B)∨¬C` can be implemented by an AND gate receiving A and B, a NOT gate receiving C, and then feeding both results into an OR gate. Thanks to this relationship, we can convert a logical requirement into a circuit, or read a circuit to write back the corresponding mathematical expression.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, Boolean algebra provides the language to model conditions, binary states, and computational correctness. This lesson belongs to the **Boolean Algebra** chapter, focusing on how Boolean expressions correspond to logic gates, how gates are combined into combinational circuits, how truth tables are used for verification, and how algebraic transformations simplify circuits.

After this lesson, you can:

- Relate the NOT, AND, OR, and XOR operations to their corresponding logic gates.
- Read truth tables and identify the Boolean function implemented by a gate or circuit.
- Convert Boolean expressions into logic gate diagrams and convert diagrams back into expressions.
- Use Boolean algebra laws and De Morgan's laws to transform equivalent circuits.
- Understand why NAND and NOR are universal gates.
- Build simple combinational circuits such as data selectors and half adders.
- Distinguish combinational circuits from sequential circuits with memory state.

## 1. From Boolean values to logic signals

Boolean algebra works with two values:

\[
\mathbb B=\{0,1\}.
\]

In logical interpretation, 0 usually represents false, while 1 represents true. In digital circuits, these two values are encoded by two electrical signal levels specified by the technology and circuit design. At the abstraction level of this lesson, we care only about the two logical values 0 and 1.

A **Boolean variable** such as A or B takes one of the two values 0, 1. A **Boolean expression** combines variables using operations such as:

- NOT: negation, denoted `¬A` or `A̅`.
- AND: conjunction, denoted `A∧B` or `A·B`.
- OR: inclusive disjunction, denoted `A∨B` or `A+B`.
- XOR: exclusive disjunction, denoted `A⊕B`.

An expression with n variables defines a Boolean function:

\[
f:\{0,1\}^n\to\{0,1\}.
\]

Each input combination receives exactly one output. A logic gate is a circuit element that implements such a Boolean function.

### Logic operations and corresponding gates

| Operation | Expression | Logic gate | Output meaning |
|---|---|---|---|
| Negation | `¬A` | NOT | Inverts 0 to 1, 1 to 0 |
| Conjunction | `A∧B` | AND | 1 when both A and B are 1 |
| Disjunction | `A∨B` | OR | 1 when at least one input is 1 |
| Exclusive disjunction | `A⊕B` | XOR | 1 when the two inputs differ |

In this lesson, OR is inclusive disjunction: when both A and B equal 1, `A∨B` still equals 1. XOR differs from OR in the case where both inputs equal 1.

## 2. Truth tables of basic gates

A truth table lists the output corresponding to every input combination. With two inputs A and B, there are four possible combinations.

| A | B | AND `A∧B` | OR `A∨B` | XOR `A⊕B` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

For a NOT gate with only one input:

| A | NOT `¬A` |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

From the table, we can interpret:

- AND is like the condition "all are true".
- OR is like the condition "at least one is true".
- XOR is like the condition "exactly one of the two is true" for two inputs.
- NOT inverts the logical value.

### NAND, NOR, and XNOR gates

In addition to basic gates, digital circuits commonly use combined gates:

\[
\begin{aligned}
NAND(A,B)&=\neg(A\land B),\\
NOR(A,B)&=\neg(A\lor B),\\
XNOR(A,B)&=\neg(A\oplus B).
\end{aligned}
\]

| A | B | NAND | NOR | XNOR |
|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 |
| 1 | 1 | 0 | 0 | 1 |

NAND is NOT placed after AND; NOR is NOT placed after OR; XNOR yields 1 when the two inputs are equal.

## 3. Reading a Boolean expression as a logic circuit

A compound expression is implemented by creating a gate for each operation, then connecting the output of an earlier gate to the input of a later gate. The expression structure can be viewed as a tree: variables are leaves, operations are internal nodes, and the root node is the output.

### Example: `Y=(A∧B)∨¬C`

We break the expression down into three steps:

1. Compute `A∧B` using an AND gate.
2. Compute `¬C` using a NOT gate.
3. OR the two results to produce Y.

```mermaid
flowchart LR
    A[A] --> G1[AND]
    B[B] --> G1
    C[C] --> G2[NOT]
    G1 --> G3[OR]
    G2 --> G3
    G3 --> Y[Y]
```

Truth table of the entire circuit:

| A | B | C | `A∧B` | `¬C` | Y |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

For example, in the last row, A and B are both 1 so AND equals 1; C equals 1 so NOT C equals 0; OR of 1 and 0 is still 1.

### Order of operations

To avoid wiring gates incorrectly, the expression structure must be read properly. The standard convention is:

1. NOT is performed first.
2. AND is performed before OR.
3. Operations of the same precedence are grouped by parentheses or the chosen associativity convention.

Example:

\[
A\lor B\land C
\]

is interpreted as:

\[
A\lor(B\land C),
\]

not `(A∨B)∧C`. The two expressions can give different results. When drawing a circuit, explicit parentheses should be added before implementation.

## 4. Converting expressions to circuits and circuits to expressions

### Procedure from expression to circuit

For any Boolean expression:

1. Identify the input and output variables.
2. Add parentheses to clarify the order of operations.
3. Locate the innermost operations in the expression.
4. Create the corresponding gate for each operation.
5. Connect signals according to dependency: the output of a sub-operation becomes an input of the parent operation.
6. Check the number and order of inputs for each gate.
7. Build a truth table to confirm the circuit computes the desired function.

For example, with:

\[
Y=\neg(A\lor B)\land C,
\]

we use OR for A and B, NOT for the OR result, and then AND with C.

```mermaid
flowchart LR
    A[A] --> G1[OR]
    B[B] --> G1
    G1 --> G2[NOT]
    G2 --> G3[AND]
    C[C] --> G3
    G3 --> Y[Y]
```

### Procedure from circuit to expression

To read a multi-level circuit:

1. Name the output of each intermediate gate.
2. Write the expression of each gate from its inputs.
3. Substitute intermediate expressions into gates at later levels.
4. Simplify the expression if needed.
5. Verify again using a truth table or by comparing against the original circuit.

For example, if gate G1 receives A, B and is an AND, while G2 receives the output G1 and C through an OR, we have:

\[
G1=A\land B,\qquad Y=G1\lor C.
\]

Substituting G1 in:

\[
Y=(A\land B)\lor C.
\]

This is the Boolean expression of the circuit.

## 5. Logic gates and Boolean algebra laws

An expression can be written in multiple ways while still describing the same Boolean function. Two expressions are equivalent when they produce the same output for every input combination. In digital circuits, this means two circuits may differ in gate wiring while performing the same logical function.

Some basic laws:

| Law | AND | OR |
|---|---|---|
| Identity | `A∧1=A` | `A∨0=A` |
| Annihilator | `A∧0=0` | `A∨1=1` |
| Idempotent | `A∧A=A` | `A∨A=A` |
| Complement | `A∧¬A=0` | `A∨¬A=1` |
| Commutative | `A∧B=B∧A` | `A∨B=B∨A` |
| Associative | `(A∧B)∧C=A∧(B∧C)` | `(A∨B)∨C=A∨(B∨C)` |

Distributive laws:

\[
A\land(B\lor C)=(A\land B)\lor(A\land C),
\]

\[
A\lor(B\land C)=(A\lor B)\land(A\lor C).
\]

These laws allow replacing one cluster of gates with an equivalent cluster of gates. Simplification can reduce gate count, logic depth, or wiring complexity, depending on design goals.

### Circuit simplification example

Consider the expression:

\[
Y=(A\land B)\lor(A\land\neg B).
\]

Factor out the common factor A:

\[
\begin{aligned}
Y&=A\land(B\lor\neg B)\\
 &=A\land1\\
 &=A.
\end{aligned}
\]

The original circuit requires a NOT, two ANDs, and one OR; the simplified expression only needs to connect A directly to Y. The two circuits have the same truth table despite having different gate counts.

## 6. De Morgan's laws and gate conversion

The two De Morgan's laws are:

\[
\boxed{\neg(A\land B)=\neg A\lor\neg B,}
\]

\[
\boxed{\neg(A\lor B)=\neg A\land\neg B.}
\]

In circuit terms, when negating the output of an AND, we can replace it with an OR whose two inputs are negated. Similarly, negating the output of an OR is equivalent to an AND whose two inputs are negated.

```mermaid
flowchart LR
    subgraph Left[Phủ định đầu ra AND]
        A1[A] --> G1[AND]
        B1[B] --> G1
        G1 --> N1[NOT]
    end
    subgraph Right[OR của hai đầu vào phủ định]
        A2[A] --> NA[NOT]
        B2[B] --> NB[NOT]
        NA --> G2[OR]
        NB --> G2
    end
    N1 --> EQ[Hai đầu ra bằng nhau]
    G2 --> EQ
```

The diagram above illustrates the algebraic relationship; in practical design, negations can be represented by small bubbles at gate inputs or outputs.

### Transformation example

Given:

\[
Y=\neg((A\land B)\lor C).
\]

Applying De Morgan's law:

\[
Y=\neg(A\land B)\land\neg C.
\]

Continuing:

\[
Y=(\neg A\lor\neg B)\land\neg C.
\]

Both ways of writing represent the same Boolean function. Depending on available gates and design goals, we can choose the expression form that yields a simpler circuit.

## 7. NAND and NOR as universal gates

A gate is called a **universal gate** if using only that gate type, we can construct every Boolean function. Both NAND and NOR have this property.

### Building NOT, AND, and OR using only NAND

Since:

\[
NAND(A,A)=\neg(A\land A)=\neg A,
\]

we can build NOT by connecting the same signal A to both inputs of a NAND gate.

AND is built by inverting the output of NAND:

\[
A\land B=NAND(NAND(A,B),NAND(A,B)).
\]

OR is built via De Morgan's law:

\[
A\lor B=NAND(NAND(A,A),NAND(B,B)).
\]

Thus, NOT, AND, and OR can all be constructed using only NAND. Since every Boolean expression can be written using NOT, AND, and OR, NAND is a universal gate.

### Building using NOR

Similarly:

\[
NOR(A,A)=\neg A,
\]

\[
A\lor B=NOR(NOR(A,B),NOR(A,B)),
\]

\[
A\land B=NOR(NOR(A,A),NOR(B,B)).
\]

Therefore NOR is also a universal gate.

Universality is very useful in circuit design: a single gate family can suffice to implement every Boolean function, although gate count and circuit depth may not be as optimal as combining multiple gate types.

## 8. Combinational circuit example: 2:1 data selector

A **2:1 multiplexer** (MUX 2:1) selects one of two data inputs `D0`, `D1` based on a select signal S. When `S=0`, the output equals D0; when `S=1`, the output equals D1.

Boolean expression:

\[
\boxed{Y=(\neg S\land D_0)\lor(S\land D_1).}
\]

Explanation:

- The `¬S∧D₀` branch passes D₀ only when S equals 0.
- The `S∧D₁` branch passes D₁ only when S equals 1.
- OR combines the two branches; because the two selection conditions are mutually exclusive, only one branch is active at a time.

```mermaid
flowchart LR
    S[S] --> NS[NOT]
    S --> A2[AND]
    D0[D0] --> A1[AND]
    NS --> A1
    D1[D1] --> A2
    A1 --> O[OR]
    A2 --> O
    O --> Y[Y]
```

Truth table summarized by the select signal:

| S | D0 | D1 | Y |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

The table shows that when S equals 0, Y always equals D0; when S equals 1, Y always equals D1. This is a direct example of how a Boolean expression describes circuit behavior.

## 9. Combinational circuit example: half adder

A half adder adds two bits A and B, producing:

- Sum bit S.
- Carry bit C passed to the next higher bit position.

Expressions:

\[
S=A\oplus B,
\qquad C=A\land B.
\]

XOR produces the sum bit because the sum of two bits has value 1 when the two bits differ. AND produces the carry bit because only when both bits equal 1 does binary addition generate a carry bit.

| A | B | Sum S | Carry C |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

The circuit diagram consists of two parallel branches:

```mermaid
flowchart LR
    A[A] --> X[XOR]
    B[B] --> X
    X --> S[Sum S]
    A --> G[AND]
    B --> G
    G --> C[Carry C]
```

For example, when `A=B=1`, we have `S=0`, `C=1`, representing the binary result `10₂`, which equals `1+1=2`.

## 10. From logic requirements to circuits

When designing a circuit from a verbal description, do not draw gates immediately. Convert the requirement into a Boolean function first:

1. Identify the input and output signals.
2. Write the output condition in words for each case.
3. Build a truth table covering all input combinations.
4. Write the Boolean expression from the truth table.
5. Convert the expression into a gate diagram.
6. Simplify the expression if possible.
7. Verify that the transformed circuit has the same truth table as the original requirement.

For example, the requirement "turn on light Y when switch A is on and sensor B detects, or when emergency signal C is on" is modeled as:

\[
Y=(A\land B)\lor C.
\]

The circuit requires one AND gate for A,B and one OR gate combining the result with C. A truth table helps check all eight cases of the three inputs.

### Sum of products and product of sums forms

A Boolean function can be written in two common forms:

- **Sum of Products (SOP):** OR of AND terms, for example `(A∧B)∨(¬A∧C)`.
- **Product of Sums (POS):** AND of OR terms, for example `(A∨B)∧(¬A∨C)`.

Both forms can be constructed from a truth table:

- SOP takes the rows with output equal to 1; each row creates a minterm.
- POS takes the rows with output equal to 0; each row creates a maxterm.

Canonical forms help systematically convert from specifications to expressions, especially when the number of variables is not too large. They can then be simplified to reduce gate count or logic levels.

## 11. Boolean equivalence and circuit equivalence

Two expressions E₁ and E₂ are Boolean equivalent if:

\[
\forall\text{ input combinations},\quad E_1=E_2.
\]

Notation:

\[
E_1\equiv E_2.
\]

If two circuits have the same inputs and produce the same output for every input combination, they are **logically equivalent**. They may differ in gate count, number of levels, delay, power, or wiring layout.

Boolean algebra proves functional equivalence; it does not automatically prove that two circuits have the same speed or power consumption. Those physical factors require separate circuit modeling and analysis.

### Using truth tables to verify equivalence

To compare two expressions with n variables:

1. List all `2ⁿ` input combinations.
2. Compute the output of the first expression.
3. Compute the output of the second expression.
4. Compare row by row.

If every row matches, the two expressions are equivalent. With many variables, algebraic transformation can be used for proof instead of building a large table; however, truth tables remain a clear finite verification method.

## 12. Combinational circuits and sequential circuits

The examples in this lesson are **combinational circuits**: the output at any moment depends only on the current inputs. Mathematically, a combinational circuit represents a Boolean function from an input vector to an output vector.

In contrast, a **sequential circuit** has state-storage elements such as flip-flops or registers. The output may depend on both current inputs and previous state. In that case, the model is not just a static Boolean function; states and state-transition rules must also be described.

For example, an AND gate is a combinational circuit. A binary counter needs to store its previous count value, so it is a sequential circuit. Boolean algebra is still used to describe next-state logic, but it must be combined with a state model to describe the complete behavior.

## 13. Common mistakes

- **Confusing OR with XOR:** OR outputs 1 when both inputs are 1; XOR outputs 0 in that case.
- **Misreading operator precedence:** add parentheses before drawing the circuit.
- **Misplacing NOT:** `¬(A∧B)` differs from `¬A∧B`; negation acts on the exact expression within its scope.
- **Omitting input combinations:** a truth table of n variables must have `2ⁿ` rows.
- **Drawing edges as if a gate output were an original input:** name intermediate signals and connect according to computation flow.
- **Assuming two expressions that look different mean circuits with different functions:** compare Boolean functions, not just visual diagrams.
- **Simplifying while dropping a condition:** every transformation must be equivalent across all input combinations.
- **Thinking NAND is AND:** NAND is the negated output of AND; NOR is the negated output of OR.
- **Using De Morgan's law without negating each input:** when negating AND/OR, switch AND to OR or OR to AND and negate all operands.
- **Equating combinational circuits with sequential circuits:** circuits with memory require state descriptions, not just a truth table of current inputs.
- **Assuming logically equivalent circuits have identical physical performance:** gate count, delay, and power may differ.

## 14. Procedure for checking a logic circuit

When given an expression or gate diagram, check:

1. Have all input variables been declared?
2. Does each gate have the right operation type and the right number of inputs?
3. Are negation signals placed with the right scope?
4. Are intermediate outputs connected in the right order?
5. Does the expression derived from the circuit match the required expression?
6. Does the truth table cover all input combinations?
7. If simplified, is the new expression equivalent to the original expression?
8. Does the problem involve memory state or depend only on current inputs?

| Component to check | Question |
|---|---|
| Gate | AND, OR, NOT, XOR, or combined gate? |
| Negation scope | Does NOT apply to one variable or the entire expression? |
| Connections | Which output feeds into the next gate? |
| Truth table | Have all `2ⁿ` combinations been checked? |
| Equivalence | Does every output match the specification? |
| State | Does the circuit have memory or not? |

## 15. Self-check exercises

**Exercise 1 – Truth table.** Construct the truth table for `Y=¬A∨B`. Identify the rows where Y equals 0.

**Exercise 2 – Distinguishing OR and XOR.** With two inputs A and B, construct the truth tables for OR and XOR. Point out the unique combination where the two gates yield different results.

**Exercise 3 – Expression to circuit.** Draw the gate diagram for `Y=(A∨B)∧¬C`. Clearly label the intermediate output of each gate.

**Exercise 4 – Reading a circuit into an expression.** A NAND gate receives A and B; the NAND output is fed into an OR gate together with signal C. Write the Boolean expression of the output and construct the truth table.

**Exercise 5 – De Morgan.** Use De Morgan's laws to transform `¬((A∨B)∧C)` into an expression where NOT, AND, and OR only apply directly to variables (with NOT on individual variables). Draw the corresponding circuit.

**Exercise 6 – Circuit simplification.** Simplify `Y=(A∧B)∨(A∧¬B)`. Draw or describe the circuit before and after simplification; explain why the two circuits are equivalent.

**Exercise 7 – Data selector.** Write the truth table and expression for a 2:1 MUX with select signal S, data D0 and D1. Explain the output when S equals 0 and when S equals 1.

**Exercise 8 – Half adder.** Given two bits A,B. Write the sum and carry output expressions; construct the truth table and explain why XOR is needed for the sum and AND for the carry.

**Comprehensive exercise:** An alarm system outputs signal Y when door A is open and motion sensor B is triggered, or emergency button C is pressed. Write the Boolean expression; build a full eight-row truth table; construct the gate diagram; then use Boolean algebra laws to check if it can be simplified further. State how to test the circuit by applying every input combination one by one.

A Boolean expression is the mathematical description of a logical function; a logic gate is the element implementing each operation; a circuit is how gates are connected to compute a complete Boolean function. When converting back and forth between expressions and circuits, preserve exact operation scopes, verify with truth tables, and simplify only using equivalent identities.
