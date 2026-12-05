# Multinomial theorem and multinomial coefficients

The binomial theorem describes the expansion of a sum of two terms. When a sum has three or more terms, we need a more general formula: the **multinomial theorem**. The coefficients appearing in the expansion are called **multinomial coefficients**. They also count the number of ways to arrange a set of elements of multiple identical types, or the number of ways to assign positions into multiple groups of specified sizes.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Multinomial coefficients help model configurations with multiple groups, count strings with prescribed symbol occurrence counts, and analyze the number of cases in algorithms.

## 1. Multinomial coefficients

Given \(n\) elements and \(r\) non-negative integers \(k_1,k_2,\ldots,k_r\) satisfying:

\[
k_1+k_2+\cdots+k_r=n.
\]

The corresponding **multinomial coefficient** is denoted:

\[
\binom{n}{k_1,k_2,\ldots,k_r}
\]

and defined by:

\[
\boxed{
\binom{n}{k_1,k_2,\ldots,k_r}
=\frac{n!}{k_1!k_2!\cdots k_r!}.
}
\]

The values \(k_i\) indicate the number of elements belonging to the \(i\)-th group. The denominator removes permutations within each group that do not produce a new result.

### Direct calculation example

Suppose there are 7 positions to fill, in which:

- 3 positions receive symbol A;
- 2 positions receive symbol B;
- 2 positions receive symbol C.

The number of distinct strings is:

\[
\binom{7}{3,2,2}
=\frac{7!}{3!\,2!\,2!}
=\frac{5040}{24}
=210.
\]

The order of positions is preserved; symbols of the same type are indistinguishable from one another. For instance, swapping two letters A does not change the displayed string.

## 2. Why does the formula have a factorial fraction form?

Treat the \(n\) positions as distinct. If we temporarily assign distinct labels to all elements, there are \(n!\) ways to arrange them.

However, in the final result, \(k_1\) elements of the first type are identical, \(k_2\) elements of the second type are identical, and similarly for the remaining types. For a fixed displayed string:

- There are \(k_1!\) ways to permute the temporary labels within the first group.
- There are \(k_2!\) ways to permute the temporary labels within the second group.
- ...
- There are \(k_r!\) ways to permute the temporary labels within the \(r\)-th group.

These permutations do not create a new string. Because the groups are independent, each displayed string is counted exactly \(k_1!k_2!\cdots k_r!\) times. Dividing \(n!\) by that overcounting factor gives:

\[
\binom{n}{k_1,\ldots,k_r}
=\frac{n!}{\prod_{i=1}^{r}k_i!}.
\]

### Interpretation by choosing groups sequentially

We can also choose positions for each type in order:

1. Choose \(k_1\) positions out of \(n\) positions.
2. Choose \(k_2\) positions out of the remaining \(n-k_1\) positions.
3. Continue until the last group.

The number of ways is:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
\binom{n-k_1-\cdots-k_{r-1}}{k_r}.
\]

Simplifying the product of binomial coefficients:

\[
\begin{aligned}
&\frac{n!}{k_1!(n-k_1)!}
\cdot
\frac{(n-k_1)!}{k_2!(n-k_1-k_2)!}
\cdots\\
&\qquad=\frac{n!}{k_1!k_2!\cdots k_r!}.
\end{aligned}
\]

Both counting methods lead to the same formula.

## 3. Multinomial theorem

For \(n\) a non-negative integer and \(x_1,x_2,\ldots,x_r\) commuting variables, we have:

\[
\boxed{
(x_1+x_2+\cdots+x_r)^n
=
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,k_2,\ldots,k_r}
x_1^{k_1}x_2^{k_2}\cdots x_r^{k_r}.
}
\]

The sum is taken over all tuples of non-negative integers \((k_1,\ldots,k_r)\) whose sum equals \(n\).

Each term corresponds to a way of distributing \(n\) choices among \(r\) variables. The exponent \(k_i\) indicates how many times variable \(x_i\) is chosen; the multinomial coefficient counts the number of orderings that produce that same tuple of exponents.

### The binomial case

When \(r=2\), we have \(k_2=n-k_1\), so:

\[
(x+y)^n
=\sum_{k=0}^{n}\binom{n}{k}x^{n-k}y^k.
\]

This is precisely the binomial theorem. Thus, the multinomial theorem extends the binomial theorem from two terms to any finite number of terms.

## 4. Proof of the multinomial theorem by counting

Write the power as a product:

\[
(x_1+\cdots+x_r)^n
=\underbrace{(x_1+\cdots+x_r)\cdots(x_1+\cdots+x_r)}_{n\text{ factors}}.
\]

When expanding, from each factor we choose exactly one variable. Since there are \(n\) factors, each choice produces a product of \(n\) variables.

Consider the term:

\[
x_1^{k_1}x_2^{k_2}\cdots x_r^{k_r},
\qquad k_1+\cdots+k_r=n.
\]

To produce this term, we need to choose:

- \(k_1\) of the \(n\) factors to take \(x_1\);
- \(k_2\) of the remaining factors to take \(x_2\);
- and continue similarly for the other variables.

The number of ways to choose is:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
=\frac{n!}{k_1!k_2!\cdots k_r!}.
\]

Therefore the coefficient of the considered term is the multinomial coefficient. Every term in the expansion has this form, so the theorem is proved.

## 5. Three-term expansion example

Expand:

\[
(x+y+z)^3.
\]

The non-negative exponent tuples summing to 3 include:

- One variable with exponent 3: \((3,0,0)\) and its permutations.
- One variable with exponent 2, one variable with exponent 1: \((2,1,0)\) and its permutations.
- All three variables with exponent 1: \((1,1,1)\).

The corresponding coefficients:

\[
\binom{3}{3,0,0}=1,\qquad
\binom{3}{2,1,0}=3,\qquad
\binom{3}{1,1,1}=6.
\]

Therefore:

\[
\begin{aligned}
(x+y+z)^3
={}&x^3+y^3+z^3\\
&+3x^2y+3x^2z+3xy^2\\
&+3xz^2+3y^2z+3yz^2\\
&+6xyz.
\end{aligned}
\]

The term \(xyz\) has coefficient \(6=3!\), because the three variables can appear in \(3!\) orders across the three factors.

### An example with unequal exponents

Consider the term \(x^2y^3z\) in the expansion of \((x+y+z)^6\). The exponent tuple is \((2,3,1)\), so its coefficient equals:

\[
\binom{6}{2,3,1}
=\frac{6!}{2!\,3!\,1!}
=60.
\]

Therefore this term is \(60x^2y^3z\).

## 6. Important properties of multinomial coefficients

### Integrality and symmetry

For non-negative \(k_i\) summing to \(n\), a multinomial coefficient is a non-negative integer. The formula does not change if the \(k_i\) are permuted:

\[
\binom{n}{k_1,k_2,\ldots,k_r}
=
\binom{n}{k_{\pi(1)},k_{\pi(2)},\ldots,k_{\pi(r)}}
\]

for every permutation \(\pi\) of the indices. This reflects that renaming the groups does not change the number of ways to partition positions when group sizes are swapped in the same way.

### Boundary cases

If a group has size \(0\), we have \(0!=1\), so:

\[
\binom{n}{k_1,\ldots,k_{r-1},0}
=\binom{n}{k_1,\ldots,k_{r-1}}.
\]

If only one \(k_i=n\) and the remaining numbers equal \(0\), the coefficient equals \(1\). There is only one way to assign all positions to the same type.

### Sum of all coefficients in a row

Set all variables equal to \(1\) in the multinomial theorem:

\[
(1+1+\cdots+1)^n
=
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,\ldots,k_r}.
\]

The left-hand side has \(r\) terms equal to \(1\), therefore:

\[
\boxed{
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,\ldots,k_r}
=r^n.
}
\]

Counting meaning: each of the \(n\) positions is independently assigned one of \(r\) types, giving \(r^n\) strings. The sum partitions the strings by the occurrence count of each type.

### Multinomial recurrence formula

For \(n\geq1\) and \(k_1+\cdots+k_r=n\), we have:

\[
\boxed{
\binom{n}{k_1,\ldots,k_r}
=
\sum_{j=1}^{r}
\binom{n-1}{k_1,\ldots,k_j-1,\ldots,k_r}.
}
\]

By convention, a coefficient on the right-hand side equals \(0\) if an index is reduced to a negative number. This can be proved by considering the type of the element at the last position: it belongs to exactly one of the \(r\) types. If the last element belongs to type \(j\), there remain \(k_j-1\) elements of that type to arrange in the first \(n-1\) positions.

### Number of exponent tuples and distinct terms

The number of tuples of non-negative integers \((k_1,\ldots,k_r)\) with sum equal to \(n\) is:

\[
\boxed{\binom{n+r-1}{r-1}.}
\]

This is the problem of distributing \(n\) identical objects into \(r\) labeled groups, where empty groups are allowed (the stars and bars method). If the variables \(x_1,\ldots,x_r\) are independent formal variables, this is also the number of monomials that can appear in the expansion after combining like terms. Some coefficients may be greater than \(1\), but each exponent tuple produces only one monomial.

## 7. What do multinomial coefficients count?

Multinomial coefficients have several equivalent interpretations.

### Arranging a multiset

Suppose there are \(n\) symbols, in which symbol type \(i\) appears \(k_i\) times. The number of distinct strings is:

\[
\frac{n!}{k_1!k_2!\cdots k_r!}.
\]

For example, the word TOANHOC has 7 letters, in which the letter O appears twice and the remaining letters appear once. The number of different strings is:

\[
\frac{7!}{2!}=2520.
\]

The multinomial formula applies directly when symbols of the same type are indistinguishable.

### Partitioning positions into labeled groups

Given \(n\) distinct tasks and \(r\) labeled servers. We need to assign exactly \(k_i\) tasks to server \(i\), with total tasks equal to \(n\). The number of assignments is:

\[
\binom{n}{k_1,\ldots,k_r}.
\]

The servers are labeled, so swapping tasks between two servers produces a different assignment.

### Counting strings with specified occurrence counts

A string of length \(n\) using \(r\) symbols, in which the \(i\)-th symbol appears exactly \(k_i\) times, has the following number of ways:

\[
\binom{n}{k_1,\ldots,k_r}.
\]

For example, a string of length 8 using A three times, B three times, and C two times has:

\[
\binom{8}{3,3,2}
=\frac{8!}{3!\,3!\,2!}
=560
\]

ways.

### Counting outcomes of multiple mutually exclusive choices

In the expansion of \((x_1+\cdots+x_r)^n\), each position chooses exactly one of \(r\) types. The multinomial coefficient counts the number of ways having the same counts of each type. This perspective is useful when partitioning cases of an algorithm into types of operations or states.

## 8. Distinguishing multinomial coefficients from combinations with repetition

Two formulas can appear in multi-group problems yet describe two different objects:

| Problem | Formula | Objects distinguished |
|---|---|---|
| Arrange \(n\) elements with \(k_i\) elements of the same type | \(\frac{n!}{k_1!\cdots k_r!}\) | Positions in the string; order matters |
| Choose quantities from \(r\) types summing to \(n\), without order | \(\binom{n+r-1}{r-1}\) | Only the quantity of each type |

For example, with 3 symbol types A, B, C and 4 symbols in total:

- Number of ways to choose quantities of A, B, C summing to 4: \(\binom{4+3-1}{3-1}=\binom{6}{2}=15\) quantity tuples.
- If the quantities are fixed as 2 A, 1 B, 1 C, the number of arranged strings is \(\frac{4!}{2!1!1!}=12\).

One formula counts the quantity tuples; the other counts the orderings for a fixed quantity tuple.

## 9. Applications in computer science

### Counting strings and categorical data

When generating or testing strings with prescribed symbol occurrence counts, multinomial coefficients give the exact number of strings to examine. For example, testing strings of length 8 with three symbols having frequencies \(3,3,2\) requires examining 560 strings if every string distinguished by position is considered a different test case.

### Assigning tasks to servers

Suppose there are 12 distinct tasks to be divided among three servers A, B, C in quantities of 5, 4, and 3 respectively. The number of ways to assign tasks is:

\[
\binom{12}{5,4,3}
=\frac{12!}{5!\,4!\,3!}
=27{,}720.
\]

If the servers are unlabeled or have other constraints, the model must change; one must not use the formula above directly while ignoring labels.

### Analyzing the number of states by type

A state has \(n\) positions, each position belonging to one of \(r\) types. If an algorithm only cares about the count of elements of each type, the number of possible frequency tuples is \(\binom{n+r-1}{r-1}\). If the algorithm cares about specific positions, the total number of strings is \(r^n\). The multinomial coefficient tells how many strings share the same frequency tuple.

### Probability analysis of multi-category outcomes

If each position independently takes one of \(r\) outcomes and the probability of type \(i\) is \(p_i\), with \(\sum_i p_i=1\), the probability of having exactly \(k_i\) occurrences of each type is:

\[
\binom{n}{k_1,\ldots,k_r}
\prod_{i=1}^{r}p_i^{k_i}.
\]

The multinomial coefficient counts the number of strings with the same frequencies; the probability product of a specific string is multiplied by that number of strings. This is the multinomial distribution formula in probability.

## 10. Computing multinomial coefficients in programs

One can compute using the factorial formula, but fixed-width integer types must be avoided because \(n!\) grows very rapidly. In Java, the BigInteger class stores arbitrary-length integers.

A direct way to compute using factorials:

~~~java
import java.math.BigInteger;

static BigInteger factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;
    for (long i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }
    return result;
}

static BigInteger multinomial(int... counts) {
    if (counts.length == 0) {
        throw new IllegalArgumentException("at least one category is required");
    }

    int total = 0;
    for (int count : counts) {
        if (count < 0) {
            throw new IllegalArgumentException("counts must be non-negative");
        }
        total = Math.addExact(total, count);
    }

    BigInteger result = factorial(total);
    for (int count : counts) {
        result = result.divide(factorial(count));
    }
    return result;
}
~~~

The function checks that all counts are non-negative, sums the total using Math.addExact to detect overflow when adding int values, and then computes:

\[
\frac{(k_1+\cdots+k_r)!}{k_1!\cdots k_r!}.
\]

The division is exact because multinomial coefficients are always integers. BigInteger avoids overflow in factorial multiplications and keeps the result exact.

Another approach is to multiply binomial coefficients sequentially:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
=\binom{n}{k_1,\ldots,k_r}.
\]

This approach can reduce the size of some intermediate values compared to constructing full factorials separately, especially when using a combination function that multiplies and divides in reduced form.

## 11. Procedure for solving multinomial coefficient problems

When encountering a problem with multiple types of elements, do the following:

1. Determine the total number of positions or elements \(n\).
2. Determine how many types \(r\) there are, and whether elements of the same type are considered identical.
3. Record the quantity of each type \(k_1,\ldots,k_r\).
4. Check the conditions \(k_i\geq0\) and \(\sum_i k_i=n\).
5. Determine whether the outcome distinguishes positions or only distinguishes quantities of each type.
6. If counting strings or assignments into labeled groups of fixed sizes, use the multinomial coefficient.
7. If only counting quantity tuples, consider the stars and bars formula.
8. Check with a small case or by summing all coefficients using the \(r^n\) sum property.

In particular, determine whether the groups are labeled or not. Multinomial coefficients count type groups distinguished by index \(i\). If swapping two groups is considered the same outcome, additional analysis of the overcounting factor is required.

## 12. Common mistakes

- **Forgetting the sum condition:** the numbers \(k_i\) must be non-negative and sum to \(n\).
- **Confusing multinomial coefficients with combinations with repetition:** one counts arrangements of positions, the other counts quantity tuples.
- **Dividing by only one factorial:** one must divide by the factorial of the occurrence count of each type.
- **Treating elements of the same type as distinct:** causes the result to be overcounted.
- **Ignoring group labels:** servers A and B have different names, so swapping tasks between the two servers can create a new assignment.
- **Forgetting the case where a type has count 0:** use \(0!=1\), do not erroneously remove that group from the formula.
- **Confusing the number of monomials with the sum of coefficients:** the number of exponent tuples is \(\binom{n+r-1}{r-1}\), whereas the sum of coefficients is \(r^n\).
- **Using small integer types:** factorials and multinomial coefficients can exceed the limits of ordinary integer types.

## 13. Self-check exercises

**Exercise 1.** Compute:

\[
\binom{6}{2,2,2}.
\]

**Exercise 2.** How many strings of length 5 consist of exactly two A symbols, two B symbols, and one C symbol?

**Exercise 3.** Expand \((x+y+z)^3\), and explain why the coefficient of \(xyz\) equals 6.

**Exercise 4.** Compute the coefficient of \(a^2b^3c^2\) in the expansion of \((a+b+c)^7\).

**Exercise 5.** Prove that the sum of multinomial coefficients in the expansion of \((x_1+\cdots+x_r)^n\) equals \(r^n\).

**Exercise 6.** There are 10 distinct tasks to assign to three labeled servers, receiving 4, 3, and 3 tasks respectively. How many assignments are there?

**Exercise 7.** With 4 types of symbols and a string of length 6, how many non-negative frequency tuples can there be?

**Exercise 8.** Distinguish the number of strings having exactly 2 A, 2 B, 1 C from the number of quantity tuples summing to 5 from the three types A, B, C.

### Suggested answers

1. \(\frac{6!}{2!2!2!}=90\).
2. \(\frac{5!}{2!2!1!}=30\) strings.
3. \((x+y+z)^3=x^3+y^3+z^3+3x^2y+3x^2z+3xy^2+3xz^2+3y^2z+3yz^2+6xyz\). The three variables must be chosen once each from the three factors, in \(3!=6\) orders.
4. \(\frac{7!}{2!3!2!}=210\).
5. Set all variables equal to \(1\) in the multinomial theorem. The left-hand side becomes \(r^n\), and the right-hand side is the sum of all multinomial coefficients.
6. \(\frac{10!}{4!3!3!}=4{,}200\) ways.
7. The number of frequency tuples is \(\binom{6+4-1}{4-1}=\binom{9}{3}=84\).
8. The number of strings with the fixed frequency tuple \((2,2,1)\) is \(\frac{5!}{2!2!1!}=30\). The number of arbitrary frequency tuples is \(\binom{5+3-1}{3-1}=\binom{7}{2}=21\).

## Conclusion

The multinomial coefficient \(\frac{n!}{k_1!\cdots k_r!}\) counts the number of ways to arrange \(n\) positions into \(r\) types with fixed quantities, or the number of strings with given symbol frequencies. The multinomial theorem uses these coefficients to expand \((x_1+\cdots+x_r)^n\). Symmetry, recurrence, and the coefficient sum \(r^n\) provide tools for computation and verification. One must distinguish counting ordered arrangements from counting quantity tuples, and clearly determine whether groups are labeled before applying the formula.
