# Indices, ordered tuples, and indexing conventions

When describing data mathematically, we often need to refer to an element at a specific position, an ordered pair of values, or an element located in a specific row and column. **Indices** tell us how to locate an element; **ordered tuples** preserve the position of each component; **indexing conventions** determine whether the first position is called 0 or 1 and how index ranges are represented.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, these conventions are the foundation for reading formulas, representing sequences and matrices, modeling data, as well as avoiding boundary errors when designing algorithms. This content belongs to the **Mathematical Language** chapter and focuses on how to read, write, convert, and check positional representations.

After this lesson, you will be able to:

- Distinguish between an element, a position, and the index used to access the element.
- Read and write ordered tuples, finite sequences, and indexed families of elements.
- Determine valid index domains under 0-based or 1-based conventions.
- Convert indices and index ranges between the two conventions without changing the selected elements.
- Interpret indices of multidimensional arrays and identify off-by-one errors.

## 1. What is an index?

An **index** is a label used to identify an element in a positional structure. For a sequence, an index is usually an integer indicating the position of the element. For a matrix, an element requires two indices: a row index and a column index.

Distinguish three concepts:

- **Element:** the stored value, such as `42`.
- **Position:** where the element stands in the structure, such as the third position.
- **Index:** the symbol used to refer to that position under the current convention, such as `2` if 0-based or `3` if 1-based.

For example, consider the sequence of values:

\[
12,\; 7,\; 7,\; 20.
\]

If 0-based, the first element is `a_0 = 12` and the last element is `a_3 = 20`. If 1-based, we write `b_1 = 12` and `b_4 = 20`. The values do not change; the labels used to access them change.

An index is not the value of an element. A sequence can contain duplicate values, like the two `7`s in the example above, yet those two occurrences still have different positions and indices. Conversely, the same value can appear at multiple indices.

## 2. Ordered tuples and sequences

### Ordered tuples

An **ordered tuple** is a finite list of components in which the position of each component matters. A tuple of n components is usually written:

\[
(x_1, x_2, \ldots, x_n).
\]

Two ordered tuples are equal when they have the same number of components and the components at each corresponding position are equal:

\[
(x_1,\ldots,x_n)=(y_1,\ldots,y_n)
\quad\Longleftrightarrow\quad
x_i=y_i\;\text{ for all }i\in\{1,\ldots,n\}.
\]

Order and multiplicity are both preserved. For instance:

\[
(\text{red},\text{blue})\ne(\text{blue},\text{red}),
\qquad
(2,2,5)\ne(2,5).
\]

This differs from a set. In the set `{red, blue}`, the order in which elements are written does not change the set; a set also does not record how many times an element occurs repeatedly. In an ordered tuple, swapping or adding a component can produce a different tuple.

### Ordered pairs and Cartesian product

An ordered pair `(a,b)` records a first component and a second component. For two sets A and B, the Cartesian product is:

\[
A\times B=\{(a,b)\mid a\in A,\;b\in B\}.
\]

For example, if `A = {1,2}` and `B = {x,y}`, then:

\[
A\times B=\{(1,x),(1,y),(2,x),(2,y)\}.
\]

In general, `A_1 × A_2 × ... × A_n` contains the tuples `(x_1,...,x_n)` such that the i-th component belongs to `A_i`. If all components are taken from the same set A, the notation `A^n` is commonly used for the set of all n-component tuples drawn from A.

### Sequences as indexed families of elements

A sequence can be described precisely as a function from an index set to a value set. With index set I and value set A, we write:

\[
a:I\to A,\qquad i\mapsto a_i.
\]

The notation `(a_i)_{i\in I}` denotes an indexed family of elements. When `I` is a finite set of consecutive integers, this family is a finite sequence. Viewing it as a function clarifies that the index specifies the input, while `a_i` is the value assigned to that index.

For a sequence of n elements (`n ≥ 1`), two common numbering schemes are:

\[
\begin{aligned}
I_n^{(0)}&=\{0,1,\ldots,n-1\}, & (a_0,a_1,\ldots,a_{n-1}),\\
I_n^{(1)}&=\{1,2,\ldots,n\}, & (a_1,a_2,\ldots,a_n).
\end{aligned}
\]

Indices can be other labels besides consecutive integers. For example, a collection of data may be indexed by country codes or attribute names. However, when speaking of positional sequences, consecutive integer indices are the most common convention.

If `n=0`, the sequence is the empty sequence and the index set is `∅`; in that case there is no first or last element. This convention allows uniform description even for the case of a list with no elements.

For infinite sequences, the index domain must also be stated clearly. Some texts use `\mathbb{N}` starting from 1, while others use `\mathbb{N}` including 0. To avoid ambiguity, one can write `\mathbb{N}_0={0,1,2,...}` explicitly for the set of natural numbers containing 0.

## 3. Two common indexing conventions

### Zero-based indexing

For a sequence of n elements (`n ≥ 0`), the valid indices are:

\[
0\le i<n,\qquad i\in\mathbb{Z}.
\]

When `n ≥ 1`, the first element has index 0 and the last element has index `n-1`. If `n=0`, there are no valid indices. This convention is widespread in many programming languages and matches how offsets from the starting address of a memory region are calculated.

### One-based indexing

For a sequence of n elements (`n ≥ 0`), the valid indices are:

\[
1\le i\le n,\qquad i\in\mathbb{Z}.
\]

When `n ≥ 1`, the first element has index 1 and the last element has index n. If `n=0`, there are no valid indices. This numbering frequently appears in textbooks, mathematical formulas, and certain computing environments.

| Item | Zero-based | One-based |
|---|---:|---:|
| First index | `0` | `1` |
| Last index if `n ≥ 1` | `n-1` | `n` |
| Valid index condition | `0 ≤ i < n` | `1 ≤ i ≤ n` |
| First element | `a_0` | `a_1` |
| Last element | `a_{n-1}` | `a_n` |

Both conventions are valid. What matters is keeping consistency within an expression, algorithm, or document. One must not take the last index under one convention while using the termination condition of the other.

### Converting between the two conventions

Let `i_0` be the index under the 0-based convention and `i_1` be the index of the same element under the 1-based convention. Then:

\[
i_1=i_0+1,\qquad i_0=i_1-1.
\]

For example, the element at index 4 under 0-based indexing is the element at index 5 under 1-based indexing. When switching conventions, one must adjust the bounds of the index range as well, not only change the label of a single element.

## 4. Index ranges: closed and half-open bounds

A common source of confusion is interval notation. The closed interval notation `[l,r]` includes both endpoints; the half-open interval `[l,r)` includes l but excludes r.

When speaking about integer indices, one should state the index set explicitly so as not to confuse real-number intervals with sets of integers:

\[
\{i\in\mathbb{Z}\mid l\le i\le r\}
\quad\text{(closed)},
\]

\[
\{i\in\mathbb{Z}\mid l\le i<r\}
\quad\text{(half-open)}.
\]

With `l,r\in\mathbb{Z}` and `l ≤ r`, the number of integers in the closed range `[l,r]` is `r-l+1`. The number of integers in the half-open range `[l,r)` is `r-l`. If `l=r`, the half-open range contains no indices; this is a concise way to represent an empty range.

For example, for a 0-based sequence of 8 elements, the index set is `{0,1,2,3,4,5,6,7}`. The index range `[2,5)` selects exactly positions `2,3,4`, having length `5-2=3`. The closed range `[2,5]` selects positions `2,3,4,5`, having length `5-2+1=4`.

### Why are half-open ranges useful?

The half-open range `[l,r)` has several convenient properties:

- The length equals the difference of the two bounds: `r-l`.
- For `l ≤ m ≤ r`, two adjacent ranges `[l,m)` and `[m,r)` combine into `[l,r)` without duplicating or omitting the boundary m.
- An empty range is represented naturally when `l=r`.
- When a sequence starts at 0, the entire sequence can be represented by `[0,n)`.

In many programming languages, slicing uses an inclusive left bound and an exclusive right bound. One should read the specific convention of the language or API before using it; not every data-slicing function follows the same rule.

### Range conversion table

For the same group of consecutive elements:

| Representation | Index range | Number of elements |
|---|---|---:|
| 0-based, half-open | `[l_0,r_0)` | `r_0-l_0` |
| 0-based, closed | `[l_0,r_0]` | `r_0-l_0+1` |
| 1-based, closed | `[l_1,r_1]` | `r_1-l_1+1` |

A 0-based range of the form `[l_0,r_0)` corresponds to a 1-based range of the form `[l_0+1,r_0]`. For instance, `[2,5)` under 0-based indexing corresponds to `[3,5]` under 1-based indexing; both select the corresponding three elements.

## 5. Indices in arrays and matrices

### One-dimensional arrays

A one-dimensional array can be viewed as a finite sequence. If an array has n elements and uses 0-based indexing, the expression `A[i]` is valid only when `i` is an integer satisfying `0 ≤ i < n`. Under the 1-based convention, the condition is `1 ≤ i ≤ n`.

For example, with `A = [12, 7, 7, 20]` under 0-based indexing:

| Expression | Result |
|---|---:|
| `A[0]` | `12` |
| `A[1]` | `7` |
| `A[3]` | `20` |
| `A[4]` | Invalid because out of index bounds |

Accessing `A[4]` does not mean retrieving a default value. In a fixed-size array model, this is an out-of-bounds access; how a program responds depends on the language and execution environment.

### Two-dimensional matrices

A matrix with m rows and n columns can be written `A=(a_{i,j})`. The first index identifies the row; the second index identifies the column. If 1-based:

\[
1\le i\le m,\qquad 1\le j\le n.
\]

If 0-based:

\[
0\le i<m,\qquad 0\le j<n.
\]

For example, the matrix:

\[
A=\begin{bmatrix}
4&8&2\\
6&1&9
\end{bmatrix}
\]

has 2 rows and 3 columns. Under the 1-based mathematical convention, `a_{2,3}=9`; under the 0-based convention, the corresponding element is accessed by `A[1,2]` in array-style notation.

For higher-dimensional structures, the index is an ordered tuple. For example `T[i,j,k]` uses three coordinates to identify an element in a three-dimensional array. Swapping the positions of indices can lead to a different element, just as swapping row and column changes the coordinates of an element in a matrix.

## 6. Applications in algorithms and source code

Indexing conventions directly affect loop conditions, range splitting, and bounds checking. Determine the number of elements and the index domain before writing a loop.

### The same operation under two numbering schemes

Suppose we need to iterate through all elements of a sequence with n elements.

```text
// Quy ước bắt đầu từ 0
for i = 0; i < n; i = i + 1:
    process(a[i])

// Quy ước bắt đầu từ 1
for i = 1; i <= n; i = i + 1:
    process(a[i])
```

The second snippet is valid only for a structure accessed with 1-based indexing. If a programming language uses 0-based arrays, the expression `a[n]` will lie outside the valid domain when the array has n elements.

In Python, the following example illustrates 0-based indexing and half-open slicing:

```python
values = [12, 7, 7, 20]

first = values[0]       # 12
last = values[len(values) - 1]  # 20
middle = values[1:3]    # [7, 7], lấy chỉ số 1 và 2
```

Python also supports negative indices such as `values[-1]` to access from the end of a sequence. This is an additional convention of the language; in the basic mathematical model of a 0-based sequence, the index domain remains `{0,...,n-1}` unless we define a different labeling scheme.

### Off-by-one errors

An off-by-one error occurs when a loop condition or bound causes one element too few to be processed or one element too many to be accessed. For example, for a 0-based array with n elements, the condition `i ≤ n` permits index n as well, whereas the last valid index is `n-1`. The correct condition to traverse the whole array is `i < n`.

Some questions to help check an algorithm:

1. How many elements does the sequence have? If there are no elements, what is the index domain?
2. What are the first and last indices under the chosen convention?
3. Is the right bound of the range closed or open?
4. When splitting a range into two subranges, do the two subranges overlap or omit an element at the boundary?
5. Are all accesses within the valid index domain?

### Example of splitting a sequence into two halves

For a 0-based sequence of n elements, choose a midpoint `m` such that `0 ≤ m ≤ n`. We can split the sequence into two ranges:

\[
[0,m)\qquad\text{and}\qquad[m,n).
\]

The first range contains indices from 0 to `m-1`; the second range contains indices from m to `n-1`. The two ranges are disjoint and their union is all of `[0,n)`. The numbers of elements are m and `n-m` respectively, totaling exactly n elements. This reasoning also holds when one of the two ranges is empty, such as `m=0` or `m=n`.

## 7. Procedure for reading and checking an indexed expression

When encountering an expression such as `a_{i+1}`, `A[i,j]`, or `(x_1,...,x_n)`, read it in order:

1. **Identify the structure:** is this a sequence, ordered tuple, array, or matrix?
2. **Identify the role of the index:** is the index a position, row, column, or label belonging to a general index set?
3. **Identify the index domain:** which values are allowed? Does it start from 0 or 1?
4. **Identify the bound convention:** closed interval, half-open interval, or an API-specific convention?
5. **Check the number of elements:** compute the length from the bounds and verify against the declared size.
6. **Test boundary cases:** empty structure, single element, first element, and last element.

| Clue in notation | Interpretation to verify |
|---|---|
| `a_i` | Value at index i in a family or sequence |
| `(a_1,...,a_n)` | Ordered tuple of n components |
| `A × B` | Set of ordered pairs with first component in A and second component in B |
| `A[i]` | Element at index i according to the structure or language convention |
| `a_{i,j}` | Component with coordinates (i,j), usually row and column |
| `[l,r)` | Values from l up to before r; if considering indices, restrict further to integers |

## 8. Self-check exercises

**Exercise 1 – Distinguishing tuples and sets.** Given two expressions `(3,5)` and `(5,3)`. Are they equal? Compare them with `{3,5}` and explain what information is preserved in each representation.

**Exercise 2 – Index domain.** A sequence has 6 elements. Write the valid index set under 0-based and 1-based conventions; indicate the index of the last element in each convention.

**Exercise 3 – Changing conventions.** Index 4 under the 0-based convention corresponds to which index under the 1-based convention? Write the general two-way conversion formulas.

**Exercise 4 – Range length.** How many elements are in the integer index range `[2,7)`? List the indices. If converted to a closed range under the 1-based convention to refer to those exact same elements, what are the two bounds?

**Exercise 5 – Matrix.** A matrix has 3 rows and 4 columns. Write the valid index ranges for rows and columns under both 0-based and 1-based conventions.

**Exercise 6 – Finding a boundary bug.** An array has n elements and is 0-based. Where is the error in the loop `for i = 0; i <= n; i = i + 1`? Fix the condition and explain why.

**Combined exercise:** A list has 10 records, numbered from 0. You need to process 4 records starting at index 3. Write the half-open interval representing the records to process, list the indices, identify the last index, and convert that range to a 1-based convention with closed bounds. Then explain why using an open right bound allows determining the number of elements by subtracting the two bounds.

When finished, you should be able to look at an ordered tuple or indexed expression and immediately determine which component is being selected, which index domain is valid, and which indexing convention is being used. This is the foundation for reading formulas about sequences, matrices, and algorithms without confusing position with value or missing boundary elements.
