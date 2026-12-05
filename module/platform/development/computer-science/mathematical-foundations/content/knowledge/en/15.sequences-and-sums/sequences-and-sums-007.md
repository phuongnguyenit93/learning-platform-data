# Telescoping sums and term cancellation

In **Computer Science Mathematical Foundations**, many problems require computing the sum of a sequence of expressions with a repeating structure. If every term is expanded, the expression can look long and hard to handle. However, sometimes each term contains two nearly identical parts with opposite signs; when summing the entire sequence, most of the terms cancel out pairwise. This technique is called a **telescoping sum**.

Telescoping sums help turn a sum with many terms into the difference of a few boundary terms. The technique appears in finite sums, infinite series, rational expression transformations, finite difference analysis, and algorithm analysis. This lesson presents how to recognize cancellation structures, write sums in difference form, handle indices and limits, and points out common mistakes when canceling terms.

## 1. Idea of a telescoping sum

A sum is called **telescoping** when intermediate terms cancel out after expanding and adding, leaving only one term at the beginning and end or a few boundary terms.

Example:

\[
S_n=(a_1-a_2)+(a_2-a_3)+(a_3-a_4)+\cdots+(a_n-a_{n+1}).
\]

Expanding completely:

\[
\begin{aligned}
S_n={}&a_1-a_2+a_2-a_3+a_3-a_4\\
&+\cdots+a_n-a_{n+1}.
\end{aligned}
\]

Each middle term appears once with a plus sign and once with a minus sign:

\[
-a_2+a_2=0,\quad -a_3+a_3=0,\quad\ldots
\]

Therefore only the following remains:

\[
\boxed{S_n=a_1-a_{n+1}}.
\]

This is the basic pattern of the telescoping technique. Instead of evaluating each pair separately, we recognize that all middle parts cancel themselves out.

### Illustration with concrete numbers

\[
\begin{aligned}
S_4={}&(10-8)+(8-5)+(5-1)+(1-(-2))\\
={}&10-\cancel8+\cancel8-\cancel5+\cancel5-\cancel1+\cancel1-(-2)\\
={}&10-(-2)=12.
\end{aligned}
\]

The numbers 8, 5, and 1 disappear because they appear in two positions with opposite signs. Only the two boundary values 10 and -2 remain.

## 2. Difference form of a sum

The clearest way to recognize a telescoping sum is to write each term as the difference of two consecutive values.

Suppose a sequence \(b_1,b_2,\ldots\) is given and:

\[
u_k=b_k-b_{k+1}.
\]

Then:

\[
\begin{aligned}
\sum_{k=1}^{n}u_k
&=\sum_{k=1}^{n}(b_k-b_{k+1})\\
&=b_1-b_{n+1}.
\end{aligned}
\]

General formula:

\[
\boxed{\sum_{k=m}^{n}(b_k-b_{k+1})=b_m-b_{n+1}}.
\]

If the term has the opposite form \(u_k=b_{k+1}-b_k\), then:

\[
\boxed{\sum_{k=m}^{n}(b_{k+1}-b_k)=b_{n+1}-b_m}.
\]

The sign of the result depends on the order of subtraction. One must preserve the order in each difference before canceling.

### Example: sum of consecutive differences

Compute:

\[
S_n=\sum_{k=1}^{n}\big((k+1)^2-k^2\big).
\]

Let \(b_k=k^2\). We have:

\[
S_n=b_{n+1}-b_1=(n+1)^2-1.
\]

Because \((k+1)^2-k^2=2k+1\), this sum can also be checked by adding the sequence of consecutive odd numbers:

\[
3+5+7+\cdots+(2n+1)=n(n+2).
\]

The simplified result is:

\[
S_n=(n+1)^2-1=n^2+2n.
\]

This example also reminds us to re-check the expression after simplifying, avoiding confusing it with the sum of consecutive even numbers.

## 3. Basic example: sum of consecutive fractions

Consider the sum:

\[
S_n=\sum_{k=1}^{n}\frac{1}{k(k+1)}.
\]

We decompose each term:

\[
\frac{1}{k(k+1)}
=\frac{1}{k}-\frac{1}{k+1},
\]

because:

\[
\frac{1}{k}-\frac{1}{k+1}
=\frac{(k+1)-k}{k(k+1)}
=\frac{1}{k(k+1)}.
\]

Substituting into the sum:

\[
S_n=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right).
\]

Expanding:

\[
\begin{aligned}
S_n={}&\left(1-\frac12\right)
+\left(\frac12-\frac13\right)
+\left(\frac13-\frac14\right)\\
&+\cdots+
\left(\frac1n-\frac1{n+1}\right).
\end{aligned}
\]

The terms from \(1/2\) to \(1/n\) cancel out. Result:

\[
\boxed{S_n=1-\frac{1}{n+1}=\frac{n}{n+1}}.
\]

Example with \(n=4\):

\[
1-\frac12+\frac12-\frac13+\frac13-\frac14+\frac14-\frac15
=1-\frac15=\frac45.
\]

We computed the sum of \(n\) fractions using only two boundary terms.

## 4. Finding cancellation structure using partial fraction decomposition

Many sums do not immediately reveal the form \(b_k-b_{k+1}\). A useful technique is decomposing a fraction into simpler parts.

For linear denominators, we often seek to write:

\[
\frac{1}{(k+a)(k+b)}
=\frac{A}{k+a}+\frac{B}{k+b}.
\]

After determining \(A,B\), the two parts can produce fractions at consecutive indices and cancel out in the sum.

### Example: sum with a gap of two indices

Compute:

\[
S_n=\sum_{k=1}^{n}\frac{1}{k(k+2)}.
\]

Decomposing:

\[
\frac{1}{k(k+2)}
=\frac12\left(\frac1k-\frac1{k+2}\right).
\]

Therefore:

\[
S_n=\frac12\sum_{k=1}^{n}
\left(\frac1k-\frac1{k+2}\right).
\]

Expanding a few initial and final terms:

\[
\begin{aligned}
2S_n={}&
\left(1+\frac12+\frac13+\cdots+\frac1n\right)\\
&-\left(\frac13+\frac14+\cdots+\frac1{n+2}\right).
\end{aligned}
\]

The terms from \(1/3\) to \(1/n\) are canceled. Remaining:

\[
2S_n=1+\frac12-\frac1{n+1}-\frac1{n+2}.
\]

Thus:

\[
\boxed{
S_n=\frac34-\frac{1}{2(n+1)}-\frac{1}{2(n+2)}
}.
\]

When two indices are separated by two units, not every term cancels immediately with the adjacent term; two initial terms and two final terms remain.

## 5. Using index shifting to reveal canceling terms

A sum may contain nearly identical expressions whose indices are not yet aligned. We can shift the index variable to bring them to the same domain.

Example:

\[
S_n=\sum_{k=1}^{n}a_k-\sum_{k=2}^{n+1}a_k.
\]

The two sums share a common part from \(a_2\) to \(a_n\). Canceling the common part:

\[
\boxed{S_n=a_1-a_{n+1}}.
\]

Another way is to shift the index in the second sum. Let \(j=k-1\); when \(k=2\) then \(j=1\), and when \(k=n+1\) then \(j=n\). Then:

\[
\sum_{k=2}^{n+1}a_k
=\sum_{j=1}^{n}a_{j+1}.
\]

We obtain:

\[
S_n=\sum_{k=1}^{n}(a_k-a_{k+1}).
\]

### Rules when shifting indices

When introducing a new index, one must simultaneously update:

1. The index in the expression.
2. The lower bound of the sum.
3. The upper bound of the sum.
4. The dummy variable name if needed to avoid confusion.

Do not change \(k\) to \(k+1\) in the expression while keeping both summation bounds unchanged.

## 6. Sums with a general index offset

A common form is:

\[
S_n=\sum_{k=m}^{n}(a_k-a_{k+r}),
\]

where \(r\) is a positive integer. Expanding:

\[
\begin{aligned}
S_n={}&(a_m+a_{m+1}+\cdots+a_n)\\
&-(a_{m+r}+a_{m+r+1}+\cdots+a_{n+r}).
\end{aligned}
\]

Terms in the intersection of the two index ranges cancel out. If \(n-m+1\geq r\), the result is:

\[
\boxed{
S_n=\sum_{k=m}^{m+r-1}a_k
-\sum_{k=n+1}^{n+r}a_k
}.
\]

Only \(r\) terms at the beginning and \(r\) terms at the end remain. With \(r=1\), we return to the basic telescoping formula.

### Example with offset three

\[
S_n=\sum_{k=1}^{n}(a_k-a_{k+3}).
\]

When \(n\geq3\):

\[
S_n=(a_1+a_2+a_3)
-(a_{n+1}+a_{n+2}+a_{n+3}).
\]

This formula is useful when a sum is formed from sliding index windows or shifted sequences.

## 7. Sums of differences and finite differences

For a sequence \(b_k\), define the **forward difference**:

\[
\Delta b_k=b_{k+1}-b_k.
\]

Then the sum of consecutive differences is:

\[
\sum_{k=m}^{n}\Delta b_k
=\sum_{k=m}^{n}(b_{k+1}-b_k)
=b_{n+1}-b_m.
\]

This is the discrete version of the idea that the integral of a derivative over an interval equals the difference of values at the two endpoints. The finite difference measures the change from one position to the next; summing all changes yields the net change from start to finish.

### Example: balance changing step by step

Suppose a balance \(B_k\) after step \(k\) changes by an amount \(\Delta B_k\):

\[
\Delta B_k=B_{k+1}-B_k.
\]

Total change over \(n\) steps:

\[
\sum_{k=0}^{n-1}\Delta B_k
=B_n-B_0.
\]

One does not need to know each intermediate change if only the net total change is needed. Intermediate increases and decreases are already accounted for in the final value.

## 8. Telescoping products

The cancellation idea also applies to products, when each factor is the ratio of two consecutive values.

If all \(b_k\) are nonzero, consider:

\[
P_n=\prod_{k=m}^{n}\frac{b_k}{b_{k+1}}.
\]

Expanding:

\[
P_n=
\frac{b_m}{b_{m+1}}
\cdot
\frac{b_{m+1}}{b_{m+2}}
\cdots
\frac{b_n}{b_{n+1}}.
\]

The intermediate factors cancel between numerators and denominators:

\[
\boxed{P_n=\frac{b_m}{b_{n+1}}}.
\]

### Example

\[
P_n=\prod_{k=1}^{n}\frac{k}{k+1}.
\]

Expanding:

\[
P_n=\frac12\cdot\frac23\cdot\frac34
\cdots\frac{n}{n+1}.
\]

Result:

\[
\boxed{P_n=\frac1{n+1}}.
\]

This is a telescoping product. One must ensure denominators are nonzero so that every factor is well-defined.

## 9. From finite sums to infinite series

For an infinite series, we do not directly add infinitely many terms. First consider the finite partial sum:

\[
S_N=\sum_{k=1}^{N}u_k.
\]

The series \(\sum_{k=1}^{\infty}u_k\) converges when the limit of the partial sum exists and is finite:

\[
\sum_{k=1}^{\infty}u_k
=\lim_{N\to\infty}S_N.
\]

If \(u_k=b_k-b_{k+1}\), we have:

\[
S_N=b_1-b_{N+1}.
\]

Therefore, if the limit \(L=\lim_{N\to\infty}b_{N+1}\) exists and is finite, then:

\[
\boxed{
\sum_{k=1}^{\infty}(b_k-b_{k+1})=b_1-L
}.
\]

If \(b_{N+1}\) does not have a finite limit, the partial sum does not converge by this formula.

### Example: a convergent series of fractions

Consider:

\[
\sum_{k=1}^{\infty}\frac{1}{k(k+1)}.
\]

The partial sum was computed in section 3:

\[
S_N=1-\frac{1}{N+1}.
\]

Taking the limit:

\[
\lim_{N\to\infty}S_N=1.
\]

Therefore:

\[
\boxed{
\sum_{k=1}^{\infty}\frac{1}{k(k+1)}=1
}.
\]

### Example: a divergent telescoping sum

Consider:

\[
\sum_{k=1}^{\infty}(k-(k+1)).
\]

Each term equals \(-1\), and the partial sum is:

\[
S_N=1-(N+1)=-N.
\]

Because \(S_N\to-\infty\), the series diverges. The telescoping form does not automatically guarantee convergence; the limit of the boundary part must still be finite.

## 10. Telescoping sums and sequence limits

Some finite sums can be used to deduce the limit of a sequence. For example, if:

\[
S_n=\sum_{k=1}^{n}(b_k-b_{k+1}),
\]

then:

\[
S_n=b_1-b_{n+1}.
\]

If it is known that \(b_n\to L\), we immediately have:

\[
S_n\to b_1-L.
\]

Conversely, if it is known that the partial sum \(S_n\) converges to \(S\), then:

\[
b_{n+1}=b_1-S_n
\]

also converges to \(b_1-S\). This relationship shows that sums of differences and sequence limits are tightly connected.

Note: a telescoping series can converge even if the terms have positive or negative signs; what determines convergence is the limit of the partial sums. Do not conclude convergence merely from seeing a few terms cancel without checking the boundary part as \(N\) approaches infinity.

## 11. Applications in algorithm analysis

Telescoping sums help simplify total cost, total state change, and potential analysis in algorithms.

### Total change of a state quantity

Suppose an algorithm starts with quantity \(B_0\). At step \(k\), the quantity changes by:

\[
\Delta B_k=B_{k+1}-B_k.
\]

After \(n\) steps:

\[
\sum_{k=0}^{n-1}\Delta B_k=B_n-B_0.
\]

If \(B_k\) is the number of elements in a data structure, the sum of changes equals the final number of elements minus the initial number of elements. This can help count total insertions and deletions when only the net change matters.

### Potential method in amortized analysis

In amortized analysis, assign a potential function \(\Phi(D_i)\) to the state of a data structure. If the \(i\)-th operation has actual cost \(c_i\), the amortized cost is defined as:

\[
\widehat c_i
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Summing over \(n\) operations:

\[
\begin{aligned}
\sum_{i=1}^{n}\widehat c_i
&=\sum_{i=1}^{n}c_i
+\sum_{i=1}^{n}(\Phi(D_i)-\Phi(D_{i-1}))\\
&=\sum_{i=1}^{n}c_i+\Phi(D_n)-\Phi(D_0).
\end{aligned}
\]

The intermediate potentials cancel out. Rearranging:

\[
\boxed{
\sum_{i=1}^{n}c_i
=\sum_{i=1}^{n}\widehat c_i+\Phi(D_0)-\Phi(D_n)
}.
\]

If \(\Phi(D_n)\geq0\) and \(\Phi(D_0)=0\), the total actual cost does not exceed the total amortized cost. This is a direct application of telescoping sums.

## 12. How to solve a telescoping problem

One can apply the following procedure:

1. **Clearly write the sum and index bounds.** Identify the first term, last term, and domain of the index.
2. **Look for two nearly identical parts.** Check whether one part appears in the next term with the opposite sign.
3. **Transform each term.** Use partial fraction decomposition, index shifting, or finite difference representation to put the sum into the form \(b_k-b_{k+1}\).
4. **Expand a few initial and final terms.** This helps detect index offsets and remaining boundary terms.
5. **Cancel the common part.** Only cancel expressions that are identical, have the same value, and have opposite signs.
6. **Re-check the bounds.** Ensure the last term has the right index, usually \(n+1\) or \(n+r\).
7. **If it is an infinite series, take the limit of the partial sum.** Do not skip checking the limit of the boundary part.

## 13. Common mistakes

| Mistake | How to fix |
|---|---|
| Canceling two similar expressions with different indices | Write the index of each term clearly before canceling. |
| Forgetting the last term has index \(n+1\) | For \(\sum_{k=1}^{n}(b_k-b_{k+1})\), the result is \(b_1-b_{n+1}\). |
| Shifting the index while keeping the summation bounds unchanged | Update both the expression and the lower and upper bounds. |
| Reversing the order of subtraction | Preserve the sign of each difference; \(b_k-b_{k+1}\) and \(b_{k+1}-b_k\) give opposite results. |
| Checking only a few initial terms | Write the sum symbolically and identify the entire canceled part accurately. |
| Applying the telescoping formula to any sum | Must prove each term actually has the consecutive-difference form or a common part to cancel. |
| Concluding an infinite series converges solely from cancellation | Examine the limit of the partial sum and boundary terms. |
| Confusing telescoping sums with telescoping products | Sums cancel by addition/subtraction; products cancel by reducing numerators and denominators of factors. |

## 14. Self-check

**Question 1.** Compute:

\[
\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right).
\]

**Hint:** The intermediate terms cancel each other out; the result is \(1-\frac1{n+1}\).

**Question 2.** Compute:

\[
\sum_{k=2}^{n}(a_k-a_{k+1}).
\]

**Hint:** This is a sum of differences with lower bound equal to 2, so the result is \(a_2-a_{n+1}\).

**Question 3.** Compute:

\[
\sum_{k=1}^{n}\left(\frac1k-\frac1{k+2}\right).
\]

**Hint:** Write the two index sequences separately; terms from \(1/3\) to \(1/n\) are canceled. The result is \(1+\frac12-\frac1{n+1}-\frac1{n+2}\).

**Question 4.** Compute:

\[
\prod_{k=1}^{n}\frac{k+1}{k}.
\]

**Hint:** Reduce consecutive numerators and denominators; the result is \(n+1\).

**Question 5.** If \(b_n\to L\), what is the value of the telescoping series \(\sum_{k=1}^{\infty}(b_k-b_{k+1})\)?

**Hint:** The partial sum equals \(b_1-b_{N+1}\), so the sum equals \(b_1-L\).

**Question 6.** In the potential method, why does the sum of differences \(\Phi(D_i)-\Phi(D_{i-1})\) leave only two boundary terms?

**Hint:** Each intermediate state potential appears once with a plus sign and once with a minus sign.

## 15. Connections to subsequent topics

Telescoping sums turn a multi-term addition into a difference of boundary values. The core of the technique is recognizing the difference structure, aligning indices, and tracking terms that do not cancel out. When moving to infinite series, we use partial sums and limits; when analyzing algorithms, we use the same cancellation to sum state changes or potentials across multiple steps.

When encountering a complex sum, look for a way to express each term as the difference of two consecutive expressions. Then write out a few initial and final terms, identify the overlap, cancel the terms properly, and retain the boundary parts. This approach makes computing sums and proving bounds concise and verifiable step by step.
