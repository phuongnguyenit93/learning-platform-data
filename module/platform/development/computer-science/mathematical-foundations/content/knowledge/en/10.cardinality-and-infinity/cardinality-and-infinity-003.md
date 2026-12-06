# Countably infinite sets and constructing enumerations

A set can contain infinitely many elements and still be arranged into an ordered list: the first element, second element, third element, and so on, without leaving any element out. Such sets are called **countably infinite**. This concept shows that “infinity” does not always have the same size: the set of natural numbers, the set of integers, and the set of rational numbers are all countably infinite, whereas the set of real numbers is not.

In discrete mathematics and computer science, enumerations help describe how to traverse state spaces, generate configurations, organize search, and analyze data sizes. However, one must distinguish mathematical enumerability from the ability to build a finite algorithm to generate elements. A set can be countable without necessarily having an efficient program to enumerate it in the way we want.

## 1. Finite, infinite, and countably infinite

### 1.1. Finite sets

A set \(A\) is finite if it has exactly \(n\) elements for some natural number \(n\). We denote the number of elements of a finite set as \(|A|=n\).

Example:

\[
A=\{2,4,6,8\},\qquad |A|=4.
\]

The empty set \(\varnothing\) is a finite set with 0 elements.

### 1.2. Infinite sets

A set that is not finite is called infinite. For example:

\[
\mathbb{N}=\{0,1,2,3,\ldots\}
\]

is an infinite set because for every natural number \(n\), the number \(n+1\) is still a natural number and is greater than \(n\). There is no last element in this sequence.

In this lesson, use the convention:

\[
\mathbb{N}=\{0,1,2,3,\ldots\},\qquad
\mathbb{N}^{+}=\{1,2,3,\ldots\}.
\]

Some texts denote \(\mathbb{N}\) starting from 1. Always check the convention before constructing bijections or writing enumerations.

### 1.3. Countably infinite sets

A set \(A\) is called **countably infinite** if there exists a bijection:

\[
f:\mathbb{N}\rightarrow A.
\]

This means we can pair each natural number with exactly one element of \(A\), and each element of \(A\) is paired with exactly one natural number.

Equivalently, we can write the elements of \(A\) as a sequence:

\[
a_0,a_1,a_2,\ldots
\]

such that:

- Each \(a_n\) belongs to \(A\).
- Every element of \(A\) appears in the sequence.
- No element appears repeatedly if the sequence is constructed as a bijection.

For example, \(\mathbb{N}\) is countably infinite because the identity map \(f(n)=n\) is a bijection from \(\mathbb{N}\) to itself.

### 1.4. The term “countable” may include finite sets

In many texts, **countable** is used in the broad sense: a finite set or a countably infinite set. Under this usage:

- A finite set is countable.
- A countably infinite set is countable but not finite.
- An uncountable set is a set that is not finite and cannot be placed in a bijection with \(\mathbb{N}\).

In this lesson, the phrase “countably infinite” always refers to the infinite case that can be enumerated using natural number indices.

## 2. Enumerations and bijections

### 2.1. Listing without omission

An enumeration of a set \(A\) is a way of producing a sequence of elements so that every element of \(A\) appears at some finite position.

If the sequence does not repeat elements:

\[
A=\{a_0,a_1,a_2,\ldots\},
\]

then it defines a bijection between \(\mathbb{N}\) and \(A\).

If the sequence allows repetition, it can be described by a surjection:

\[
g:\mathbb{N}\rightarrow A.
\]

For an infinite set, if each element appears at least once in the sequence, we can remove repeated occurrences to obtain a duplicate-free enumeration. Therefore, for infinite sets, the two descriptions “there exists a surjection from \(\mathbb{N}\)” and “there exists a bijection with \(\mathbb{N}\)” lead to the same concept of countably infinite.

### 2.2. Why must every element appear at a finite position?

An enumeration must specify that each element lies at a concrete index \(n\in\mathbb{N}\). One cannot say an element only appears “after infinitely many steps,” because no natural number index represents such a position.

For example, the sequence:

\[
0,2,4,6,8,\ldots
\]

lists all non-negative even natural numbers. Each even number \(2k\) appears at position \(k\), which is a finite index.

### 2.3. A countably infinite set can have arbitrarily large elements

A countably infinite set does not necessarily come with a natural order or a simple arithmetic pattern. If the set has a defined order relation, it also does not necessarily have a smallest element under that relation. What matters for countability is the existence of a way to pair the elements of the set with natural number indices.

For example, the set:

\[
S=\{2^n\mid n\in\mathbb{N}\}
=\{1,2,4,8,16,\ldots\}
\]

is countably infinite via the mapping \(f(n)=2^n\). The elements grow very fast, yet each element still has a well-defined natural number index.

## 3. Enumerating the integers

The set of integers:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}
\]

cannot be listed in ascending order starting from a smallest element, because there is no smallest integer. Nevertheless, we can alternate non-negative and negative numbers:

\[
0,1,-1,2,-2,3,-3,\ldots
\]

Define the mapping \(f:\mathbb{N}\rightarrow\mathbb{Z}\):

\[
f(n)=
\begin{cases}
0,&n=0,\\
\frac{n+1}{2},&n\text{ odd},\\
-\frac{n}{2},&n>0\text{ even}.
\end{cases}
\]

The first few values:

| \(n\) | \(f(n)\) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | -1 |
| 3 | 2 |
| 4 | -2 |
| 5 | 3 |
| 6 | -3 |

Each positive integer \(k\) appears at index \(2k-1\) when \(k>0\), while 0 is at index 0. Each negative integer \(-k\), with \(k>0\), appears at index \(2k\). Thus every integer appears exactly once.

We have constructed a bijection from \(\mathbb{N}\) to \(\mathbb{Z}\), so:

\[
|\mathbb{Z}|=|\mathbb{N}|.
\]

This equality states that the two sets have the same cardinality, even though \(\mathbb{N}\) is a proper subset of \(\mathbb{Z}\). For infinite sets, a proper subset can still have the same cardinality as the original set.

## 4. Enumerating pairs of natural numbers

### 4.1. Why can't we list row by row forever?

Consider the Cartesian product:

\[
\mathbb{N}\times\mathbb{N}
=\{(a,b)\mid a,b\in\mathbb{N}\}.
\]

We can visualize the pairs as an infinite table:

| \(a\backslash b\) | 0 | 1 | 2 | 3 | ... |
|---|---|---|---|---|---|
| 0 | (0,0) | (0,1) | (0,2) | (0,3) | ... |
| 1 | (1,0) | (1,1) | (1,2) | (1,3) | ... |
| 2 | (2,0) | (2,1) | (2,2) | (2,3) | ... |
| 3 | (3,0) | (3,1) | (3,2) | (3,3) | ... |
| ... | ... | ... | ... | ... | ... |

If we list all of row 0 first, we will never move to row 1 because row 0 has infinitely many elements. The fix is to traverse along diagonals with a fixed sum of coordinates.

### 4.2. Diagonal enumeration

We sequentially list the pairs whose coordinate sums are:

\[
a+b=0,\;1,\;2,\;3,\ldots
\]

The sequence begins:

\[
(0,0),
(0,1),(1,0),
(0,2),(1,1),(2,0),
\]

\[
(0,3),(1,2),(2,1),(3,0),\ldots
\]

For each pair \((a,b)\), the sum \(a+b\) is a finite natural number. Therefore, that pair lies on a finite diagonal and will be enumerated after finitely many steps.

Each pair appears exactly once because the sum \(a+b\) uniquely determines the diagonal, and the position on the diagonal determines \(a\) and \(b\). Hence \(\mathbb{N}\times\mathbb{N}\) is countably infinite.

### 4.3. Pairing formula

A bijection from \(\mathbb{N}\times\mathbb{N}\) to \(\mathbb{N}\) can be constructed by indexing the diagonals.

Let \(s=a+b\). Before the \(s\)-th diagonal there are:

\[
0+1+\cdots+s=\frac{s(s+1)}{2}
\]

pairs. Within diagonal \(s\), if we follow the order \((0,s),(1,s-1),\ldots,(s,0)\), the position of \((a,b)\) is \(a\). Therefore the index of the pair is:

\[
\pi(a,b)=\frac{(a+b)(a+b+1)}{2}+a.
\]

This is a pairing function. Each pair of natural numbers has a unique natural number index.

## 5. Enumerating the rational numbers

### 5.1. Rational numbers as quotients of two integers

The set of rational numbers:

\[
\mathbb{Q}=
\left\{\frac{p}{q}\mid p\in\mathbb{Z},\;q\in\mathbb{Z},\;q\ne0\right\}.
\]

Each rational number can be represented by a fraction. However, one number has multiple representations:

\[
\frac12=\frac24=\frac36=\cdots.
\]

If we list all pairs of numerator and denominator without handling duplicates, the same rational number will appear multiple times.

### 5.2. Using reduced fractions

For positive rational numbers, we can choose the reduced representation:

\[
\frac{p}{q},\qquad p,q\in\mathbb{N}^{+},\quad
\gcd(p,q)=1.
\]

The condition \(\gcd(p,q)=1\) ensures that the numerator and denominator have no common divisor greater than 1. Each positive rational number has a unique reduced representation with a positive denominator.

We list the pairs \((p,q)\) along the diagonals \(p+q=s\), keeping only coprime pairs:

\[
\begin{aligned}
s=2 &: \quad \frac11,\\
s=3 &: \quad \frac12,\frac21,\\
s=4 &: \quad \frac13,\frac31,\\
s=5 &: \quad \frac14,\frac23,\frac32,\frac41,\\
s=6 &: \quad \frac15,\frac51,\\
&\quad\ldots
\end{aligned}
\]

The fractions \(2/2\), \(2/4\), \(3/3\) do not appear because they are not in reduced form.

Every pair of positive integers \((p,q)\) has a finite sum, so it belongs to a finite diagonal. If \(\gcd(p,q)=1\), the corresponding fraction will be enumerated. Since every positive rational number has a reduced representation, this enumeration neither misses any number nor repeats any number.

### 5.3. Enumerating all rational numbers

After enumerating the positive rational numbers, we can prepend 0 and interleave each positive number with its negative:

\[
0,\;1,\;-1,\;\frac12,\;-\frac12,\;2,\;-2,\;
\frac13,\;-\frac13,\ldots
\]

The specific order may vary; what matters is that every positive rational number appears, all of their negatives appear, and 0 appears exactly once.

Therefore there exists a duplicate-free enumeration of \(\mathbb{Q}\), which implies:

\[
|\mathbb{Q}|=|\mathbb{N}|.
\]

Thus the set of rational numbers is countably infinite, even though between any two distinct rational numbers there is always another rational number.

### 5.4. Density does not mean uncountable

The property “between any two different numbers there is always another number” is the **density** of the order on \(\mathbb{Q}\). It does not make the set of rational numbers uncountable.

Countability refers to the ability to pair elements with natural number indices, whereas density refers to the relative position between elements in an order. These are two different properties.

## 6. Rules for constructing countable sets

The following results are very useful when proving a new set is countable.

### 6.1. Subset of a countable set

Every subset of a countable set is also countable or finite.

If \(A\) has an enumeration \(a_0,a_1,\ldots\), we scan this sequence and keep only the elements belonging to the subset \(B\subseteq A\). If \(B\) is infinite, the filtering process produces an enumeration of \(B\). If \(B\) is finite, we obtain a finite list.

For example, the set of perfect squares:

\[
S=\{0,1,4,9,16,\ldots\}
\]

is a subset of \(\mathbb{N}\), so it is countable. It can be enumerated directly via \(n\mapsto n^2\).

### 6.2. Union of finitely many countable sets

If \(A_1,\ldots,A_k\) are all countable, then the union:

\[
A_1\cup A_2\cup\cdots\cup A_k
\]

is also countable. We enumerate each set in turn; if there are repeated elements across sets, later occurrences can be omitted.

Example:

\[
\mathbb{Z}=\mathbb{N}\cup(-\mathbb{N}^{+})
\]

is the union of two countable sets.

### 6.3. Countable union of countable sets

A stronger result: if each set \(A_i\) is countable, for \(i\in\mathbb{N}\), then:

\[
\bigcup_{i\in\mathbb{N}}A_i
\]

is also countable.

Suppose each set \(A_i\) has an enumeration \(a_{i,0},a_{i,1},\ldots\). We can order the index pairs \((i,j)\) along diagonals as in the product \(\mathbb{N}\times\mathbb{N}\), and then output the element \(a_{i,j}\). Because every index pair appears at a finite position, every element belonging to the union is encountered. If an element repeats, omit subsequent repetitions.

This is why a countable union of countable sets remains countable. This result is often used when dividing a set into groups by length, size, or a natural number index.

### 6.4. Cartesian product of two countable sets

If \(A\) and \(B\) are countable, then \(A\times B\) is countable. Indeed, we can encode each element of \(A\) and \(B\) with a natural number index, then use a pairing function to encode the pair of indices into a single natural number.

Repeating this argument, a finite product:

\[
A_1\times A_2\times\cdots\times A_k
\]

of countable sets is also countable.

### 6.5. Set of finite strings over a finite alphabet

Given a finite alphabet \(\Sigma\). Let \(\Sigma^n\) be the set of strings of length \(n\), and \(\Sigma^*\) be the set of all finite strings, including the empty string:

\[
\Sigma^*=\bigcup_{n=0}^{\infty}\Sigma^n.
\]

For each \(n\), the set \(\Sigma^n\) is finite because the alphabet is finite. \(\Sigma^*\) is a countable union of finite sets, so it is countable.

This is the mathematical foundation for enumerating strings, variable names, syntactic expressions, and finite inputs of a program.

## 7. Uncountable sets: contrasting with real numbers

### 7.1. The set of real numbers cannot be enumerated

The set of real numbers \(\mathbb{R}\) is uncountable. A stronger result is that the interval \((0,1)\) is also uncountable.

The idea of Cantor's proof is to assume there is a list containing all real numbers in the interval, and then construct a new real number that differs from every element in the list in at least one digit.

To avoid the ambiguity of decimal representations such as \(0.5000\ldots=0.4999\ldots\), one can first prove that the set of all infinite binary sequences is uncountable.

### 7.2. Cantor's diagonal argument for binary sequences

Suppose all infinite sequences consisting of digits 0 and 1 can be listed:

\[
\begin{aligned}
s_0&=(s_{00},s_{01},s_{02},\ldots),\\
s_1&=(s_{10},s_{11},s_{12},\ldots),\\
s_2&=(s_{20},s_{21},s_{22},\ldots),\\
&\vdots
\end{aligned}
\]

We construct the sequence \(t=(t_0,t_1,t_2,\ldots)\) by flipping the digits on the diagonal:

\[
t_n=1-s_{nn}.
\]

Since \(t_n\ne s_{nn}\), the sequence \(t\) differs from \(s_n\) at least at position \(n\). This holds for every \(n\), so \(t\) does not match any sequence in the list.

We have constructed an infinite binary sequence that was left out, contradicting the assumption that the list contains all sequences. Therefore the set of infinite binary sequences is uncountable.

### 7.3. Relating binary sequences to a subset of real numbers

Each binary sequence \((b_1,b_2,\ldots)\) defines a real number:

\[
x=\sum_{n=1}^{\infty}\frac{2b_n}{3^n},
\qquad b_n\in\{0,1\}.
\]

This is a representation in base 3 using only the digits 0 and 2. Two different binary sequences give two different real numbers: at the first position where they differ, the difference in that digit is greater than the maximum sum of all trailing digits that could compensate.

Therefore there is an injection from the set of infinite binary sequences into the interval \([0,1]\). Because the set of binary sequences is uncountable, the interval \([0,1]\), and hence \(\mathbb{R}\), is also uncountable.

This result shows that there is more than one infinite size: \(\mathbb{N}\) and \(\mathbb{Q}\) are countable, whereas \(\mathbb{R}\) is uncountable.

## 8. Mathematical enumeration and element-generating algorithms

### 8.1. Computable enumerations

In mathematics, saying a set is countable only asserts the existence of a bijection with \(\mathbb{N}\), or a sequence covering that set. This by itself does not guarantee that we have a finite, efficient program to compute the \(n\)-th element.

An **effective enumeration** requires a procedure that computes the next element in finitely many steps. In computer science, this is an important distinction between:

- Existence of a mathematical numbering.
- Having a concrete algorithm to generate elements by index.
- Having an efficient algorithm with acceptable time and memory.

These three conditions are not synonymous.

### 8.2. Generating integers in alternating order

A simple integer generator:

    def integers():
        yield 0
        n = 1
        while True:
            yield n
            yield -n
            n += 1

The generated sequence is:

    0, 1, -1, 2, -2, 3, -3, ...

Each integer appears exactly once. The generator is infinite, but at any time it only needs to store a counter variable and the current value.

### 8.3. Generating positive rational numbers via reduced fractions

Positive rational numbers can be generated by the sum of numerator and denominator. Using Fraction to normalize fractions and gcd to keep coprime pairs:

    from fractions import Fraction
    from math import gcd

    def positive_rationals():
        total = 2
        while True:
            for numerator in range(1, total):
                denominator = total - numerator
                if gcd(numerator, denominator) == 1:
                    yield Fraction(numerator, denominator)
            total += 1

Each positive reduced fraction \(p/q\) appears when total = p + q. Because each positive rational number has a unique reduced form with a positive denominator, the generator does not miss or repeat any value.

To generate all rational numbers, we can emit 0 first and then alternate each positive number with its negative:

    def rationals():
        yield Fraction(0, 1)
        for value in positive_rationals():
            yield value
            yield -value

This is an infinite generator. No single call returns “all” of \(\mathbb{Q}\); each iteration only retrieves one more element.

### 8.4. Diagonal enumeration to avoid getting stuck

An important principle in designing enumerations is not letting one infinite group consume all the time before moving to the next group.

If we traverse an entire infinite row before switching rows, subsequent rows will never be examined. Diagonal traversal ensures that every index pair with a finite sum is encountered after finitely many steps.

This idea appears in:

- Generating all parameter pairs.
- Traversing multidimensional configurations.
- Fair search across multiple infinite generation branches.
- Traversing pairs of programs, formulas, or states encoded as natural numbers.

## 9. Applications in computer science

### 9.1. Countable state spaces

If the state of a system is described by a finite number of components drawn from countable sets, the state space can be encoded by a set of natural number indices.

For example, a state consisting of a pair of integers \((a,b)\) in \(\mathbb{Z}\times\mathbb{Z}\) is countable because \(\mathbb{Z}\) is countable and the product of two countable sets is also countable.

Encoding states by indices is useful when building traversal, storage, or search algorithms, or when proving that every state will be examined at a finite step.

### 9.2. Finite strings and sequential data

With a finite alphabet, the set of all finite strings is countable. This includes:

- Variable names and finite identifiers.
- Sequences of instructions in a programming language.
- Messages of finite length over a character set.
- Text configurations or protocols encoded as finite strings.

In theory, every string can be listed by increasing length, and then in lexicographical order within each length. Every finite string will appear after finitely many steps.

### 9.3. Fair search in infinite spaces

A search algorithm may have multiple branches, each capable of generating infinitely many candidates. If the algorithm goes infinitely deep into the first branch, it may never check a solution lying in the second branch.

Level-order or diagonal traversal allocates examination turns across branches. If a solution lies at a finite position in the enumeration, a fair strategy will encounter that solution after finitely many steps, provided each step processing a candidate terminates.

This is the basic idea behind breadth-first search on trees with finite branching and dovetailing strategies in computation.

### 9.4. Finite input space of a program

With a finite alphabet and inputs being strings of finite length, all inputs can be enumerated. This supports:

- Exhaustive testing for small length bounds.
- Finding counterexamples in order of size.
- Systematic test data generation.
- Specifying input spaces in mathematical models.

However, a countable input set can be infinite. Testing a finite prefix of the enumeration does not prove a program is correct for all inputs.

## 10. Common misconceptions

- **Confusing infinite with uncountable:** the sets of natural numbers, integers, and rational numbers are all countably infinite.
- **Confusing proper subset with smaller cardinality:** an infinite set can have a bijection with a proper subset of itself.
- **Traversing by infinite rows:** can cause subsequent rows to never be visited; diagonal or fair ordering is needed.
- **Listing fraction pairs without deduplication:** \(1/2\), \(2/4\), and \(3/6\) are the same rational number.
- **Confusing density with uncountability:** between two rational numbers there is always another rational number, yet \(\mathbb{Q}\) is still countable.
- **Assuming every mathematical enumeration is computable:** existence of a bijection does not automatically provide an efficient algorithm.
- **Assuming a finite prefix covers an infinite set:** every element must appear at a finite index, yet no finite prefix contains the entire infinite set.
- **Confusing surjection with bijection:** a sequence can repeat elements and still cover the set; for a bijection, a duplicate-free listing is required.

## 11. Self-check

1. Define a countably infinite set using a bijection.
2. Why does the sequence \(0,1,-1,2,-2,\ldots\) prove \(\mathbb{Z}\) is countable?
3. Why might row-by-row traversal of \(\mathbb{N}\times\mathbb{N}\) never reach the second row?
4. What is the role of the condition \(\gcd(p,q)=1\) when enumerating positive rational numbers?
5. Why is \(\mathbb{Q}\) dense yet still countable?
6. Give one reason why the set of finite strings over a finite alphabet is countable.
7. How does a mathematical enumeration differ from an effective enumeration?
8. What is Cantor's diagonal idea used to prove?
9. Why is diagonal traversal useful when searching across multiple infinite branches?

**Suggested answers:**

1. There exists a bijection \(f:\mathbb{N}\rightarrow A\).
2. Every non-negative and negative integer appears at a finite natural number index, exactly once.
3. Because the first row has infinitely many elements; waiting to finish traversing that row means never switching rows.
4. It keeps the unique reduced representation of each positive rational number, avoiding repetition of the same value.
5. Density describes the order between elements; countability describes the ability to pair with \(\mathbb{N}\). The two properties are independent.
6. The set of strings is a countable union of sets of fixed-length strings; each set at a given length is finite.
7. A mathematical enumeration only requires a numbering to exist; an effective enumeration requires a procedure that computes elements in finitely many steps.
8. It proves that the set of all infinite binary sequences cannot be completely listed, from which it follows that the real numbers are uncountable.
9. It ensures every finite index pair is encountered after finitely many steps, preventing one infinite branch from taking over the entire process.

## 12. Connecting to upcoming topics

Countably infinite sets show that an infinite set can still be numbered using the natural numbers. Enumerations of integers, rational numbers, and pairs of natural numbers illustrate techniques for constructing bijections, while closure rules under countable unions and finite products help prove that many new structures remain countable.

Contrasting this with Cantor's diagonal argument shows that sets of larger cardinality exist, such as the set of real numbers. In computer science, enumerations and fair traversal support configuration generation, searching infinite spaces, and modeling finite strings. Always distinguish mathematical enumerability from the ability to compute a specific element with an algorithm.