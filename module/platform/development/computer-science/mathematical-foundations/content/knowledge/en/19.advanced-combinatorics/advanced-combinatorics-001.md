# Inclusion-exclusion principle for multiple sets

When counting the number of elements belonging to at least one of several sets, adding the size of each set separately overcounts elements that lie in multiple sets. The *inclusion–exclusion principle* corrects that overcounting by adding the sizes of the sets, subtracting pairwise intersections, adding back three-set intersections, and continuing to alternate signs according to the number of sets in each intersection.

This principle directly extends the counting rule for two sets to any finite number of sets. It also allows counting elements satisfying an exact number of conditions, at least a certain number of conditions, none of the conditions, the number of surjective functions, and the number of permutations with no fixed points. This is an important tool of advanced combinatorics in discrete mathematics, especially when groups of objects overlap.

## 1. Why is inclusion–exclusion needed?

Let `A` and `B` be two finite sets. If we add `|A|+|B|`, each element lying in both sets is counted twice. To count the number of elements belonging to `A` or `B`, we subtract the intersection once:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|.}
\]

For example, in a group of 20 students, 12 know Java, 9 know Python, and 5 know both. The number of people who know at least one language is:

\[
12+9-5=16.
\]

If we only add `12+9`, the five people who know both languages will be counted twice. Subtracting the intersection ensures each person is counted exactly once.

From here, the general problem is: given multiple sets `A₁,A₂,...,Aₘ`, how do we count their union without overcounting?

## 2. Inclusion–exclusion principle for two and three sets

### Two sets

For two finite sets `A₁,A₂`:

\[
\boxed{|A_1\cup A_2|
=|A_1|+|A_2|-|A_1\cap A_2|.}
\]

Each element belonging to exactly one set is counted once in the first sum. Each element belonging to both is counted twice, so the intersection is subtracted once.

### Three sets

For three finite sets `A₁,A₂,A₃`:

\[
\boxed{
\begin{aligned}
|A_1\cup A_2\cup A_3|
={}&|A_1|+|A_2|+|A_3|\\
&-|A_1\cap A_2|-|A_1\cap A_3|-|A_2\cap A_3|\\
&+|A_1\cap A_2\cap A_3|.
\end{aligned}}
\]

We add the sizes of the three sets. Elements belonging to two sets are counted twice, so we subtract each pairwise intersection. However, an element belonging to all three sets is initially counted three times and, after subtracting the three pairwise intersections, is subtracted three times, giving a temporary total of 0. Because that element must be counted once, we add back the three-set intersection.

The sign rule is:

- Add the individual sets.
- Subtract the intersections of every pair.
- Add the intersections of every triple.
- Continue adding/subtracting alternately according to the number of sets in the intersection.

## 3. General formula for m sets

Let `A₁,A₂,...,Aₘ` be finite sets. For each nonempty index set `I⊆{1,2,...,m}`, denote:

\[
A_I=\bigcap_{i\in I}A_i.
\]

The inclusion–exclusion principle states:

\[
\boxed{
\left|\bigcup_{i=1}^{m}A_i\right|
=\sum_{\emptyset\ne I\subseteq\{1,\ldots,m\}}
(-1)^{|I|+1}\left|\bigcap_{i\in I}A_i\right|.
}
\]

It can be written in terms of the number of sets in each intersection:

\[
\boxed{
\left|\bigcup_{i=1}^{m}A_i\right|
=S_1-S_2+S_3-S_4+\cdots+(-1)^{m+1}S_m,
}
\]

where:

\[
S_k=\sum_{1\le i_1<\cdots<i_k\le m}
|A_{i_1}\cap\cdots\cap A_{i_k}|.
\]

In other words:

- `S₁` is the sum of the sizes of all single sets.
- `S₂` is the sum of the sizes of all pairwise intersections.
- `S₃` is the sum of the sizes of all three-set intersections.
- `Sₖ` is the sum of the sizes of all intersections formed from `k` distinct sets.

The coefficient `(-1)^(k+1)` determines the sign of `Sₖ`. The formula has a total of `2^m-1` nonempty intersections, so the number of terms grows exponentially with the number of sets unless additional structure is exploited.

## 4. Proof by counting how many times an element appears

We prove the general formula by examining the contribution of each element.

Take an element `x` in the union of the sets. Suppose `x` belongs to exactly `r` sets among `A₁,...,Aₘ`, with `r≥1`.

- In the sum `S₁`, element `x` is counted `r` times.
- In the sum `S₂`, it is counted `C(r,2)` times.
- In the sum `S₃`, it is counted `C(r,3)` times.
- In general, in `Sₖ`, it is counted `C(r,k)` times.

The signed contribution of `x` to the right-hand side is:

\[
\begin{aligned}
\sum_{k=1}^{r}(-1)^{k+1}\binom rk
&=1,
\end{aligned}
\]

because by the binomial expansion:

\[
0=(1-1)^r=\sum_{k=0}^{r}(-1)^k\binom rk.
\]

Therefore every element belonging to at least one set is counted exactly once. An element belonging to no set does not appear in any intersection, so it is counted 0 times. Thus the signed sum equals the exact size of the union.

This argument explains why signs must alternate: it corrects the exact number of times an element is overcounted, regardless of how many sets that element belongs to.

## 5. Counting the complement: belonging to no set

Let `U` be a finite universal set containing all objects under consideration. Elements not belonging to any set `Aᵢ` are precisely the elements in the complement of the union:

\[
U\setminus\bigcup_{i=1}^{m}A_i.
\]

Therefore:

\[
\boxed{
\left|U\setminus\bigcup_{i=1}^{m}A_i\right|
=|U|-\left|\bigcup_{i=1}^{m}A_i\right|.
}
\]

Substituting the inclusion–exclusion formula gives:

\[
|U|-S_1+S_2-S_3+\cdots+(-1)^mS_m.
\]

For example, among the numbers from 1 to 100, if 74 numbers are divisible by at least one of 2, 3, or 5, then the number of integers not divisible by any of 2, 3, or 5 is:

\[
100-74=26.
\]

Complement counting is often simpler than directly counting objects satisfying several negative conditions simultaneously.

## 6. Example: counting integers divisible by at least one of several numbers

Count the integers from 1 to 100 divisible by 2, 3, or 5.

Set:

- `A`: numbers divisible by 2.
- `B`: numbers divisible by 3.
- `C`: numbers divisible by 5.

We have:

\[
|A|=\left\lfloor\frac{100}{2}\right\rfloor=50,
\]

\[
|B|=\left\lfloor\frac{100}{3}\right\rfloor=33,
\qquad
|C|=\left\lfloor\frac{100}{5}\right\rfloor=20.
\]

The pairwise intersections correspond to least common multiples:

\[
|A\cap B|=\left\lfloor\frac{100}{\operatorname{lcm}(2,3)}\right\rfloor
=\left\lfloor\frac{100}{6}\right\rfloor=16,
\]

\[
|A\cap C|=\left\lfloor\frac{100}{10}\right\rfloor=10,
\qquad
|B\cap C|=\left\lfloor\frac{100}{15}\right\rfloor=6.
\]

The three-set intersection consists of numbers divisible by `lcm(2,3,5)=30`:

\[
|A\cap B\cap C|=\left\lfloor\frac{100}{30}\right\rfloor=3.
\]

Applying the three-set formula:

\[
\begin{aligned}
|A\cup B\cup C|
&=50+33+20-16-10-6+3\\
&=74.
\end{aligned}
\]

Thus there are **74 numbers** in the range from 1 to 100 divisible by at least one of 2, 3, 5; there are `100-74=26` numbers not divisible by any of those three numbers.

### Formula for counting multiples in a general range

For positive integers `N` and `d>0`, the number of positive multiples of `d` not exceeding `N` is:

\[
\left\lfloor\frac Nd\right\rfloor.
\]

Therefore, the intersection of the sets of numbers divisible by `d₁,...,dₖ` is counted by:

\[
\left\lfloor\frac{N}{\operatorname{lcm}(d_1,\ldots,d_k)}\right\rfloor.
\]

This is a very common pattern when counting integers satisfying at least one divisibility condition.

## 7. Counting elements belonging to exactly one set

Sometimes the requirement is not "belonging to at least one set" but "belonging to exactly one set". For three sets `A,B,C`, the number of elements belonging to exactly one set is:

\[
\boxed{
\begin{aligned}
&|A|+|B|+|C|\\
&\quad-2\bigl(|A\cap B|+|A\cap C|+|B\cap C|\bigr)\\
&\quad+3|A\cap B\cap C|.
\end{aligned}}
\]

Check the coefficient by the number of sets to which an element belongs:

- Belonging to exactly one set: contributes `1`.
- Belonging to exactly two sets: contributes `2-2=0`.
- Belonging to all three sets: contributes `3-2·3+3=0`.

Therefore only elements belonging to exactly one set are retained.

For `m` sets, the general formula is:

\[
\boxed{
\text{Number of elements belonging to exactly one set}
=\sum_{k=1}^{m}(-1)^{k+1}kS_k.
}
\]

The factor `k` appears because an element belonging to exactly `k` sets is counted `k` times in the sum of intersections of `k` sets.

## 8. Counting elements belonging to exactly r sets or at least r sets

Let `Sₖ` be the sum of the sizes of intersections of every group of `k` sets as in Section 3. Stronger formulas can be derived.

### Belonging to exactly r sets

The number of elements belonging to precisely `r` of the `m` sets is:

\[
\boxed{
E_r=\sum_{k=r}^{m}(-1)^{k-r}\binom kr S_k.
}
\]

Reason: if an element belongs to exactly `q` sets, it appears in `C(q,k)` intersections of `k` sets. Its contribution to the expression is:

\[
\sum_{k=r}^{q}(-1)^{k-r}\binom kr\binom qk
=\binom qr\sum_{j=0}^{q-r}(-1)^j\binom{q-r}{j}.
\]

The final sum equals 1 when `q=r` and 0 when `q>r`; if `q<r`, the element does not appear. Thus the expression counts only elements belonging to exactly `r` sets.

### Belonging to at least r sets

The number of elements belonging to at least `r` sets is:

\[
\boxed{
L_r=\sum_{k=r}^{m}(-1)^{k-r}\binom{k-1}{r-1}S_k.
}
\]

For an element belonging to exactly `q` sets, the contribution is:

\[
\sum_{k=r}^{q}(-1)^{k-r}\binom{k-1}{r-1}\binom qk,
\]

which equals 1 when `q≥r` and 0 when `q<r`. Therefore each element belonging to at least `r` sets is counted exactly once.

When only the union needs to be counted, setting `r=1` in the "at least r sets" formula recovers the standard inclusion–exclusion principle.

## 9. Counting surjective functions via inclusion–exclusion

Let domain `X` have `n` elements and codomain `Y` have `m` elements. The total number of functions `f:X→Y` is:

\[
m^n,
\]

because each element of `X` has `m` independent image choices.

We want to count the number of **surjective** functions, meaning every element of `Y` is mapped to by at least one element of the domain.

For each `y∈Y`, let `A_y` be the set of functions that do not take the value `y`. We need to count the functions not belonging to the union of the `A_y`, i.e., missing no element of `Y`.

If we choose a group of `k` target values to omit, each domain element only has `m-k` choices left. There are `(m-k)^n` such functions. There are `C(m,k)` ways to choose the group of `k` omitted values. Applying inclusion–exclusion gives:

\[
\boxed{
\#\{f:X\twoheadrightarrow Y\}
=\sum_{k=0}^{m}(-1)^k\binom mk(m-k)^n.
}
\]

For `n>0`, by convention `0^n=0`; if `n<m`, there are no surjective functions and the formula gives 0. If `n=0` and `m>0`, there are also no surjective functions; this case is handled separately to avoid the expression `0^0`.

**Example:** the number of surjective functions from a 3-element set to a 2-element set is:

\[
\begin{aligned}
2^3-\binom21 1^3+\binom22 0^3
&=8-2+0\\
&=6.
\end{aligned}
\]

This is an important application of inclusion–exclusion when counting assignments, label distributions, and configurations that use all resource types.

## 10. Counting permutations with no fixed points (derangements)

A permutation `π` of the set `{1,2,...,n}` has a **fixed point** at `i` if `π(i)=i`. A derangement is a permutation with no fixed points:

\[
\pi(i)\ne i\quad\text{for all }i.
\]

The total number of permutations is `n!`. For each `i`, let `Aᵢ` be the set of permutations fixing element `i`. We need to count permutations belonging to none of the `Aᵢ`.

If a group of `k` elements is fixed, the number of permutations of the remaining elements is `(n-k)!`; there are `C(n,k)` ways to choose the group of fixed elements. Inclusion–exclusion gives:

\[
\begin{aligned}
!n
&=n!-\binom n1(n-1)!+\binom n2(n-2)!\\
&\quad-\binom n3(n-3)!+\cdots+(-1)^n\binom nn0!.
\end{aligned}
\]

Simplifying `C(n,k)(n-k)!=n!/k!`:

\[
\boxed{
!n=n!\sum_{k=0}^{n}\frac{(-1)^k}{k!}.
}
\]

For `n=4`:

\[
\begin{aligned}
!4&=4!\left(1-1+\frac12-\frac16+\frac1{24}\right)\\
&=24\cdot\frac38=9.
\end{aligned}
\]

Thus there are 9 permutations of 4 elements in which no element stays in its original position.

When `n` is large, the ratio of derangements to total permutations approaches `1/e`, so:

\[
!n\approx\frac{n!}{e}.
\]

This is an approximate result; the finite sum formula above is the exact expression.

## 11. Probability version of the inclusion–exclusion principle

If `A₁,...,Aₘ` are events in a probability space, a similar formula applies to probability:

\[
\boxed{
P\left(\bigcup_{i=1}^{m}A_i\right)
=\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
+\sum_{i<j<k}P(A_i\cap A_j\cap A_k)-\cdots.
}
\]

This has the same algebraic structure, simply replacing set sizes with probabilities. It is useful when calculating the probability that at least one event occurs and the events may be dependent.

One must not simply add probabilities if events overlap; only when events are pairwise mutually exclusive does the probability of the union equal the sum of individual event probabilities. The inclusion–exclusion principle handles the overlapping case by correcting for intersections.

## 12. Counting intersections using problem structure

The inclusion–exclusion principle gives a formula for the union, but to use it one must compute the intersections. In some problems, intersections have a simpler structure than the individual sets themselves.

### Intersections of divisibility sets

The set of positive integers not exceeding `N` divisible by each of `d₁,...,dₖ` is precisely the set of multiples of:

\[
\operatorname{lcm}(d_1,\ldots,d_k).
\]

Therefore the number of elements in the intersection is:

\[
\left\lfloor\frac{N}{\operatorname{lcm}(d_1,\ldots,d_k)}\right\rfloor.
\]

### Intersections of attribute conditions

If `Aᵢ` is the set of records satisfying the `i`-th condition, the intersection `Aᵢ∩Aⱼ` consists of records satisfying both conditions simultaneously. Intersections can be computed via queries, indexes, or a combined filter, as long as each record is counted exactly once.

### Intersections of independent events

In probability, if events are independent across appropriate groups, the probability of an intersection can be the product of probabilities. However, independence is a separate assumption; it must not be inferred automatically just because events are described by different conditions.

## 13. Implementing inclusion–exclusion for a moderate number of sets

If there are `m` sets and the intersection size of any group of sets can be computed, one can iterate over all nonempty index subsets:

```text
inclusionExclusion(sets):
    total = 0
    m = number of sets

    for mask from 1 to (1 << m) - 1:
        selected = indices whose bit is set in mask
        intersectionSize = size(intersection of selected sets)
        k = number of selected indices

        if k is odd:
            total += intersectionSize
        else:
            total -= intersectionSize

    return total
```

Each mask represents a group of sets. The number of nonempty groups is `2^m-1`, so the number of intersection evaluations grows as `O(2^m)`, not counting the cost of finding the intersection. This approach is suitable when the number of sets `m` is small or moderate and the intersection operation is efficient.

If `m` is large, enumerating all subsets can be too expensive. In that case one must exploit special structure, use dynamic programming, group equivalent conditions, represent via bitsets, or use a specialized algorithm for the problem. One should not apply the formula mechanically if the required intersections cannot be computed.

In practical implementation, note the following:

- Avoid integer overflow when summing intersection sizes.
- Do not recompute the same intersection multiple times if intermediate results can be stored.
- Handle empty sets and empty intersections properly.
- Ensure each input set has removed duplicate elements if using a set model.
- For large `m`, bit shifts like `1 << m` have limits according to numeric types; an appropriate type or representation is needed.

## 14. Variants and interpretations

| Counting requirement | Approach |
|---|---|
| Belonging to at least one set | Apply inclusion–exclusion directly |
| Belonging to no set | Subtract union size from universe size |
| Belonging to exactly one set | Use `Σ(-1)^(k+1) kSₖ` |
| Belonging to exactly `r` sets | Use `Σ(-1)^(k-r) C(k,r)Sₖ` |
| Belonging to at least `r` sets | Use `Σ(-1)^(k-r) C(k-1,r-1)Sₖ` |
| Surjective functions | Subtract functions omitting at least one target value |
| Permutations with no fixed points | Subtract permutations fixing at least one element |
| Probability that at least one event occurs | Use the probability version of inclusion–exclusion |

The "exactly `r`" and "at least `r`" formulas use `Sₖ` as the sum of all intersections consisting of `k` sets. They do not require the sets to be disjoint.

## 15. Common mistakes

**Only adding the sizes of the sets.** If the sets intersect, common elements are counted multiple times. Pairwise intersections must be subtracted and higher-order intersections corrected further.

**Subtracting pairwise intersections but forgetting to add three-set intersections.** Elements belonging to all three sets, after adding individual sets and subtracting pairwise intersections, are counted 0 times; the three-set intersection must be added to bring them back to exactly once.

**Adding three-set intersections before subtracting pairwise intersections.** Signs must alternate according to the number of sets in the intersection: add odd-sized terms, subtract even-sized terms.

**Confusing inclusive "or" with exclusive "or".** In ordinary language, "A or B" usually allows both to be true. Inclusion–exclusion counts the union in the inclusive sense.

**Computing intersection size incorrectly.** With divisibility conditions, the intersection of sets divisible by `a,b` is the set of multiples of `lcm(a,b)`, not `gcd(a,b)`.

**Forgetting the universal set when counting the complement.** To count elements belonging to no set, one must know the domain of objects under consideration `U`.

**Applying the formula to infinite sets without checking.** The cardinality counting formulas here are presented for finite sets; for infinite sets, convergence conditions or appropriate cardinality concepts must be examined.

**Assuming events are independent because they have different names.** To multiply intersection probabilities, the independence assumption must be proved; the inclusion–exclusion principle does not create independence on its own.

**Ignoring the `2^m` cost.** The general formula can have a number of terms growing exponentially with the number of sets. One must consider the number of sets and the ability to compute intersections before choosing an implementation.

## 16. Procedure for solving a problem with the inclusion–exclusion principle

1. **Identify the universe `U`:** clearly list the objects allowed to be counted.
2. **Define each set `Aᵢ`:** each set represents a specific condition.
3. **Identify the target quantity:** union, complement, exactly one, exactly `r`, at least `r`, or another configuration.
4. **Compute the sizes of individual sets:** find `|Aᵢ|`.
5. **Compute the required intersections:** start from pairwise intersections, then three-set intersections and higher orders.
6. **Apply the correct signs:** add when the number of sets in the intersection is odd, subtract when even, when counting the union.
7. **Use the complement if convenient:** subtract the number of elements satisfying at least one condition from `|U|`.
8. **Check for overcounting:** consider an element belonging to exactly 1, 2, 3,... sets and verify that it is ultimately counted the desired number of times.
9. **Check the value range:** the result must be an integer in `[0,|U|]`.
10. **Evaluate computation cost:** if the number of sets is large, see if structure can be exploited or another algorithm used to avoid iterating over `2^m` intersections.

## 17. Self-check

1. A class has 30 students; 18 study Java, 14 study Python, and 7 study both. How many study at least one of the two languages?
2. There are 40 integers from 1 to 40. Count how many are divisible by 2 or 3.
3. Among the numbers from 1 to 100, how many are divisible by at least one of 2, 3, 5?
4. For three sets `A,B,C`, write the formula for counting `|A∪B∪C|`.
5. Why must the three-set intersection be added back in the three-set formula?
6. If `S₁=30`, `S₂=12`, `S₃=2` for three sets, what is the size of the union?
7. For three sets, write the formula for counting elements belonging to exactly one set.
8. How many surjective functions are there from a 3-element set to a 2-element set?
9. How many derangements are there of 4 elements?
10. For `m` sets, how many intersections corresponding to nonempty index sets need to be considered in the general formula?

**Answer hints:**

1. `18+14-7=25` students.
2. There are `⌊40/2⌋=20` numbers divisible by 2, `⌊40/3⌋=13` divisible by 3, intersection has `⌊40/6⌋=6`; result `20+13-6=27`.
3. `50+33+20-16-10-6+3=74` numbers.
4. `|A|+|B|+|C|-|A∩B|-|A∩C|-|B∩C|+|A∩B∩C|`.
5. An element belonging to all three sets, after adding individual sets and subtracting three pairwise intersections, has contribution 0; adding the three-set intersection makes it counted exactly once.
6. `S₁-S₂+S₃=30-12+2=20`.
7. `|A|+|B|+|C|-2(|A∩B|+|A∩C|+|B∩C|)+3|A∩B∩C|`.
8. `2^3-C(2,1)·1^3+C(2,2)·0^3=8-2=6`.
9. `!4=4!(1-1+1/2-1/6+1/24)=9`.
10. `2^m-1` nonempty intersections.

## Conclusion

The inclusion–exclusion principle counts the union of multiple sets by adding individual set sizes, subtracting the sum of pairwise intersections, adding the sum of three-set intersections, and continuing to alternate signs. The proof relies on the fact that an element belonging to exactly `r` sets has a total contribution of `Σ(-1)^(k+1)C(r,k)=1`. From the union formula, we can count complements, elements belonging to an exact or minimum number of sets, surjective functions, and permutations with no fixed points. In applications, the crucial step is defining the sets accurately and computing the intersection sizes precisely; one must also watch out for costs that can grow as `2^m` when the number of sets is large.
