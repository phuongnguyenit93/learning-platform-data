# Floor and ceiling functions and handling non-divisible counts

## Learning Objectives

After this lesson, you can:

- Define the floor function and the ceiling function using inequalities.
- Correctly compute the integer part of a quotient, including when the quotient is negative.
- Use division with remainder to handle counts of elements not divisible by the group size.
- Compute the number of blocks, the size of the last block, and how to distribute work evenly.
- Analyze the number of iterations when the step size does not divide the index range evenly.
- Use floor and ceil in recursive partitioning, search trees, and asymptotic bounds.
- Avoid errors caused by integer division conventions, integer overflow, and floating-point rounding.

## 1. Why Do We Need Floor and Ceiling Functions?

In algorithms, data is often divided into groups of fixed size. For example:

- Dividing 23 records into pages, where each page holds at most 5 records.
- Distributing 100 tasks across 6 processors.
- Traversing an array in blocks of 8 elements.
- Splitting a problem with \(n\) elements into two nearly equal subproblems.
- Computing the number of loop iterations when each step increases the index by \(k\).

When the number of elements is not divisible by the group size, we need to decide what to do with the remainder. If we only use integer division without specifying a rounding convention, the program may omit the last elements or create one group too few.

Two mathematical functions that solve this are the **floor function** and the **ceiling function**:

- The floor function takes the greatest integer not exceeding a real number.
- The ceiling function takes the smallest integer not less than a real number.

They appear frequently in algorithm analysis because many countable quantities must be integers, whereas dividing two sizes can yield a non-integer result.

## 2. Definition of the Floor and Ceiling Functions

For a real number \(x\), the floor of \(x\), denoted \(\lfloor x\rfloor\), is the greatest integer not exceeding \(x\):

\[
\lfloor x\rfloor \leq x < \lfloor x\rfloor+1.
\]

The ceiling of \(x\), denoted \(\lceil x\rceil\), is the smallest integer not less than \(x\):

\[
\lceil x\rceil-1 < x \leq \lceil x\rceil.
\]

In other words:

- Floor rounds down along the number line.
- Ceiling rounds up along the number line.

If \(x\) is already an integer, both functions give the same result:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

If \(x\) is not an integer, then:

\[
\lfloor x\rfloor < x < \lceil x\rceil
\]

and

\[
\lceil x\rceil=\lfloor x\rfloor+1.
\]

### Examples with positive numbers

\[
\lfloor 4.2\rfloor=4,\qquad
\lceil 4.2\rceil=5.
\]

\[
\lfloor 7\rfloor=7,\qquad
\lceil 7\rceil=7.
\]

### Examples with negative numbers

\[
\lfloor -2.3\rfloor=-3,\qquad
\lceil -2.3\rceil=-2.
\]

\[
\lfloor -5\rfloor=-5,\qquad
\lceil -5\rceil=-5.
\]

The point to remember is that floor does not mean truncating the fractional part. For negative numbers, truncating the fractional part usually rounds toward 0, whereas floor rounds toward negative infinity. For example, \(-2.3\) has a floor of \(-3\), not \(-2\).

## 3. Some Useful Properties

For every real number \(x\), we have:

\[
\lfloor x\rfloor \leq x \leq \lceil x\rceil.
\]

And the two operations are related through negation:

\[
\lfloor -x\rfloor=-\lceil x\rceil,
\qquad
\lceil -x\rceil=-\lfloor x\rfloor.
\]

For example:

\[
\lfloor -3.7\rfloor=-4
=-\lceil 3.7\rceil.
\]

If \(m\) is an integer, then:

\[
\lfloor x+m\rfloor=\lfloor x\rfloor+m,
\]

\[
\lceil x+m\rceil=\lceil x\rceil+m.
\]

If \(a\leq b\), both functions preserve order:

\[
\lfloor a\rfloor\leq\lfloor b\rfloor,
\qquad
\lceil a\rceil\leq\lceil b\rceil.
\]

For non-negative \(n\) and positive integer \(k\), we can use these functions to turn a real quotient into an integer number of groups. For example, the minimum number of groups of capacity \(k\) to hold \(n\) elements is \(\lceil n/k\rceil\).

### Floor and ceiling do not distribute arbitrarily over addition

There is no general identity allowing floor or ceiling to be distributed over addition:

\[
\lfloor a+b\rfloor
\ne
\lfloor a\rfloor+\lfloor b\rfloor
\]

and

\[
\lceil a+b\rceil
\ne
\lceil a\rceil+\lceil b\rceil.
\]

For instance, with \(a=b=0.6\):

\[
\lfloor a+b\rfloor=1,
\quad
\lfloor a\rfloor+\lfloor b\rfloor=0.
\]

We have the useful inequalities:

\[
\lfloor a\rfloor+\lfloor b\rfloor
\leq \lfloor a+b\rfloor
\]

and

\[
\lceil a+b\rceil
\leq \lceil a\rceil+\lceil b\rceil.
\]

These relations often help bound the number of elements or the number of steps in proofs.

## 4. Division with Remainder and Writing Floor and Ceiling Using Integers

For two integers \(n\geq 0\) and \(k>0\), Euclidean division gives two integers \(q,r\) such that:

\[
n=qk+r,\qquad 0\leq r<k.
\]

Where:

\[
q=\left\lfloor\frac{n}{k}\right\rfloor,
\qquad
r=n\bmod k.
\]

- \(q\) is the number of full groups containing exactly \(k\) elements.
- \(r\) is the number of remaining elements after taking the full groups.

The number of groups needed if each group holds at most \(k\) elements is:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\begin{cases}
q, & r=0,\\
q+1, & r>0.
\end{cases}
\]

This can be written compactly:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n}{k}\right\rfloor
+
\begin{cases}
0,&n\bmod k=0,\\
1,&n\bmod k\ne 0.
\end{cases}
\]

For non-negative integers, a common programming idiom is:

~~~text
groups = n / k
if n % k != 0:
    groups = groups + 1
~~~

Here integer division \(n/k\) gives the floor result because \(n\) is non-negative and \(k\) is positive.

Another familiar mathematical way to write this is:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n+k-1}{k}\right\rfloor.
\]

This formula is convenient for reasoning, but in programs with bounded integer types, the addition \(n+k-1\) can overflow. Dividing and then checking the remainder is usually safer when \(n\) and \(k\) are near the data type limit.

### Example: 23 elements, at most 5 elements per group

We have:

\[
23=4\cdot 5+3.
\]

Therefore:

- There are 4 full groups, each with 5 elements.
- 3 elements remain.
- One more final group is needed.

The total number of groups is:

\[
\left\lceil\frac{23}{5}\right\rceil
=4+1=5.
\]

If we used floor, we would get 4 groups and omit 3 elements. Floor only counts full groups; ceiling counts the number of groups needed to hold all elements.

### Divisible case

With \(n=25\), \(k=5\):

\[
25=5\cdot5+0,
\qquad
\left\lceil\frac{25}{5}\right\rceil=5.
\]

There is no remainder group, so floor and ceiling are equal.

### Case with fewer elements than capacity

With \(n=3\), \(k=8\):

\[
\left\lceil\frac{3}{8}\right\rceil=1.
\]

We still need one group to hold the three elements. We must not use floor because \(\lfloor 3/8\rfloor=0\).

If \(n=0\), the number of groups needed is 0. The ceiling formula also gives this result when \(k>0\).

## 5. Last Group Size and Distributing Work Evenly

We do not always only need to know the number of groups. Sometimes we need to determine the size of each group.

With \(n\) elements divided into groups of maximum capacity \(k\), the number of groups is:

\[
g=\left\lceil\frac{n}{k}\right\rceil.
\]

If \(n>0\), the size of the last group is:

\[
last=n-k(g-1).
\]

Another way is to use the remainder:

\[
last=
\begin{cases}
k,&n\bmod k=0,\\
n\bmod k,&n\bmod k\ne 0.
\end{cases}
\]

For example, dividing 23 elements into groups of at most 5 elements:

| Group | Elements | Size |
|---|---|---:|
| 1 | 1–5 | 5 |
| 2 | 6–10 | 5 |
| 3 | 11–15 | 5 |
| 4 | 16–20 | 5 |
| 5 | 21–23 | 3 |

The last group is smaller than the previous groups, but no elements are omitted.

### Distributing evenly across exactly \(p\) processors

Another problem is distributing \(n\) tasks across exactly \(p\) processors so that the workload is as balanced as possible. Let:

\[
q=\left\lfloor\frac{n}{p}\right\rfloor,
\qquad
r=n\bmod p.
\]

We assign:

- \(r\) processors receive \(q+1\) tasks.
- The remaining \(p-r\) processors receive \(q\) tasks.

Then the total number of tasks is:

\[
r(q+1)+(p-r)q=pq+r=n.
\]

The number of tasks between any two processors differs by at most 1.

For example, distributing 23 tasks across 5 processors:

\[
q=\lfloor 23/5\rfloor=4,\qquad r=3.
\]

Three processors receive 5 tasks, and two processors receive 4 tasks. The total is \(3\cdot5+2\cdot4=23\).

If \(n<p\), some processors receive 0 tasks. This is a valid result when we have exactly \(p\) processors but fewer tasks than processors.

## 6. Number of Blocks and Block Indices in an Array

When processing an array in blocks of size \(B\), we often need to map an element index to the block containing it.

Suppose the array is 0-indexed and \(B>0\). For an element at index \(i\):

\[
block(i)=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
offset(i)=i\bmod B.
\]

Where:

- \(block(i)\) is the block number.
- \(offset(i)\) is the position of the element inside the block.

Example with \(B=4\):

| Element index \(i\) | Block | Position within block |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 0 | 1 |
| 2 | 0 | 2 |
| 3 | 0 | 3 |
| 4 | 1 | 0 |
| 5 | 1 | 1 |
| 8 | 2 | 0 |
| 9 | 2 | 1 |

If the array has \(n\) elements, the number of blocks to process is:

\[
blocks=\left\lceil\frac{n}{B}\right\rceil.
\]

For example, \(n=10\), \(B=4\), the number of blocks is 3. The first two blocks have 4 elements, and the last block has 2 elements.

If 1-based indexing is used, the mapping formula changes:

\[
block(i)=\left\lfloor\frac{i-1}{B}\right\rfloor,
\qquad
offset(i)=(i-1)\bmod B.
\]

This is why index conventions must be consistent. Using the formula for 0-based indexing on a 1-based array can cause block misalignment errors.

## 7. Floor and Ceiling in Loops

Consider the loop:

~~~text
for i = 0; i < n; i = i + k:
    process(i)
~~~

with \(n\geq0\), \(k>0\). The values of \(i\) are:

\[
0,k,2k,3k,\ldots
\]

The loop runs when \(jk<n\). The non-negative integers \(j\) satisfying the condition are:

\[
j=0,1,\ldots,\left\lceil\frac{n}{k}\right\rceil-1
\]

if \(n>0\). Therefore, the number of iterations is:

\[
iterations=\left\lceil\frac{n}{k}\right\rceil.
\]

For example, \(n=17\), \(k=5\), the processed indices are 0, 5, 10, 15. The loop runs 4 times, which equals:

\[
\left\lceil\frac{17}{5}\right\rceil=4.
\]

If we used \(\lfloor n/k\rfloor=3\), we would undercount the last iteration.

### Loops starting from 1

For the loop:

~~~text
for i = 1; i <= n; i = i + k:
    process(i)
~~~

the processed values are \(1,1+k,1+2k,\ldots\), as long as they do not exceed \(n\). For \(n\geq1\), the number of iterations is still:

\[
\left\lceil\frac{n}{k}\right\rceil.
\]

If the range starts at \(a\) and ends at \(b\), with \(a\leq b\) and step size \(k>0\), the number of iterations is:

\[
\left\lfloor\frac{b-a}{k}\right\rfloor+1.
\]

We use floor because we only count complete steps not exceeding \(b-a\).

For example, from 3 to 20 with step size 6, the values are 3, 9, 15. The number of iterations:

\[
\left\lfloor\frac{20-3}{6}\right\rfloor+1
=\lfloor 17/6\rfloor+1
=2+1=3.
\]

### Being careful with the step at the end of the range

A loop that increments the index by adding \(k\) can encounter integer overflow if the index is near the limit of the integer type. In programs that need to handle very large sizes, one can compute the end boundary of each block by taking the minimum of the array bound and the start position plus the block size, while avoiding additions that exceed the representable range.

A safer way to structure this is to compute the number of remaining elements and then take the size of the next block:

~~~text
start = 0
while start < n:
    count = min(k, n - start)
    process_range(start, start + count)
    start = start + count
~~~

Here \(n-start\) is non-negative if the invariant \(0\leq start\leq n\) is maintained. This way of writing also makes it clear that the last block may be smaller than \(k\).

## 8. Floor and Ceiling When Dividing Recursive Problems

In divide-and-conquer algorithms, the problem size is often not divisible by an equal number of parts. We can split into parts of floor and ceiling sizes to guarantee no elements are lost.

For example, splitting an array of \(n\) elements into two halves:

\[
n_1=\left\lfloor\frac{n}{2}\right\rfloor,
\qquad
n_2=\left\lceil\frac{n}{2}\right\rceil.
\]

We always have:

\[
n_1+n_2=n
\]

and

\[
|n_1-n_2|\leq1.
\]

If \(n=9\), the two halves have sizes 4 and 5. If \(n=10\), both halves have size 5.

### Example in merge sort

Merge sort splits the array into two halves, sorts each half, and merges the results. When \(n\) is not a power of 2, the two subproblems have floor and ceiling sizes:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)
+\Theta(n).
\]

The \(\Theta(n)\) term is the cost of merging the two halves. Although the two subproblem sizes sometimes differ by one element, the depth of the recursion tree is still \(O(\log n)\), and the total cost is still \(\Theta(n\log n)\).

If we just write \(T(n)=2T(n/2)+\Theta(n)\), we are using a convenient approximation. The floor/ceil form expresses the integer sizes of the subproblems more accurately.

### Height of a halving tree

If each step splits a set of \(n\) elements into two nearly equal parts until each part has one element left, the maximum number of splitting levels is:

\[
h=\lceil\log_2 n\rceil
\]

for \(n\geq1\). For example, 9 elements require at most 4 splits along a path from the root to a leaf because:

\[
\lceil\log_2 9\rceil=4.
\]

When \(n\) is a power of 2, the logarithm is already an integer and needs no rounding. When \(n\) lies between two consecutive powers, ceiling ensures we have enough levels to reduce the size down to 1.

## 9. Floor and Ceiling in Asymptotic Analysis

Floor and ceiling usually do not change the asymptotic order when the argument grows sufficiently large. From the definition:

\[
x-1<\lfloor x\rfloor\leq x
\]

and

\[
x\leq\lceil x\rceil<x+1.
\]

Therefore, the two functions differ from their argument by less than 1.

As \(n\) grows with fixed \(k>0\):

\[
\left\lfloor\frac{n}{k}\right\rfloor
=\Theta(n),
\qquad
\left\lceil\frac{n}{k}\right\rceil
=\Theta(n).
\]

If \(k\) also varies with \(n\), \(k\) must be kept in the expression. For \(n\geq k>0\):

\[
\left\lceil\frac{n}{k}\right\rceil
=\Theta\left(\frac{n}{k}\right).
\]

The condition \(n\geq k\) is important. If \(0<n<k\), the ceiling equals 1 while \(n/k<1\), so one cannot conclude that the two quantities have the same asymptotic order over the entire domain \(n,k>0\) without stating the condition.

In many analyses, we can replace \(\lceil n/2\rceil\) with \(n/2\) to apply theorems or simplify expressions. However, when proving the correctness of indices, partitions, or group counts, exact floor/ceil must be kept.

## 10. Dividing Negative Numbers: Floor Differs from Truncation Toward 0

In mathematics, floor always rounds toward negative infinity. However, many programming languages define integer division by truncating the fractional part toward 0.

For example, when dividing by the positive number 5:

| Expression | Floor division | Truncation toward 0 |
|---|---:|---:|
| \(-17/5\) | \(-4\) | \(-3\) |
| \(-12/5\) | \(-3\) | \(-2\) |
| \(17/5\) | \(3\) | \(3\) |

Some languages use floor division for the integer division operator; several popular languages such as C, C++, and Java truncate the quotient toward 0. Therefore, the same source code expression may require different handling when negative numbers appear.

### Example with negative indices

Suppose we want to map an integer coordinate \(i\) into blocks of size \(B=5\), where block 0 contains coordinates 0 to 4, and block -1 contains coordinates -5 to -1.

For \(i=-1\), floor division gives:

\[
\left\lfloor-\frac{1}{5}\right\rfloor=-1.
\]

That is the correct block. If the language truncates toward 0, the integer division result is 0 and the element is mistakenly placed in block 0.

Therefore, when handling negative coordinates, spatial partitioning, shifted indices, or time windows before time 0, the correct division convention must be chosen.

### Adjusting a quotient truncated toward 0 to floor

Suppose \(a\) is an integer, \(b>0\), and the language provides a quotient \(q_0\) truncated toward 0 along with a remainder \(r_0\):

\[
a=q_0b+r_0.
\]

If \(a<0\) and \(r_0\ne0\), the floor quotient is one less than the quotient truncated toward 0:

\[
\lfloor a/b\rfloor=q_0-1.
\]

In all other cases, floor equals \(q_0\).

Similarly, ceiling can be computed from a quotient truncated toward 0:

- If \(a>0\) and \(r_0\ne0\), add 1 to the quotient.
- Otherwise, keep the quotient unchanged.

In real programs, one should prefer floor division or ceiling functions already provided by the library/language and clearly understand their contract. When adjusting manually, one must also check the sign convention of the modulo operation.

## 11. Avoiding Overflow and Floating-Point Rounding Errors

### Overflow in the add-before-dividing formula

The formula:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n+k-1}{k}\right\rfloor
\]

is mathematically true for \(n\geq0\), \(k>0\). However, if \(n\) and \(k\) are bounded integers, computing \(n+k-1\) can exceed the maximum value before the division takes place.

For example, if an integer type can only represent up to \(M\), and \(n\) is close to \(M\), adding \(k-1\) can overflow even though the resulting number of groups is still less than or equal to \(M\).

Computing:

~~~text
groups = n / k
if n % k != 0:
    groups = groups + 1
~~~

avoids the addition \(n+k-1\) and is suitable for \(n\geq0\), \(k>0\), provided division and remainder are defined according to the corresponding convention.

### Avoid using floating-point numbers for exact integer division

One could compute the number of groups by converting to floating-point and calling the ceiling function:

~~~text
groups = ceil(n / k)
~~~

This approach can run into problems if the conversion or floating-point division rounds incorrectly near an integer. For very large integers, floating-point types do not represent every integer exactly.

If only an integer group count is needed, using integer division and remainder is usually more accurate. The floating-point ceil function is appropriate when the inputs are genuinely real numbers and representation error has been accounted for.

### Checking the denominator

Every division in the formulas above requires \(k>0\). If \(k=0\), the number of groups is undefined. In programs, this condition must be checked before dividing to avoid division-by-zero errors.

For element counts, \(n\) usually must be non-negative. If the input is negative, it must be rejected or have its meaning clearly defined before applying group-counting formulas.

## 12. Process for Choosing Floor or Ceiling

When encountering division in a counting problem, ask:

1. **Are we counting full groups or needed groups?** Full groups usually use floor; the minimum number of groups to hold all elements usually uses ceiling.
2. **Do we need to keep the remainder?** If yes, use division and modulo instead of keeping only the quotient.
3. **Is a smaller last group acceptable?** If yes, ceiling is usually appropriate for computing the number of groups.
4. **Does the value domain include negative numbers?** If yes, the language's division convention must be checked.
5. **Can the integer type overflow?** Avoid the add-before-dividing formula if the addition risks exceeding the limit.
6. **Are the arguments integers or real numbers?** Use exact operations suited to the data type.
7. **Do we need an exact count or only an asymptotic order?** For asymptotic bounds, floor/ceil may be simplified when conditions allow, but they must not be dropped in boundary calculations.

A helpful interpretation is: floor usually counts how many times an interval is completely filled; ceiling usually counts how many intervals need to be opened to cover the entire range.

## 13. Common Mistakes

- **Using floor to compute the required number of groups.** The remainder will be omitted if no final group is created.
- **Using ceiling to count full groups.** The result can be one group too many when there is a remainder.
- **Confusing floor with truncation toward 0.** The two conventions differ for negative quotients.
- **Using \((n+k-1)/k\) without considering overflow.** The intermediate addition can exceed the data type limit.
- **Dividing by 0 or using a negative group size.** Group-counting formulas require \(k>0\).
- **Forgetting the \(n=0\) case.** With no elements, the required number of groups is 0.
- **Confusing 0-based indexing with 1-based indexing.** Block and offset formulas must change accordingly.
- **Ignoring the smaller last group.** Block-processing loops need to limit by the actual number of remaining elements.
- **Replacing floor/ceil with imprecise floating-point numbers.** For large integers, integer arithmetic is usually more reliable.
- **Simplifying asymptotically too early.** Floor/ceil may not affect the growth order, yet still determine the correctness of counts and indices.

## 14. Self-Check

### Question 1

There are 41 elements, and each group holds at most 8 elements. How many groups are needed, and how many elements are in the last group?

**Answer:** \(41=5\cdot8+1\), so \(\lceil41/8\rceil=6\) groups are needed. The first five groups have 8 elements, and the last group has 1 element.

### Question 2

Distribute 29 tasks across 4 processors so that the number of tasks between processors differs by at most 1. How many tasks does each processor receive?

**Answer:** \(q=\lfloor29/4\rfloor=7\), \(r=29\bmod4=1\). One processor receives 8 tasks, and the other three processors receive 7 tasks.

### Question 3

A loop starts from 0, increments by 6 each time, and runs while the index is less than 20. How many iterations are there?

**Answer:** The indices are 0, 6, 12, 18. The number of iterations is \(\lceil20/6\rceil=4\).

### Question 4

In a language where integer division truncates toward 0, the division expression \(-17/5\) yields \(-3\). What is the floor of this quotient?

**Answer:** \(\lfloor-17/5\rfloor=-4\), because \(-4\leq-3.4<-3\). The result truncated toward 0 is not the floor.

### Question 5

A 0-indexed array has 18 elements, divided into blocks of size 7. Which block does the element at index 16 belong to, and at what position within the block?

**Answer:** \(block=\lfloor16/7\rfloor=2\), \(offset=16\bmod7=2\). This is the third element if positions inside the block are counted from 1.

## Conclusion

Floor and ceiling functions convert quotients into integers for two different purposes: floor counts completed parts, whereas ceiling usually counts the number of groups or steps needed to cover the entire data. When handling non-divisible element counts, division with remainder gives the number of full groups and the remainder; combining with ceiling helps avoid omitting the last group. In algorithm analysis, these functions also describe subproblem sizes, loop iteration counts, and recursion tree heights. For correct implementation, one must pay attention to negative division conventions, integer overflow, starting indices, and floating-point errors.
