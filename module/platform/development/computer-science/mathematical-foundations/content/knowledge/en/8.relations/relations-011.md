# Congruence relations compatible with operations

In the **Relations** chapter, this lesson presents how a relation on a set can be preserved when operations are applied. We call this **compatibility with operations**. This concept connects relation theory with algebraic structures, especially compatible equivalence relations (congruences), operations on equivalence classes, and constructing quotient structures.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures. Compatible relations help determine when an object can be replaced by an equivalent object in a computation while the result still preserves the same relation; this is the foundation for defining operations on equivalence classes, modular arithmetic, and structure-preserving transformations.

After this lesson, learners can:

- Define a relation compatible with a unary or n-ary operation.
- Check whether a relation is preserved by addition, multiplication, or another operation.
- Distinguish a compatible relation from an equivalence relation and a congruence relation.
- Explain why a compatible equivalence relation allows defining operations on equivalence classes.
- Prove the compatibility of congruence modulo with arithmetic operations.
- Detect when an operation on equivalence classes is not well-defined due to lack of compatibility.
- Relate compatibility to algebraic transformations and structural modeling in computer science.

## 1. Relations and operations on a set

Let `A` be a set. A binary relation `R` on `A` is a subset of `A × A`. If `(a,b) ∈ R`, we write `a R b`.

A **`k`-ary operation** on `A` is a function:

\[
f:A^k\to A.
\]

A unary operation takes one argument, such as negation `neg(a)=-a`. A binary operation takes two arguments, such as addition `+(a,b)=a+b` or multiplication `×(a,b)=ab`. A ternary operation takes three arguments, and so on.

A relation and an operation can exist independently. The question of this lesson is: if the inputs are related by `R` position by position, does the output after applying the operation still satisfy the relation `R`?

## 2. Definition of a relation compatible with an operation

Given a relation `R` on `A` and a `k`-ary operation `f:A^k → A`. We say `R` is **compatible with `f`** if:

\[
\forall a_1,\ldots,a_k,b_1,\ldots,b_k\in A,
\]

\[
\left(\bigwedge_{i=1}^{k} a_i R b_i\right)
\Rightarrow
f(a_1,\ldots,a_k)\;R\;f(b_1,\ldots,b_k).
\]

In words: if each pair of corresponding arguments satisfies the relation `R`, then the two results obtained when applying the same operation must also satisfy the relation `R`.

For a binary operation `⋆`, the condition becomes:

\[
a R b\land c R d
\quad\Rightarrow\quad
a\star c\;R\;b\star d.
\]

For a unary operation `g`, the condition is:

\[
a R b\quad\Rightarrow\quad g(a)\;R\;g(b).
\]

This definition requires the property to hold for **all** arguments in the domain, not just a few test cases. If a structure has multiple operations, we say `R` is compatible with the structure when it is compatible with each specified operation in that structure.

## 3. Compatibility differs from equivalence relations

The two concepts often appear together but answer two different questions:

| Concept | Condition | Meaning |
|---|---|---|
| Equivalence relation | Reflexive, symmetric, transitive | Partitions a set into classes of objects regarded as equivalent |
| Relation compatible with an operation | Related inputs yield related outputs | The operation preserves the relation |
| Congruence relation | Both an equivalence relation and compatible with the operations under consideration | Consistent operations can be constructed on the equivalence classes |

A compatible relation is not necessarily an equivalence relation. Conversely, an equivalence relation is not automatically compatible with every operation.

For example, the relation `≤` on `ℤ` is compatible with addition in the sense that:

\[
a\le b\land c\le d
\quad\Rightarrow\quad
a+c\le b+d.
\]

However, `≤` is not symmetric, so it is neither an equivalence relation nor a congruence relation.

An equivalence relation may fail to be compatible with an operation. We will see this via the "having the same absolute value" relation in the counterexample section.

## 4. Example 1: congruence modulo is compatible with addition

Let `n` be a positive integer. On the set of integers `ℤ`, define:

\[
a\equiv b\pmod n
\quad\Longleftrightarrow\quad
n\mid(a-b).
\]

This means the difference `a-b` is divisible by `n`. The congruence modulo `n` relation is an equivalence relation on `ℤ`.

We prove that this relation is compatible with addition. Suppose:

\[
a\equiv b\pmod n,
\qquad c\equiv d\pmod n.
\]

By definition, there exist integers `r,s` such that:

\[
a-b=nr,\qquad c-d=ns.
\]

Then:

\[
(a+c)-(b+d)
=(a-b)+(c-d)
=nr+ns
=n(r+s).
\]

Since `r+s ∈ ℤ`, the difference `(a+c)-(b+d)` is divisible by `n`. Therefore:

\[
\boxed{a+c\equiv b+d\pmod n.}
\]

Thus congruence modulo `n` is compatible with addition.

**Numerical example:** modulo 5, we have `7 ≡ 2 (mod 5)` and `8 ≡ 3 (mod 5)`. Adding the corresponding sides:

\[
7+8=15\equiv 2+3=5\equiv0\pmod5.
\]

Two choices of representatives for the same two residue classes give results in the same residue class.

## 5. Example 2: congruence modulo is compatible with multiplication

Continuing to suppose:

\[
a\equiv b\pmod n,
\qquad c\equiv d\pmod n.
\]

We can write:

\[
ac-bd=a(c-d)+d(a-b).
\]

Since `n` divides `c-d` and `a-b`, `n` also divides `a(c-d)` and `d(a-b)`. The sum of two numbers divisible by `n` is still divisible by `n`. Therefore:

\[
n\mid(ac-bd),
\]

or:

\[
\boxed{ac\equiv bd\pmod n.}
\]

Thus congruence modulo `n` is compatible with multiplication.

With modulo 5 from the previous example:

\[
7\cdot8=56\equiv1\pmod5,
\qquad
2\cdot3=6\equiv1\pmod5.
\]

The results are still in the same residue class. Combined with addition, we can perform polynomial operations on residue classes modulo `n` without depending on the chosen representatives.

## 6. Example 3: congruence modulo is compatible with negation

Suppose `a ≡ b (mod n)`. Then `n | (a-b)`. We have:

\[
(-a)-(-b)=-(a-b).
\]

If `n` divides `a-b`, it also divides the negation of that difference. Therefore:

\[
\boxed{-a\equiv-b\pmod n.}
\]

The congruence relation is compatible with the unary negation operation.

The results above allow us to conclude that if an integer is replaced by an integer congruent to it modulo `n`, the value of an expression built from addition, multiplication, and negation preserves the same residue class. We do not need to re-prove from scratch for each specific expression; we can use the compatibility of the component operations.

## 7. Example 4: same-parity relation

On `ℤ`, define `a R b` if `a` and `b` have the same parity, that is:

\[
a R b\quad\Longleftrightarrow\quad 2\mid(a-b).
\]

This is precisely congruence modulo 2. By the proofs above, `R` is an equivalence relation and is compatible with addition, multiplication, and negation.

We can check with a table:

| `a` | `b` | Relation | `a+1` | `b+1` | Relation after adding 1 |
|---:|---:|---|---:|---:|---|
| 2 | 8 | Both even | 3 | 9 | Both odd |
| 3 | 7 | Both odd | 4 | 8 | Both even |
| -2 | 4 | Both even | -1 | 5 | Both odd |

Adding the same number to two numbers of the same parity preserves the relation. This example also shows that the relation does not require the two numbers to be equal; they only need to belong to the same equivalence class.

## 8. Counterexample: an equivalence relation not compatible with addition

On `ℤ`, define:

\[
a R b\quad\Longleftrightarrow\quad |a|=|b|.
\]

This is an equivalence relation:

- Reflexive because `|a|=|a|`.
- Symmetric because if `|a|=|b|` then `|b|=|a|`.
- Transitive because if `|a|=|b|` and `|b|=|c|` then `|a|=|c|`.

However, `R` is not compatible with addition. We have:

\[
1 R (-1),\qquad 1 R 1.
\]

If it were compatible with addition, we would have to have:

\[
1+1\;R\;(-1)+1.
\]

This requires `2 R 0`, i.e., `|2|=|0|`, but `2 ≠ 0`. Thus the compatibility condition is violated.

This example proves that equivalence alone is not enough to guarantee that an operation on equivalence classes is well-defined. We additionally need the compatibility condition.

## 9. A relation compatible with one operation need not be compatible with another

Compatibility is always considered with respect to a specific operation. A relation can be compatible with addition but not compatible with multiplication, or vice versa.

For example, the relation `≤` on `ℤ` is compatible with addition as stated. However, it is not compatible with multiplication over all integers. Choose:

\[
0\le1,\qquad -1\le-1.
\]

If it were compatible with multiplication, we would have to have:

\[
0\cdot(-1)\le1\cdot(-1),
\]

that is, `0 ≤ -1`, which is false. Hence `≤` is not compatible with multiplication on `ℤ`. The reason is that multiplying an inequality by a negative number can reverse the order.

On the set of non-negative integers, the order `≤` is compatible with both addition and multiplication: if `0≤a≤b` and `0≤c≤d`, then `ac≤bc≤bd`. The domain and conditions of the operation can change the conclusion.

When stating compatibility, always specify:

- The underlying set `A`.
- The relation `R`.
- The operation under consideration and its arity.
- The domain of values that the arguments are allowed to take.

## 10. Congruence relations and operations on equivalence classes

Let `~` be an equivalence relation on a set `A`. The equivalence class of `a` is denoted:

\[
[a]=\{x\in A\mid x\sim a\}.
\]

The set of all equivalence classes is denoted `A/~` and is called the **quotient set**.

Suppose `⋆` is a binary operation on `A`. We want to define an operation on the equivalence classes by:

\[
[a]\;\widehat{\star}\;[b]=[a\star b].
\]

For this definition to make sense, the result must not depend on the representative chosen for each class. If `a~a'` and `b~b'`, we need:

\[
[a\star b]=[a'\star b'].
\]

This is equivalent to:

\[
a\star b\sim a'\star b'.
\]

That is precisely the compatibility condition of `~` with the operation `⋆`. Therefore, when `~` is an equivalence relation and is compatible with `⋆`, we can consistently define the operation on the quotient set.

An equivalence relation compatible with all operations of an algebraic structure is called a **congruence relation** on that structure.

## 11. Why compatibility is needed: operations must be well-defined

A definition on equivalence classes must yield the same result regardless of which representative is chosen in each class.

With the "having the same absolute value" relation `R` from the previous section, we have:

\[
[1]=[-1].
\]

If we try to define class addition by adding representatives, we can obtain:

- Choosing representative `1` for both classes: `1+1=2`, giving class `[2]`.
- Choosing representative `-1` for the first class and `1` for the second class: `-1+1=0`, giving class `[0]`.

But `[2] ≠ [0]` because `|2| ≠ |0|`. The same pair of input classes yields two different output classes. Hence addition on the quotient set is not well-defined.

Conversely, for congruence modulo `n`, the proved compatibility guarantees that class addition and multiplication do not depend on representatives. We can write:

\[
\mathbb Z/n\mathbb Z
\]

for the set of residue classes modulo `n`, and define addition and multiplication of classes by taking the class of the sum or product of representatives.

## 12. Example: modulo 5 arithmetic on residue classes

With modulo 5, the quotient set has five classes:

\[
\mathbb Z/5\mathbb Z=\{[0],[1],[2],[3],[4]\}.
\]

Every integer belongs to exactly one of these five classes. For example:

\[
[7]=[2],\qquad[-3]=[2],\qquad[12]=[2].
\]

Class addition is defined as:

\[
[a]+[b]=[a+b].
\]

For instance:

\[
[7]+[8]=[15]=[0],
\]

and if using representatives `2` and `3`:

\[
[2]+[3]=[5]=[0].
\]

Both choices of representatives for the same two classes yield the result class `[0]`.

Similarly, class multiplication:

\[
[a]\cdot[b]=[ab]
\]

is well-defined. For example:

\[
[7]\cdot[8]=[56]=[1],
\qquad
[2]\cdot[3]=[6]=[1].
\]

This is why modular arithmetic can be performed directly on residue classes instead of having to choose a specific integer as a representative at every step.

## 13. Compatibility with multiple operations and algebraic structures

An algebraic structure can consist of an underlying set together with multiple operations, such as:

- Group: one binary operation, an identity element, and inversion.
- Ring: two binary operations usually denoted addition and multiplication, along with the corresponding properties.
- Field: addition and multiplication operations, with multiplicative inversion on nonzero elements.

For an equivalence relation to be a congruence relation of the structure, it must be compatible with all operations belonging to the structure. For a ring, proving compatibility with addition alone is not enough; one must also check multiplication and negation (or the corresponding primitive operations in the structure's definition).

For a `k`-ary operation `f`, the condition is always checked position by position:

\[
a_1\sim b_1,\ldots,a_k\sim b_k
\quad\Rightarrow\quad
f(a_1,\ldots,a_k)\sim f(b_1,\ldots,b_k).
\]

If a structure has multiple operations, we apply the condition to each operation. One cannot infer compatibility with a new operation merely because the relation is already compatible with another operation, unless there is an additional theorem or argument.

## 14. Compatibility and expressions built from operations

If an equivalence relation `~` is compatible with the primitive operations, it also preserves expressions finitely constructed from those operations.

For example, if `~` is compatible with addition and multiplication, from:

\[
a\sim a',\qquad b\sim b'
\]

we deduce:

\[
a+b\sim a'+b',
\qquad
ab\sim a'b'.
\]

Applying this repeatedly, for a polynomial expression `p(x₁,...,xₖ)` with appropriate coefficients and operations, if each input variable is replaced by an equivalent element, the value of the expression still belongs to the same equivalence class.

This is a useful principle when simplifying modular calculations: we can replace a number by its remainder after each step without changing the final result in the quotient set.

However, it must not be applied automatically to division. Division is not always a total operation on the underlying set; in `ℤ`, the quotient of two integers is not necessarily an integer, and in `ℤ/nℤ`, not every nonzero class has an inverse when `n` is composite. To use an operation, one must specify the domain on which the operation is defined and check compatibility on that domain.

## 15. Procedure for checking compatibility

When asked whether a relation `R` is compatible with an operation `f`, follow these steps:

1. **Specify the underlying set and domain:** identify `A`, relation `R`, and the argument types of `f`.
2. **Write the exact condition:** for a `k`-ary operation, assume `aᵢ R bᵢ` for every position `i`.
3. **Compute the two results:** compare `f(a₁,...,aₖ)` with `f(b₁,...,bₖ)`.
4. **Use the definition of the relation:** prove that the two results satisfy `R`.
5. **To disprove it:** find a tuple of arguments satisfying all premises whose outputs do not satisfy `R`.
6. **If constructing a quotient set:** additionally check that `R` is an equivalence relation and compatible with every operation to be lifted to the quotient set.

A general proof must use arbitrary arguments. A specific example can disprove compatibility, but cannot by itself prove compatibility for all cases.

## 16. Common mistakes

| Mistake | Why is it wrong? | How to fix |
|---|---|---|
| Checking only one pair of values | Does not prove the condition for all arguments | Write a general proof with arbitrary elements |
| Assuming an equivalence relation is always compatible | The three equivalence properties do not constrain operations | Check the preservation condition separately for each operation |
| Assuming compatibility is synonymous with equivalence | The relation `≤` is compatible with addition but not symmetric | Distinguish relation properties from operation-preservation properties |
| Checking only addition in a structure with both addition and multiplication | The relation might not be compatible with multiplication | Check every operation belonging to the structure |
| Defining an operation on equivalence classes using an arbitrary representative | The result may depend on the representative | Prove compatibility before defining the quotient operation |
| Ignoring the domain of definition of the operation | Might treat a partial operation as if it always exists | State the domain and conditions of definition before checking |
| Using a valid example to conclude generally | An example only confirms a single case | Use the definition for a general proof; use a counterexample to disprove |

## 17. Key takeaways

- A relation `R` is compatible with a `k`-ary operation if related corresponding inputs produce related results.
- Compatibility is examined separately for each operation and domain of definition.
- A compatible relation is not necessarily an equivalence relation; an equivalence relation is not necessarily compatible with an operation.
- A congruence relation is an equivalence relation compatible with the operations of the structure under consideration.
- Compatibility guarantees that operations on equivalence classes do not depend on the chosen representative.
- Congruence modulo is compatible with addition, multiplication, and negation, thus allowing arithmetic to be constructed on residue classes.
- Before defining an operation on a quotient set, one must prove that the relation is an equivalence relation and compatible with that operation.
