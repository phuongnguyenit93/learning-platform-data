# Summation, product notation, and boundary conventions

When describing a sequence of operations, writing each term one by one quickly becomes long and hard to check. The summation symbol \(\sum\) and the product symbol \(\prod\) allow a concise representation of an addition or multiplication over many elements according to a common rule. These symbols appear in mathematical formulas, proofs, probability, algorithm analysis, and loop specifications.

In mathematical foundations for computer science, it is important to read the starting index, ending index, and element-selection condition accurately. Misreading just one endpoint can invalidate counting results, recurrence formulas, or the iteration count of an algorithm. This lesson presents summation notation, product notation, basic manipulation rules, and how to connect mathematical boundary conventions with index ranges in programs.

## 1. Summation notation \(\sum\)

Given a sequence of numbers \(a_m,a_{m+1},\ldots,a_n\), where \(m,n\) are integers and \(m\le n\). The sum of the elements from index \(m\) to \(n\) is written:

\[
\sum_{i=m}^{n} a_i
=a_m+a_{m+1}+\cdots+a_n.
\]

In this notation:

- \(\sum\) is the summation symbol.
- \(i\) is the running index, also called the index variable.
- \(m\) is the lower bound, specifying the first index included.
- \(n\) is the upper bound, specifying the last index included.
- \(a_i\) is the term corresponding to index \(i\).

Under standard convention, both the lower bound and the upper bound are included. If \(m\le n\), the number of terms is:

\[
n-m+1.
\]

**Example 1.** Evaluate the sum:

\[
\sum_{i=1}^{4}i=1+2+3+4=10.
\]

**Example 2.** If \(a_i=i^2\), then:

\[
\sum_{i=1}^{3}i^2=1^2+2^2+3^2=14.
\]

**Example 3.** Sum of a sequence with identical elements:

\[
\sum_{i=2}^{5} 7=7+7+7+7=28.
\]

There are four terms because \(5-2+1=4\).

### 1.1. The summation index is a dummy variable

The name of the index does not determine the value of the sum. The index merely serves to label each term, so it can be renamed if renamed consistently:

\[
\sum_{i=1}^{n}a_i
=\sum_{j=1}^{n}a_j.
\]

The index variable \(i\) or \(j\) in a summation expression is called a dummy index. Its scope of meaning exists only inside the summation symbol. For instance, the following two expressions are identical:

\[
\sum_{i=1}^{3}i^2
=\sum_{k=1}^{3}k^2.
\]

However, one must distinguish the index variable from variables appearing free in the term. If we write \(\sum_{i=1}^{n}x_i\), then \(i\) is the summed index, whereas \(n\) and the sequence \(x_i\) define the expression. One cannot arbitrarily rename another symbol in the term if doing so changes its meaning or value.

## 2. Product notation \(\prod\)

Product notation is used to multiply the elements of a sequence. With integers \(m,n\) and \(m\le n\):

\[
\prod_{i=m}^{n}a_i
=a_m\cdot a_{m+1}\cdots a_n.
\]

The components of the notation are analogous to summation notation: \(i\) is the index, \(m\) is the lower bound, \(n\) is the upper bound, and \(a_i\) is the factor at index \(i\). Both bounds are also included under standard convention.

**Example 1.**

\[
\prod_{i=1}^{4}i=1\cdot2\cdot3\cdot4=24.
\]

**Example 2.**

\[
\prod_{i=1}^{3}(i+1)=2\cdot3\cdot4=24.
\]

**Example 3.** Product of four 5s:

\[
\prod_{i=2}^{5}5=5^4=625.
\]

The product index is also a dummy variable. Therefore:

\[
\prod_{i=1}^{n}a_i
=\prod_{j=1}^{n}a_j.
\]

The symbols \(\sum\) and \(\prod\) have the same index structure, but the operation performed differs: summation adds the terms, whereas product multiplies the factors.

## 3. Empty sums and empty products

An important convention is allowing the lower bound to be greater than the upper bound. For finite sums and products over consecutive integer indices, if \(m>n\), no indices are taken. In that case:

\[
\sum_{i=m}^{n}a_i=0,\qquad
\prod_{i=m}^{n}a_i=1
\quad\text{when }m>n.
\]

A sum with no terms is called an **empty sum**, with value 0. A product with no factors is called an **empty product**, with value 1.

These two values are not chosen arbitrarily. They are the identity elements of the corresponding operations:

- Adding 0 does not change a number: \(x+0=0+x=x\).
- Multiplying by 1 does not change a number: \(x\cdot1=1\cdot x=x\).

Thanks to this convention, many formulas remain valid in the zero-element case. For example:

\[
\sum_{i=1}^{0}i=0,\qquad
\prod_{i=1}^{0}i=1.
\]

Factorial is defined by:

\[
n!=\prod_{i=1}^{n}i\quad(n\ge1),\qquad 0!=1.
\]

The convention \(0!=1\) is precisely the empty product case. It keeps combinatorial formulas, such as the binomial coefficient formula, working consistently when choosing 0 elements.

In programs, this convention corresponds to a loop that executes zero times: a product variable keeps its initial value 1, while a sum variable keeps its initial value 0. Therefore, when writing an algorithm to compute a sum or product, one must initialize the product variable to 1 instead of 0.

## 4. Rules for manipulating sums

The rules below apply to finite sums with the same index set. They help simplify expressions and prove formulas.

### 4.1. Splitting sums and linearity

A sum of two sequences can be split into two sums:

\[
\sum_{i=m}^{n}(a_i+b_i)
=\sum_{i=m}^{n}a_i+\sum_{i=m}^{n}b_i.
\]

A constant can be factored out of the summation sign:

\[
\sum_{i=m}^{n}c\,a_i
=c\sum_{i=m}^{n}a_i.
\]

Combining both properties:

\[
\sum_{i=m}^{n}(c\,a_i+d\,b_i)
=c\sum_{i=m}^{n}a_i+d\sum_{i=m}^{n}b_i.
\]

Example:

\[
\sum_{i=1}^{3}(2i+1)
=2(1+2+3)+(1+1+1)=15.
\]

In particular, if \(m\le n\):

\[
\sum_{i=m}^{n}c=c(n-m+1).
\]

### 4.2. Splitting a sum into ranges

For \(m\le k<n\), a sum over an interval can be split at \(k\):

\[
\sum_{i=m}^{n}a_i
=\sum_{i=m}^{k}a_i+\sum_{i=k+1}^{n}a_i.
\]

Example:

\[
\sum_{i=1}^{5}i
=\sum_{i=1}^{2}i+\sum_{i=3}^{5}i
=(1+2)+(3+4+5)=15.
\]

The endpoint \(k\) appears only in the first part; the second part starts at \(k+1\). If both parts included \(k\), that element would be counted twice.

### 4.3. Index shifting

An index can be replaced by a new variable to put the bounds into a convenient form. For example, set \(j=i+c\), where \(c\) is an integer constant. As \(i\) runs from \(m\) to \(n\), \(j\) runs from \(m+c\) to \(n+c\):

\[
\sum_{i=m}^{n}a_{i+c}
=\sum_{j=m+c}^{n+c}a_j.
\]

Example:

\[
\sum_{i=0}^{3}(i+1)
=\sum_{j=1}^{4}j=10.
\]

When shifting indices, one must update simultaneously:

1. The term expression.
2. The lower bound.
3. The upper bound.

If only the dummy index name is changed without shifting, the value does not change. If the index is shifted, the bounds must be shifted accordingly. This is a common cause of off-by-one errors in proofs and counting formulas.

## 5. Rules for manipulating products

Products can also be split into index ranges:

\[
\prod_{i=m}^{n}a_i
=\left(\prod_{i=m}^{k}a_i\right)
\left(\prod_{i=k+1}^{n}a_i\right)
\quad(m\le k<n).
\]

If each factor is multiplied by the same constant \(c\), and there are \(n-m+1\) factors, we have:

\[
\prod_{i=m}^{n}(c\,a_i)
=c^{n-m+1}\prod_{i=m}^{n}a_i.
\]

Example:

\[
\prod_{i=1}^{3}(2i)
=2^3(1\cdot2\cdot3)=48.
\]

There is no rule distributing product over addition analogous to the linearity of summation. In general:

\[
\prod_{i=1}^{n}(a_i+b_i)
\ne
\left(\prod_{i=1}^{n}a_i\right)
+
\left(\prod_{i=1}^{n}b_i\right).
\]

For instance, with \(n=2\), the left side is \((a_1+b_1)(a_2+b_2)\), which includes cross terms. Therefore, one must not split the product of a sum into a sum of products in that way.

## 6. Common summation and product formulas

The following formulas are useful when computing and analyzing algorithms. With \(n\) a non-negative integer:

### 6.1. Sum of consecutive natural numbers

\[
\sum_{i=1}^{n}i
=1+2+\cdots+n
=\frac{n(n+1)}{2}.
\]

For example, \(1+2+\cdots+100=100\cdot101/2=5050\).

### 6.2. Sum of squares

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}.
\]

With \(n=3\), the formula gives \(3\cdot4\cdot7/6=14\), matching \(1^2+2^2+3^2\).

### 6.3. Geometric sum

For \(r\ne1\):

\[
\sum_{i=0}^{n-1}r^i
=1+r+r^2+\cdots+r^{n-1}
=\frac{1-r^n}{1-r}.
\]

If \(r=1\), the sum has \(n\) terms all equal to 1, so the result is \(n\). This case must be handled separately because the rational formula has denominator \(1-r=0\).

### 6.4. Factorials and consecutive products

For \(n\ge1\):

\[
n!=\prod_{i=1}^{n}i.
\]

For example \(5!=1\cdot2\cdot3\cdot4\cdot5=120\). Factorials appear in permutations, combinations, and numbers of arrangements. The convention \(0!=1\) is used consistently with the empty product.

## 7. Nested sums and index-dependent bounds

A sum can contain another sum. Example:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1.
\]

For each \(i\), the inner sum has \(i\) terms equal to 1, so the expression equals:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

This is also the number of integer pairs \((i,j)\) satisfying \(1\le j\le i\le n\). The bound of \(j\) depends on \(i\), so the inner sum must be read after fixing a value of the outer index.

For finite sums, if the index domain is an independent rectangle, the order of summation can be swapped:

\[
\sum_{i=m}^{n}\sum_{j=p}^{q}a_{i,j}
=\sum_{j=p}^{q}\sum_{i=m}^{n}a_{i,j}.
\]

When index domains depend on each other, changing the order may require rewriting the bounds. One cannot simply swap the two summation signs while keeping all bounds unchanged if the conditions on the indices have changed.

## 8. Boundary conventions in mathematics and programming

This section is especially important when translating formulas into loops. Summation and product notation with two integer bounds usually include **both endpoints**:

\[
\sum_{i=l}^{r}a_i
=a_l+a_{l+1}+\cdots+a_r
\quad(l\le r).
\]

The number of indices included is \(r-l+1\). In many programming languages and libraries, index ranges are instead commonly represented in **half-open** form \([l,r)\): including \(l\), but excluding \(r\). Then:

\[
[l,r)=\{l,l+1,\ldots,r-1\},
\]

and there are \(r-l\) elements if \(l\le r\). The connection to summation notation is:

\[
\sum_{i=l}^{r-1}a_i.
\]

The two notations describe two different boundary conventions:

| Notation | Indices included | Number of elements when range is nonempty |
|---|---|---:|
| Closed bounds \([l,r]\) | \(l,l+1,\ldots,r\) | \(r-l+1\) |
| Half-open bounds \([l,r)\) | \(l,l+1,\ldots,r-1\) | \(r-l\) |

### 8.1. Example of converting a sum to a loop

Suppose we need to compute:

\[
S=\sum_{i=2}^{5}i=2+3+4+5=14.
\]

The loop uses a less-than-or-equal condition on the upper bound:

~~~java
int sum = 0;
for (int i = 2; i <= 5; i++) {
    sum += i;
}
~~~

If the condition \(i<5\) is used, the loop only takes 2, 3, 4 and omits the term 5. Conversely, if the upper bound is already an exclusive bound, then \(i<r\) must be used:

~~~java
int sum = 0;
for (int i = 2; i < 6; i++) {
    sum += i;
}
~~~

Both code snippets compute the sum from 2 to 5. The termination condition must match the meaning of the bound.

### 8.2. Half-open intervals and array indices

An array of \(n\) elements usually has indices from 0 to \(n-1\). Therefore, iterating over the entire array can be written:

~~~java
for (int i = 0; i < n; i++) {
    // xử lý phần tử a[i]
}
~~~

The range \([0,n)\) has exactly \(n\) positions. When iterating over a range from position \(l\) up to before position \(r\), use \([l,r)\); the number of elements is \(r-l\). This representation is convenient when splitting adjacent ranges: \([l,k)\) and \([k,r)\) do not overlap, do not omit elements, and combine into \([l,r)\).

### 8.3. The empty range case

The half-open interval \([l,l)\) contains no elements. The loop:

~~~java
for (int i = l; i < l; i++) {
    // không chạy
}
~~~

will not execute its loop body. If a product variable is initialized to 1, the result remains 1; if a sum variable is initialized to 0, the result remains 0. This matches the empty product and empty sum conventions.

## 9. Using summation notation to analyze algorithms

Summation notation helps count the operations of nested loops. Consider an algorithm whose outer loop runs \(i=1,\ldots,n\) and whose inner loop runs \(j=1,\ldots,i\):

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

In iteration \(i\), the inner loop runs \(i\) times. The total number of executions of the inner statement is:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\frac{n^2+n}{2}.
\]

As \(n\) grows, the number of operations grows quadratically, so \(T(n)\in\Theta(n^2)\). If the inner bound is mistakenly taken as \(j=1,\ldots,i-1\), the number of operations will be:

\[
\sum_{i=1}^{n}(i-1)=\frac{n(n-1)}{2}.
\]

The two expressions differ in exact value, even though both have growth order \(\Theta(n^2)\). When proving exact operation counts, differences at the bounds must not be ignored.

## 10. Common mistakes

1. **Forgetting to include the upper bound.** In \(\sum_{i=1}^{n}a_i\), index \(n\) is included. If you want to stop before \(n\), write the bound or condition explicitly under the half-open convention.
2. **Miscounting the number of elements.** The closed range \([l,r]\) has \(r-l+1\) elements; the half-open range \([l,r)\) has \(r-l\) elements.
3. **Shifting the index but forgetting to shift the bounds.** When setting \(j=i+c\), both the lower and upper bounds must be shifted by \(c\).
4. **Initializing a product to 0.** A product must be initialized to the identity element 1; if initialized to 0, all subsequent results become 0.
5. **Applying linearity to products.** Sums can be split over addition, but products do not distribute in the same way.
6. **Forgetting the empty case.** When the lower bound exceeds the upper bound, apply the empty sum convention of 0 and empty product convention of 1 if using standard finite sum/product conventions.
7. **Using a conditional formula while ignoring special cases.** The geometric sum formula has denominator \(1-r\), so \(r=1\) must be handled separately.

## 11. Self-check exercises

**Question 1.** Expand and compute \(\sum_{i=3}^{6}(2i-1)\).

**Question 2.** How many terms are in \(\sum_{i=4}^{12}a_i\)?

**Question 3.** Compute \(\prod_{i=1}^{4}(i+1)\).

**Question 4.** Under the empty sum and empty product conventions, what are the values of \(\sum_{i=5}^{2}a_i\) and \(\prod_{i=5}^{2}a_i\)?

**Question 5.** Shift the index to write \(\sum_{i=0}^{n-1}a_{i+1}\) with the index starting at 1.

**Question 6.** A loop has condition \(i<10\), starts at \(i=3\), and increments by 1 each time; how many times does it run and which index range does it correspond to?

**Question 7.** An outer loop runs \(i=1,\ldots,n\) and an inner loop runs \(j=1,\ldots,i-1\). Express the total number of inner loop iterations using summation notation and simplify.

### Suggested answers

1. \(5+7+9+11=32\).
2. \(12-4+1=9\) terms.
3. \(2\cdot3\cdot4\cdot5=120\).
4. Empty sum equals 0; empty product equals 1.
5. Set \(j=i+1\), giving \(\sum_{j=1}^{n}a_j\).
6. Runs 7 times with values \(3,4,5,6,7,8,9\), i.e., the range \([3,10)\).
7. The iteration count is \(\sum_{i=1}^{n}(i-1)=n(n-1)/2\).

## Conclusion

The notation \(\sum\) describes adding terms by index, while \(\prod\) describes multiplying factors. The lower and upper bounds of these two notations are usually understood to include both endpoints; when the lower bound exceeds the upper bound, the empty sum equals 0 and the empty product equals 1. When translating formulas into programs, one must distinguish the closed range \([l,r]\) from the half-open range \([l,r)\), check the number of elements, and handle the zero-element case properly. These conventions help write formulas, construct proofs, and count algorithm operations accurately.
