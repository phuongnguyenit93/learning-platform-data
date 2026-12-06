# Congruence relations and residue classes

When dividing an integer by a positive integer, we obtain a quotient and a remainder. Many problems do not need to distinguish two integers that have the same remainder: for example, two times exactly 24 hours apart show the same hour on a clock; two numbers with the same remainder when divided by 2 have the same parity. Mathematics describes this idea using **congruence relations** and **residue classes**.

A congruence relation is an equivalence relation on the set of integers. Each residue class gathers all integers that have the same remainder when divided by a fixed modulus. This structure is the foundation of modular arithmetic, divisibility-checking algorithms, hash functions, periodic schedules, and many techniques in computer science.

## 1. Definition of the congruence relation

Let \(n\) be a positive integer. Two integers \(a,b\) are called **congruent modulo \(n\)** if their difference is divisible by \(n\):

\[
a\equiv b\pmod n
\iff n\mid(a-b).
\]

The notation \(a\equiv b\pmod n\) is read as "\(a\) is congruent to \(b\) modulo \(n\)".

Since \(n\mid(a-b)\) means there exists an integer \(k\) such that:

\[
a-b=kn,
\]

we can write equivalently:

\[
a=b+kn\qquad\text{for }k\in\mathbb Z.
\]

In other words, two numbers are congruent modulo \(n\) when they differ only by an integer multiple of \(n\).

**Examples.**

\[
17\equiv5\pmod{12}
\]

because \(17-5=12\), which is divisible by 12.

Similarly:

\[
-8\equiv2\pmod5
\]

because \(-8-2=-10\), which is a multiple of 5.

However \(14\not\equiv5\pmod6\), because \(14-5=9\) is not divisible by 6.

## 2. Congruence and remainders upon division

By the Euclidean division theorem, for any integer \(a\) and positive integer \(n\), there exist unique two integers \(q,r\) such that:

\[
a=qn+r,\qquad 0\le r<n.
\]

The number \(r\) is the **canonical remainder** of \(a\) when divided by \(n\). Two integers are congruent modulo \(n\) if and only if they have the same canonical remainder.

\[
a\equiv b\pmod n
\iff r_a=r_b.
\]

For example, when dividing by 7:

- \(23=3\cdot7+2\), so the canonical remainder of 23 is 2.
- \(9=1\cdot7+2\), so the canonical remainder of 9 is also 2.

Therefore:

\[
23\equiv9\pmod7.
\]

### 2.1. Remainders of negative numbers

By convention, the canonical remainder always lies in the range \(0\le r<n\), even when the dividend is negative.

Example:

\[
-17=(-4)\cdot5+3.
\]

Therefore the canonical remainder of \(-17\) modulo 5 is 3, and:

\[
-17\equiv3\pmod5.
\]

In programming, the remainder operator in some languages returns a remainder with the sign of the left operand, so -17 % 5 may give -2, not the canonical remainder 3. If normalizing to \([0,n)\) with \(n>0\) is needed, one can use:

~~~text
remainder = ((a % n) + n) % n
~~~

Here one must ensure the operation does not overflow under the data type being used.

## 3. Congruence is an equivalence relation

For a modulus \(n>0\), define the relation \(R_n\) on \(\mathbb Z\):

\[
aR_nb\iff a\equiv b\pmod n.
\]

We prove that \(R_n\) has the three properties: reflexivity, symmetry, and transitivity.

### 3.1. Reflexivity

For all \(a\in\mathbb Z\):

\[
a-a=0=0\cdot n.
\]

Since \(n\mid0\), it follows that:

\[
a\equiv a\pmod n.
\]

Therefore the congruence relation is reflexive.

### 3.2. Symmetry

Suppose \(a\equiv b\pmod n\). Then there exists \(k\in\mathbb Z\) such that:

\[
a-b=kn.
\]

It follows that:

\[
b-a=(-k)n.
\]

Since \(-k\) is still an integer, \(n\mid(b-a)\), so:

\[
b\equiv a\pmod n.
\]

Therefore the congruence relation is symmetric.

### 3.3. Transitivity

Suppose \(a\equiv b\pmod n\) and \(b\equiv c\pmod n\). Then there exist \(k,l\in\mathbb Z\) such that:

\[
a-b=kn,\qquad b-c=ln.
\]

Adding the two equations:

\[
a-c=(k+l)n.
\]

Since \(k+l\in\mathbb Z\), we have \(n\mid(a-c)\), i.e.:

\[
a\equiv c\pmod n.
\]

Thus the congruence relation is transitive.

Since it has all three properties—reflexivity, symmetry, and transitivity—congruence modulo \(n\) is an **equivalence relation** on \(\mathbb Z\).

## 4. Residue classes

For an integer \(a\), the **congruence class of \(a\) modulo \(n\)** is the set of all integers congruent to \(a\):

\[
[a]_n=\{b\in\mathbb Z\mid b\equiv a\pmod n\}.
\]

From the definition of congruence:

\[
[a]_n=\{a+kn\mid k\in\mathbb Z\}.
\]

For example, modulo 5:

\[
[2]_5=\{\ldots,-8,-3,2,7,12,17,\ldots\}.
\]

Every element in this class has canonical remainder 2 when divided by 5.

A congruence class is determined by any of its elements. For instance:

\[
[2]_5=[7]_5=[-3]_5,
\]

because 2, 7, and \(-3\) are all congruent modulo 5.

### 4.1. Two congruence classes are either equal or disjoint

For all \(a,b\in\mathbb Z\):

\[
[a]_n=[b]_n
\iff a\equiv b\pmod n.
\]

If \(a\not\equiv b\pmod n\), the two classes \([a]_n\) and \([b]_n\) have no common element. Indeed, if there were some \(x\) belonging to both classes, then:

\[
x\equiv a\pmod n,\qquad x\equiv b\pmod n.
\]

By symmetry and transitivity, it would follow that \(a\equiv b\pmod n\), contradicting the assumption.

Therefore, any two congruence classes either coincide completely or do not intersect.

## 5. Residue classes form a partition of \(\mathbb Z\)

A **partition** of a set \(X\) is a family of non-empty subsets that are pairwise disjoint and whose union equals \(X\).

The congruence classes modulo \(n\) form a partition of \(\mathbb Z\), because:

1. Each integer \(a\) belongs to the class \([a]_n\), so every integer lies in at least one class.
2. Two classes are either equal or disjoint, by the property in the previous section.
3. Each class is non-empty because the representative \(a\) itself belongs to \([a]_n\).

By the Euclidean division theorem, every integer has exactly one canonical remainder in:

\[
\{0,1,\ldots,n-1\}.
\]

Therefore there are exactly \(n\) distinct congruence classes:

\[
[0]_n,[1]_n,\ldots,[n-1]_n.
\]

We can write the set of congruence classes as:

\[
\mathbb Z/n\mathbb Z
=\{[0]_n,[1]_n,\ldots,[n-1]_n\}.
\]

This notation is called the quotient set of \(\mathbb Z\) by congruence modulo \(n\), commonly referred to simply as the integers modulo \(n\).

### 5.1. Example modulo 3

There are three classes:

\[
[0]_3=\{\ldots,-6,-3,0,3,6,9,\ldots\},
\]

\[
[1]_3=\{\ldots,-5,-2,1,4,7,10,\ldots\},
\]

\[
[2]_3=\{\ldots,-4,-1,2,5,8,11,\ldots\}.
\]

Every integer belongs to exactly one of these three classes. No integer has both remainder 1 and remainder 2 when divided by 3.

### 5.2. The case of modulus 1

If \(n=1\), all integers are congruent to each other because the difference of any two integers is divisible by 1. There is only one class:

\[
\mathbb Z/1\mathbb Z=\{[0]_1\}=\{\mathbb Z\}.
\]

This is a valid boundary case of the definition.

## 6. Operations on congruence classes

We can add, subtract, and multiply congruence classes by performing the operation on representatives:

\[
[a]_n+[b]_n=[a+b]_n,
\]

\[
[a]_n-[b]_n=[a-b]_n,
\]

\[
[a]_n\cdot[b]_n=[ab]_n.
\]

These operations must be well-defined: if a representative is replaced by another number in the same class, the result must belong to the same resulting class.

### 6.1. Why is addition well-defined?

Suppose:

\[
a\equiv a'\pmod n,\qquad b\equiv b'\pmod n.
\]

Then \(n\mid(a-a')\) and \(n\mid(b-b')\). Adding the two differences:

\[
(a+b)-(a'+b')=(a-a')+(b-b').
\]

The right-hand side is divisible by \(n\), so:

\[
a+b\equiv a'+b'\pmod n.
\]

Therefore \([a+b]_n=[a'+b']_n\). The result of addition does not depend on the chosen representatives.

### 6.2. Why is multiplication well-defined?

Still assuming \(a\equiv a'\pmod n\) and \(b\equiv b'\pmod n\). We have:

\[
ab-a'b'=a(b-b')+b'(a-a').
\]

Each term on the right is divisible by \(n\), so the sum is also divisible by \(n\). Therefore:

\[
ab\equiv a'b'\pmod n.
\]

Thus multiplication on congruence classes is also well-defined.

## 7. Modular computation and examples

Since we only care about the congruence class, we can reduce large numbers to canonical remainders before computing.

**Example 1: addition modulo 7**

\[
38+29\equiv3+1\equiv4\pmod7.
\]

We have \(38\equiv3\pmod7\), \(29\equiv1\pmod7\), so the sum is congruent to 4.

**Example 2: multiplication modulo 10**

\[
23\cdot17\equiv3\cdot7=21\equiv1\pmod{10}.
\]

**Example 3: exponentiation modulo 5**

\[
2^{10}\equiv(2^4)\cdot2^4\cdot2^2
\equiv1\cdot1\cdot4
\equiv4\pmod5.
\]

In practice, to compute modular exponentiation with large exponents, exponentiation by squaring reduces modulo after each multiplication, avoiding creating gigantic integers.

## 8. Cannot divide arbitrarily in modular arithmetic

Addition and multiplication are always compatible with congruence, but division cannot always be performed.

An integer \(a\) has a **multiplicative inverse modulo \(n\)** if there exists \(x\) such that:

\[
ax\equiv1\pmod n.
\]

That inverse exists if and only if:

\[
\gcd(a,n)=1.
\]

For example modulo 7, the number 3 has inverse 5 because:

\[
3\cdot5=15\equiv1\pmod7.
\]

However modulo 8, the number 2 has no inverse because \(\gcd(2,8)=2\ne1\).

Therefore, when solving congruence equations or canceling a factor on both sides, one must check the coprimality condition. For example:

\[
2\cdot1\equiv2\cdot7\pmod{12}
\]

because the two sides are 2 and 14, differing by 12. However:

\[
1\not\equiv7\pmod{12}.
\]

One cannot cancel the factor 2 in a congruence modulo 12 like dividing both sides of a real-number equality.

## 9. Congruence of polynomials

If \(a\equiv b\pmod n\), then for every polynomial \(p(x)\) with integer coefficients:

\[
p(a)\equiv p(b)\pmod n.
\]

The reason is that both addition and multiplication preserve congruence, and integer coefficients can also be multiplied by congruence classes.

For example, if \(x\equiv2\pmod5\), then:

\[
x^2+3x+1
\equiv2^2+3\cdot2+1
=11
\equiv1\pmod5.
\]

We can replace a number with its corresponding remainder before evaluating a polynomial modulo \(n\).

## 10. Applications in computer science

### 10.1. Clocks and cycles

A 24-hour clock operates modulo 24. If the current time is 22:00 and 5 hours later:

\[
(22+5)\bmod24=3.
\]

The result is 3:00. Two times separated by a multiple of 24 hours belong to the same congruence class modulo 24.

Similarly, days of the week can be modeled modulo 7. Advancing 10 days is equivalent to advancing 3 days modulo 7.

### 10.2. Parity checking

Two integers have the same parity when they are congruent modulo 2:

\[
a\equiv b\pmod2.
\]

There are only two classes:

- \([0]_2\): the even numbers.
- \([1]_2\): the odd numbers.

Many conditional checks in programs only need to examine the remainder modulo 2.

### 10.3. Hash functions

With \(m>0\) slots, a simple hash function can map an integer key \(k\) into one of \(m\) slots using the canonical remainder:

\[
h(k)=k\bmod m.
\]

Keys that are congruent modulo \(m\) will be mapped to the same slot. This creates collisions; hash data structures need a collision-handling strategy such as chaining or open addressing. If keys can be negative, one must use the canonical remainder in the range \(0,\ldots,m-1\) so that the index is always valid.

### 10.4. Arithmetic in finite counters

An \(n\)-state counter can be modeled by congruence classes modulo \(n\). When incrementing the last state, the counter wraps back to the first state:

\[
(n-1)+1\equiv0\pmod n.
\]

This is a suitable model for circular buffers, wrap-around indices, and periodic counters.

### 10.5. Cryptography and digital signatures

Many public-key cryptosystems use operations on congruence classes modulo a large integer. Properties of modular arithmetic help define multiplication, exponentiation, and inverses in finite structures. Building a secure cryptosystem requires additional results on prime numbers, groups, and computational hardness; knowing congruences alone is not enough to evaluate security.

## 11. Procedure for checking whether two numbers are congruent

For \(a,b\in\mathbb Z\) and \(n>0\), one can check in either of two ways:

1. Compute the difference \(a-b\) and check \(n\mid(a-b)\).
2. Compute the canonical remainders of \(a\) and \(b\), then compare the two remainders.

Example checking modulo 9:

\[
2026=225\cdot9+1,\qquad
154=17\cdot9+1.
\]

Both numbers have canonical remainder 1, so:

\[
2026\equiv154\pmod9.
\]

When programming with bounded integers, note that the subtraction \(a-b\) can overflow even when each operand is representable. Comparing normalized remainders or using a sufficiently wide numeric type can avoid this bug.

## 12. Common mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Confusing congruence with equality | Two numbers can be different yet differ by a multiple of \(n\) | Use the condition \(n\mid(a-b)\) |
| Allowing a modulus of 0 | The modular divisibility relation is defined here with \(n>0\) | Check that \(n\) is a positive integer |
| Assuming a negative remainder is the canonical remainder | The canonical remainder convention requires \(0\le r<n\) | Normalize negative remainders |
| Thinking each integer forms a different class | Many integers belong to the same class | Use exactly \(n\) representatives \(0,\ldots,n-1\) |
| Confusing a congruence class with a single remainder | A class is an infinite set of integers | Write \([a]_n=\{a+kn\mid k\in\mathbb Z\}\) |
| Dividing both sides of a congruence arbitrarily | A factor might not have an inverse modulo \(n\) | Check \(\gcd(a,n)=1\) before canceling |
| Assuming the remainder operator in every language gives the canonical remainder | Negative remainder rules differ across languages | Normalize the result into \([0,n)\) |
| Ignoring overflow when taking the difference | \(a-b\) may exceed the data type range | Use a sufficiently wide type or compare canonical remainders |

## 13. Self-check exercises

**Question 1.** Write the definition of \(a\equiv b\pmod n\) using the divisibility relation.

**Question 2.** Prove that congruence modulo \(n\) is reflexive, symmetric, and transitive.

**Question 3.** List the three congruence classes modulo 3 and explain why they partition \(\mathbb Z\).

**Question 4.** Find the canonical remainder of \(-29\) when divided by 6.

**Question 5.** Compute \(1234+5678\) modulo 9 by reducing each number before adding.

**Question 6.** Why cannot the factor 3 be canceled from both sides of \(3x\equiv3y\pmod{12}\) without an additional condition?

**Question 7.** Find the multiplicative inverse of 4 modulo 9.

### Suggested answers

1. \(a\equiv b\pmod n\iff n\mid(a-b)\), with \(n>0\).
2. Reflexive because \(n\mid0\); symmetric because \(a-b\) divisible by \(n\) implies \(b-a\) divisible by \(n\); transitive because the sum of two multiples of \(n\) is still a multiple of \(n\).
3. \([0]_3,[1]_3,[2]_3\). Each integer has exactly one canonical remainder in \(\{0,1,2\}\), so every number belongs to exactly one class.
4. \(-29=(-5)\cdot6+1\), so the canonical remainder is 1.
5. \(1234\equiv1\pmod9\), \(5678\equiv2\pmod9\), so the sum is congruent to \(1+2=3\pmod9\).
6. Because \(\gcd(3,12)=3\ne1\), 3 has no inverse modulo 12. For instance \(3\cdot1\equiv3\cdot5\pmod{12}\), yet \(1\not\equiv5\pmod{12}\).
7. \(4\cdot7=28\equiv1\pmod9\), so the inverse is 7.

## Conclusion

Congruence modulo \(n\) groups integers whose difference is divisible by \(n\) into the same class. This is an equivalence relation, so the residue classes partition all of \(\mathbb Z\) into exactly \(n\) classes, which can be represented by \(0,1,\ldots,n-1\). Addition and multiplication are consistently defined on the classes, while division requires checking the existence condition for a modular inverse. These concepts are the foundation for modular arithmetic, periodic counters, hash functions, and many algorithms in computer science.
