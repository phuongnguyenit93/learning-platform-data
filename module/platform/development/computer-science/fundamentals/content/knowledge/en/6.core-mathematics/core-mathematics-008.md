# Counting Principles, Permutations, Arrangements, and Combinations

## 1. Why Count Without Enumerating Everything?

A learning system has 20 questions and wants to pick 5 questions for a quiz. How many different quizzes are possible? If learners can arrange the 5 chosen questions in any order, how does the count change? What if questions are allowed to repeat?

These are **counting** problems. We want to determine the number of valid options without generating every option and counting manually. These principles belong to **combinatorics**, a branch of discrete mathematics that underpins algorithms, data structures, probability, software testing, information encoding, database queries, and complexity analysis.

For example, with 20 questions, the number of ways to **choose 5 distinct questions without regard to order** is:

\[
\binom{20}{5}=15\,504.
\]

If the 5 positions in the quiz are **ordered** and no question repeats, the count is:

\[
20\times19\times18\times17\times16=1\,860\,480.
\]

The two numbers differ greatly because they count **two different sets of outcomes**. Before applying any formula, the most important step is defining precisely: "When are two outcomes considered different?".

After this lesson, the learner will be able to:

1. Use the sum rule and product rule to decompose counting problems.
2. Distinguish **permutations, k-permutations (arrangements), and combinations** based on order, subset size, and repetition.
3. Handle cases with identical items, circular seating, selection with repetition, and constraints.
4. Know when to apply complements, inclusion–exclusion, recurrences, or dynamic programming.
5. Verify answers via reasoning, small examples, and Python code; distinguish counting outcomes from enumerating them.

## 2. Modeling the Problem: Identifying Exactly What to Count

Before computing, answer these questions:

- **Source objects:** how many distinct objects exist? Are objects labeled, or are some identical?
- **Target outcome:** are we choosing a set, an ordered list, a symbol string, or a partition?
- **Size:** do we use all `n` items or only `k` items?
- **Order:** does swapping two items create a new outcome?
- **Repetition:** can an item be chosen multiple times?
- **Constraints:** are there forbidden items, "at least", "exactly one", adjacency, or fixed-position rules?
- **When are two outcomes equivalent:** do rotations, group renaming, or position swaps count as the same outcome?

For example, picking An and Binh as **two members of a committee**: `{An, Binh}` and `{Binh, An}` are the same group. However, picking An as team lead and Binh as secretary differs from swapping those two roles; here order or **role** distinguishes the two outcomes.

### 2.1. Do Not Confuse "Ways to Count" with "Ways to Construct"

One outcome can be generated multiple times if the counting process fails to distinguish carefully. For example, picking a 3-person committee by picking first, second, and third members counts each fixed committee `3! = 6` times across selection orders. To count **roleless** committees, that overcounting must be divided out.

Conversely, if there are roles lead – deputy – secretary, those six role assignments for the same trio are six distinct outcomes and must not be divided out.

### 2.2. Every Formula Rests on Assumptions

| Question | Example | What must be specified |
| --- | --- | --- |
| How many choices from groups? | Pick one Math topic or one CS topic | Do the two groups overlap? |
| How many sequences of decisions? | Pick a shirt then pick trousers | Does the number of later choices depend on earlier choices? |
| Arranging everything? | Place 5 distinct books on a shelf | Are all books distinguishable? |
| Pick `k`, order matters? | Award gold, silver, bronze medals | Can one person win two medals? |
| Pick `k`, order does not matter? | Pick 3 people for an audit panel | Are there distinct roles or just a group? |
| Repetition allowed? | 4-character PIN | Are positions independent in choice? |

A result is trustworthy only when its assumptions match the real problem.

## 3. Sum Rule: Choosing One of Mutually Exclusive Cases

**Sum rule:** if a valid outcome belongs to **exactly one** of pairwise disjoint groups of options with counts `a₁, a₂, ..., aₘ`, the total number of outcomes is:

\[
N=a_1+a_2+\cdots+a_m.
\]

Example: a person must pick exactly **one** presentation topic from 4 algorithm topics and 3 networking topics, all distinct. The number of choices is:

\[
4+3=7.
\]

The key condition is that **no option can appear in two groups at once**.

### 3.1. When Groups Overlap

Suppose a class has:

- 18 learners who know Python;
- 12 learners who know Java;
- 5 learners who know both.

The number of learners who know **Python or Java or both** is:

\[
|P\cup J|=|P|+|J|-|P\cap J|
=18+12-5=25.
\]

Adding 18 + 12 counts the 5 learners knowing both twice. This is the simplest case of the **inclusion–exclusion principle**; a later section expands on it.

### 3.2. Case Splits Must Be Exhaustive and Non-Overlapping

Selecting a 3-person group with **at least two women** from 5 women and 4 men splits into:

- Exactly 2 women and 1 man.
- Exactly 3 women.

These two cases are disjoint and cover all valid outcomes, so their counts add. Splitting into "has two women" and "has three women" where "has two women" meant **at least two** would overlap.

## 4. Product Rule: Performing Sequential Choices

**Product rule:** an outcome is built across multiple steps. If step 1 has `a` choices and **for every** choice in step 1, step 2 has exactly `b` choices, there are:

\[
N=a\times b
\]

ways to construct the outcome.

For `m` steps with fixed choice counts `a₁, a₂, ..., aₘ`:

\[
N=\prod_{i=1}^{m}a_i.
\]

**Example:** an account selects one of 3 avatars and one of 4 UI themes, with every avatar compatible with every theme. There are:

\[
3\times4=12
\]

configurations.

**Example with value dependence:** choose 2 **distinct** people as team lead and deputy out of 6 people. There are 6 choices for lead; once chosen, 5 choices remain for deputy:

\[
6\times5=30.
\]

Which choices remain at step 2 **depends on who was chosen**, yet the *count* of choices is always 5. Thus the product rule applies. Do not confuse this counting condition with **probabilistic independence**: choices here are dependent in value.

### 4.1. When Downstream Branch Counts Vary

Suppose step 1 has two choices `A` and `B`. After `A`, there are 2 ways to finish; after `B`, there are 5 ways. The total is:

\[
2+5=7,
\]

not `2 × 5` or `2 × 2`. When branch counts vary with earlier choices, **count each branch and add**.

Tree diagram:

~~~text
Step 1
  |
  +-- A --> a1, a2                  (2 outcomes)
  |
  +-- B --> b1, b2, b3, b4, b5      (5 outcomes)

Total = 2 + 5 = 7
~~~

The product rule and sum rule are routinely **combined**: multiply along steps within a case, and add across mutually exclusive cases.

## 5. Factorial: Counting Full Orderings

For an integer `n ≥ 1`, the **factorial** of `n` is defined as:

\[
n!=n(n-1)(n-2)\cdots2\cdot1.
\]

By mathematical convention:

\[
0!=1.
\]

Examples:

| n | n! |
| ---: | ---: |
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 10 | 3,628,800 |

`0! = 1` does not mean "zero ways"; it reflects that there is **one ordering of the empty set**, the empty sequence, and keeps combinatorial formulas uniform.

Factorials grow extremely fast:

\[
10!=3\,628\,800,\qquad
20!=2\,432\,902\,008\,176\,640\,000.
\]

Hence **computing the count** can remain easy even when **enumerating every outcome** is infeasible.

## 6. Permutations: Ordering All Distinct Items

A **permutation** of `n` **pairwise distinct** items is an ordering of all `n` items in a sequence.

There are `n` choices for the first item, `n−1` for the second, down to 1:

\[
P_n=n!.
\]

### 6.1. Book-Arranging Example

With 5 distinct books arranged in a row, the number of orderings is:

\[
5!=120.
\]

Each book appears **exactly once**, and swapping two books yields a new permutation.

### 6.2. Example with Fixed or Adjacent Positions

Six learners stand in a line; An must stand first. Fixing An leaves 5 other people with:

\[
5!=120
\]

arrangements.

If **An and Binh must stand next to each other**, treat them as one **block**, forming 5 objects with the remaining 4 people. There are `5!` ways to order the block and the 4 others; inside the block there are 2 orders (An–Binh or Binh–An):

\[
5!\times2!=240.
\]

This "grouping block" argument only applies when the requirement is specifically **adjacent** and the other objects are distinct.

### 6.3. Permutations with Identical Items (Multiset Permutations)

If there are `n` objects where some are **indistinguishable**, with type counts `n₁, n₂, ..., nₜ` such that:

\[
n_1+n_2+\cdots+n_t=n,
\]

the number of **distinct** orderings is:

\[
\frac{n!}{n_1!n_2!\cdots n_t!}.
\]

Reason: treating every object as labeled produces `n!` permutations, yet permuting the `nᵢ` identical items of type `i` produces no observable change; hence we divide by `nᵢ!` for each type.

**Example:** the letters in `BANANA` consist of 6 characters: `A` appears 3 times, `N` twice, and `B` once. The number of distinct strings is:

\[
\frac{6!}{3!\,2!\,1!}=\frac{720}{12}=60.
\]

One cannot use `6!` because swapping identical `A`s or `N`s is overcounted.

### 6.4. Circular Permutations

If `n≥1` distinct people sit around a **round table**, where arrangements differing only by **rotating the whole table** are considered identical while reversing direction **remains distinct** (for `n≥3`), the count is:

\[
(n-1)!.
\]

Fix one person as a reference point and arrange the remaining `n−1` people. For example, 5 people around a round table have `4! = 24` arrangements.

If **mirror reflections** are also considered identical (direction reversal is not distinguished), the count can differ. Always clarify what makes "two arrangements identical" before applying a formula.

## 7. k-Permutations (Arrangements Without Repetition): Picking k Items and Ordering Them

A **k-permutation of n items** (without repetition; often called *chỉnh hợp* in Vietnamese texts) is an ordered sequence of `k` positions chosen from `n` distinct items, each used **at most once**.

A common notation in many Vietnamese references is \(A_n^k\), for `0 ≤ k ≤ n` (internationally also written \(P(n,k)\)):

\[
A_n^k=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

For `k = 0`, there is one empty sequence and \(A_n^0=1\). For `k = n`:

\[
A_n^n=n!,
\]

so a full k-permutation is simply a permutation.

**Example:** from 8 learners, pick a team lead, a deputy, and a secretary, with no one holding two roles. The three roles are distinct, so:

\[
A_8^3=8\times7\times6=336.
\]

If we only picked **three people for a roleless committee**, this count would count every committee 6 times; we would need **combinations**.

### 7.1. k-Permutations and Rankings

A contest has 10 participants, awarding first, second, and third prizes to 3 distinct people. The number of prize outcomes is:

\[
A_{10}^3=10\times9\times8=720.
\]

Swapping first and second place changes the outcome because **position/award carries meaning**.

### 7.2. From Full Permutations to k-Permutations

There are `n!` ways to order all `n` items. Caring only about the first `k` positions, the last `n−k` items can be permuted in `(n−k)!` ways without altering the first `k` items. Thus:

\[
A_n^k=\frac{n!}{(n-k)!}.
\]

This is another **count-then-deduplicate** argument; it holds only when items are distinct and cannot repeat.

## 8. k-Tuples with Repetition: Picking for k Positions, Allowing Reuse

If there are `n` allowed values and we build an **ordered sequence of length `k`** allowing repeated values, each position has `n` choices:

\[
N=n^k.
\]

Some textbooks call this a **permutation with repetition** or **sequence with replacement**.

**Example:** a 4-digit PIN using digits 0 through 9, allowing repeated digits and leading zeros:

\[
10^4=10\,000.
\]

If the PIN **forbids repeated digits**, the count is:

\[
A_{10}^4=10\times9\times8\times7=5\,040.
\]

However, if the problem asks for "**a 4-digit natural number**", the first digit **cannot be 0**. Allowing repetition, there are:

\[
9\times10^3=9\,000
\]

four-digit numbers. **Character-code** problems and **four-digit-number** problems carry different assumptions.

### 8.1. State Space and Bits

A sequence of length `k` over an alphabet of `n` symbols has `n^k` possible strings if every symbol choice is independent and valid. The minimum bits to assign each string a fixed-length binary code is:

\[
b_{\min}=\left\lceil\log_2(n^k)\right\rceil
=\left\lceil k\log_2 n\right\rceil.
\]

This measures **state-distinguishing capacity**, not actual string storage size in a runtime, file, or database. If symbols occur with unequal probabilities, unpredictability or entropy can also be lower than `n^k` suggests.

## 9. Combinations: Picking k Items Without Regard to Order

A **k-combination of n distinct items** is a `k`-element subset, **unordered**, with no element chosen twice.

Notation:

\[
C_n^k=\binom{n}{k}
=\frac{n!}{k!(n-k)!},
\quad 0\le k\le n.
\]

Some texts write `C(n,k)` or `\binom{n}{k}`. Read as "`n` choose `k`".

### 9.1. Why Divide by k!?

Picking `k` items and arranging them in `k` positions counts every subset `k!` times: each ordering uses the exact same `k` items. Therefore:

\[
\binom{n}{k}=\frac{A_n^k}{k!}.
\]

For example, choosing a 2-person group from 6 people:

\[
\binom{6}{2}=\frac{6\times5}{2}=15.
\]

Choosing a team lead and deputy gives `6×5 = 30` ways. The difference lies not in how many people are picked, but in whether **swapping positions creates a new outcome**.

### 9.2. Two Basic Identities

Choosing `k` items is equivalent to choosing `n−k` items to **leave out**:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

For `n≥0`:

\[
\binom{n}{0}=\binom{n}{n}=1.
\]

There is one empty subset and one way to choose the whole set.

### 9.3. Exam Creation Example

With 20 distinct questions, choosing 5 for an exam without regard to order gives:

\[
\binom{20}{5}
=\frac{20\times19\times18\times17\times16}{5\times4\times3\times2\times1}
=15\,504.
\]

If the 5 questions must be placed in 5 ordered slots, multiply by `5!`:

\[
15\,504\times120=1\,860\,480.
\]

Same source data, two different outcome models.

## 10. Decision Table: Which Formula Applies?

Before calculating, ask two questions: **does order matter?** and **is repetition allowed?**

| Problem | Order matters? | Repetition? | Basic count |
| --- | --- | --- | --- |
| Arrange all `n` distinct items | Yes | No | `n!` |
| Pick `k` from `n` and order them | Yes | No | `A_n^k=n!/(n-k)!` |
| Build length-`k` sequence from `n` symbols | Yes | Yes | `n^k` |
| Pick group of `k` from `n` distinct items | No | No | `C_n^k=n!/[k!(n-k)!]` |
| Pick `k` items from `n` types, multiple per type allowed | No | Yes | `C_{n+k-1}^k`, for `n≥1` |
| Arrange `n` items with groups of identical items | Yes | Uses full multiset | `n!/(n_1!\cdots n_t!)` |

Table conditions represent **basic models without extra constraints** such as forbidding leading zeros, forbidding two people from sitting together, per-type caps, or cross-choice couplings.

### 10.1. Illustration with 4 Objects A, B, C, D

Selecting 2 objects:

- **k-Permutations without repetition:** `AB` and `BA` differ. `4×3=12` sequences.
- **Combinations without repetition:** `{A,B}` and `{B,A}` are the same. `C(4,2)=6` groups.
- **Ordered sequences with repetition:** includes `AA`, `BB`, ... `4²=16` sequences.
- **Unordered selection with repetition:** `{A,A}` allowed; `{A,B}` and `{B,A}` are the same. `C(4+2−1,2)=C(5,2)=10` multisets.

Keep **"distinct"** and **"repetition"** separate: distinct refers to **identity of source items**; allowing repetition refers to **how many times a source item can be chosen**.

## 11. Combinations with Repetition: Distributing k Items Across n Types

Suppose there are `n` **types** of items, with unlimited supply of each type, and we pick `k` items total. We care only about **how many of each type are taken**, not selection order.

Let `x_i` be the quantity chosen from type `i`. The problem counts non-negative integer solutions to:

\[
x_1+x_2+\cdots+x_n=k,
\qquad x_i\ge0.
\]

For `n≥1, k≥0`, the count is:

\[
\binom{n+k-1}{k}=\binom{n+k-1}{n-1}.
\]

This is the **combinations with repetition** formula, also known as the **stars and bars** method.

### 11.1. Explaining "Stars and Bars"

Pick 5 pastries from 3 types A, B, C, each in unlimited supply, ignoring order. Each choice is a tuple `(x_A,x_B,x_C)` summing to 5.

Represent 5 items by 5 stars `*` and use 2 bars `|` to divide them into 3 groups. For example:

~~~text
**|***|
~~~

corresponds to `x_A=2, x_B=3, x_C=0`.

There are `5+2=7` positions total, and we choose 2 positions for bars (or 5 for stars):

\[
\binom{7}{2}=\binom{7}{5}=21.
\]

Because every bar placement maps uniquely to a non-negative solution, this counts without omissions or duplicates.

### 11.2. Each Type Must Have at Least One

If we require `x_i≥1`, substitute `y_i=x_i−1≥0`. Then:

\[
y_1+\cdots+y_n=k-n.
\]

For `k≥n≥1`, the number of positive integer solutions to the original equation is:

\[
\binom{k-1}{n-1}.
\]

For example, distributing 7 identical prizes to 3 distinct learners so everyone receives at least 1:

\[
\binom{7-1}{3-1}=\binom{6}{2}=15.
\]

If `k<n`, there is no way for every person to receive at least one prize.

### 11.3. Boundaries of the Formula

Stars and bars applies when:

- Types are **distinct** (A differs from B).
- Units of the same type are **indistinguishable**.
- Total number of units is fixed.
- There are no per-type upper bounds, unless handled by extra reasoning.

If type A only has 2 pastries in stock while B and C are unlimited, you cannot apply `C(n+k−1,k)` directly and treat every solution as valid.

## 12. Common Constraints and Decomposition

### 12.1. "At Least" and "Not Allowed" Conditions

Example: pick a 3-person group from 5 women and 4 men with **at least 2 women**:

\[
\binom{5}{2}\binom{4}{1}
+\binom{5}{3}\binom{4}{0}
=10\times4+10=50.
\]

We split by exact woman count: 2 or 3. Within each case, apply the product rule since choosing women and choosing men jointly determine a group; then add the mutually exclusive cases.

We can double-check by **complement**. Total arbitrary groups:

\[
\binom{9}{3}=84.
\]

Invalid groups have 0 women or 1 woman:

\[
\binom{4}{3}+\binom{5}{1}\binom{4}{2}
=4+30=34.
\]

Valid groups equal `84−34=50`, matching the first answer.

### 12.2. Two People Cannot Sit Next to Each Other

Six distinct people stand in a line. Count how many arrangements have An and Binh **not adjacent**:

- Total arrangements: `6!=720`.
- Adjacent: merge into one block, `5!×2!=240`.
- Not adjacent: `720−240=480`.

The complement method is often simpler than enumerating gap placements directly.

### 12.3. Gap Method

Arrange 4 people from group A and 2 people from group B in a line (all distinct), requiring **the two B people not be adjacent**.

1. Arrange the 4 A people first: `4!` ways.
2. This creates 5 gaps around and between the A people:

~~~text
_ A _ A _ A _ A _
~~~

3. Pick 2 **distinct gaps** for the two B people: `C(5,2)` ways.
4. Arrange the two distinct B people in those two chosen gaps: `2!` ways.

Result:

\[
4!\binom{5}{2}2!=24\times10\times2=480.
\]

If the two B people were **identical**, the `2!` factor would disappear.

### 12.4. Upper Bounds When Distributing Quantities

Count solutions to:

\[
x_1+x_2+x_3=4,\quad 0\le x_i\le2.
\]

Ignoring upper bounds, stars and bars gives:

\[
\binom{4+3-1}{3-1}=\binom{6}{2}=15.
\]

Solutions violating `x_1≤2` have `x_1≥3`. Setting `y_1=x_1−3` gives:

\[
y_1+x_2+x_3=1,
\]

yielding `C(3,2)=3` solutions. By symmetry across 3 variables there are `3×3=9` violating solutions, and two variables cannot simultaneously be ≥3 since the sum is 4. Result:

\[
15-9=6.
\]

Direct check: valid tuples are permutations of `(2,2,0)` and `(2,1,1)`, 3 each, totaling 6.

If the total were larger so multiple upper-bound violations could overlap, **inclusion–exclusion** would be required instead of simply subtracting each group once.

## 13. Inclusion–Exclusion Principle

When groups **can overlap**, naive addition counts some outcomes multiple times.

For two finite sets `A` and `B`:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

For three sets:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

The general pattern alternates signs: **add** single-set sizes, **subtract** pairwise intersections, **add** triple intersections, and so on.

### 13.1. Example: Symbol Strings Containing Both 0 and 1

How many length-3 strings over `{0,1,2}` contain **at least one 0 and at least one 1**?

Total strings:

\[
3^3=27.
\]

Let:

- `A`: strings containing no 0; `2³=8` strings.
- `B`: strings containing no 1; `2³=8` strings.
- `A∩B`: strings containing neither 0 nor 1, i.e., only 2s; `1³=1` string.

Valid strings are the complement of `A∪B`:

\[
27-(8+8-1)=12.
\]

Merely subtracting `8+8` would subtract `222` twice instead of once.

### 13.2. Example: Permutations with No Fixed Points (Derangements)

`n` people receive `n` gifts labeled with their names. Count ways to hand out gifts so **nobody gets their own gift**.

This is the **derangement** problem. Let `D_n` be the count. By inclusion–exclusion:

\[
D_n=n!\sum_{j=0}^{n}\frac{(-1)^j}{j!}.
\]

For `n=4`:

\[
D_4=4!\left(1-1+\frac1{2!}-\frac1{3!}+\frac1{4!}\right)=9.
\]

This formula is not a brand-new rule replacing permutations: it comes from taking all `n!`, removing permutations where at least one person gets their own gift, and correcting for overlaps.

## 14. Pigeonhole Principle: Counting to Prove Guaranteed Existence

The **pigeonhole principle** states that if `N` items are placed into `m≥1` containers, at least one container holds **at least**:

\[
\left\lceil\frac{N}{m}\right\rceil
\]

items.

For example, among 13 people and 12 birth months, no matter how birthdays are distributed, **at least two people share a birth month**, because:

\[
\left\lceil\frac{13}{12}\right\rceil=2.
\]

This tool **proves something must happen**, without necessarily computing how many ways it can happen.

Another example: a hash table has 10 buckets and holds 31 keys. Regardless of how keys hash into buckets, at least one bucket contains at least:

\[
\left\lceil\frac{31}{10}\right\rceil=4
\]

keys. That does not tell how many buckets hold 4 keys or how the hash table resolves collisions.

### 14.1. Proof by Contradiction

If every bucket held fewer than `q` items, each would hold at most `q−1`, for a maximum total of `m(q−1)`. When `N>m(q−1)`, this contradicts having `N` items. This perspective is very useful in proving algorithm correctness and lower bounds.

## 15. Pascal's Identity, Binomial Theorem, and Subset Counts

Combinatorial formulas do not stand in isolation; they connect through identities explainable by **counting the same set in two ways**.

### 15.1. Pascal's Identity

For `1≤k≤n−1`:

\[
\binom{n}{k}
=
\binom{n-1}{k-1}
+
\binom{n-1}{k}.
\]

**Case-split proof:** fix one person `An` among `n` people, and pick a committee of `k` people:

- If **An is chosen**, pick `k−1` more from the remaining `n−1` people: `C(n−1,k−1)` ways.
- If **An is not chosen**, pick all `k` from the remaining `n−1` people: `C(n−1,k)` ways.

The two cases are mutually exclusive and exhaustive, so they add.

This recurrence builds **Pascal's triangle**:

~~~text
n=0                 1
n=1               1   1
n=2             1   2   1
n=3           1   3   3   1
n=4         1   4   6   4   1
n=5       1   5  10  10   5   1
~~~

Each interior entry equals the sum of the two entries directly above it.

### 15.2. Number of Subsets of an n-Element Set

An `n`-element set has:

\[
2^n
\]

subsets, **including the empty set and the set itself**.

Reason: for each element we choose **include** or **exclude**, giving 2 choices for each of `n` elements. The product rule over `n` decisions gives `2^n`.

On the other hand, subsets can have size 0 through `n`, giving:

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n.
\]

This key identity links **combinatorics, binary numbers, and state spaces**. In programming, a subset can be encoded as an **`n`-bit bitmask**, where bit `i` indicates whether element `i` is selected.

### 15.3. Binomial Theorem

For `n≥0`:

\[
(a+b)^n
=
\sum_{k=0}^{n}\binom{n}{k}a^{n-k}b^k.
\]

Why is the coefficient `C(n,k)`? When expanding `n` factors of `(a+b)`, obtaining an `a^{n-k}b^k` term requires picking `b` from **exactly `k` factors** and `a` from the remaining ones. There are `C(n,k)` ways to choose which factors contribute `b`.

Example:

\[
(a+b)^3=a^3+3a^2b+3ab^2+b^3.
\]

Setting `a=b=1` recovers the identity that the coefficients sum to `2^n`.

## 16. Counting Grid Paths: From Combinatorics to Dynamic Programming

Suppose a robot starts at `(0,0)` and wants to reach `(r,d)` on a grid. It may **only move right (R)** or **up (U)** one unit per step.

Every path must contain exactly `r` R-steps and `d` U-steps, totaling `r+d` steps. Choosing `r` positions in the step sequence for R leaves the rest as U:

\[
N=\binom{r+d}{r}=\binom{r+d}{d}.
\]

**Example:** 3 right steps and 2 up steps. Path count:

\[
\binom{5}{3}=\binom{5}{2}=10.
\]

The formula applies because there are no obstacles and every ordering of 3 R-steps and 2 U-steps forms a valid path.

### 16.1. One Blocked Cell

Suppose cell `(1,1)` is blocked in the path problem to `(3,2)`.

- Total paths: `C(5,2)=10`.
- Paths **passing through `(1,1)`**: from `(0,0)` to `(1,1)` there are `C(2,1)=2` paths; from `(1,1)` to `(3,2)` there remain 2 R-steps and 1 U-step, giving `C(3,1)=3` paths.
- Product rule for paths hitting the obstacle: `2×3=6`.
- Paths avoiding the obstacle: `10−6=4`.

Here each path through `(1,1)` splits **uniquely** into prefix and suffix, so multiplication does not overcount.

### 16.2. Multiple Obstacles: Using Recurrence (DP)

When multiple cells are blocked or the grid shape is irregular, subtracting paths through individual obstacles creates messy overlaps. A general approach is **dynamic programming**.

Let `dp[i][j]` be the number of valid paths from `(0,0)` to `(i,j)`. If `(i,j)` is unblocked and not the start:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1],
\]

treating out-of-bounds indices as 0. If `(i,j)` is blocked, `dp[i][j]=0`; at an unblocked start, `dp[0][0]=1`.

Because paths entering `(i,j)` must arrive from **the left or below**, and those two cases differ in their last step, the sum rule applies cleanly.

~~~python
def dem_duong_di(r: int, d: int, chan: set[tuple[int, int]]) -> int:
    """Count paths from (0, 0) to (r, d), moving only right or up."""
    if r < 0 or d < 0:
        raise ValueError("Target coordinates must be non-negative")

    dp = [[0] * (d + 1) for _ in range(r + 1)]

    for i in range(r + 1):
        for j in range(d + 1):
            if (i, j) in chan:
                continue
            if i == 0 and j == 0:
                dp[i][j] = 1
            else:
                tu_trai = dp[i - 1][j] if i > 0 else 0
                tu_duoi = dp[i][j - 1] if j > 0 else 0
                dp[i][j] = tu_trai + tu_duoi

    return dp[r][d]

print(dem_duong_di(3, 2, {(1, 1)}))  # 4
~~~

This algorithm uses `O((r+1)(d+1))` memory and time, assuming membership lookup in `chan` takes `O(1)` average time. Memory can be optimized to `O(d+1)` when only the final count is needed and states are updated in order.

## 17. Counting in Python: Formulas and Enumeration

Python provides tools for basic counting formulas:

~~~python
from math import factorial, perm, comb

print(factorial(5))  # 120
print(perm(8, 3))    # 336: k-permutations without repetition
print(comb(6, 2))    # 15: combinations without repetition
print(comb(20, 5))   # 15504
~~~

In supported Python versions, `math.perm(n,k)` computes k-permutations and `math.comb(n,k)` computes combinations as exact integers. Python supports arbitrary-precision integers, though memory and computation time still have practical limits.

### 17.1. Distinguish Counting from Generating All Outcomes

The `itertools` module can **generate** selections:

~~~python
from itertools import permutations, combinations, product
from itertools import combinations_with_replacement

ds = ["A", "B", "C"]

print(list(permutations(ds, 2)))
# [('A', 'B'), ('A', 'C'), ('B', 'A'),
#  ('B', 'C'), ('C', 'A'), ('C', 'B')]

print(list(combinations(ds, 2)))
# [('A', 'B'), ('A', 'C'), ('B', 'C')]

print(list(product(ds, repeat=2)))
# 9 ordered tuples, allowing repetition

print(list(combinations_with_replacement(ds, 2)))
# [('A', 'A'), ('A', 'B'), ('A', 'C'),
#  ('B', 'B'), ('B', 'C'), ('C', 'C')]
~~~

These functions generate tuples based on **element positions in the input**. If the input has duplicate values like `["A", "A", "B"]`, `permutations` or `combinations` can emit **tuples with identical values** from different positions. To count outcomes distinct **by value**, deduplicate or model explicitly whether copies are distinguishable.

**Note:** calling `list(...)` to hold every outcome works only for small inputs. For large `n`, `n!`, `A_n^k`, or `n^k` explodes. If you only need **the count**, compute it via formula or dynamic programming without generating the outcomes.

### 17.2. Verifying with Small Enumeration

~~~python
from itertools import combinations

ds = ["An", "Binh", "Chi", "Dung"]
nhom = list(combinations(ds, 2))
print(len(nhom))  # 6
print(nhom)
# [('An', 'Binh'), ('An', 'Chi'), ('An', 'Dung'),
#  ('Binh', 'Chi'), ('Binh', 'Dung'), ('Chi', 'Dung')]
~~~

Small examples catch modeling errors like missing cases or overcounting. However, they **do not replace a general proof** for all `n, k`.

## 18. Dynamic Programming When No Simple Closed Formula Exists

Not every counting problem reduces to a neat factorial formula. A general strategy defines the count for **subproblems** and combines cases using the sum or product rule.

### 18.1. Counting Unordered Coin-Change Ways

Suppose coins have denominations 1, 2, and 5, with **unlimited supply** of each. How many ways can we make total 5 if **only coin counts per denomination matter**, not the order in which coins are given?

Ways:

- `5`.
- `2+2+1`.
- `2+1+1+1`.
- `1+1+1+1+1`.

There are **4 ways**.

We can maintain `dp[s]`, the number of ways to form sum `s` using the denominations **processed so far**:

~~~python
def dem_cach_doi_tien(kinds: list[int], target: int) -> int:
    if target < 0:
        return 0
    if any(c <= 0 for c in kinds) or len(set(kinds)) != len(kinds):
        raise ValueError("Denominations must be positive and distinct")

    dp = [0] * (target + 1)
    dp[0] = 1

    for coin in kinds:
        for s in range(coin, target + 1):
            dp[s] += dp[s - coin]

    return dp[target]

print(dem_cach_doi_tien([1, 2, 5], 5))  # 4
~~~

**Why does loop order matter?** By iterating **one denomination at a time** in the outer loop, a combination of two 2-coins and one 1-coin is counted **once by multiset count**. Iterating `s` upward allows reusing the same denomination multiple times.

To count **ordered coin sequences**, place the sum loop outside and the denomination loop inside:

~~~python
def dem_chuoi_tien(kinds: list[int], target: int) -> int:
    if target < 0:
        return 0
    if any(c <= 0 for c in kinds) or len(set(kinds)) != len(kinds):
        raise ValueError("Denominations must be positive and distinct")

    dp = [0] * (target + 1)
    dp[0] = 1

    for s in range(1, target + 1):
        for coin in kinds:
            if coin <= s:
                dp[s] += dp[s - coin]

    return dp[target]

print(dem_chuoi_tien([1, 2, 5], 5))  # 9
~~~

The count jumps from **4 to 9** because sequences `2,1,2` and `1,2,2` are treated as **distinct**. This clearly shows that **whether order matters** determines not only the combinatorial formula, but also **the DP state and loop traversal order**.

### 18.2. Picking Each Item at Most Once

If each item has a value and can be used at most once, iterate over **each item** and sweep the target sum **downward** so no item is reused in the same step.

~~~python
def dem_tap_con_co_tong(values: list[int], target: int) -> int:
    if target < 0 or any(v <= 0 for v in values):
        raise ValueError("Require positive values and non-negative target")

    dp = [0] * (target + 1)
    dp[0] = 1

    for v in values:
        for s in range(target, v - 1, -1):
            dp[s] += dp[s - v]

    return dp[target]

print(dem_tap_con_co_tong([1, 2, 2], 3))  # 2
~~~

In this example, the two items of value 2 are **distinguished by their positions in the list**, so there are two ways to pick "item 1" together with one of the two value-2 items. If the two value-2 items are **indistinguishable**, a different counting model is needed.

### 18.3. Cost of Dynamic Programming

With `m` denominations and target sum `T`, these DP approaches typically perform `O(mT)` updates and use `O(T)` memory. This is **pseudo-polynomial** complexity in the numeric value `T`: in binary, writing `T` takes only `O(log T)` bits. Do not mistake `O(mT)` for an algorithm polynomial in **input bit length**.

## 19. Computational Complexity and Large Integers

### 19.1. Being Able to Count Does Not Mean Being Able to Enumerate

Suppose there are 30 distinct items:

\[
30!\approx 2.65\times10^{32}.
\]

A program can **compute the number `30!`** quickly using big-integer multiplications. Yet **enumerating** every permutation produces roughly `2.65×10³²` results—an output space far too vast to process in practice.

Similarly, computing `C(n,k)` can be fast, whereas listing all `k`-element subsets must output at least `C(n,k)` items.

Since each output is a `k`-element tuple, merely emitting every item takes at least `Ω(k C(n,k))` operations ignoring encoding overhead. **Output size** itself limits any exhaustive enumeration algorithm.

### 19.2. Computing Combinations Without Three Huge Factorials

Use symmetry:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

Set `r = min(k,n−k)` and use:

\[
\binom{n}{r}
=\prod_{i=1}^{r}\frac{n-r+i}{i}.
\]

This can be computed incrementally in integers; at every intermediate step, `C(n−r+i,i)` is already an exact integer:

~~~python
def to_hop(n: int, k: int) -> int:
    if n < 0 or k < 0 or k > n:
        raise ValueError("Require 0 <= k <= n")
    k = min(k, n - k)
    value = 1
    for i in range(1, k + 1):
        value = value * (n - k + i) // i
    return value

print(to_hop(20, 5))  # 15504
~~~

This takes `O(min(k,n−k))` loop iterations; the actual cost of big-integer multiplication/division depends on bit length, so do not assume constant-time arithmetic for arbitrary sizes.

In Python, `math.comb` is the standard library choice when an exact integer result is needed.

### 19.3. Overflow in Fixed-Width Integer Languages

A signed 32-bit integer cannot represent `13! = 6,227,020,800` because it exceeds `2,147,483,647`. In languages like C/C++ or Java, pay attention to integer widths and overflow rules; for large numbers, use arbitrary-precision libraries or overflow-safe computation strategies.

You cannot recover exact combinations by computing factorials and dividing if **the factorials themselves overflowed**.

### 19.4. Modular Arithmetic

In competitive programming, answers are often requested modulo `m`, such as `1,000,000,007`, to keep values small.

If `m` is **prime** and denominators are not divisible by `m`, you can use **modular inverses** to handle division in combinations. Never replace integer division by "ordinary division after taking modulo":

\[
\frac{a\bmod m}{b\bmod m}
\]

does not automatically equal `(a/b) mod m`. Modular division requires an **invertible element**; when `b` and `m` are not coprime, no inverse of `b` exists.

For prime `m` and `n<m`, precomputed factorials and inverse factorials answer many `C(n,k)` queries quickly. If `n≥m`, `n! ≡ 0 (mod m)`, so direct inverse tables break and methods such as Lucas's theorem or specialized algorithms are needed.

## 20. Connection to Probability and Sample Spaces

Counting outcomes lets us compute probabilities when elementary outcomes are **equally likely**.

If a finite sample space is `Ω` and all elementary outcomes are equiprobable, then for event `E⊆Ω`:

\[
\Pr(E)=\frac{|E|}{|\Omega|}.
\]

**Example:** roll two fair dice, distinguishing the first die from the second. Each has 6 faces, giving:

\[
6\times6=36
\]

**ordered**, equally likely pairs.

Pairs summing to 7 are:

~~~text
(1,6), (2,5), (3,4), (4,3), (5,2), (6,1)
~~~

There are 6 pairs, so:

\[
\Pr(\text{sum is 7})=\frac6{36}=\frac16.
\]

**Why preserve order?** If `(1,6)` and `(6,1)` were collapsed into one **unordered** pair, groups would no longer be equally likely: `{1,6}` corresponds to two elementary outcomes whereas `{3,3}` corresponds to one. Never divide favorable group count by total group count unless groups are equiprobable.

### 20.1. Uniformly Sampling a Group of k People

If a group of 3 is chosen **uniformly at random** from 5 women and 4 men, the probability of at least 2 women is:

\[
\Pr(\text{at least 2 women})
=\frac{\binom{5}{2}\binom{4}{1}+\binom{5}{3}}
{\binom{9}{3}}
=\frac{50}{84}
=\frac{25}{42}.
\]

The assumption "each group is equally likely" must be stated explicitly. If the selection favors certain individuals, favorable-over-total group counts will be wrong.

## 21. Applications in Computer Science

### 21.1. Generating Test Suites

An API takes three independent parameters in a test model:

- `format` has 3 values.
- `language` has 4 values.
- `mode` has 2 values.

If every combination is valid, an exhaustive suite has:

\[
3\times4\times2=24
\]

test cases.

If some combinations are invalid, you cannot multiply and claim 24 **valid** test cases; constraints must be modeled and invalid ones excluded. When parameter counts grow large, exhaustive testing becomes costly; sampling or pairwise testing is a **test-design strategy** that does not shrink the full combination space itself.

### 21.2. State Spaces and Bitmasks

With 12 independent on/off toggles, the number of states is:

\[
2^{12}=4\,096.
\]

A 12-bit bitmask can encode each configuration via **bit `i` = 1 iff option `i` is enabled**. Trying every configuration scales exponentially, which can make brute-force search fail to scale.

### 21.3. Edge Pairs in Graphs

A simple undirected graph on `n` distinct vertices with no self-loops has **at most one edge** per vertex pair. The maximum number of edges is:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

For `n=10`, there are at most 45 edges.

In a **directed** graph without self-loops, `u→v` differs from `v→u`, so the maximum number of directed edges is:

\[
A_n^2=n(n-1).
\]

For `n=10`, there are 90 possible directed edges. That is the difference between **combinations** and **k-permutations** right inside a data structure model.

### 21.4. Pairwise Comparisons

Comparing every **unordered pair** among `n` records yields `C(n,2)` pairs. An all-pairs algorithm has a pair count growing as `Θ(n²)`, though total runtime also depends on the cost of each comparison.

If both directional comparisons matter, ordered pairs rise to `n(n−1)`.

### 21.5. Databases and Uniqueness Constraints

Suppose a table has `n` distinct accounts; a naive algorithm comparing **every pair** for duplicate names checks `C(n,2)` pairs. Using a hash set or proper index detects duplicates far more efficiently without inspecting every pair.

Counting rules reveal the size of the potential pair space, explaining why one algorithmic approach scales as `O(n²)` instead of `O(n)` average under appropriate assumptions.

## 22. Common Reasoning Errors

| Mistake | Wrong example | Fix |
| --- | --- | --- |
| Ignoring order | Choosing 3 distinct roles with `C(n,3)` | When roles differ, use `A_n^3` |
| Overcounting order | Choosing a group with `A_n^k` | Each group is counted `k!` times; use `C_n^k` |
| Forgetting repetition | PIN allows repeats yet using `A_{10}^4` | Use `10^4` when all positions have 10 options |
| Allowing leading 0 when forbidden | "4-digit number" using `10^4` | First digit has 9 choices |
| Adding overlapping groups | `|A∪B|=|A|+|B|` | Subtract `|A∩B|` |
| Multiplying when branches differ | Multiplying a fixed count across unequal branches | Count each branch and add |
| Treating identical items as distinct | Arranging `BANANA` as `6!` | Divide by `3!2!` |
| Using stars and bars with upper bounds | Distributing with `x_i≤M` while ignoring the cap | Use case splits, inclusion–exclusion, or DP |
| Counting only value outcomes while ignoring item identity | Two same-valued items labeled separately | Identify distinctness by item identity |
| Assuming small counts mean cheap enumeration | `C(n,k)` can still be huge | Estimate output size first |
| Counting for probability without equiprobability | Grouping dice pairs into unordered sets | Use proper ordered sample space and outcome probabilities |
| Dividing normally after modulo | `(a mod m)/(b mod m)` | Use valid modular inverses or another algorithm |

## 23. Practice Exercises with Solutions

### Exercise 1. Three Distinct Roles

**Problem:** From 7 candidates, choose a team lead, deputy, and treasurer; nobody holds two roles. How many ways?

**Solution:** Ordered roles, no repetition:

\[
A_7^3=7\times6\times5=210.
\]

### Exercise 2. Roleless Committee

**Problem:** Choose 4 learners from 9 distinct learners to attend a workshop, with no roles assigned.

**Solution:**

\[
\binom94=\frac{9!}{4!5!}=126.
\]

### Exercise 3. Codes with Repetition

**Problem:** A 5-character code uses letters A, B, or C; repetition allowed, order matters. How many codes?

**Solution:**

\[
3^5=243.
\]

### Exercise 4. Permutations with Repeated Letters

**Problem:** How many distinct strings can be formed from the letters of `LEVEL`?

**Solution:** 5 characters total: `L` appears twice, `E` twice, `V` once:

\[
\frac{5!}{2!2!}=30.
\]

### Exercise 5. Selecting Pastries with Repetition

**Problem:** Pick 4 pastries from 3 types with unlimited supply, order irrelevant. How many ways?

**Solution:** Combinations with repetition:

\[
\binom{3+4-1}{4}=\binom64=15.
\]

### Exercise 6. Distributing Prizes

**Problem:** Distribute 8 identical prizes among 3 distinct learners so each receives **at least one**. How many ways?

**Solution:** Positive integer solutions to `x₁+x₂+x₃=8`:

\[
\binom{8-1}{3-1}=\binom72=21.
\]

### Exercise 7. Constrained Group Selection

**Problem:** From 6 women and 5 men, choose a 4-person group with **exactly 2 women and 2 men**.

**Solution:**

\[
\binom62\binom52=15\times10=150.
\]

This is one specific case, so apply the product rule across picking women and picking men.

### Exercise 8. Complement in Ordering

**Problem:** Five distinct people stand in a line. An and Binh must not stand next to each other.

**Solution:** Total `5!=120`; adjacent `2!4!=48`. Valid count:

\[
120-48=72.
\]

### Exercise 9. Selecting Edges

**Problem:** Eight distinct computers. With at most one undirected link between any pair, how many potential links exist?

**Solution:**

\[
\binom82=28.
\]

### Exercise 10. Counting Grid Paths

**Problem:** A robot walks from `(0,0)` to `(4,3)`, moving only right or up, with no obstacles.

**Solution:** Requires 4 right steps and 3 up steps:

\[
\binom74=\binom73=35.
\]

### Exercise 11. Inclusion–Exclusion

**Problem:** Among 30 learners, 17 know Java, 14 know Python, and 6 know both. How many know at least one of the two languages? How many know neither?

**Solution:**

\[
|J\cup P|=17+14-6=25.
\]

Learners in neither group:

\[
30-25=5.
\]

### Exercise 12. At Least One Enabled

**Problem:** From 8 independent on/off features, choose **at least one** feature to enable. How many configurations?

**Solution:** Total `2^8=256` configurations; exclude the all-off configuration:

\[
2^8-1=255.
\]

### Exercise 13. Counting One Number Two Ways

**Problem:** Prove `C(n,k)=C(n,n−k)`.

**Solution:** Every `k`-element subset of an `n`-element set corresponds uniquely to its `(n−k)`-element complement. Taking the complement is a bijection (one-to-one and onto), so the two subset counts are equal.

### Exercise 14. Exactly k Bits Set

**Problem:** A 12-bit string must have exactly 4 bits equal to 1. How many valid strings?

**Solution:** Choose 4 positions out of 12 to place 1s:

\[
\binom{12}{4}=495.
\]

Bit positions are fixed, so each subset of 4 positions uniquely defines a bit string.

### Exercise 15. Distinguishing Counting vs. Enumeration

**Problem:** Someone wants to generate all permutations of 12 distinct elements. How many outcomes exist? Why is having a fast algorithm for generating a single permutation insufficient to handle the whole set?

**Solution:**

\[
12!=479\,001\,600.
\]

Emitting every permutation requires producing nearly 479 million outcomes of 12 items each. Output and storage costs can exceed limits, even though computing the integer `12!` itself is very fast.

## 24. Practical Workflow for Choosing a Counting Method

When facing a math problem or software requirement asking "how many ways?", follow this sequence:

1. **Clarify what a single outcome is:** a group, sequence, ordering, subset, configuration, quantity allocation, or path.
2. **Determine distinguishability and repetition:** do source items have individual identities? How many times can one item be used?
3. **Check whether order matters:** does swapping positions, roles, or timestamps create a new outcome?
4. **Draw a tree or list a tiny case:** for `n=2` or `n=3`, verify what counts as identical.
5. **Split cases:** mutually exclusive cases add; sequential steps with consistent choice counts multiply.
6. **Pick the basic formula:** `n!`, `A_n^k`, `C_n^k`, `n^k`, combinations with repetition, or multiset permutations.
7. **Handle constraints:** block grouping, gaps, complements, inclusion–exclusion, or dynamic programming.
8. **Cross-check with another counting method if possible:** e.g., direct case split and complement must agree.
9. **Separate needing the count from emitting every outcome:** if only the count is needed, avoid enumerating huge outcome spaces.
10. **Connect to the implementation model:** in code, databases, or networks, do data rules allow all counted outcomes?

A very effective final sanity check is asking: **"Could the same outcome have been counted twice, or was any valid outcome missed?"** **Double-counting** and **omission** cause the vast majority of mistakes in counting and combinatorics.

Permutations, k-permutations, and combinations are not merely factorial formulas to memorize. They flow from **the sum rule, the product rule, and clearly defining when two outcomes differ**. From forming study groups to designing test suites, from counting grid paths to sizing algorithm state spaces, accurate modeling turns a practical question into a calculation you can explain, verify, and apply in software design.
