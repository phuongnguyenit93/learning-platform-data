# Selections with and without repetition

When creating a PIN, we can reuse a digit in multiple positions; when selecting members for a team, each person can only be selected once. These two situations differ in **whether repeated selections are allowed**. Another equally important question is **whether order produces a different outcome**. The code `123` is different from the code `321`, but a team consisting of An, Binh, and Chi is still the same team regardless of the order in which we list their names.

Combining these two questions creates four basic counting models: ordered selection with repetition, ordered selection without repetition, unordered selection without repetition, and unordered selection with repetition. Each model has its own formula. Choosing the right model before substituting numbers is the most important step to avoid undercounting or overcounting.

This lesson belongs to the **Counting Principles** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The formulas are built from the product rule, the division rule, and the stars-and-bars method; they are useful when counting configurations, data combinations, identifiers, test cases, and algorithm search spaces.

After this lesson, you can:

- Distinguish between selections with and without repetition.
- Determine when selection order is meaningful.
- Calculate the number of sequences of length k from n choices when repetition is allowed or forbidden.
- Calculate the number of ways to choose an unordered group, with or without repetition allowed.
- Explain the formulas for k-permutations, combinations, and combinations with repetition.
- Use the product rule and the stars-and-bars method to derive formulas.
- Model real-world problems and check boundary cases such as `k=0`, `k>n`.

## 1. Two questions to answer before counting

Suppose there are n distinct choices and k selections must be made. Before using a formula, answer:

1. **Can an already used choice be selected again?** If yes, selections are allowed to repeat; if no, each choice can be used at most once.
2. **Does changing the order create a new outcome?** If yes, we are counting ordered sequences or arrangements; if no, we are counting groups or multisets.

The two questions are independent of each other. One must not infer that “with repetition” means “unordered”, or that “without repetition” means “ordered”.

### Illustrative example

There are three colors `Red`, `Blue`, `Yellow`, and two selections need to be made:

- Ordered, with repetition: `Red-Blue` and `Blue-Red` are different; `Red-Red` is allowed.
- Ordered, without repetition: `Red-Blue` is different from `Blue-Red`; `Red-Red` is forbidden.
- Unordered, without repetition: `{Red, Blue}` and `{Blue, Red}` are the same group; `{Red, Red}` is forbidden.
- Unordered, with repetition: `{Red, Red}` is allowed and is a different choice from `{Red, Blue}`.

With n choices and k selections, the four models have the formulas:

| Order | Repetition | Number of ways |
|---|---|---|
| Yes | Yes | \(n^k\) |
| Yes | No | \(n(n-1)\cdots(n-k+1)=\dfrac{n!}{(n-k)!}\) |
| No | No | \(\binom nk=\dfrac{n!}{k!(n-k)!}\) |
| No | Yes | \(\binom{n+k-1}{k}\) |

The formulas above assume n distinct choices, n is positive, and k is a non-negative integer. The case without repetition requires `k≤n`; if `k>n`, there are no ways to choose.

## 2. Ordered and with repetition: product rule

When each position can take any of n choices and changing positions produces a different outcome, we have:

\[
\boxed{n^k}
\]

ways to form a sequence of length k.

The reason is the product rule:

- The first position has n ways to choose.
- The second position still has n ways because reusing choices is allowed.
- Each subsequent position also has n ways.
- There are k positions, so the number of sequences is the product of k factors of n.

\[
\underbrace{n\cdot n\cdots n}_{k\text{ factors}}=n^k.
\]

### Example: four-digit PIN code

A PIN consists of four positions, each being a digit from 0 to 9. If digits can repeat and a code starting with 0 is still valid, each position has 10 choices:

\[
10^4=10\,000.
\]

There are 10,000 different PIN codes. The code `0042` is counted as a valid code because it is a four-digit string, not an integer written in standard form.

### Example: bit strings of length k

Each position in a bit string takes 0 or 1. There are two choices for each position and bits can repeat:

\[
2^k
\]

bit strings of length k. With `k=8`, there are `2⁸=256` different strings.

### General model

If the positions have different numbers of choices, the product rule still applies but it is not necessarily a power:

\[
N=n_1n_2\cdots n_k.
\]

For example, a code consisting of two uppercase letters (26 choices per position) followed by three digits (10 choices per position) has:

\[
26^2\cdot10^3
\]

ways to create, if all characters are allowed to repeat.

## 3. Ordered and without repetition: k-permutations

When order is meaningful but a choice can be used at most once, the number of ways to form a sequence of k elements from n distinct elements is:

\[
\boxed{A_n^k=n(n-1)(n-2)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.}
\]

This is commonly called the **k-permutation of n** or the number of ordered selections without repetition.

In the first position there are n choices. After using one element, the second position has `n−1` choices left. The third position has `n−2` choices left, continuing like this until the k-th position has `n−k+1` choices left. Applying the product rule yields the formula.

### Example: ranking three people in a competition

There are 8 contestants and we need to determine the first, second, and third place winners. Each person receives only one position and different positions are meaningful:

\[
A_8^3=8\cdot7\cdot6=336.
\]

There are 336 ranking outcomes. The outcome An first, Binh second, Chi third is different from Binh first, An second, Chi third.

### Example: codes with distinct digits

A code consists of 4 digits, taken from the 10 digits 0–9, without repetition allowed and allowing the first digit to be 0. The number of codes is:

\[
A_{10}^4=10\cdot9\cdot8\cdot7=5040.
\]

If the problem requires the code to be a four-digit number in the integer sense, the first digit cannot be 0. Then the first position has 9 choices (1–9), and the next three positions have 9, 8, and 7 choices respectively:

\[
9\cdot9\cdot8\cdot7=4536.
\]

The two results differ because the condition on the first digit differs.

### Case where k is greater than n

If `k>n` and repetition is not allowed, it is impossible to form a sequence of k positions from n distinct choices:

\[
A_n^k=0\quad\text{when }k>n.
\]

The product `n(n−1)...` must not be continued through negative factors; the k-permutation formula in factorial form applies directly when `0≤k≤n`.

## 4. Unordered and without repetition: combinations

When we only care about which elements are in the group, while the listing order does not matter, and each element can only be chosen once, we use **k-combinations of n**:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

We can derive the formula from k-permutations. There are `A_n^k` ordered sequences. However, each group of k distinct elements has exactly `k!` arrangements. Because order does not create a new group, we divide by `k!`:

\[
\binom nk=\frac{A_n^k}{k!}
=\frac{n!}{k!(n-k)!}.
\]

### Example: choosing a three-person team

From 8 people, choose 3 people for a team, without assigning roles. A group consisting of An, Binh, and Chi is just one team regardless of the order the list is written:

\[
\binom83=\frac{8!}{3!5!}=56.
\]

There are 56 different teams.

### Example: choosing elective courses

A student chooses 2 courses out of 6 elective courses, without considering registration order and unable to choose the same course twice:

\[
\binom62=15.
\]

### Symmetry property

Choosing k elements to include in a group is equivalent to choosing `n−k` elements to exclude. Therefore:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

This property is useful when k is close to n: sometimes computing `C(n,n−k)` is shorter than computing `C(n,k)` directly.

## 5. Unordered and with repetition: combinations with repetition

Suppose there are n distinct types of choices and k elements need to be taken, allowing the same type to be taken multiple times without caring about order. We are choosing a **multiset** of size k from n types.

The number of ways is:

\[
\boxed{\binom{n+k-1}{k}
=\binom{n+k-1}{n-1}.}
\]

This is **combinations with repetition**.

### Deriving the formula using the stars-and-bars method

Let `xᵢ` be the number of times type i is chosen. We need to count the number of non-negative integer solutions of:

\[
x_1+x_2+\cdots+x_n=k,
\qquad x_i\ge0.
\]

Each solution describes exactly one unordered selection: `x₁` elements of type 1, `x₂` elements of type 2, etc.

We represent the k chosen elements by k stars `*`. Use `n−1` bars `|` to divide the row of stars into n groups:

- The number of stars before the first bar is `x₁`.
- The number of stars between the first and second bar is `x₂`.
- Continue up to the n-th group.
- Two bars standing next to each other represent a type chosen 0 times; a bar at the beginning or end also allows an empty group.

Example with `n=3`, `k=4`:

```text
**|*|*
```

represents `(x₁,x₂,x₃)=(2,1,1)`. The string:

```text
|****|
```

represents `(0,4,0)`.

Each selection corresponds to a string of k stars and `n−1` bars. The total number of symbols is `n+k−1`. Choose k positions to place stars (the remaining positions are bars), so the number of ways is:

\[
\binom{n+k-1}{k}.
\]

### Example: choosing cakes with three flavors

A shop has 5 ice cream flavors. A customer chooses 3 scoops, allowed to choose the same flavor multiple times and without distinguishing the order of the scoops. We have `n=5`, `k=3`:

\[
\binom{5+3-1}{3}=\binom73=35.
\]

There are 35 ways to choose. For example, three scoops of vanilla is one choice; two scoops of vanilla and one scoop of strawberry is another choice, regardless of the order of taking the ice cream.

### When each type has a limit on the number of selections

The combinations-with-repetition formula assumes each type can be chosen without limit, except that the total number of elements is k. If type i can be chosen at most `mᵢ` times, we need to count solutions:

\[
0\le x_i\le m_i,\qquad \sum_{i=1}^{n}x_i=k.
\]

This is a different problem; `C(n+k−1,k)` cannot be applied directly if per-type limits can be violated.

## 6. Comparing the four models through the same situation

There are 4 distinct types of toppings and 3 portions need to be taken. The number of ways varies depending on whether order is meaningful and whether repetition is allowed:

| Model | Interpretation | Formula | Result |
|---|---|---:|---:|
| Ordered, with repetition | Three topping positions, types can be reused | `4³` | 64 |
| Ordered, without repetition | Arrange three different types into three positions | `4·3·2` | 24 |
| Unordered, without repetition | Choose three different topping types | `C(4,3)` | 4 |
| Unordered, with repetition | Choose three portions from four types, allowing duplicate types | `C(6,3)` | 20 |

This example shows that changing just one condition in a problem statement can significantly change the number of outcomes. When modeling, state clearly whether “a choice” is a type, a specific object, or a position in a sequence.

## 7. The case k equals 0 and boundary conventions

If 0 elements need to be chosen, there is only one way: choosing nothing. Therefore:

\[
\binom n0=1,\qquad n^0=1\quad(n>0).
\]

For k-permutations:

\[
A_n^0=\frac{n!}{n!}=1.
\]

For combinations with repetition and positive n:

\[
\binom{n+0-1}{0}=1.
\]

This result matches having one empty sequence or one empty group.

If `n=0` and `k>0`, there are no choices to take so the number of ways is 0. The combinations-with-repetition formulas above are stated for `n≥1`; the case with no types of choices needs to be handled separately.

## 8. Ordered counting with repetition when occurrence counts are bounded

Some problems still consider order but do not allow a choice to appear more than a fixed number of times. Then the formula `n^k` is no longer suitable if the limit can be exceeded.

For example, strings of length 4 over the alphabet `{A,B,C}` with the condition that each character appears at most twice. We can count by classifying by occurrence counts or using multinomial coefficients. If the occurrence counts of A, B, C are `a,b,c` respectively with:

\[
a+b+c=4,
\]

then the number of strings corresponding to that tuple of occurrence counts is:

\[
\frac{4!}{a!b!c!}.
\]

Only sum the tuples `(a,b,c)` satisfying `0≤a,b,c≤2`. The valid distribution patterns are of the form `(2,2,0)` and `(2,1,1)`, including permutations of each tuple:

- There are 3 ways to choose the character that does not appear in the pattern `(2,2,0)`; each pattern creates `4!/(2!2!)=6` strings.
- There are 3 ways to choose the character that appears twice in the pattern `(2,1,1)`; each pattern creates `4!/(2!1!1!)=12` strings.

The total number of strings is:

\[
3\cdot6+3\cdot12=54.
\]

This is an application of multinomial coefficients; the repetition count for each type must be explicitly determined rather than using an unrestricted selection formula.

## 9. Applications in computer science

### Code and password spaces

A password of k characters, each position chosen from an alphabet of n characters, with repetition allowed has `nᵏ` possibilities. If repetition is not allowed, the number of possibilities is `Aₙᵏ` when `k≤n`.

For example, a 6-character password using 26 lowercase letters with repetition allowed has:

\[
26^6
\]

possibilities. If the policy forbids repetition, the number of possibilities drops to:

\[
A_{26}^{6}=26\cdot25\cdot24\cdot23\cdot22\cdot21.
\]

When evaluating the search space, one must distinguish ordered strings from unordered sets of characters. A password is a string, so character order is meaningful.

### Selecting a test suite

If k different test cases need to be selected from n specified cases without caring about execution order, the number of test suites is `C(n,k)`. If each run selects one case, rerunning is allowed, and execution order is recorded, the number of run sequences of length k is `nᵏ`.

The two numbers answer two different questions: the number of selected test sets and the number of test execution schedules.

### Resource allocation configurations

Allocating k identical units to n machines, without limiting the number of units per machine, is equivalent to finding non-negative integer solutions:

\[
x_1+\cdots+x_n=k.
\]

The number of ways to allocate is `C(n+k−1,k)`. If the machines are considered distinct and the order of allocating each unit is meaningful, the model will differ; one must determine whether the resource units are distinct or not.

### Counting configurations in brute-force algorithms

A brute-force algorithm may iterate over all strings of length k over n values, generate all k-permutations, or generate all subsets of size k. The number of states to examine may be `nᵏ`, `Aₙᵏ`, or `C(n,k)` respectively. Identifying the right model helps estimate the search space size before implementation.

## 10. How to choose a formula in a problem

Describe the outcome to be counted before calculating:

1. **Identify the distinct choices:** how many types or elements can be chosen? Call that number n.
2. **Identify the number of selections:** how many positions need to be created, elements taken, or what group size chosen? Call that number k.
3. **Consider order:** does swapping two elements create a different outcome?
4. **Consider repetition:** can an already used choice be reused?
5. **Check additional constraints:** are there conditions on the first position, occurrence counts, stock quantities, or any forbidden element types?
6. **Choose the formula:** use the four-case table to determine the basic model.
7. **Check boundaries:** examine `k=0`, `k>n` when without repetition, and special cases of the problem.
8. **Check with small examples:** list directly when n and k are small to confirm the formula does not overcount or miss cases.

| Clues in the problem | Common model |
|---|---|
| Code, string, position, rank | Ordered |
| Group, team, subset, committee | Unordered |
| Can be reused, can choose the same type multiple times | With repetition |
| Each person/object chosen once, distinct elements | Without repetition |
| Dividing identical objects into distinct groups | Unordered by unit, often using stars-and-bars |

Keywords are only hints. One must read the meaning of the outcome: are two listings in different orders considered two different outcomes?

## 11. Common mistakes

- **Confusing order with repetition:** these are two independent conditions, creating four different cases.
- **Using `nᵏ` for selections without repetition:** this formula allows each position to have n choices again.
- **Using k-permutations when only choosing a group:** if order does not matter, each group has been counted `k!` times.
- **Using combinations `C(n,k)` when repetition is allowed:** this formula requires distinct elements.
- **Using combinations with repetition when order matters:** stars-and-bars counts the quantity of each type, not the arrangement order.
- **Forgetting the condition `k≤n` without repetition:** if k is greater than n, the number of ways is 0.
- **Forbidding leading 0 without reason:** a PIN code can start with 0; a k-digit number cannot.
- **Dividing by `k!` twice:** k-permutations already count order; only divide by `k!` when converting to an unordered group of k distinct elements.
- **Using the combinations-with-repetition formula for limited inventory:** if each type has a maximum quantity, additional constraints are needed.
- **Not distinguishing types and objects:** two objects of the same type but being two separate physical objects may be considered distinct in another problem.
- **Not checking small cases:** listing outcomes when n=2 or 3 often helps spot an incorrect formula.

## 12. Self-check exercises

**Exercise 1 – Ordered, with repetition.** There are 5 different symbols. How many strings of length 4 can be formed if each symbol can be reused arbitrarily? Explain the role of the product rule.

**Exercise 2 – Ordered, without repetition.** From 9 people, choose the first, second, and third place winners. How many ranking outcomes are there? What changes if the three people are only chosen to form a team?

**Exercise 3 – Unordered, without repetition.** A class has 12 students; choose 4 people for a project group without assigning roles. Calculate the number of groups.

**Exercise 4 – Unordered, with repetition.** A shop has 6 types of pastries. A customer buys 5 pieces, allowed to buy multiple pieces of the same type and regardless of order. How many ways are there to buy if supply is unlimited?

**Exercise 5 – Numeric codes.** A code has 5 digits taken from 0 to 9, allowing repetition. Calculate the number of codes if the first digit is allowed to be 0, then recalculate if the code must represent an exact 5-digit number.

**Exercise 6 – Stars-and-bars.** Use the stars-and-bars method to count the number of non-negative integer solutions of `x₁+x₂+x₃+x₄=7`. Explain why there are 3 bars and 7 stars.

**Exercise 7 – Choosing formulas.** For each of the following situations, determine whether it is ordered or not, with repetition or without repetition, and then write the formula: (a) create a 3-character string from 8 characters; (b) choose 3 people from 8 people; (c) seat 3 people in 3 chairs; (d) choose 3 candies from 8 types, able to take the same type multiple times.

**Exercise 8 – Checking conditions.** There are 4 distinct choices and a sequence of 6 elements without repetition needs to be formed. How many ways are there? Explain why the k-permutation formula with a product of decreasing factors cannot be applied.

**Comprehensive exercise:** A system needs to create a code consisting of 3 letters from 5 letters and 2 digits from 10 digits. Calculate the number of codes if all positions allow repetition; recalculate if no character repeats anywhere in the entire code; then calculate the number of ways to choose a set of 3 distinct letters from 5 letters and a set of 2 distinct digits from 10 digits when order within each set is not considered. State clearly why the three models use three different counting expressions.

Whether selection is with or without repetition determines the number of remaining choices at each step; whether order is meaningful determines whether we keep the arrangements or divide by the corresponding number of permutations. Identify these two conditions first, check additional limits, and only then apply the counting formula.
