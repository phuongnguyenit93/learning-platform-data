# Product rule and sequential choices

Many counting problems do not require listing every outcome. Instead, we describe how an outcome is formed across multiple steps: choosing an item from a menu, choosing a size, and then choosing a delivery method; or choosing the first character, the next character, and the remaining characters to form a code. Once the number of choices at each step has been determined, we can calculate the total number of outcomes using the **product rule**.

The product rule is a foundational principle of discrete mathematics. It helps count the number of choice sequences, configurations, paths, and possible cases without having to generate a complete list. In computer science, this principle supports analyzing state spaces, the number of input configurations, parameter combinations, and the execution counts of nested loops.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. We will model an outcome as an ordered sequence of decisions, determine the number of remaining options after each step, and choose how to multiply or split into cases when steps depend on one another.

## Learning objectives

After this lesson, learners can:

- State the product rule for a process consisting of multiple choice steps.
- Represent an outcome as an ordered tuple or a path in a choice tree.
- Explain why the number of outcomes equals the product of the number of options at each step when the counting conditions are satisfied.
- Distinguish a fixed number of choices at each step from a number of choices that depends on previous steps.
- Compute the number of sequences when repetition is allowed and when repetition is not allowed.
- Combine the product rule with splitting into disjoint cases.
- Recognize when addition is needed instead of multiplication.
- Apply the product principle to passwords, codes, routes, configurations, and algorithm analysis.

## 1. Modeling a sequential choice process

An outcome can be formed by making several decisions in order. For example, to create an order, a customer sequentially chooses:

1. A type of cake.
2. A size.
3. A type of drink.

Each complete order corresponds to a tuple of choices:

\[
(\text{cake},\text{size},\text{drink})
\]

The order of the components is meaningful because each position describes a different decision. Such an ordered tuple is a natural way to model a sequential choice process.

### 1.1. Choice sets at each step

Suppose:

- Step 1 has choice set \(A_1\).
- Step 2 has choice set \(A_2\).
- Continuing up to step k with choice set \(A_k\).

If all choices across the steps can be combined freely, a complete outcome is an element of the Cartesian product:

\[
A_1\times A_2\times\cdots\times A_k
\]

Each element has the form:

\[
(a_1,a_2,\ldots,a_k),\qquad a_i\in A_i
\]

Denote \(|A_i|\) as the number of elements in the choice set at step i. When the steps can be combined freely, the number of outcomes is:

\[
|A_1\times A_2\times\cdots\times A_k|
=|A_1|\cdot|A_2|\cdots|A_k|
\]

This is the general form of the product rule.

### 1.2. Product rule for two steps

**Product rule:** If a task is performed in two steps, where the first step has m ways to choose and for each way in the first step, the second step has n ways to choose, then the task has:

\[
\boxed{m\cdot n}
\]

ways to complete.

The point to note is that the second step has n choices **for each choice already made in the first step**. The two steps do not necessarily have to be independent in the probabilistic sense; what matters is that the number of ways to complete the remainder has been counted correctly for each prefix.

### 1.3. Product rule for multiple steps

If a process consists of k steps and at step i there are \(m_i\) choices for every valid prefix, then the number of complete outcomes is:

\[
\boxed{m_1m_2\cdots m_k}
\]

For example, if there are 3 ways to choose the first part, 4 ways to choose the middle part, and 2 ways to choose the final part, the number of complete outcomes is:

\[
3\cdot4\cdot2=24
\]

There is no need to list all 24 outcomes.

### 1.4. Why must order be determined?

A sequence of choices usually distinguishes the position of each decision. For example, a code consisting of the two digits 2 and 7 can be 27 or 72. If the two positions have different roles, the two sequences are two different outcomes.

When a problem only cares about a set of choices without caring about order, the ordered-tuple model can overcount. Before multiplying, determine precisely what counts as a distinct outcome.

## 2. Illustration with a choice tree

A choice tree represents decisions layer by layer:

- The root is the initial state.
- Each edge represents a choice at the next step.
- Each path from the root to a leaf represents a complete outcome.

For example, choosing one cake from 2 types A, B and then choosing one drink from 3 types X, Y, Z:

~~~mermaid
flowchart TD
    S["Bắt đầu"] --> A["Bánh A"]
    S --> B["Bánh B"]
    A --> AX["Đồ uống X"]
    A --> AY["Đồ uống Y"]
    A --> AZ["Đồ uống Z"]
    B --> BX["Đồ uống X"]
    B --> BY["Đồ uống Y"]
    B --> BZ["Đồ uống Z"]
~~~

Each branch at the first step has 3 subsequent choices. There are 2 initial branches, each leading to 3 outcomes:

\[
2\cdot3=6
\]

The outcomes are:

\[
(A,X),(A,Y),(A,Z),(B,X),(B,Y),(B,Z)
\]

### 2.1. Counting leaves by branch counts

If each node at the first level has m branches and each node at the next level has n branches, the number of leaves is \(mn\). With k levels, if each node at level i has \(m_i\) branches, the number of leaves is the product of the branch counts:

\[
m_1m_2\cdots m_k
\]

This is the product rule viewed in terms of a tree structure.

### 2.2. When the tree is uneven

Not every choice tree has the same number of branches at every node. If one choice at the first step leads to 2 subsequent options, while another choice leads to 5 options, the total number of outcomes is:

\[
2+5=7
\]

In this case, we add the numbers of leaves of the first branches because those branches are mutually exclusive cases. The product rule is applied inside each branch; the sum rule combines the branches.

As a general example, if the first step has choices \(a_1,\ldots,a_m\), and after choice \(a_i\) there are \(r_i\) ways to complete, then:

\[
N=r_1+r_2+\cdots+r_m
\]

If every branch has the same r ways to complete, the formula simplifies to \(mr\).

## 3. Basic examples of the product rule

### 3.1. Choosing a product set

A store allows customers to choose:

- 3 shirt styles.
- 4 colors.
- 2 print styles.

Suppose every shirt style is available in all 4 colors and 2 print styles. A customized product is determined by the triple (shirt style, color, print style). The number of products that can be created is:

\[
3\cdot4\cdot2=24
\]

The condition “every style has all options available” is important: if one shirt style does not come in a certain color, the product 3 × 4 × 2 cannot be used directly.

### 3.2. Menu selection

A meal consists of one appetizer, one main course, and one dessert. The menu has 5 appetizers, 6 main courses, and 3 desserts. If all combinations are served, the number of different meals is:

\[
5\cdot6\cdot3=90
\]

If some main courses cannot be paired with a specific appetizer, it is necessary to count the valid pairs first or split into cases.

### 3.3. Creating codes made of digits

A code has 4 positions, where each position may be a digit from 0 to 9 and digits may repeat. Each position has 10 choices, so the number of codes is:

\[
10\cdot10\cdot10\cdot10=10^4=10000
\]

A code can start with 0 because it is an identifier, not an integer that needs to be represented in standard decimal form.

If it is required that the first digit cannot be 0, the number of ways for the first position is 9, while the remaining three positions still have 10 choices:

\[
9\cdot10^3=9000
\]

### 3.4. Creating character strings

A string of length k uses an alphabet of q characters. If each position can use any character and repetition is allowed, the number of strings is:

\[
\boxed{q^k}
\]

For example, binary strings of length 8 have:

\[
2^8=256
\]

possibilities. Each position chooses 0 or 1.

### 3.5. Choosing a route through stages

A journey has three consecutive stages:

- The first stage has 2 routes.
- The second stage has 4 routes for each route chosen in the first stage.
- The final stage has 3 routes for each pair of previous routes.

If every combination is valid, the number of journeys is:

\[
2\cdot4\cdot3=24
\]

Each journey is an ordered sequence of three routes. If a later stage depends on the destination of the previous stage and the number of routes changes, we need to consider the remaining number of routes in each branch.

## 4. Choices with and without repetition

An important factor is whether a choice that has already been used is allowed to appear again in a later step.

### 4.1. Repetition allowed

Suppose we form a string of k positions from a set of q symbols. If each symbol can be reused at every position, each step has q choices:

\[
N=\underbrace{q\cdot q\cdots q}_{k\text{ factors}}=q^k
\]

For example, a 6-digit PIN allowing repetition has:

\[
10^6=1000000
\]

possibilities.

### 4.2. Repetition not allowed

If an already chosen symbol cannot be reused, the number of choices decreases after each step. With q distinct symbols and a string of k positions, where \(k\leq q\):

\[
N=q(q-1)(q-2)\cdots(q-k+1)
\]

For example, choosing and ordering 3 distinct digits from 10 digits:

\[
10\cdot9\cdot8=720
\]

At the first position there are 10 choices; after choosing one digit, the second position has 9 left; the third position has 8 left.

### 4.3. Example of a code without repetition and with a nonzero first digit

Create a code of 4 distinct digits where the first digit cannot be 0:

- The first position has 9 choices (1 to 9).
- The second position has 9 choices left, because 0 can be used but the first digit cannot be reused.
- The third position has 8 choices left.
- The fourth position has 7 choices left.

The number of codes is:

\[
9\cdot9\cdot8\cdot7=4536
\]

One should not take \(9\cdot8\cdot7\cdot6\), because the digit 0 can still appear in the three later positions.

### 4.4. The number of choices does not necessarily decrease uniformly

When there are different constraints at each step, the number of choices may vary with the position and the chosen prefix. For example:

- The first position only allows digits 1 to 9.
- The second position can use 0 to 9 but must differ from the first position.
- The third position must be an even digit that has not appeared yet.

We cannot use a fixed number for every position if the choice set changes. Count the exact number of choices at each step, or split according to cases of the chosen prefix.

### 4.5. When k is greater than q

If repetition is not allowed and k positions need to be chosen from q symbols, but \(k>q\), no valid string exists:

\[
N=0
\]

This is a case that should be checked before applying the product formula. A step with no choices left makes it impossible for any prefix leading to that step to form a complete outcome.

## 5. When the number of choices depends on previous decisions

The product rule does not require the steps to be independent. We can multiply by the number of remaining ways to complete for each prefix, as long as the number of branches at each step is counted correctly.

### 5.1. Equal number of branches for every prefix

Suppose the first step has 4 choices. After each choice, the second step always has 3 valid choices; after each pair of choices, the final step always has 2 choices. Then:

\[
N=4\cdot3\cdot2=24
\]

The fact that the specific choice set at a later step changes depending on the previous choice does not break the product rule, provided that the counts are always 3 and then 2.

### 5.2. Different numbers of branches depending on the previous choice

A person chooses a starting point:

- Choosing A has 2 valid next routes.
- Choosing B has 5 valid next routes.
- Choosing C has 3 valid next routes.

Each next route already determines a complete journey. The cases A, B, C are mutually exclusive, so the total number of journeys is:

\[
2+5+3=10
\]

Here, there is no single uniform branch count to multiply by the number of initial choices. We add the numbers of outcomes across the disjoint branches.

### 5.3. Combining addition and multiplication

Suppose a code starts with:

- Letter A or B: there are 2 initial choices, each allowing 3 second characters and 4 third characters.
- Letter C: there is 1 initial choice, allowing 5 second characters and 2 third characters.

The A/B branch has:

\[
2\cdot3\cdot4=24
\]

outcomes. The C branch has:

\[
1\cdot5\cdot2=10
\]

outcomes. Since the first character cannot simultaneously belong to the A/B branch and be C, the two branches are disjoint. The total number of codes is:

\[
24+10=34
\]

The product rule counts the steps inside each branch; the sum rule combines disjoint branches.

### 5.4. General formula by prefix

Let P be the set of valid prefixes after some initial steps. For each prefix p, let \(C(p)\) be the number of ways to complete the remaining steps after p. Then:

\[
\boxed{N=\sum_{p\in P}C(p)}
\]

If every prefix has the same number of completion ways c, we have:

\[
N=|P|\cdot c
\]

This is the general formulation that helps recognize when we can multiply directly and when we must add different counts.

## 6. Why is the product rule true?

We can prove the product rule by partitioning the set of outcomes into disjoint groups.

Suppose the first step has m choices:

\[
a_1,a_2,\ldots,a_m
\]

For each choice \(a_i\), the second step has exactly n ways to complete:

\[
b_{i,1},b_{i,2},\ldots,b_{i,n}
\]

The complete outcomes starting with \(a_i\) form the i-th group. Each group has n outcomes. Two different groups do not intersect because their outcomes have different first choices.

Because there are m disjoint groups, each containing n outcomes, the total number of outcomes is:

\[
\underbrace{n+n+\cdots+n}_{m\text{ groups}}=mn
\]

Thus, the product rule is derived from the sum rule for disjoint sets.

### 6.1. Proof for multiple steps by induction

For one step, the number of outcomes is \(m_1\), which equals the product with one factor.

Suppose that for k steps, the number of choice sequences is:

\[
N_k=m_1m_2\cdots m_k
\]

If for each k-step sequence there are exactly \(m_{k+1}\) ways to choose the next step, each old sequence produces \(m_{k+1}\) new sequences. Therefore:

\[
N_{k+1}=N_km_{k+1}
\]

Substituting the inductive hypothesis:

\[
N_{k+1}=m_1m_2\cdots m_km_{k+1}
\]

Thus the formula holds for k+1 steps. By the principle of induction, the product formula holds for any finite number of steps when the number of branches at each step is determined as assumed.

### 6.2. Conditions so multiplication does not miscount

Before using \(m_1m_2\cdots m_k\), verify that:

- Each complete outcome uniquely determines a sequence of choices in the chosen order.
- Each valid sequence of choices produces exactly one counted outcome.
- The number of choices at the next step is counted for every valid prefix.
- No constraint that changes the number of branches is overlooked.

If an outcome can be formed by multiple different sequences, or a sequence is counted multiple times, the product of the branch counts may not equal the number of outcomes to be counted.

## 7. Applications in computer science

### 7.1. Configuration space

A program has three configuration parameters:

- Run mode has 3 choices.
- Logging level has 4 choices.
- Interface has 2 choices.

If all combinations are valid, the number of configurations is:

\[
3\cdot4\cdot2=24
\]

If all configurations need to be tested, the number 24 is the size of the test space. If one more parameter with 5 choices is added, the number of configurations increases to:

\[
3\cdot4\cdot2\cdot5=120
\]

The number of combinations grows as the product of the choice counts; therefore, configurations with many parameters can quickly create a large test space.

### 7.2. Counting bit strings

A bit string of length n has n positions, each with two choices 0 or 1. Because the positions are chosen combinatorially independently and repetition is allowed:

\[
2\cdot2\cdots2=2^n
\]

For example, there are \(2^{10}=1024\) bit strings of length 10.

If certain positions are fixed exactly, the remaining positions still have two choices. For example, 8-bit strings with the first bit equal to 1 and the last bit equal to 0 have:

\[
1\cdot2^6\cdot1=64
\]

strings.

### 7.3. Input space for testing

Suppose a function takes:

- A state value with 4 possibilities.
- A Boolean flag with 2 possibilities.
- A priority level with 3 possibilities.

The number of discrete input tuples is:

\[
4\cdot2\cdot3=24
\]

If exhaustive testing is desired, it may be necessary to run the function on 24 input tuples. In practice, data may also have large value domains or constraints between fields; in that case, valid tuples must be modeled accurately.

### 7.4. Analyzing nested loops

The product rule also explains the execution count of nested loops. If the outer loop has n values and for each value, the inner loop has m values, the inner body runs:

\[
n\cdot m
\]

times.

For example:

~~~text
for row = 0 to rows - 1:
    for col = 0 to cols - 1:
        visit(row, col)
~~~

If there are R rows and C columns, the function visit is called \(R\cdot C\) times. When R = C = n, the number of calls is \(n^2\).

If the number of inner iterations depends on the value of row, we need to sum the iteration counts for each row instead of taking a fixed product.

### 7.5. Choice combinations in protocols

A packet can be described by its fields:

- Protocol version: 2 values.
- Message type: 5 values.
- Status flags: 4 combinations.

If all field tuples are valid, the number of header configurations is:

\[
2\cdot5\cdot4=40
\]

If a message type only allows certain flags, we must count the valid tuples for each type and then add the cases. We should not multiply the field domain sizes when there are cross-field constraints.

### 7.6. Estimating the number of branches in a workflow

A workflow has 3 consecutive decisions, with 2, 3, and 4 choices respectively. If every branch proceeds to the next step:

\[
2\cdot3\cdot4=24
\]

complete paths. This is the number of cases that may need to be considered when checking all paths in a simple model. If some choices terminate early or there are invalid branches, we need to count the actual number of leaves in the tree.

## 8. Distinguishing the product rule from the sum rule

The two principles are often used together but address two different structures:

- **Product rule:** perform multiple steps sequentially to form one complete outcome.
- **Sum rule:** choose one of mutually exclusive cases to form an outcome.

### 8.1. Choosing one of two types of activities

A person can choose one activity:

- 4 movie screenings; or
- 3 concerts.

If no event belongs to both groups, the number of choices is:

\[
4+3=7
\]

This is the sum rule because the person chooses one activity belonging to the movie group or the concert group.

### 8.2. Choosing a tuple of two components

A person chooses one movie screening out of 4 screenings and one seat out of 5 sections. If every section is available for every screening, the number of (screening, section) pairs is:

\[
4\cdot5=20
\]

This is the product rule because one outcome requires completing both decisions.

### 8.3. Recognition cues

Ask yourself:

- “Choose A **or** choose B” and the two groups are disjoint: usually use addition.
- “Choose A **and then** choose B” to form a complete tuple: usually use multiplication.

The words “and” or “or” in phrasing are only hints. It is necessary to determine the structure of the outcome and the disjointness of the cases before choosing the operation.

### 8.4. When cases are not disjoint

If two groups of cases have an intersection, adding their counts will count the intersection twice. In that case, we need to remove the intersection:

\[
|A\cup B|=|A|+|B|-|A\cap B|
\]

This is the inclusion–exclusion principle for two sets. For multiple groups, we need to extend the formula or partition into disjoint cases before adding.

## 9. Common mistakes

**Multiplying counts without checking constraints.** If not every choice at a later step is valid with the previous choice, a simple product can overcount.

**Assuming the number of choices at a later step is always fixed.** When the number of branches varies with the prefix, we must add the number of completion ways of each branch or group prefixes that have the same number of branches.

**Confusing the product rule with the sum rule.** Multiple steps together forming one outcome usually lead to a product; alternative and disjoint cases usually lead to a sum.

**Counting order when not required.** The codes 27 and 72 are two different strings if position matters. However, if the problem only asks to choose the set {2, 7}, the two orders do not create two different outcomes.

**Forgetting whether repetition is allowed or not.** If repetition is allowed, the number of choices may stay the same across positions. If repetition is not allowed, the number of choices usually decreases after each step.

**Forbidding the digit 0 at all positions.** For codes or strings, 0 can be valid at the first position. Only exclude 0 if the problem requires a decimal integer or has a specific constraint.

**Confusing codes with integers.** Identifiers usually keep leading zeros; integers written in standard form do not have a leading zero.

**Multiplying the number of ways to choose incompatible attributes.** For example, a color is not available for a product style; valid combinations must be examined.

**Counting an outcome multiple times.** If an outcome can be described in multiple ways or belongs to multiple cases, we must define a unique classification rule or exclude the intersection.

**Using a product when a branch can terminate early.** An uneven choice tree requires counting the leaves of each branch and adding them together.

**Overlooking the case with no choices.** If a step has no valid option, that branch contributes 0 outcomes; if all branches are like that, the total number of outcomes is 0.

## 10. Procedure for solving sequential choice problems

When solving a counting problem, perform the following steps:

1. **Define a complete outcome.** State clearly which components make up an outcome and whether order matters.
2. **Break the process into steps.** Each step corresponds to a decision that needs to be completed.
3. **List the constraints.** Determine whether choices can repeat, whether the first position has any restrictions, and whether steps depend on one another.
4. **Count the number of choices for each prefix.** Do not just count the overall number of options; ask how many ways remain after each prior choice.
5. **Choose the operation.** Multiply when every prefix has the same number of completion ways; add when combining disjoint cases whose outcome counts have been computed.
6. **Check for duplicates and omissions.** Every outcome must be counted exactly once.
7. **Calculate and verify the result.** For small problems, draw a tree or list outcomes to cross-check.
8. **State the assumptions.** Clearly state that all combinations are valid, whether repetition is allowed or not, and whether order is distinguished.

## 11. Self-check exercises

### Exercise 1: Three choice steps

An order consists of one main dish from 4 dishes, one side dish from 3 dishes, and one drink from 5 drinks. Every combination is valid. How many different orders are there?

**Answer:**

\[
4\cdot3\cdot5=60
\]

### Exercise 2: Code with repetition allowed

A code consists of 5 digits, where each position can be 0 to 9 and repetition is allowed. How many codes are there?

**Answer:**

\[
10^5=100000
\]

### Exercise 3: Code without repetition

Form a string of 3 distinct digits from 10 digits. The first digit can be 0. How many strings are there?

**Answer:**

\[
10\cdot9\cdot8=720
\]

### Exercise 4: First digit cannot be 0

Form a 3-digit number with distinct digits from the digits 0 to 9. How many numbers are there?

**Answer:** The first digit has 9 choices; the second digit has 9 choices left (can be 0); the third digit has 8 left:

\[
9\cdot9\cdot8=648
\]

### Exercise 5: Bit string with fixed positions

How many bit strings of length 6 start with 1 and end with 0?

**Answer:** Two positions are fixed, and the four middle positions have 2 choices each:

\[
1\cdot2^4\cdot1=16
\]

### Exercise 6: Uneven number of branches

A first choice has three options A, B, C. After A there are 2 ways to complete; after B there are 4 ways; after C there are 3 ways. How many outcomes are there?

**Answer:** The initial branches are disjoint, so:

\[
2+4+3=9
\]

### Exercise 7: Combining addition and multiplication

A code can start with A or B; each first choice has 2 second characters and 3 third characters. Or the code can start with C; this branch has 4 second characters and 2 third characters. The branches are disjoint. How many codes are there?

**Answer:**

\[
(2\cdot2\cdot3)+(1\cdot4\cdot2)=12+8=20
\]

### Exercise 8: Nested loops

A program segment has an outer loop that runs 12 times; for each iteration, the inner loop runs 7 times. How many times is the inner body executed?

**Answer:**

\[
12\cdot7=84
\]

### Exercise 9: Not enough symbols

Form a string of length 5 from 4 distinct symbols, without allowing repetition. How many strings are there?

**Answer:** It is impossible to form a string because 5 positions are needed while there are only 4 distinct symbols and repetition is not allowed. The number of strings is 0.

### Exercise 10: Choosing the operation

A club has 8 sports activities and 5 arts activities. A member only registers for one activity. If the activities in the two groups do not overlap, how many choices are there?

**Answer:** Choose one activity belonging to one group or the other:

\[
8+5=13
\]

## Conclusion

The product rule counts the outcomes of a sequential choice process: if every valid prefix has the same number of completion ways at the next step, the number of outcomes is the product of the number of choices across the steps. A choice tree helps visualize the branches and paths; when the number of branches is uneven, we add the numbers of outcomes of disjoint branches and can use the product rule inside each branch. To apply it accurately, it is necessary to determine the order, repetition condition, constraints between steps, and ensure every outcome is counted exactly once. This principle supports counting codes, bit strings, configurations, test inputs, paths, and the execution counts of nested loops.

