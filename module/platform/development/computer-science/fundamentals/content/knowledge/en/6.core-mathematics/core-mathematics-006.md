# Exponents, Logarithms, and Their Meaning in Halving, Encoding, and Searching

> **Chapter:** Core Mathematics  
> **Scope:** Using exponents and logarithms to describe representational capacity, problem-size growth, halving steps, binary search, and branching data structures.

Suppose a library holds **1,000,000 books**. Scanning sequentially can require checking up to one million codes. Yet if the codes are sorted and we repeatedly discard half of the search range, roughly **20 comparisons** can suffice to locate a book or confirm its absence.

Why is the difference so dramatic? And if we need to assign distinct binary codes to one million books, how many bits are minimally required? Both questions share a single mathematical idea:

- **Exponents** answer: if each step multiplies the number of possibilities, how many possibilities exist after \(k\) steps?
- **Logarithms** answer the reverse: how many repeated multiplications or divisions are needed to reach a given scale?

Understanding these two operations lets us read \(O(\log n)\) accurately, analyze binary search, compute encoding lengths, choose data structures, and evaluate algorithms in computer science.

## 1. Learning Objectives

After this lesson, you can:

1. Compute and interpret exponents and logarithms; apply basic transformation rules under valid domain conditions.
2. Explain why \(b\) bits yield \(2^b\) bit patterns and why \(\lceil\log_2 N\rceil\) bits are needed to distinguish \(N\) uniform identifiers.
3. Derive halving-loop counts from exponential or logarithmic expressions.
4. Explain the correctness conditions and comparison count of binary search.
5. Recognize linear, logarithmic, polynomial, and exponential growth patterns in algorithm analysis.
6. Connect logarithms to balanced tree height, database indexes, divide-and-conquer, and information encoding.

## 2. Exponents: Repeated Multiplication

For base \(a\) and positive integer exponent \(k\):

\[
a^k=\underbrace{a\times a\times\cdots\times a}_{k\text{ factors}}.
\]

Examples:

\[
2^3=2\times2\times2=8,\qquad 10^4=10\,000.
\]

Terminology:

- \(a\) is the **base**.
- \(k\) is the **exponent**.
- \(a^k\) is the power value.

In mathematics, exponentiation extends beyond positive integers. For \(a\ne0\), \(a^0=1\); for \(a\ne0\) and \(k>0\), \(a^{-k}=1/a^k\). For \(a>0\), \(a^x\) is also defined for real exponents \(x\). This lesson focuses mainly on base 2 and non-negative integer exponents.

### 2.1. Scaling by Powers of 2

| Exponent \(k\) | \(2^k\) | Interpretation |
| :---: | ---: | --- |
| 0 | 1 | One possibility (a set with one case). |
| 1 | 2 | Two possibilities. |
| 2 | 4 | Four possibilities. |
| 3 | 8 | Eight possibilities. |
| 4 | 16 | Sixteen possibilities. |
| 8 | 256 | Distinct bit patterns in an 8-bit byte. |
| 10 | 1,024 | Close to \(10^3\), though not equal to \(1,000\). |
| 16 | 65,536 | Bit patterns of 16 bits. |
| 20 | 1,048,576 | Over one million possibilities. |

Incrementing \(k\) by 1 **doubles** \(2^k\):

\[
2^{k+1}=2\cdot2^k.
\]

Conversely, decrementing the exponent by 1 halves the count. This is the principle behind halving problems.

### 2.2. Important Exponent Rules

For values where the expressions are defined:

| Rule | Formula | Example |
| --- | --- | --- |
| Product of same base | \(a^m a^n=a^{m+n}\) | \(2^3\cdot2^4=2^7=128\). |
| Quotient of same base, \(a\ne0\) | \(a^m/a^n=a^{m-n}\) | \(2^7/2^3=2^4=16\). |
| Power of a power | \((a^m)^n=a^{mn}\) | \((2^3)^2=2^6=64\). |
| Power of a product | \((ab)^n=a^n b^n\) | \((2\cdot3)^2=4\cdot9\). |
| Zero exponent, \(a\ne0\) | \(a^0=1\) | \(2^0=1\). |
| Negative exponent, \(a\ne0\) | \(a^{-n}=1/a^n\) | \(2^{-3}=1/8\). |

In particular, \((a+b)^n\) does **not** equal \(a^n+b^n\) in general. For example, \((2+3)^2=25\), whereas \(2^2+3^2=13\). Avoid applying multiplication rules to addition.

### 2.3. When Choices Multiply

Suppose a code has \(b\) positions, each independently choosing 0 or 1. By the product rule in counting:

\[
\underbrace{2\times2\times\cdots\times2}_{b\text{ positions}}=2^b.
\]

For a 5-bit code, there are \(2^5=32\) distinct strings from `00000` to `11111`. This is why bit count determines **how many distinct codes can be distinguished**, even though what those codes mean depends on encoding conventions.

If each of \(k\) positions has \(q\) independent choices, there are \(q^k\) strings of length \(k\). If constraints couple different positions, one cannot simply take \(q^k\).

## 3. Logarithms: Asking Backwards for the Exponent

If

\[
a^x=N,
\]

then

\[
\boxed{x=\log_a N}.
\]

The **base-\(a\) logarithm of \(N\)** is the exponent to which \(a\) must be raised to obtain \(N\).

Over real numbers, **\(a>0\), \(a\ne1\), and \(N>0\)** are required to define \(\log_a N\).

Examples:

\[
\log_2 8=3\quad\text{because}\quad 2^3=8;
\]

\[
\log_2 1024=10\quad\text{because}\quad 2^{10}=1024;
\]

\[
\log_{10}1000=3\quad\text{because}\quad 10^3=1000.
\]

Logarithms need not be integers:

\[
\log_2 10\approx3.322
\quad\text{because}\quad 2^3<10<2^4.
\]

Intuitively, a logarithm measures **the number of multiplications by a fixed factor** needed to grow from 1 to a target scale.

### 3.1. Special Properties of Logarithms

For \(a>0\), \(a\ne1\):

\[
\log_a 1=0,\qquad \log_a a=1.
\]

For \(a>1\), both \(a^x\) and \(\log_a x\) are **strictly increasing**: larger inputs give larger outputs. For \(0<a<1\), logarithms decrease. In computer science, we most often use bases 2, 10, or \(e\), all greater than 1.

In particular, \(\log_2 0\) is **undefined in real numbers**. When expressing loop counts for an empty input, do not substitute \(n=0\) into \(\log_2 n\) without an explicit special-case convention.

### 3.2. Logarithm Rules

For \(x>0\), \(y>0\), \(a>0\), \(a\ne1\):

| Rule | Formula |
| --- | --- |
| Logarithm of a product | \(\log_a(xy)=\log_a x+\log_a y\). |
| Logarithm of a quotient | \(\log_a(x/y)=\log_a x-\log_a y\). |
| Logarithm of a power | \(\log_a(x^r)=r\log_a x\) for \(x>0\) and real \(r\). |
| Change of base | \(\displaystyle\log_a x=\frac{\log_b x}{\log_b a}\), with \(b>0\), \(b\ne1\). |
| Inverse operations | \(a^{\log_a x}=x\) for \(x>0\); \(\log_a(a^t)=t\). |

Example:

\[
\log_2(8\cdot16)=\log_2 8+\log_2 16=3+4=7.
\]

**There is no rule** \(\log_a(x+y)=\log_a x+\log_a y\). Although \(\log_2(2+2)=2\) and \(\log_2 2+\log_2 2=2\) happen to match by coincidence, changing to \(x=2,y=4\) gives \(\log_2 6\ne\log_2 2+\log_2 4=3\). Never generalize a rule from a coincidental example.

### 3.3. Change of Base and Meaning in Algorithm Analysis

From the change-of-base formula:

\[
\log_2 n=\frac{\log_{10}n}{\log_{10}2}
\approx 3.322\,\log_{10}n.
\]

In Big-O notation, any **fixed logarithm base greater than 1** alters only a constant multiplier:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

Hence we usually write simply \(O(\log n)\). Yet when **computing exact loop counts or bit counts**, you must use the exact base: halving uses \(\log_2\), while 10-way splitting per step uses \(\log_{10}\) in the corresponding model.

## 4. Integers, Bit Counts, and Binary Representation

In digital computers, bit strings represent integers, identifiers, characters, images, machine instructions, and many other types of data. A **bit** has two states, 0 or 1; a **byte** usually has 8 bits.

### 4.1. How Many Values Can \(b\) Bits Represent?

With exactly \(b\) bits, there are:

\[
2^b
\]

distinct binary patterns.

When those patterns represent **unsigned** integers in the standard way, the value range is:

\[
0,1,\dots,2^b-1.
\]

For example, 8 bits have \(2^8=256\) patterns, encoding values 0 through 255. Representing 256 as a standalone unsigned integer requires at least **9 bits**.

This does not mean every system actually provides a 9-bit integer type: numeric widths in programming languages and hardware follow implementation rules, typically fixed widths that are multiples of bytes.

### 4.2. Minimum Bits Needed for \(N\) Possibilities

To assign distinct **fixed-length** bit codes to \(N\) states with \(N\ge1\), we need \(b\) such that:

\[
2^b\ge N.
\]

Taking base-2 logarithms:

\[
b\ge\log_2 N.
\]

Since \(b\) is a non-negative integer, the mathematical minimum bit count is:

\[
\boxed{b_{\min}=\lceil\log_2 N\rceil}.
\]

The notation \(\lceil x\rceil\) denotes the **ceiling** function—the smallest integer not less than \(x\).

| Possibilities \(N\) | Minimum bits \(b\) | Explanation |
| ---: | :---: | --- |
| 1 | 0 | With only one known possibility, theoretically no bit is needed to distinguish; practical formats may still require at least one bit or byte. |
| 2 | 1 | \(2^1=2\). |
| 3 | 2 | 1 bit has only 2 patterns; 2 bits have 4. |
| 8 | 3 | \(2^3=8\). |
| 9 | 4 | \(2^3<9\le2^4\). |
| 256 | 8 | \(2^8=256\). |
| 257 | 9 | \(2^8<257\le2^9\). |
| 1,000,000 | 20 | \(2^{19}=524,288<10^6\le2^{20}=1,048,576\). |

**Important:** this is the minimum bit count to *distinguish* \(N\) possibilities using fixed-width codes, excluding delimiters, error correction, storage framing, compression, security, or metadata.

### 4.3. Bits Needed to Write a Positive Integer

For a positive integer \(x\), the minimum number of bits to write **the value \(x\) itself** in binary is:

\[
\boxed{\lfloor\log_2 x\rfloor+1}.
\]

The notation \(\lfloor x\rfloor\) denotes the **floor** function.

Examples:

- \(7=111_2\), needs 3 bits; \(\lfloor\log_2 7\rfloor+1=3\).
- \(8=1000_2\), needs 4 bits; \(\lfloor\log_2 8\rfloor+1=4\).
- \(255=11111111_2\), needs 8 bits.
- \(256=100000000_2\), needs 9 bits.

Do not confuse the two problems:

1. **Encoding \(N\) states** takes \(\lceil\log_2 N\rceil\) bits, using labels 0 through \(N-1\).
2. **Encoding a positive integer value \(x\)** takes \(\lfloor\log_2 x\rfloor+1\) bits.

They are related, yet \(N\) is a **count of possibilities**, whereas \(x\) is the **largest numeric value to write**.

### 4.4. Character Encoding Is Not Simply One Byte Per Character

One byte has 256 bit patterns, yet that does not mean every Unicode character takes one byte. In UTF-8, a Unicode code point takes 1 to 4 bytes. A single visible character to a user may also consist of multiple Unicode code points.

Logarithms give a **lower bound on bits to distinguish codes** given a symbol count. Actual byte size depends on encoding standards, representation rules, symbol frequencies, and variable-length encodings.

For example, "500 distinct symbols require at least 9 bits for fixed-width IDs" does not mean "a 500-character Unicode string uses 500×9 bits in UTF-8".

## 5. Halving and Logarithms: From Size \(n\) Down to 1

Suppose there are \(n\) candidates. Each step keeps **at most roughly half** of the previous candidates. After \(k\) steps, the scale is approximately:

\[
\frac{n}{2^k}.
\]

To shrink the size to at most 1, solve:

\[
\frac{n}{2^k}\le1
\ \Longleftrightarrow\ 2^k\ge n
\ \Longleftrightarrow\ k\ge\log_2 n.
\]

The minimum integer step count in an ideal halving model is:

\[
\boxed{k=\lceil\log_2 n\rceil},\qquad n\ge1.
\]

This is why logarithms appear in processes that **repeatedly shrink scale by a constant factor**.

### 5.1. Tracing an Example \(n=1000\)

| Halving steps | Remaining candidates (rounded up) |
| :---: | ---: |
| 0 | 1000 |
| 1 | 500 |
| 2 | 250 |
| 3 | 125 |
| 4 | 63 |
| 5 | 32 |
| 6 | 16 |
| 7 | 8 |
| 8 | 4 |
| 9 | 2 |
| 10 | 1 |

Because \(2^9=512<1000\le1024=2^{10}\), 10 steps reduce 1000 down to at most one candidate under ceiling rounding.

If we start with \(n=1\), **zero halving steps** are needed to reach one candidate. However, checking that final candidate against the target may still require **one comparison**. The number of *range-narrowing steps* and the number of *target comparisons* are closely related, yet not always equal.

### 5.2. Not Every Loop Is \(O(\log n)\)

Compare three loops:

```python
# Linear: decreases by 1 each step
x = n
while x > 0:
    x -= 1

# Logarithmic: roughly halves each step
x = n
while x > 1:
    x //= 2

# Logarithmic: doubles each step
x = 1
while x < n:
    x *= 2
```

The first loop runs \(n\) times, so it is \(O(n)\). The latter two run roughly \(\log_2 n\) times for \(n\ge1\), so they are \(O(\log n)\). You must examine **how the control variable changes**, not merely the presence of a loop.

For the halving loop with integer division `x //= 2`, when \(n\ge1\), the iteration count is \(\lfloor\log_2 n\rfloor\); for the doubling loop from 1 up to at least \(n\), it runs \(\lceil\log_2 n\rceil\) times. The two counts can differ by 1 due to termination conditions and rounding.

## 6. Binary Search: Turning Halving into an Algorithm

**Binary search** locates a value in a **sorted sequence** by comparing the target with the middle element and discarding the half that cannot contain the answer.

Suppose an ascending array is:

```text
Index:   0    1    2    3    4    5    6    7
Value:   3    7   12   18   25   31   44   50

Search for 31:
  Compare with 25 (index 4) -> 31 is larger, discard indices 0..4.
  Compare with 44 (index 6) -> 31 is smaller, discard indices 6..7.
  Compare with 31 (index 5) -> found.
```

Each midpoint comparison allows the algorithm to eliminate an entire interval **thanks to the sorted-array precondition**.

### 6.1. Python Implementation with Half-Open Intervals

In the code below, the candidate region is tracked as the half-open index interval \([left,right)\), meaning **`left` is included while `right` is excluded**:

```python
def tim_nhi_phan(a: list[int], target: int) -> int | None:
    """Return the index of an element equal to target, or None.

    Precondition: a is sorted in non-decreasing order.
    """
    left = 0
    right = len(a)

    while left < right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return None


du_lieu = [3, 7, 12, 18, 25, 31, 44, 50]
assert tim_nhi_phan(du_lieu, 31) == 5
assert tim_nhi_phan(du_lieu, 19) is None
assert tim_nhi_phan([], 19) is None
```

**Why write the midpoint formula as `left + (right - left) // 2`?** In Python, integers do not overflow fixed machine widths, but in languages with fixed-width integers this idiom avoids overflow when adding `left + right` directly. One must still ensure `left` and `right` are valid for the integer type used.

### 6.2. Why Is the Algorithm Correct?

One proof uses a **loop invariant**:

> If `target` exists in the array, at least one index containing it lies within the current candidate interval \([left,right)\).

Initially the interval covers the whole array, so the invariant holds.

- If `a[mid] == target`, a valid index is returned.
- If `a[mid] < target`, since the array is non-decreasing, every index from `left` to `mid` has value at most `a[mid]`, hence strictly less than `target`. We can safely discard that entire prefix: `left = mid + 1`.
- If `a[mid] > target`, every index from `mid` onward in the current interval has value at least `a[mid]`, so none can be the answer; set `right = mid`.

Every non-terminating iteration **strictly shrinks the interval length**, so the algorithm terminates. If the interval becomes empty without finding the target, by the invariant no index can hold it, so returning `None` is correct.

With duplicate values, this implementation returns **an arbitrary matching index**, not necessarily the first or last occurrence. Finding left/right boundaries requires a variant with an adapted invariant and comparison condition.

### 6.3. Complexity and Comparison Count

With \(O(1)\) midpoint access and comparison, the candidate range roughly halves every iteration. Hence:

\[
\boxed{T(n)=O(\log n)}
\]

search time, and \(O(1)\) auxiliary space for the iterative version above.

**Exact worst-case iteration bound:** for \(n\ge1\), in the algorithm above, the maximum number of midpoint checks is:

\[
\boxed{\lceil\log_2(n+1)\rceil}.
\]

| Number of elements \(n\) | Maximum midpoint iterations |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 8 | 4 |
| 100 | 7 |
| 1,000 | 10 |
| 1,000,000 | 20 |
| 1,024 | 11 |

Do not confuse this formula with \(\lceil\log_2 n\rceil\) for **halving down to one candidate**. The algorithm must still **inspect the final candidate**; for \(n=1\), no halving is needed, yet one element check is still required.

The count in the table is the number of midpoint probes. A single iteration may execute both an equality check and a less-than comparison; thus counting **individual comparison instructions** can be higher than the iteration count, though still \(O(\log n)\).

### 6.4. Conditions Required for Halving

Binary search does **not** work properly on an unsorted list. It requires:

1. Elements have a comparison relation consistent with the sorting order.
2. Midpoint access is efficient; arrays typically support \(O(1)\) indexed access.
3. Data is sorted by the exact search key and is not mutated in a way that breaks order during the search.

If you have to sort from scratch just for a single lookup, sorting cost can exceed a single linear scan. Binary search shines when data is **already sorted** or receives **many queries** over rarely changing data.

On a linked list, reaching the middle takes \(O(n)\) because direct indexing is unavailable; do not apply \(O(\log n)\) total time when midpoint access is no longer \(O(1)\).

## 7. From Binary Search to "Binary Search on the Answer"

We do not have to search for an element in an array. We can search for the **smallest threshold** satisfying a **monotonic** predicate.

Example: how many bits are needed to encode at least \(N\) states? Condition:

\[
P(b): 2^b\ge N.
\]

For \(N>0\), if \(P(b)\) holds then \(P(b+1)\) also holds. This condition is **monotonic in \(b\)**, so the smallest threshold can be found via binary search over integers.

Mathematically:

\[
b_{\min}=\lceil\log_2 N\rceil.
\]

In other settings, there may be no closed-form logarithm. We can still apply binary search on the answer whenever we can construct a **monotonic feasibility check**.

For example, "if a machine can complete \(k\) jobs in \(t\) seconds, can it also complete them in \(t+1\) seconds?" Only when feasibility is properly defined and truly monotonic is halving the time interval justified.

### 7.1. Pitfall When Ignoring Monotonicity

Suppose \(P(x)\) is true at \(x=2\), false at \(x=3\), and true again at \(x=4\). Assuming every value after a true point is also true causes the algorithm to miss answers. Threshold binary search requires evidence that the domain has the pattern:

```text
False False False ... False | True True True ... True
```

or the reverse, depending on convention. Monotonicity is the decisive requirement, not merely the ability to split a numeric interval in half.

## 8. Balanced Trees, Branching, and Data Indexes

Binary search on an array is one way to halve possibilities. Tree structures organize data into multi-level branching hierarchies.

### 8.1. Binary Trees

A complete binary tree down to depth \(h\), with the root at depth 0, has at most:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nodes, and at most \(2^h\) nodes at depth \(h\).

Because node capacity grows as a power of 2 with depth, the height needed to store many nodes in a tree **kept balanced** typically grows as \(\log_2 n\).

```mermaid
flowchart TD
    R["Root"] --> A["Left branch"]
    R --> B["Right branch"]
    A --> C["Leaf 1"]
    A --> D["Leaf 2"]
    B --> E["Leaf 3"]
    B --> F["Leaf 4"]
```

For example, after roughly 20 binary branching levels, a full tree can distinguish \(2^{20}\approx1.05\) million leaf paths.

**Note:** an **unbalanced** tree can degenerate into a long chain of height \(O(n)\). Searching in such a binary search tree can take \(O(n)\), even though the structure's name contains "binary". Self-balancing trees like AVL or red-black trees maintain invariants keeping height \(O(\log n)\).

### 8.2. Multi-Way Trees and Database Indexes

In external storage, reading a data page from disk is usually far costlier than a few CPU comparisons. Consequently, database management systems commonly use multi-way index trees such as **B-trees / B+ trees**.

If each step branches roughly \(B\) ways with \(B>1\), the ideal height to distinguish \(n\) items has the form:

\[
h\approx\log_B n.
\]

Idealized example with \(B=100\) and \(n=1,000,000\):

\[
100^3=1,000,000,
\]

so roughly three branching levels can suffice in path count. **This is not a literal prediction that every database query performs exactly three disk reads**: actual height depends on page size, node fill factor, key length, leaf structure, buffer caching, and query plans.

Logarithms explain the slow-growing height trend, while actual performance must be measured on the specific DBMS and dataset.

## 9. Exponents and Information Encoding

### 9.1. Minimum Bits and Information Content

If there are \(N\) **equally likely** possibilities to distinguish, specifying one of those \(N\) outcomes corresponds to roughly:

\[
\log_2 N
\]

**bits of information** under an equiprobable model.

For example, a fair coin has two outcomes, providing 1 bit of information per toss. Three independent tosses yield \(2^3=8\) equally likely sequences, corresponding to 3 bits.

If outcomes are **not equally likely**, counting possibilities alone does not imply every outcome carries equal information. In information theory, for probabilities \(p_i>0\), Shannon entropy is:

\[
H(X)=-\sum_i p_i\log_2 p_i.
\]

Outcomes with probability 0 contribute 0 by the limit convention \(0\log 0=0\). For \(N\) equiprobable outcomes \(p_i=1/N\), this reduces to:

\[
H(X)=\log_2 N.
\]

Entropy is the **average information under a probability model**; it does not equal every practical code length, capture the semantic meaning of a message, or automatically guarantee secrecy.

### 9.2. Fixed-Length and Variable-Length Codes

If 5 states are assigned **fixed-length** codes, we need at least:

\[
\lceil\log_2 5\rceil=3\text{ bits}.
\]

There are 8 three-bit codes, of which 5 can be assigned to the 5 states and 3 left unused.

If some states occur more frequently, **variable-length** codes can reduce average bit count, provided the design enables unambiguous decoding and has suitable structure. For example, a **prefix code** ensures no complete codeword is a prefix of another, allowing concatenated codes to be decoded sequentially.

Reducing average length depends on occurrence probabilities, code-table overhead, and other factors. One cannot losslessly compress **every** arbitrary string into a shorter string via a one-to-one mapping: that follows from counting input and output strings.

### 9.3. Bit Length Alone Does Not Guarantee Security

A code space may theoretically have \(2^{128}\) values. That **is not enough** to conclude an access token is secure if users pick predictable strings, the random source is weak, or the system leaks codes through error handling.

Logarithms and possibility counts measure **search-space size**, while actual unpredictability depends on value distribution, attacker knowledge, rate limiting, and broader system properties.

## 10. Exponential vs. Logarithmic Growth: Opposite Directions

Two recurring relationships:

\[
f(n)=2^n \quad\text{and}\quad g(n)=\log_2 n.
\]

- \(2^n\) **grows extremely fast** with \(n\): incrementing \(n\) by 1 doubles the possibilities.
- \(\log_2 n\) **grows extremely slowly** with \(n\): doubling \(n\) increases the logarithm by only 1.

| \(n\) | \(n\) | Approx. \(\log_2 n\) | \(2^n\) |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 2 |
| 2 | 2 | 1 | 4 |
| 4 | 4 | 2 | 16 |
| 8 | 8 | 3 | 256 |
| 10 | 10 | 3.32 | 1,024 |
| 16 | 16 | 4 | 65,536 |
| 20 | 20 | 4.32 | 1,048,576 |

These columns are not costs of a specific algorithm; they show mathematical growth rates. For large \(n\), the gap between \(O(\log n)\), \(O(n)\), and \(O(2^n)\) becomes decisive.

### 10.1. Why Is Enumerating All Subsets Usually Exponential?

Given \(n\) elements, each element has two choices: **in the subset** or **not in the subset**. There are:

\[
2^n
\]

distinct subsets in total, including the empty set and the full set.

If an algorithm examines **all subsets**, there are already \(2^n\) cases before accounting for the work per case. Going from \(n=20\) to \(n=30\) multiplies the subset count by:

\[
\frac{2^{30}}{2^{20}}=2^{10}=1024\text{ times}.
\]

That is **combinatorial explosion**. Some problems avoid exhaustive enumeration via structure, dynamic programming, pruning, or other methods; never assume every subset-related problem inherently takes \(O(2^n)\).

### 10.2. Comparing Complexity Orders

| Growth form | Example | Intuition |
| --- | --- | --- |
| \(O(1)\) | Reading an array element at a valid index. | Independent of array length in a random-access model. |
| \(O(\log n)\) | Binary search on a sorted array. | Each step shrinks the search space by a fixed ratio. |
| \(O(n)\) | Scanning an entire list. | Adding an element can require one more operation. |
| \(O(n\log n)\) | Certain comparison-based sorts, such as merge sort. | Logarithmic halving levels, each doing \(O(n)\) total work. |
| \(O(n^2)\) | Comparing every pair of elements in a simple algorithm. | Pair count grows quadratically. |
| \(O(2^n)\) | Enumerating all subsets of \(n\) elements. | Adding one element doubles the number of cases. |

Big-O describes an **asymptotic upper bound** under the stated cost model and scope, not exact seconds or step counts for every input. Two algorithms with the same Big-O can still differ markedly due to constant factors, data structures, cache locality, and memory access costs.

### 10.3. Logarithms in Divide-and-Conquer

An algorithm splits a problem into two subproblems of size roughly \(n/2\), solves them, and merges results. For example, in **merge sort**:

```text
Size n
  ├─ n/2
  │   ├─ n/4
  │   └─ n/4
  └─ n/2
      ├─ n/4
      └─ n/4
```

There are about \(\log_2 n\) split levels. If total **merge** work per level is \(O(n)\), total time is roughly \(O(n\log n)\).

**Not** every halving algorithm is \(O(\log n)\): binary search recurses on **one** half, whereas merge sort processes **both** halves and pays merge overhead. To deduce complexity, count both the number of active branches and the work at every level.

## 11. Fast Exponentiation: Logarithms Also Speed Up Power Computation

Suppose we need \(a^k\) for non-negative integer \(k\). Multiplying \(a\) repeatedly \(k\) times takes \(O(k)\) multiplications. Instead, use:

\[
a^{2m}=(a^m)^2,\qquad
a^{2m+1}=a\,(a^m)^2.
\]

Because the exponent halves at each step, we get **exponentiation by squaring**.

```python
def luy_thua_nhanh(a: int, k: int) -> int:
    """Compute a**k for non-negative integer k."""
    if k < 0:
        raise ValueError("Exponent must be non-negative")

    ket_qua = 1
    co_so = a
    so_mu = k

    while so_mu > 0:
        if so_mu % 2 == 1:
            ket_qua *= co_so
        co_so *= co_so
        so_mu //= 2

    return ket_qua


assert luy_thua_nhanh(2, 10) == 1024
assert luy_thua_nhanh(3, 5) == 243
assert luy_thua_nhanh(7, 0) == 1
```

The loop runs only \(O(\log(k+1))\) iterations instead of \(O(k)\) step-by-step multiplications. **Scope limit:** this counts multiplications assuming each multiplication has constant cost. When the result is a huge integer, each big-integer multiplication costs more as operand bit length grows; actual runtime must account for multiprecision arithmetic cost.

For very large exponents and integers, languages and math libraries may use additional algorithms. This example illustrates the principle of **halving the exponent**.

## 12. Computing Logarithms and Bit Counts in Code

### 12.1. Floating-Point Logarithms and Precision Error

Python provides `math.log2(x)` to compute base-2 logarithms as floating-point values. Example:

```python
import math

print(math.log2(1024))  # 10.0
print(math.log2(10))    # approximately 3.321928
```

However, when you need the **exact bit count of a very large integer**, prefer integer arithmetic rather than rounding floating-point results. Rounding errors near powers of 2 can yield the wrong bit count if `ceil(log2(...))` is used carelessly.

### 12.2. `bit_length()` and Exact Integer Formulas

In Python, for a non-negative integer \(x\), `x.bit_length()` returns the number of bits needed to represent \(x\) in unsigned binary; for `x=0`, it returns 0.

```python
def bit_cho_so_trang_thai(n: int) -> int:
    """Minimum bits to assign fixed-width codes for n states."""
    if n < 1:
        raise ValueError("Number of states must be positive")
    return (n - 1).bit_length()


assert bit_cho_so_trang_thai(1) == 0
assert bit_cho_so_trang_thai(8) == 3
assert bit_cho_so_trang_thai(9) == 4
assert bit_cho_so_trang_thai(1_000_000) == 20

assert (255).bit_length() == 8
assert (256).bit_length() == 9
```

Because \(n-1\) is the **largest code** in \(0,1,\ldots,n-1\), `(n - 1).bit_length()` equals \(\lceil\log_2 n\rceil\) exactly for \(n\ge1\), without floating-point rounding error.

For a wire transmission format, a 0-bit result at \(n=1\) may not suffice: the format must specify minimum byte counts, message framing, and field layout. **Theoretical lower bounds** differ from **actual record sizes**.

### 12.3. Do Not Confuse Logarithms with Data Type Width

If a program has at most 300 states, we deduce 9 bits are needed for minimal fixed-length codes. Yet if the platform only offers 8-, 16-, 32-, and 64-bit integers, a developer might pick 16 bits or another encoding structure.

Moreover, storing the same code in JSON, a database, a text file, or a binary protocol can consume different amounts of space because each format has its own representation rules.

## 13. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "A logarithm is a kind of division." | A logarithm asks for **the required exponent**, even though it frequently arises under proportional division. |
| "Binary search always takes exactly \(\log_2 n\) steps." | Integer iteration counts depend on rounding, stopping condition, element count, and whether the key is found. |
| "Binary search runs on any list." | Data must be sorted by the key and support efficient midpoint access to achieve the stated cost. |
| "Every halving algorithm is \(O(\log n)\)." | If both halves are processed, as in merge sort, total cost also depends on work across branches. |
| "\(2^b\) is the number of non-negative values of a signed integer type." | \(2^b\) is total bit patterns; how they split into negatives, positives, and special values depends on representation rules. |
| "\(O(\log n)\) means instantaneous on all data." | Logarithms grow slowly, yet real runtime includes per-step cost, memory, storage I/O, and network latency. |
| "One Unicode character is always 8 bits." | Real text encodings like UTF-8 use variable byte counts per code point; one displayed character can contain multiple code points. |
| "\(\log_2 0=0\)." | Logarithm of 0 is undefined in real numbers. |
| "128-bit length always means 128-bit security." | Must check code distribution, randomness quality, and attack model, not merely total code-space size. |
| "Changing logarithm base changes Big-O order." | For any fixed base \(>1\), different logarithm bases differ only by a constant multiplier. |

## 14. Practice Exercises with Guided Solutions

### Exercise 1 — Choosing Code Length

A system has 300 status types. To assign fixed-length binary codes, what is the minimum number of bits needed?

**Solution:** since \(2^8=256<300\le512=2^9\), we need:

\[
\lceil\log_2 300\rceil=9\text{ bits}.
\]

8 bits fall short by 44 codes; 9 bits offer 512 patterns, enough for 300 distinct codes.

### Exercise 2 — Expanding Capacity

How many possibilities does a 10-bit code have? How many extra bits are needed to double the capacity?

**Solution:** \(2^{10}=1,024\) patterns. Adding 1 bit yields \(2^{11}=2,048\) patterns, double the count. For fixed-length codes, adding \(k\) bits multiplies patterns by \(2^k\).

### Exercise 3 — Number of Halving Steps

Starting with 1,000 candidates, each step keeps at most \(\lceil n/2\rceil\) candidates. At least how many steps reduce the count to at most one?

**Solution:** \(\lceil\log_2 1000\rceil=10\) steps, because \(2^9=512<1000\le2^{10}=1024\). In a specific algorithm, also check rounding details and how the final candidate is verified.

### Exercise 4 — Comparing Linear Search and Binary Search

There are one million records sorted by ID. Each lookup seeks one exact ID.

1. How many elements might linear search inspect in the worst case?
2. How many midpoint probes at most does the binary search in Section 6 perform?
3. Why can real-world runtime not be deduced from those two numbers alone?

**Solution:** (1) Up to 1,000,000 elements. (2) \(\lceil\log_2(1,000,000+1)\rceil=20\) midpoint probes. (3) Access cost, sorted precondition, CPU, memory, I/O, network, and storage layout also affect runtime.

### Exercise 5 — Computing Tree Height

A binary tree can hold at most \(2^h\) leaves at depth \(h\) (root at depth 0). To hold at least 1,000 distinct leaves at the deepest level, what is the smallest \(h\)?

**Solution:** \(h=\lceil\log_2 1000\rceil=10\). However, **capacity** for 1,000 leaves does not guarantee the tree is actually balanced or that all leaves sit at the same depth.

### Exercise 6 — Loop Complexity

Determine the asymptotic order of iteration counts:

```python
# A
i = 1
while i < n:
    i *= 2

# B
j = n
while j > 0:
    j -= 1

# C
k = n
while k > 1:
    k //= 2
```

**Solution:** A is \(O(\log n)\), B is \(O(n)\), C is \(O(\log n)\) for positive integer \(n\); specifically A takes \(\lceil\log_2 n\rceil\) iterations, B takes \(n\) iterations, and C takes \(\lfloor\log_2 n\rfloor\) iterations. When \(n=0\), A and C do not run; do not plug \(\log_2 0\).

### Exercise 7 — Binary Search Bug

Where can the following code fail?

```python
def tim_sai(a, x):
    left, right = 0, len(a)
    while left < right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid       # Problem here
        else:
            right = mid
    return None
```

**Solution:** when `a[mid] < x`, `mid` has already been proven not equal to `x`, so it must be excluded via `left = mid + 1`. Assigning `left = mid` can leave the interval unchanged and cause an infinite loop, e.g., on `[1, 3]` with `x=2`. Proving correctness requires checking **invariants and termination**, not merely outputs on a few examples.

### Exercise 8 — Distinguishing Exponential and Logarithmic Growth

An algorithm iterates over all subsets of \(n\) elements. Increasing \(n\) from 15 to 20 multiplies the subset count by what factor? If binary search runs on an array growing from \(2^{15}\) to \(2^{20}\) elements, how does the maximum step count change?

**Solution:** subsets increase by \(2^{20}/2^{15}=2^5=32\) times. On an array of \(2^{15}\) elements, maximum midpoint checks are 16; on \(2^{20}\) elements, 21—an increase of **5 iterations**. Data scales 32-fold while logarithmic steps increase by only 5.

### Exercise 9 — Domain and Rounding

Consider \(\lceil\log_2 N\rceil\). What happens when \(N=0\), \(N=1\), and \(N=257\)?

**Solution:** \(N=0\) lies outside the real logarithm domain and does not represent a set of states needing codes; handle it separately. \(N=1\) yields 0 bits as a mathematical lower bound. \(N=257\) yields 9 bits since \(256<257\le512\).

## 15. Application Checklist for New Problems

When encountering exponents or logarithms in programming, ask:

1. **Which quantity scales multiplicatively or divisively?** Possibilities, remaining items, interval width, bit count, or tree height?
2. **What is the right base?** Halving is base 2; ideal \(B\)-way splitting is base \(B\).
3. **What are the domain and input conditions?** Can \(n=0\), negative values, missing values, or unsupported data types occur?
4. **Should we round up or down?** Step counts and bit counts must be integers; boundary conditions and termination change exact formulas.
5. **Are we counting possibilities or the largest value?** \(\lceil\log_2 N\rceil\) for \(N\) possibilities differs from \(\lfloor\log_2 x\rfloor+1\) for a positive value \(x\).
6. **Are binary search preconditions satisfied?** Sorted data, fast midpoint access, and a valid comparison criterion?
7. **How much work happens per step?** Halving down one branch differs from solving both branches.
8. **Is this an information lower bound or real storage size?** Real formats also include framing, protocols, indexes, and metadata.
9. **Does the Big-O conclusion match the measurement goal?** Also inspect memory, I/O, networking, data distribution, and practical runtime.

## 16. Summary

Two operations are inverses of each other:

\[
\boxed{a^k=N\quad\Longleftrightarrow\quad k=\log_a N}
\quad (a>0,\ a\ne1,\ N>0).
\]

In computer science, base 2 is especially central:

- **Exponent \(2^b\):** counts bit patterns of \(b\) bits, branches, or choices when each step has two options.
- **Logarithm \(\log_2 N\):** yields the bits needed to distinguish \(N\) possibilities, tree branching depth, or steps to narrow a search space.
- **Binary search \(O(\log n)\):** fast because each probe discards a large fraction of candidates thanks to **data ordering**.
- **Exponential algorithms \(O(2^n)\):** grow prohibitively expensive when inspecting all combinations; adding one input item can double the cases.
- **Balanced data structures and encodings:** use counting, branching, and logarithms for theoretical bounds, followed by checks on real implementation conditions.

Whenever encountering a new algorithm or format, ask: **"What factor scales the size up or down? How many steps reach the threshold? And what assumptions underlie this logarithm?"** Answering these three questions turns formula memorization into real understanding of how programs use mathematics.
