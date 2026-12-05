# Permutations of multisets

When arranging a set of pairwise distinct elements, there are \(n!\) orderings. However, in many problems, some elements belong to the same type and are considered identical. Swapping two identical elements does not produce a new arrangement. Therefore, taking \(n!\) will overcount some results.

We handle this duplication by dividing the number of permutations of the elements temporarily treated as distinguishable by the number of ways to swap within each group of identical elements. The result is the permutation formula for a multiset, also known as the multinomial coefficient in the case of multiple groups.

## 1. Problem model

Suppose there are a total of \(n\) elements belonging to \(r\) types. Elements of the same type are indistinguishable from one another, while two different types are still considered distinct. Let:

- \(n_1\) be the number of elements of the first type;
- \(n_2\) be the number of elements of the second type;
- \(\ldots\)
- \(n_r\) be the number of elements of the \(r\)-th type.

We have:

\[
n_1+n_2+\cdots+n_r=n.
\]

Each arrangement is a sequence of \(n\) positions. Two sequences are considered the same arrangement if at every position, they contain the same type of element. For example, with two identical letters A and one letter B, the sequences AAB, ABA, and BAA are three different arrangements; swapping the two letters A does not create a new arrangement.

## 2. Formula for permutations with repeated elements

The number of ways to arrange \(n\) elements, consisting of \(r\) types with corresponding counts \(n_1,n_2,\ldots,n_r\), is:

\[
\boxed{P=\frac{n!}{n_1!\,n_2!\cdots n_r!}}
\]

Where \(n=n_1+n_2+\cdots+n_r\). Each factor in the denominator is the factorial of the number of elements of a type, not the factorial of the number of types.

### Why divide by the factorials?

Temporarily attach a label to each element, including those that are originally identical. When all elements have distinct labels, there are \(n!\) arrangements.

Then remove the labels to return to the original problem. For a sequence with labels removed, we can re-label the \(n_1\) positions of the first type in \(n_1!\) ways, the \(n_2\) positions of the second type in \(n_2!\) ways, and similarly for the remaining types. Therefore, each unlabeled sequence was counted exactly \(n_1!n_2!\cdots n_r!\) times among the \(n!\) arrangements.

Dividing the labeled count by this repetition count, we obtain:

\[
P=\frac{n!}{n_1!n_2!\cdots n_r!}.
\]

### Checking with AAB

If we temporarily distinguish the two letters A as A₁ and A₂, the three letters A₁, A₂, B have \(3!=6\) arrangements. However, each unlabeled sequence appears only twice, because A₁ and A₂ can swap places with each other. The number of distinct sequences is:

\[
P=\frac{3!}{2!}=3.
\]

The three results are AAB, ABA, and BAA.

## 3. Perspective via choosing positions

We can also count by choosing positions for each type of element:

1. Choose \(n_1\) out of \(n\) positions for the first type: \(\binom{n}{n_1}\) ways.
2. Choose \(n_2\) out of the remaining \(n-n_1\) positions for the second type: \(\binom{n-n_1}{n_2}\) ways.
3. Continue until a type has been assigned to every position.

Multiplying the choices:

\[
\begin{aligned}
P
&=\binom{n}{n_1}
  \binom{n-n_1}{n_2}\cdots\\
&=\frac{n!}{n_1!(n-n_1)!}
  \cdot\frac{(n-n_1)!}{n_2!(n-n_1-n_2)!}
  \cdots\\
&=\frac{n!}{n_1!n_2!\cdots n_r!}.
\end{aligned}
\]

This perspective shows that the formula is also the number of ways to partition \(n\) positions into groups of given sizes, where the order within each group does not matter.

## 4. Worked examples

### Example 1: Arranging the letters in BANANA

The word BANANA has six letters, consisting of:

- A appears 3 times;
- N appears 2 times;
- B appears 1 time.

If all six letters are treated as distinct, there are \(6!\) orderings. However, swapping the letters A among themselves has \(3!\) ways and swapping the letters N among themselves has \(2!\) ways without changing the visible letter sequence. Therefore:

\[
P=\frac{6!}{3!\,2!\,1!}
 =\frac{720}{6\cdot2}
 =60.
\]

There are 60 distinct ways to arrange the letters of BANANA.

### Example 2: Arranging the letters in LEVEL

LEVEL has five letters: L appears 2 times, E appears 2 times, and V appears 1 time. The number of arrangements is:

\[
P=\frac{5!}{2!\,2!\,1!}
 =\frac{120}{4}
 =30.
\]

### Example 3: Binary strings with a fixed number of 0 bits and 1 bits

A binary string of length 8 has exactly five 0 bits and three 1 bits. The 0 bits are identical, and the 1 bits are also identical. We only need to choose three positions for the 1 bits; the remaining five positions are automatically 0 bits:

\[
P=\frac{8!}{5!\,3!}=\binom{8}{3}=56.
\]

Therefore, there are 56 binary strings satisfying the condition.

### Example 4: Arranging cards of three colors

There are 9 cards arranged in a row, consisting of 4 identical red cards, 3 identical blue cards, and 2 identical yellow cards. The number of different color sequences is:

\[
P=\frac{9!}{4!\,3!\,2!}=1260.
\]

If cards of the same color have their own markings and each card must be distinguished, the assumption of the problem changes; in that case, we must not divide by the factorial of the number of cards of the same color.

## 5. Connection to ordinary permutations and multinomial coefficients

The general formula includes familiar cases:

- **All elements are distinct:** each type has only one element, so \(n_i=1\) and \(P=n!\).
- **All elements are identical:** there is only one type with \(n_1=n\), so \(P=n!/n!=1\).
- **There are some repeated groups:** divide \(n!\) by the factorial of the count of each group.

The expression

\[
\binom{n}{n_1,n_2,\ldots,n_r}
=\frac{n!}{n_1!n_2!\cdots n_r!}
\]

is called the multinomial coefficient. It counts the number of ways to form a sequence having exactly \(n_i\) positions of the \(i\)-th type, with every position used.

## 6. Problem-solving procedure

When encountering an arrangement problem with repeated elements, proceed in order:

1. Determine precisely what is considered identical. Two elements are only grouped into one type when swapping them does not produce a new result.
2. Count the total number of elements \(n\).
3. List the occurrences \(n_1,n_2,\ldots,n_r\) of each type and verify that their sum equals \(n\).
4. Substitute into the formula \(n!/(n_1!n_2!\cdots n_r!)\).
5. Check the assumptions: does order matter, are all positions used, and are there any additional conditions restricting positions.

If the problem includes an additional condition such as two elements of the same type cannot stand next to each other, the formula above only counts all unconstrained arrangements. It is necessary to combine it with a counting method suited to that condition.

## 7. Common mistakes

- **Dividing by only one repeated group:** if there are multiple repeated types, you must divide by the factorial of the count of each type.
- **Dividing by the count instead of the factorial:** if there are 3 identical elements, the number of ways to relabel them is \(3!\), not 3.
- **Dividing by the factorial of the number of types:** the denominator depends on the number of elements of each type, not directly on the number of types.
- **Grouping elements that merely look alike:** if the problem treats each element as a distinct object, they must still be distinguished when counting.
- **Ignoring additional conditions:** the basic formula assumes all linear orderings are valid. Conditions on positions or spacing can change the way of counting.

## 8. Programmatic computation

In programming problems, we usually already know the number of elements of each type. It can be computed directly using factorials and integer division:

~~~python
from math import factorial

def count_multiset_permutations(counts):
    if any(count < 0 for count in counts):
        raise ValueError("So luong phan tu khong the am")

    total = sum(counts)
    denominator = 1
    for count in counts:
        denominator *= factorial(count)

    return factorial(total) // denominator


print(count_multiset_permutations([3, 2, 1]))  # 60
print(count_multiset_permutations([5, 3]))     # 56
~~~

The list counts holds the count of each type of element. The program uses integer division because the result of the formula is always an integer. For large inputs, pay attention to the numeric type limits of the programming language; Python supports arbitrary-length integers, while some other languages may require big-integer types or a combination-based computation to avoid overflow.

## 9. Significance in computer science

Permutations with repeated elements arise when counting symbol sequences, binary strings with a fixed number of bits, event sequences with multiple events of the same type, or configurations represented by multiple repeated values. Properly identifying groups of equivalent elements helps avoid double counting when analyzing state spaces and when estimating the number of cases to traverse.

For example, if an algorithm needs to examine all sequences consisting of 4 symbols X and 2 symbols Y, the number of distinct sequences is:

\[
\frac{6!}{4!\,2!}=15,
\]

instead of \(6!=720\) ways to assign labels to six positions. The right model helps us estimate the number of cases that actually need to be examined and choose an appropriate data generation method.

## 10. Self-check

**Problem 1.** How many ways are there to arrange the letters in MISS?

MISS has four letters, in which S appears twice; M and I each appear once:

\[
\frac{4!}{2!\,1!\,1!}=12.
\]

**Problem 2.** How many strings of length 7 consist of exactly four 0 bits and three 1 bits?

\[
\frac{7!}{4!\,3!}=\binom{7}{3}=35.
\]

**Problem 3.** A sequence of 10 symbols has three types, appearing 4, 4, and 2 times respectively. How many distinct sequences are there?

\[
\frac{10!}{4!\,4!\,2!}=3150.
\]

In all three problems, the important thing is to determine the number of occurrences of each type before applying the formula. When elements of the same type are treated as indistinguishable, each arrangement is counted only once.
