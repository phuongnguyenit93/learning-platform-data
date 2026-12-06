# Minterms, maxterms, and canonical normal forms

In the **Computer Science Mathematical Foundations** module, Boolean algebra describes functions taking values `0` or `1` and serves as the foundation for designing logic circuits, controllers, and conditional expressions in programs. A Boolean function can be represented by an expression, a truth table, or a circuit. **Minterms** and **maxterms** provide a canonical representation: each minterm corresponds to exactly one row with output `1`, while each maxterm corresponds to exactly one row with output `0`. From there, we systematically construct sum-of-products and product-of-sums forms.

## 1. Review of Boolean operations

A Boolean variable takes only one of two values `0` (false) or `1` (true). The three basic operations are:

| Operation | Notation | Meaning |
|---|---|---|
| NOT | `¬x` or `x'` | Inverts the value of `x` |
| AND | `x ∧ y` or `xy` | Equals `1` when both inputs equal `1` |
| OR | `x ∨ y` or `x + y` | Equals `1` when at least one input equals `1` |

In this lesson, `+` denotes OR, multiplication or juxtaposition denotes AND, and an apostrophe on `x'` denotes NOT. Thus `x'y` means `¬x ∧ y`.

A Boolean function `f` of `n` variables is a mapping:

```text
f: {0,1}^n → {0,1}
```

With `n` variables, there are `2^n` input combinations and the truth table has `2^n` rows. Each row is a specific assignment to all variables.

## 2. Literals, products, and sums

A **literal** is a Boolean variable or its complement. For example, for variable `x`, the two literals are `x` and `x'`.

A **product of literals** is the AND of one or more literals, for example `x'yz`. This product equals `1` when all literals in the product equal `1`.

A **sum of literals** is the OR of one or more literals, for example `x + y' + z`. This sum equals `0` when all literals in the sum equal `0`.

In Boolean expressions:

- A product joined with other products by OR forms a **sum of products** (SOP).
- A sum joined with other sums by AND forms a **product of sums** (POS).

For canonical representation, each product or sum will contain exactly one literal for every variable of the function.

## 3. Minterms

For `n` Boolean variables `x₁, x₂, ..., xₙ`, a **minterm** is the AND of exactly `n` literals, in which each variable appears exactly once, in uncomplemented or complemented form.

For example, with three variables `x, y, z`, minterms have forms such as:

```text
x'y'z,  x'yz,  xy'z',  xyz
```

Each minterm equals `1` at exactly one input combination and equals `0` at all other combinations. Therefore, with `n` variables there are exactly `2^n` minterms.

### 3.1. Rule for forming a minterm from a row

To form the minterm corresponding to a truth table row:

- If the variable in that row equals `1`, use the uncomplemented literal of the variable.
- If the variable in that row equals `0`, use the complemented literal of the variable.
- Join all literals with AND.

For example, the row `x=0, y=1, z=0` gives the minterm:

```text
x' y z'
```

Only at row `010` do we have `x'=1`, `y=1`, `z'=1`, so the product equals `1`. At any other row, at least one literal will equal `0`.

### 3.2. Minterm index

We usually number rows by treating the variable values in the chosen order as a binary number. With variable order `x, y, z`, row `010` has binary index `010₂ = 2`, so the corresponding minterm is denoted `m₂`.

With three variables in the order `x, y, z`:

| Index `i` | Row `xyz` | Minterm `mᵢ` |
|---:|:---:|---|
| 0 | 000 | `x'y'z'` |
| 1 | 001 | `x'y'z` |
| 2 | 010 | `x'yz'` |
| 3 | 011 | `x'yz` |
| 4 | 100 | `xy'z'` |
| 5 | 101 | `xy'z` |
| 6 | 110 | `xyz'` |
| 7 | 111 | `xyz` |

The variable order must be kept consistent when assigning indices. If the order is changed from `xyz` to `zyx`, the index of the same assignment may change.

## 4. Maxterms

For `n` Boolean variables, a **maxterm** is the OR of exactly `n` literals, in which each variable appears exactly once.

Each maxterm equals `0` at exactly one input combination and equals `1` at all other combinations. With `n` variables there are exactly `2^n` maxterms.

### 4.1. Rule for forming a maxterm from a row

To form a maxterm that equals `0` at a specific row:

- If the variable in that row equals `0`, use the uncomplemented literal of the variable.
- If the variable in that row equals `1`, use the complemented literal of the variable.
- Join the literals with OR.

For example, the row `x=0, y=1, z=0` gives the maxterm:

```text
(x + y' + z)
```

At row `010`, all three literals equal `0`, so the sum equals `0`. At every other row, at least one literal equals `1`, so the sum equals `1`.

### 4.2. Maxterm index

The maxterm corresponding to row index `i` is denoted `Mᵢ`. With variable order `x, y, z`:

| Index `i` | Row `xyz` | Maxterm `Mᵢ` |
|---:|:---:|---|
| 0 | 000 | `(x + y + z)` |
| 1 | 001 | `(x + y + z')` |
| 2 | 010 | `(x + y' + z)` |
| 3 | 011 | `(x + y' + z')` |
| 4 | 100 | `(x' + y + z)` |
| 5 | 101 | `(x' + y + z')` |
| 6 | 110 | `(x' + y' + z)` |
| 7 | 111 | `(x' + y' + z')` |

The rule for choosing literals of a maxterm is opposite to that of a minterm: a variable equal to `0` uses the uncomplemented form, and a variable equal to `1` uses the complemented form. This guarantees the sum equals `0` only at the exact row being represented.

## 5. Relationship between minterms and maxterms

Minterm `mᵢ` equals `1` only at row `i`; maxterm `Mᵢ` equals `0` only at row `i`. Therefore the two expressions are complements of each other:

```text
Mᵢ = (mᵢ)'
mᵢ = (Mᵢ)'
```

Example with row `010`:

```text
m₂ = x' y z'
M₂ = x + y' + z
```

By De Morgan's law:

```text
(x' y z')' = x + y' + z
```

Thus `M₂ = (m₂)'`.

## 6. Canonical sum of minterms (canonical SOP)

Every Boolean function can be represented as the OR of all minterms corresponding to the rows where the function takes value `1`. This form is called **canonical sum of products**.

If `f` equals `1` at the rows with indices in set `I`, we write:

```text
f = Σ m(I) = Σ mᵢ, với i ∈ I
```

For example, if a three-variable function equals `1` at rows `001`, `010`, and `111`, we have:

```text
f(x,y,z) = Σm(1, 2, 7)
         = m₁ + m₂ + m₇
         = x'y'z + x'yz' + xyz
```

Checking row by row:

- Row `001`: `m₁=1`, so `f=1`.
- Row `010`: `m₂=1`, so `f=1`.
- Row `111`: `m₇=1`, so `f=1`.
- All other rows: all three minterms equal `0`, so `f=0`.

### 6.1. Why does canonical SOP always represent the function accurately?

For each row where `f=1`, the minterm of that row equals `1`; hence the OR of these minterms equals `1` at that row. At a row where `f=0`, none of the selected minterms equals `1`, because each minterm is true only at its own row. Therefore the OR equals `0` at that row.

Since the expression and the function have the same value on every row, they are equivalent.

## 7. Canonical product of maxterms (canonical POS)

Every Boolean function can also be represented as the AND of all maxterms corresponding to the rows where the function takes value `0`. This form is called **canonical product of sums**.

If `f` equals `0` at the rows with indices in set `J`, we write:

```text
f = Π M(J) = Π Mⱼ, với j ∈ J
```

With the example from the previous section, `f=1` at indices `1, 2, 7`, so `f=0` at indices `0, 3, 4, 5, 6`. Therefore:

```text
f(x,y,z) = ΠM(0, 3, 4, 5, 6)
         = M₀ M₃ M₄ M₅ M₆
         = (x+y+z)
           (x+y'+z')
           (x'+y+z)
           (x'+y+z')
           (x'+y'+z)
```

At each row where `f=0`, the corresponding maxterm equals `0`, so the entire product equals `0`. At a row where `f=1`, all selected maxterms equal `1`, so the product equals `1`.

### 7.1. Why does canonical POS always represent the function accurately?

Each maxterm `Mⱼ` equals `0` only at row `j`. Therefore at a row where `f=0`, the product has the corresponding factor equal to `0`. At a row where `f=1`, no maxterm in the product equals `0`, so every factor equals `1` and the product equals `1`.

Hence canonical POS has the same truth table as the original function.

## 8. Rules for choosing SOP or POS from a truth table

Given the truth table of function `f`:

1. List the rows with output `1`; create a minterm for each row; OR the minterms to obtain canonical SOP.
2. List the rows with output `0`; create a maxterm for each row; AND the maxterms to obtain canonical POS.
3. Use the same variable order when indexing the rows.
4. Verify the expression by substituting each row or comparing truth tables.

SOP is convenient when the number of rows with output `1` is small; POS is convenient when the number of rows with output `0` is small. However, canonical forms can be long because every term contains all variables, regardless of whether the expression can be simplified.

## 9. Complete example from a truth table

Consider the three-variable function `f(x,y,z)` with the truth table:

| `x` | `y` | `z` | `f` | Index |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 0 | 1 | 2 |
| 0 | 1 | 1 | 0 | 3 |
| 1 | 0 | 0 | 0 | 4 |
| 1 | 0 | 1 | 0 | 5 |
| 1 | 1 | 0 | 0 | 6 |
| 1 | 1 | 1 | 1 | 7 |

The rows with output `1` have indices `1, 2, 7`, so:

```text
f = Σm(1, 2, 7)
  = x'y'z + x'yz' + xyz
```

The rows with output `0` have indices `0, 3, 4, 5, 6`, so:

```text
f = ΠM(0, 3, 4, 5, 6)
  = (x+y+z)(x+y'+z')(x'+y+z)
    (x'+y+z')(x'+y'+z)
```

The two expressions have different forms yet represent the same Boolean function. One expression is an OR of products, and the other is an AND of sums.

## 10. Canonical forms and simplified normal forms

We must distinguish **full canonical forms** from ordinary SOP/POS forms:

- In canonical SOP, each product (minterm) contains exactly one literal for every variable.
- In canonical POS, each sum (maxterm) contains exactly one literal for every variable.
- In simplified SOP/POS, a product or sum may contain only a subset of the variables.

For example, with three variables `x,y,z`:

```text
g = xy + z
```

`g` is an SOP, but not a canonical SOP because the product `xy` is missing variable `z`, and the product `z` is missing variables `x` and `y`. To convert to canonical SOP, terms missing variables must be expanded using identities such as `z = z(x + x')(y + y')`.

In another example, with two variables `x,y`, the expression `x'y + xy` is the canonical SOP of the function `f=y`; after simplifying to `y`, we get a shorter expression, but it is no longer in canonical SOP form because the product contains only one of the two variables.

Canonical forms are deterministic given the truth table and chosen variable order. Simplified forms can be shorter, but multiple equivalent expressions may exist representing the same function.

## 11. Converting between the two canonical forms

A function can be converted from canonical SOP to canonical POS by identifying the remaining rows in the truth table:

- The chosen minterm indices are the set of rows with `f=1`.
- The chosen maxterm indices are the set of rows with `f=0`.
- These two index sets are disjoint and their union is the entire `{0,1,...,2^n−1}`.

If:

```text
f = Σm(1, 2, 7)
```

with three variables, then the remaining rows are `0,3,4,5,6`, therefore:

```text
f = ΠM(0, 3, 4, 5, 6)
```

These two index sets are always disjoint and together form all of `{0,1,...,2^n−1}`. Thus, the same set of indices cannot be used for both canonical SOP and canonical POS of the same function.

## 12. Constant functions and boundary cases

With `n` variables:

- The constant function `0` has canonical SOP as the empty sum, by convention equal to `0`; canonical POS is the product of all `2^n` maxterms.
- The constant function `1` has canonical SOP as the sum of all `2^n` minterms; canonical POS is the empty product, by convention equal to `1`.

The conventions that an empty sum equals `0` and an empty product equals `1` match the identity-element roles of OR and AND.

If there is only one variable `x`, the two minterms are `x'`, `x`; the two maxterms are `x`, `x'`. The general rules still apply normally.

## 13. Minimizing expressions after obtaining canonical form

Canonical SOP/POS guarantees an accurate representation but is not necessarily minimal. To reduce the number of literals or logic gates, we can use Boolean algebra laws or Karnaugh maps.

Some commonly used laws:

```text
x + 0 = x             x · 1 = x
x + 1 = 1             x · 0 = 0
x + x = x             x · x = x
x + x' = 1            x · x' = 0
x + xy = x            x(x + y) = x
```

Example:

```text
f = x'y + xy
  = y(x' + x)
  = y · 1
  = y
```

Simplification does not change the function, only its representation. In circuit design, a shorter expression can often reduce gate count or complexity, though actual cost still depends on the gate library, delay, and design requirements.

## 14. Applications in computer science

**Combinational circuit design.** Each output function of a circuit can be described by a truth table, then converted to SOP or POS to build an AND-OR or OR-AND gate diagram.

**Decoders and selector circuits.** A minterm recognizes exactly one input combination, so minterms form the basis for building decoders and distinct selection signals.

**Conditions in programs.** A Boolean expression accurately describes a branching condition. SOP shows the sufficient cases for the condition to be true; POS shows the constraints that each group of conditions must satisfy.

**Checking logical equivalence.** Two expressions are equivalent when they have the same truth table. Converting both to canonical form or comparing their minterm/maxterm index sets is a systematic way to verify equivalence.

**Test generation.** Rows making the function evaluate to `1` or `0` provide concrete input tuples for testing a circuit or conditional function. With many variables, the truth table has `2^n` rows, so reduced testing or equivalence partitioning should be considered.

## 15. Procedure for constructing canonical forms from a truth table

Follow these steps:

1. Explicitly write the variable order, e.g. `x,y,z`; this order determines the binary indices.
2. List all `2^n` rows in ascending binary order.
3. Read the output `f` at each row.
4. For each row with `f=1`, form the minterm: bit `1` uses the uncomplemented variable, bit `0` uses the complemented variable.
5. OR all minterms to obtain canonical SOP and write `Σm(...)`.
6. For each row with `f=0`, form the maxterm: bit `0` uses the uncomplemented variable, bit `1` uses the complemented variable.
7. AND all maxterms to obtain canonical POS and write `ΠM(...)`.
8. Verify that both expressions yield the correct results on representative rows or check against the full truth table.

## 16. Common mistakes

1. **Reversing the minterm literal rule:** minterms use the uncomplemented variable when the bit is `1`, and the complemented variable when the bit is `0`.
2. **Reversing the maxterm literal rule:** maxterms use the uncomplemented variable when the bit is `0`, and the complemented variable when the bit is `1`.
3. **Confusing the minterm row with the maxterm row:** `mᵢ` equals `1` at row `i`, whereas `Mᵢ` equals `0` at row `i`.
4. **Using the wrong index:** indices depend on the chosen variable order; that order must be kept consistent.
5. **Confusing Σ and Π:** canonical SOP takes the rows with `f=1`; canonical POS takes the rows with `f=0`.
6. **Calling any SOP a canonical SOP:** full canonical form requires every product to have exactly one literal for every variable.
7. **Assuming SOP and POS must have the same number of terms:** the number of minterms is the number of `f=1` rows; the number of maxterms is the number of `f=0` rows.
8. **Forgetting constant function cases:** the empty sum equals `0`, and the empty product equals `1`.
9. **Assuming canonical forms are always minimal:** canonical forms guarantee completeness, not the fewest literals or gates.

## 17. Self-check

1. With three variables, how many minterms and maxterms exist? Answer: `2^3 = 8` of each type.
2. What is the minterm of row `x=1,y=0,z=1`? Answer: `xy'z`.
3. What is the maxterm that equals `0` at row `x=1,y=0,z=1`? Answer: `(x' + y + z')`.
4. What canonical SOP does a function equal to `1` at rows `0` and `3` have? Answer: `Σm(0,3) = x'y' + xy` with variable order `x,y`.
5. Which output rows does canonical POS take? Answer: rows with `f=0`.
6. Why is each minterm true at only one row? Because each variable's literal is chosen so that only the corresponding assignment makes all literals equal `1`.
7. Why is each maxterm false at only one row? Because only the corresponding assignment makes all literals in the sum equal `0`.
8. How does canonical SOP differ from simplified SOP? Each product in canonical SOP contains exactly one literal for every variable; simplified SOP may omit variables.
9. Is a canonical form necessarily minimal? No; it is a complete representation from the truth table, whereas minimization is a separate simplification goal.

Minterms and maxterms directly link each row of a truth table to a Boolean expression. Remember that a minterm takes value `1` only at the indexed row, and a maxterm takes value `0` only at that row; from these two rules, canonical SOP takes rows with output `1` while canonical POS takes rows with output `0`. This provides a systematic way to convert between truth tables and logic expressions.
