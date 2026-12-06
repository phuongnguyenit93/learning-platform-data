# Functional completeness of operator sets

In Boolean algebra, a set of operations is called **functionally complete** if the operations in that set can be combined to express every Boolean function with a finite number of inputs. This property answers the question: does a set of logic gates or a set of operations have enough expressive power to represent every logical computation?

For example, the set `AND`, `OR`, `NOT` is functionally complete. In particular, `NAND` alone or `NOR` alone is also sufficient to build every Boolean function. Conversely, having only `AND` and `OR` is not sufficient, because every expression formed is monotone and cannot represent negation. This concept is foundational for designing digital circuits, minimizing gate sets, designing expression languages, and analyzing the expressive power of computing systems.

## 1. Boolean functions and Boolean operations

The Boolean domain consists of two values:

\[
\mathbb{B}=\{0,1\},
\]

where `0` represents false and `1` represents true. An `n`-variable Boolean function is a mapping:

\[
f:\mathbb{B}^n\rightarrow\mathbb{B}.
\]

Examples with two variables:

- `AND`: `f(x,y)=x∧y` equals 1 only when both inputs equal 1.
- `OR`: `f(x,y)=x∨y` equals 1 when at least one input equals 1.
- `NOT`: `f(x)=¬x` inverts the input value.
- `XOR`: `f(x,y)=x⊕y` equals 1 when the two inputs differ.
- `NAND`: `f(x,y)=¬(x∧y)`.
- `NOR`: `f(x,y)=¬(x∨y)`.

An `n`-variable function has `2^n` input combinations. For each combination, the function chooses one of two output values, so the number of `n`-variable Boolean functions is:

\[
2^{2^n}.
\]

For instance, there are `2^(2²)=16` two-variable Boolean functions. A functionally complete set of operations must be capable of representing all of those functions, not just a few common ones.

## 2. Functionally complete sets of operations

Let `F` be a set of Boolean operations. We can build expressions by:

1. Using input variables.
2. Applying an operation in `F` to existing expressions.
3. Repeating finitely many times to build larger expressions.

The set `F` is **functionally complete** if for every Boolean function `f` of a finite number of variables, there exists an expression using only operations in `F` (and input variables) that accurately represents `f`.

In other words, every finite Boolean truth table can be realized by a formula or circuit using only operations in `F`.

Examples:

- `{AND, OR, NOT}` is functionally complete.
- `{NAND}` is functionally complete.
- `{NOR}` is functionally complete.
- `{AND, NOT}` is functionally complete because `OR` can be derived using De Morgan's law.
- `{OR, NOT}` is functionally complete because `AND` can be derived.
- `{AND, OR}` is not functionally complete because it cannot represent every Boolean function, such as `NOT`.

Completeness depends on which operations are allowed and on conventions regarding the constants `0` and `1`. In this section, unless stated otherwise, we consider formulas with input variables and operations that can be repeated arbitrarily; basic sets such as NAND and NOR can generate Boolean constants themselves when needed.

## 3. Why can `AND`, `OR`, `NOT` represent every Boolean function?

We prove this by representing an arbitrary function in disjunctive normal form (DNF, sum of products).

Given a Boolean function `f(x₁,...,xₙ)`. Consider each row of the truth table where the output equals 1. For a specific row, construct a **minterm** by:

- Using `xᵢ` if the input value at position `i` is 1.
- Using `¬xᵢ` if the input value at position `i` is 0.
- Joining all literals with `AND`.

That minterm equals 1 only at the input row under consideration. Taking the `OR` of all minterms corresponding to rows with output 1 yields an expression equal to `f` on all inputs.

For example, the XOR function has output 1 at two rows `(0,1)` and `(1,0)`. Its DNF is:

\[
x\oplus y=(\neg x\land y)\lor(x\land\neg y).
\]

The expression uses only `AND`, `OR`, `NOT`, so these three operations can represent XOR. The above argument applies to every Boolean function of finitely many variables; therefore `{AND, OR, NOT}` is functionally complete.

If the function is identically 0, we use constant 0; if the function is identically 1, we use constant 1. Constants can be viewed as 0-ary operations, or constructed from a variable `x`:

\[
0=x\land\neg x,\qquad 1=x\lor\neg x.
\]

Therefore, with at least one input variable, the constants can also be expressed using `{AND, OR, NOT}`.

## 4. Conjunctive normal form and disjunctive normal form

DNF is not the only representation. We can also use **conjunctive normal form** (CNF), which is an `AND` of maxterms.

To form the maxterm corresponding to an input row where `f` equals 0:

- Using `xᵢ` if the input value at position `i` is 0.
- Using `¬xᵢ` if the input value at position `i` is 1.
- Joining the literals with `OR`.

That maxterm equals 0 only at the row under consideration. Taking the `AND` of all maxterms corresponding to rows with output 0 yields `f`.

For example, XOR has output 0 at `(0,0)` and `(1,1)`, so one CNF form is:

\[
x\oplus y=(x\lor y)\land(\neg x\lor\neg y).
\]

DNF is convenient when there are few rows with output 1; CNF is convenient when there are few rows with output 0. Both prove that `AND`, `OR`, `NOT` are sufficient to represent every Boolean function.

## 5. NAND alone is still functionally complete

Definition of NAND:

\[
x\uparrow y=\neg(x\land y).
\]

We can construct the three basic operations using only NAND.

**Negation:** tie both NAND inputs to the same variable:

\[
\boxed{\neg x=x\uparrow x.}
\]

**AND:** NAND the NAND result with itself once more:

\[
\boxed{x\land y=(x\uparrow y)\uparrow(x\uparrow y).}
\]

**OR:** use De Morgan's law:

\[
\boxed{x\lor y=(x\uparrow x)\uparrow(y\uparrow y).}
\]

Thus, with NAND alone we can construct `NOT`, `AND`, `OR`. Since `{AND, OR, NOT}` is already functionally complete, `{NAND}` is also functionally complete.

### Verification via truth table

| `x` | `y` | `x NAND y` | `x OR y` built from NAND |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 |

NAND is often called a **universal gate** because it alone can be used to build any finite Boolean logic circuit.

## 6. NOR alone is still functionally complete

Definition of NOR:

\[
x\downarrow y=\neg(x\lor y).
\]

Similarly to NAND, we can construct the basic operations:

**Negation:**

\[
\boxed{\neg x=x\downarrow x.}
\]

**OR:**

\[
\boxed{x\lor y=(x\downarrow y)\downarrow(x\downarrow y).}
\]

**AND:**

\[
\boxed{x\land y=(x\downarrow x)\downarrow(y\downarrow y).}
\]

Since NOR can also construct `NOT`, `OR`, `AND`, NOR alone is a functionally complete set of operations.

NAND and NOR are both binary operations, yet on their own they are sufficient to represent every Boolean function. In circuit design, this allows building systems from a single basic gate type, although gate count and circuit depth may differ from using multiple gate types.

## 7. Other functionally complete sets of operations

### `{AND, NOT}`

By De Morgan's law:

\[
x\lor y=\neg(\neg x\land\neg y).
\]

Thus, `OR` is constructed from `AND` and `NOT`. The set `{AND, NOT}` derives `{AND, OR, NOT}`, so it is functionally complete.

### `{OR, NOT}`

Similarly:

\[
x\land y=\neg(\neg x\lor\neg y).
\]

Hence `{OR, NOT}` is also functionally complete.

### `{IMPLIES, FALSE}`

Implication is defined as:

\[
x\rightarrow y=\neg x\lor y.
\]

If constant `0` (FALSE) is available, we can construct negation:

\[
\neg x=x\rightarrow0.
\]

Once we have `NOT` and `IMPLIES`, we can construct `OR`:

\[
x\lor y=(\neg x)\rightarrow y.
\]

Since `AND` can be derived using De Morgan's law, the set `{IMPLIES, FALSE}` is functionally complete. The constant `FALSE` is essential in this set; using `IMPLIES` alone, every resulting formula evaluates to 1 when all input variables equal 1, so it cannot represent the negation function.

## 8. Sets of operations that are not functionally complete

Not every set containing familiar logical operations is functionally complete. We need to find a property preserved by every constructible expression, while some Boolean function fails to preserve that property.

### Only AND and OR

Both `AND` and `OR` are monotone: if one or more inputs increase from 0 to 1, the output cannot decrease from 1 to 0. Composing monotone functions using `AND` or `OR` still produces a monotone function.

Negation `NOT` is not monotone because `0≤1` yet `¬0=1` is greater than `¬1=0`. Therefore `{AND, OR}` cannot represent `NOT`, and hence is not functionally complete.

### Only XOR and constants

Expressions built from XOR, variables, and constants all have affine form:

\[
f(x_1,\ldots,x_n)=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n,
\]

where `c,aᵢ∈{0,1}`. They cannot represent two-variable `AND`, because `x∧y` does not have affine form. Therefore this set is not functionally complete.

### Only AND

AND preserves the value 0: if all inputs equal 0, the output equals 0. Every expression using only AND also preserves 0, whereas constant 1 and the `NOT` function do not have this property. Thus AND alone is not functionally complete.

## 9. Post's criterion for testing functional completeness

For an arbitrary set of Boolean functions, Post's theorem provides a general criterion: a set of operations `F` is functionally complete if and only if `F` is not wholly contained in any of the following five classes of functions closed under composition.

### 0-preserving (`T₀`)

An `n`-variable function is 0-preserving if:

\[
f(0,0,\ldots,0)=0.
\]

For example, `AND` and `OR` are 0-preserving; `NAND` is not 0-preserving because `NAND(0,0)=1`.

### 1-preserving (`T₁`)

A function is 1-preserving if:

\[
f(1,1,\ldots,1)=1.
\]

For example, `AND` and `OR` are 1-preserving; `NAND` is not 1-preserving because `NAND(1,1)=0`.

### Monotone (`M`)

A function `f` is monotone if for any two input vectors `u,v` satisfying `uᵢ≤vᵢ` in every position, we have:

\[
f(u)\le f(v).
\]

`AND` and `OR` are monotone. `NOT` and `NAND` are not monotone.

### Self-dual (`S`)

A function is self-dual if inverting all inputs also inverts the output:

\[
f(\neg x_1,\ldots,\neg x_n)=\neg f(x_1,\ldots,x_n).
\]

### Affine (`L`)

A function is affine if it can be written as a linear XOR possibly with a constant:

\[
f(x_1,\ldots,x_n)=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n.
\]

For example, `XOR`, `NOT`, and constants are affine; two-variable `AND` is not affine.

### How to apply the criterion

Post's theorem states that `F` is functionally complete if and only if:

- At least one function in `F` is not 0-preserving.
- At least one function in `F` is not 1-preserving.
- At least one function in `F` is not monotone.
- At least one function in `F` is not self-dual.
- At least one function in `F` is not affine.

The functions witnessing the five conditions can be different elements of `F`. A single function is not required to violate all five classes.

For example, the set `{NAND}` satisfies all five conditions: NAND is not 0-preserving, not 1-preserving, not monotone, not self-dual, and not affine. Therefore Post's criterion concludes that `{NAND}` is functionally complete.

This criterion is useful when the set of operations has many components or cannot easily be transformed directly into `AND`, `OR`, `NOT`. For small sets, directly constructing the three basic operations is usually easier to understand.

## 10. Comparison of some operation sets

| Operation set | Functionally complete? | Reason or derivation |
|---|---:|---|
| `{AND, OR, NOT}` | Yes | Represents every function via DNF or CNF |
| `{NAND}` | Yes | Can construct NOT, AND, OR |
| `{NOR}` | Yes | Can construct NOT, OR, AND |
| `{AND, NOT}` | Yes | Constructs OR via De Morgan |
| `{OR, NOT}` | Yes | Constructs AND via De Morgan |
| `{IMPLIES, FALSE}` | Yes | Constructs NOT, OR, then AND |
| `{AND, OR}` | No | Every constructible function is monotone |
| `{XOR, NOT}` | No | Every constructible function is affine |
| `{AND}` | No | 0-preserving and monotone |
| `{OR}` | No | 1-preserving and monotone |

## 11. From functional completeness to logic circuits

A Boolean expression can be viewed as a combinational circuit. Each operation is a gate, wires carry Boolean values, and inputs can be used multiple times.

For example, XOR can be built from NAND:

\[
t=x\uparrow y,
\]

\[
x\oplus y=(x\uparrow t)\uparrow(y\uparrow t).
\]

This expression uses four NAND gates. Each case can be verified:

| `x` | `y` | `t=NAND(x,y)` | `NAND(x,t)` | `NAND(y,t)` | XOR result |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 1 | 0 |
| 0 | 1 | 1 | 1 | 0 | 1 |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 | 1 | 0 |

Functional completeness guarantees that a circuit can be constructed for the desired function, but does not guarantee that the circuit has the smallest gate count, lowest delay, or lowest power consumption. Circuit optimization is a separate problem depending on the gate set, fan-in, expression sharing, and hardware technology.

## 12. Applications in computer science

### Digital circuit design

If a hardware library only has NAND gates, a designer can still build any Boolean combinational circuit. This is useful when a single gate type is readily available, easy to fabricate, or has better electrical characteristics in a specific technology.

### Expression normalization in compilers

A compiler or expression optimizer can transform a logical expression into DNF, CNF, or a target operation set. For example, an expression using `OR` can be rewritten using `NAND` via De Morgan's law. The transformation must preserve the truth table.

### Language and DSL design

A condition-description language may provide a minimal yet functionally complete set of operations. The compiler then implements the remaining operations using the base operations. However, a minimal set by count is not necessarily optimal for readability or execution cost.

### Equivalence verification

Two Boolean expressions are equivalent if they produce the same output for all input combinations. This can be checked by truth tables for a small number of variables, or by using SAT/BDD and verification techniques for large circuits. Functional completeness ensures an operation set can express the formulas to be verified, whereas the equivalence problem determines whether two representations share the same semantics.

## 13. Procedure for evaluating an operation set

When asked whether a set of operations is functionally complete, follow this sequence:

1. **List the allowed operations and constants:** determine arities and whether `0`, `1` are permitted.
2. **Try constructing the basic set:** find ways to express `NOT`, `AND`, `OR` from the given operations.
3. **Use DNF/CNF:** if all three basic operations are obtained, completeness is proved.
4. **If not yet constructed:** look for a closure property preserved by every operation in the set, while some Boolean function does not preserve it.
5. **Apply Post's criterion:** check the five classes `T₀`, `T₁`, `M`, `S`, `L` if a general criterion is needed.
6. **Separate expressiveness from cost:** concluding functional completeness does not mean the implementation is optimal.

A proof of non-completeness is often shorter: simply show that every expression in the set is restricted by some property and give a function that lacks that property.

## 14. Common mistakes

**Assuming many operations guarantee functional completeness.** The number of operations does not determine completeness; what matters is the ability to express distinct functions.

**Confusing functional completeness with being able to compute a few common operations.** An operation set must represent every finite Boolean function, not just AND, OR, or XOR.

**Forgetting Boolean constants in a base set.** `{IMPLIES, FALSE}` is functionally complete, but that conclusion uses the FALSE constant. If the context does not allow constants, it must be rechecked.

**Assuming AND and OR suffice because they can be combined arbitrarily.** Every expression using only AND/OR remains monotone; they cannot express NOT.

**Confusing NAND with AND.** NAND is the negation of AND. It is precisely the negation layer that gives NAND broader expressive power than AND.

**Interpreting functional completeness as hardware efficiency.** Functional completeness only speaks to expressive power; gate count, depth, delay, and power are separate optimization criteria.

**Applying Post's criterion while missing one of the five classes.** To conclude functional completeness, one must prove the set is not contained in each of `T₀`, `T₁`, `M`, `S`, `L`.

## 15. Self-check

1. What does it mean for an operation set to be functionally complete?
2. Why can `{AND, OR, NOT}` represent every Boolean function?
3. Express `NOT x`, `x AND y`, and `x OR y` using only NAND.
4. Express `AND` using only NOR.
5. Why is `{AND, OR}` not functionally complete?
6. Which function class in Post's criterion restricts `{XOR, NOT}`?
7. List the five classes in Post's criterion.
8. Why is `{IMPLIES, FALSE}` functionally complete?
9. Does a functionally complete set guarantee that the resulting circuit is optimal?
10. Why is NAND called a universal logic gate?

**Suggested answers:**

1. Every finite Boolean function can be formed by combining operations in the set.
2. Every function can be represented in DNF or CNF, using only AND, OR, NOT, and constants.
3. `NOT x = NAND(x,x)`; `AND(x,y)=NAND(NAND(x,y),NAND(x,y))`; `OR(x,y)=NAND(NAND(x,x),NAND(y,y))`.
4. `AND(x,y)=NOR(NOR(x,x),NOR(y,y))`.
5. Both AND and OR are monotone, so every constructible expression is monotone; NOT is not monotone.
6. The affine class `L`; both XOR and NOT have affine form.
7. 0-preserving (`T₀`), 1-preserving (`T₁`), monotone (`M`), self-dual (`S`), and affine (`L`).
8. `NOT x = x → FALSE`; then use implication and negation to build OR, and then build AND via De Morgan's law.
9. No. Completeness only guarantees expressiveness; optimizing gates, depth, and power are separate concerns.
10. Because using NAND alone, one can construct NOT, AND, OR and thereby express every Boolean function.

## Conclusion

A functionally complete set of Boolean operations can represent every Boolean function with a finite number of inputs. DNF and CNF prove that `AND`, `OR`, `NOT` form a complete basis; De Morgan's identities show that NAND or NOR alone is also sufficient. Conversely, sets that produce only monotone or affine functions are not functionally complete. Post's criterion classifies expressive limits via five classes: 0-preserving, 1-preserving, monotone, self-dual, and affine. In computer science, functional completeness supports circuit design, expression normalization, and logic language design, but must be distinguished from implementation efficiency.
