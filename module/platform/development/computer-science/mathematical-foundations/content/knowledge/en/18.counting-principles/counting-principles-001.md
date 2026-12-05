# Defining the counted objects and validity constraints

In **Computer Science Mathematical Foundations**, counting principles help answer questions such as how many passwords satisfy a rule, how many ways there are to assign tasks, how many inputs have a given structure, or how many states a program can reach. Before applying the sum rule, the product rule, or combinations, we must determine precisely **which objects are counted** and **which conditions make an object valid**.

A counting problem usually starts from an initial set of possibilities, then eliminates the possibilities that do not meet the requirements. If the description of the object is ambiguous, we may miscount order, double-count an outcome, or miss cases. This lesson builds a way to model objects using sets, validity predicates, and appropriate representations; it then applies them to identifiers, passwords, strings, selections, and assignments in computer science problems.

## 1. What are we counting? Define the object before calculating

The first question is not “which formula should we use?” but “what kind of object is each counted outcome?”.

For example, the phrase “choose three people from a group” can describe at least two different problems:

- Choose a group of three people, regardless of order.
- Choose three people for three different roles, such as team leader, secretary, and tester.

If the chosen group is Lan, Minh, and An, then writing them in the order Lan–Minh–An or An–Lan–Minh is still the same group in the first case. In the second case, however, different people holding each role form different outcomes.

Therefore, we need to determine:

1. What components does one complete outcome consist of?
2. Does the order of the components matter?
3. Are the components allowed to repeat?
4. Can two different representations refer to the same outcome?
5. Which conditions must be satisfied?

Only after answering these questions can we choose a counting model.

## 2. Modeling with a universe of candidates and a validity predicate

Suppose \(U\) is a finite set containing all objects that can be considered before applying the conditions. We call \(U\) the **universe of candidates**.

A predicate \(P(x)\) describes the condition that object \(x\) must satisfy. The predicate takes the value true or false. The set of valid objects is:

\[
V=\{x\in U\mid P(x)\text{ is true}\}.
\]

The counting problem seeks:

\[
\boxed{|V|}.
\]

This notation clearly separates three parts:

- \(U\): the scope of possibilities under consideration.
- \(P\): the rule deciding whether a possibility is valid or not.
- \(V\): the subset consisting of the possibilities that are actually counted.

### Example: four-digit PIN

Suppose a PIN has exactly four positions, where each position is a digit from 0 to 9. Digits may repeat and the digit 0 is allowed at the beginning.

We model each code as an ordered tuple:

\[
x=(d_1,d_2,d_3,d_4),
\qquad d_i\in\{0,1,\ldots,9\}.
\]

The universe consists of all four-digit tuples. The validity conditions are:

- There are exactly four positions.
- Each position is a digit from 0 to 9.
- There is no condition forbidding repeated digits.
- The first position is allowed to be 0.

There are 10 independent choices for each position, so the number of PINs is:

\[
|V|=10\cdot10\cdot10\cdot10
=\boxed{10^4=10000}.
\]

If the problem changes to “four-digit natural number”, the condition on the first position changes: \(d_1\ne0\). Then there are 9 choices for the first position and 10 choices for each remaining position:

\[
9\cdot10^3=9000.
\]

The two problems use the same digits but have different sets of valid objects. Distinguishing between a PIN and a four-digit natural number helps avoid mistakenly excluding codes starting with 0.

## 3. Distinguishing objects from representations

An outcome can be written in many ways. When counting, we need to know whether we are counting representations or actual objects.

For example, the set \(\{A,B,C\}\) can be listed as:

\[
\{A,B,C\},\quad \{B,C,A\},\quad \{C,A,B\}.
\]

These are three ways of writing the same set, not three different sets. If the problem counts subsets, the listing order does not create a new object.

Conversely, the string `ABC` and the string `BAC` are two different strings because character position is part of the object.

A useful way to model:

| Object type | Common representation | Does order matter? |
|---|---|---|
| PIN, character string | Ordered tuple or string | Yes |
| Daily assignment schedule | Function from days to people | Yes, by day |
| Group of people | Set | No |
| Task list | Sequence or list | Yes |
| Choose \(k\) elements | Subset of size \(k\) | No |
| Assign \(k\) roles | Ordered tuple by role | Yes |

If an object has multiple representations, an equivalence relation can be used to group the representations that describe the same outcome. In that case, we must count the equivalence classes or choose a canonical representation, rather than counting all ways of writing them.

## 4. Validity conditions need to be written clearly

A validity condition often consists of multiple constraints. They can be combined using logical operations.

For example, a username can be valid when it simultaneously satisfies:

\[
P(x)=P_1(x)\land P_2(x)\land P_3(x),
\]

where:

- \(P_1(x)\): the length is within the allowed range.
- \(P_2(x)\): contains only characters from the accepted alphabet.
- \(P_3(x)\): the first character is not an underscore.

Using the conjunction \(\land\) means every component condition must be true.

If the problem allows one of several types of objects, we can use the disjunction \(\lor\). For example, a file is accepted if it is a PNG or JPEG image file:

\[
P(x)=P_{\mathrm{PNG}}(x)\lor P_{\mathrm{JPEG}}(x).
\]

When counting by cases, we need to check whether two cases overlap. If an object can satisfy both branches simultaneously, adding the counts of the two branches will count that object twice.

### Local conditions and global conditions

- **Local conditions** check each component individually, such as requiring each character to be a digit.
- **Global conditions** check relationships among multiple components, such as no two consecutive characters being identical or the sum of digits being even.

For example, the condition “each digit is in 0–9” is local. The condition “the digits are pairwise distinct” is global because positions must be compared with one another.

We should not assume choices are independent if a global condition makes the number of choices at a later step depend on earlier steps.

## 5. Choosing an appropriate representation: string, tuple, set, or function

The mathematical representation determines how to count.

### String or ordered tuple

Used when position carries meaning. For example, a six-character password is:

\[
x=(c_1,c_2,c_3,c_4,c_5,c_6).
\]

Swapping \(c_1\) and \(c_2\) usually creates a different password.

### Set

Used when we only care which elements are chosen, not the order. For example, choosing three courses from a list of ten courses is modeled as a subset of three elements.

### Function

Used when each element of a domain is assigned exactly one value. For example, a duty schedule assigns each day of the week to an employee:

\[
f:\{\text{Monday},\ldots,\text{Sunday}\}
\rightarrow
\{\text{An},\text{Binh},\text{Chi}\}.
\]

Two schedules are different if there is at least one day assigned to a different person.

### Relation or graph

Used when the object is a structure consisting of linked pairs. For example, a connection network between servers can be represented by a set of vertices and a set of edges. We need to determine whether edges are directed or undirected, and whether self-loops or parallel edges are allowed.

Choosing the right representation helps us know precisely what makes two outcomes different.

## 6. Product rule: counting objects constructed through multiple steps

If an object is formed from multiple consecutive choices, we can use the **multiplication principle**.

If the first step has \(m_1\) ways, and for each outcome of that step the second step has exactly \(m_2\) ways, then there are:

\[
m_1m_2
\]

ways to combine the two steps.

In general, if the steps have \(m_1,m_2,\ldots,m_k\) independent choices respectively in the sense that the number of choices at each step does not depend on previous outcomes, the number of complete objects is:

\[
\boxed{m_1m_2\cdots m_k}.
\]

### Example: code consisting of two letters and three digits

Suppose the code has the form:

- Two uppercase letters from A to Z.
- Three digits from 0 to 9.
- Characters are allowed to repeat.

Each code is an ordered tuple of five positions. The numbers of choices are 26, 26, 10, 10, 10 respectively:

\[
26^2\cdot10^3.
\]

If the two letters must be different, the number of choices for the second letter becomes 25:

\[
26\cdot25\cdot10^3.
\]

The “different” condition makes the number of choices of the second step depend on the character chosen in the first step. We still use the product rule, but we must count the number of choices at each step accurately.

## 7. Sum rule: dividing into disjoint cases

If a valid object belongs to exactly one of mutually disjoint cases, the total number of objects equals the sum of the counts of each case.

For pairwise disjoint sets \(V_1,\ldots,V_k\):

\[
|V_1\cup\cdots\cup V_k|
=|V_1|+\cdots+|V_k|.
\]

The “disjoint” condition is very important. If an object belongs to multiple cases, adding directly will double-count.

### Example: code with a letter or digit prefix

Suppose a code has exactly three characters. The first character must be an uppercase letter or a digit; the next two characters are digits. Positions are allowed to repeat.

The two cases for the first character are disjoint:

- First character is a letter: \(26\cdot10^2\) codes.
- First character is a digit: \(10\cdot10^2\) codes.

Total number of codes:

\[
26\cdot10^2+10\cdot10^2
=(26+10)10^2=3600.
\]

Here, the first character cannot simultaneously be a letter and a digit, so the two cases are disjoint.

## 8. The “at least one” condition: complement counting

A condition like “has at least one character A” is sometimes difficult to count directly because we have to consider many positions where A can appear. We can count all objects and subtract those that do not satisfy it.

If \(U\) is the set of all candidates and \(B\) is the set of objects violating the condition, then:

\[
|V|=|U|-|B|.
\]

### Example: string of length five with at least one letter A

The alphabet consists of three letters:

\[
\Sigma=\{A,B,C\}.
\]

Each position is chosen independently, so there are:

\[
|U|=3^5
\]

strings of length five.

Strings without the letter A only use B or C, so there are:

\[
|B|=2^5.
\]

Thus the number of strings with at least one letter A is:

\[
\boxed{3^5-2^5=211}.
\]

Complement counting avoids having to split into cases “A at position 1”, “A at position 2”, ... which can overlap.

## 9. Conditions with multiple required types: inclusion–exclusion principle

When an object must contain at least one element from each group, we often need to handle the intersection of the violating sets.

For example, a six-character password where each character belongs to one of three disjoint groups:

- 26 uppercase letters.
- 26 lowercase letters.
- 10 digits.

Character repetition is allowed. The password is required to have at least one uppercase letter and at least one digit.

Total number of candidate strings:

\[
|U|=62^6.
\]

Let:

- \(A\): passwords with no uppercase letters.
- \(D\): passwords with no digits.

Passwords with no uppercase letters use only lowercase letters and digits:

\[
|A|=36^6.
\]

Passwords with no digits use only uppercase letters and lowercase letters:

\[
|D|=52^6.
\]

Passwords with neither uppercase letters nor digits use only lowercase letters:

\[
|A\cap D|=26^6.
\]

Using the inclusion–exclusion principle:

\[
|A\cup D|=|A|+|D|-|A\cap D|.
\]

The number of passwords meeting the requirement is the complement of \(A\cup D\):

\[
\boxed{62^6-36^6-52^6+26^6}.
\]

The term \(+26^6\) is added back because passwords with only lowercase letters were subtracted twice when subtracting both \(A\) and \(D\).

## 10. Ordered and unordered counting

This is one of the points that need to be determined earliest.

### Ordered selection

If choosing \(k\) distinct elements from \(n\) elements and position matters, the number of ways is:

\[
P(n,k)=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

For example, choosing a team leader, secretary, and tester from 10 people, with each person holding only one role:

\[
10\cdot9\cdot8=720.
\]

### Unordered selection

If only choosing a group of \(k\) elements and order does not matter, the number of ways is:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

For example, choosing a group of three people from 10 people:

\[
\binom{10}{3}=120.
\]

A group of three people has \(3!\) ways to be arranged, but all of them are the same group. Therefore:

\[
\frac{10\cdot9\cdot8}{3!}=120.
\]

Before using permutations or combinations, ask yourself: if we swap the order of two elements, is the result considered new?

## 11. No-repetition and with-repetition conditions

The repetition condition directly affects the number of choices at each step.

### Repetition allowed

Forming a string of length \(k\) from an alphabet of \(m\) characters, with each position chosen independently:

\[
m^k.
\]

For example, a four-digit PIN allowing repetition has \(10^4\) possibilities.

### Repetition not allowed

If the characters must be pairwise distinct:

\[
m(m-1)\cdots(m-k+1).
\]

For example, a code consisting of three distinct digits from 0 to 9, allowing the first digit to be 0:

\[
10\cdot9\cdot8=720.
\]

If the code must be a three-digit natural number with distinct digits, the first digit cannot be 0:

\[
9\cdot9\cdot8=648.
\]

The first number of choices is 9; then there are 9 digits left to choose from for the second position because the first digit used a non-zero digit; the third position has 8 choices left.

## 12. Counting by chosen positions: binary string example

A binary string of length \(n\) is a sequence of \(n\) positions, where each position is 0 or 1. The total number of strings is:

\[
2^n.
\]

If we need strings with exactly \(r\) bits equal to 1, we only need to choose \(r\) positions to place bit 1. The remaining positions are forced to be 0. Therefore:

\[
\boxed{\binom nr}.
\]

### Example: eight-bit string with exactly three 1 bits

Choose three of the eight positions to place bit 1:

\[
\binom83=\frac{8!}{3!5!}=56.
\]

Each selection of positions uniquely determines one string, so there is no double-counting.

### Applications

This way of counting appears in:

- The number of bitmasks with exactly \(r\) bits turned on.
- The number of subsets of size \(r\).
- The number of ways to choose marked positions in an array.
- The number of binary states with exactly \(r\) active components.

## 13. Checking double-counting with a bijection

One way to prove two finite sets have the same number of elements is to construct a **bijection** between them. A bijection is a function that is both injective and surjective: each object in one set corresponds to exactly one object in the other set and vice versa.

In counting problems, a bijection helps confirm that a representation procedure neither misses nor double-counts objects.

### Example: subsets and binary strings

Given a set \(S=\{s_1,s_2,\ldots,s_n\}\). Each subset \(T\subseteq S\) corresponds to a binary string of length \(n\):

- The \(i\)-th bit is 1 if \(s_i\in T\).
- The \(i\)-th bit is 0 if \(s_i\notin T\).

Each subset produces exactly one binary string and each binary string determines exactly one subset. Since there are \(2^n\) binary strings, the set \(S\) has:

\[
\boxed{2^n}
\]

subsets.

A bijection is also useful when a complex object can be encoded into a more familiar structure whose count is already known.

## 14. Counting by systematic case division

When conditions are complex, divide the set into smaller cases that are easy to count. A good division needs to satisfy two requirements:

- **Exhaustive:** every valid object lies in at least one case.
- **Disjoint:** every valid object lies in exactly one case.

For example, positive three-digit integers with an even sum of digits can be divided by whether the units digit is even or odd, and then considering the parity condition on the sum of the remaining two digits. The cases must be defined so that no number is counted in both branches.

If the cases are not disjoint, we must use inclusion–exclusion or adjust the division.

### Choice tree

For objects constructed step by step, a choice tree helps list the branches:

```mermaid
flowchart TD
    A["Bắt đầu tạo đối tượng"] --> B["Chọn loại ký tự đầu"]
    B --> C["Chọn thành phần tiếp theo"]
    B --> D["Nhánh khác"]
    C --> E["Kiểm tra điều kiện"]
    D --> F["Kiểm tra điều kiện"]
    E --> G["Giữ nếu hợp lệ"]
    E --> H["Loại nếu không hợp lệ"]
    F --> I["Giữ nếu hợp lệ"]
    F --> J["Loại nếu không hợp lệ"]
```

Each leaf represents a complete outcome or a group of outcomes. The tree helps reveal missing branches, duplicate branches, and conditions to check at each step.

## 15. Using indicator functions to count conditions

For a condition \(P(x)\), define the indicator function:

\[
\mathbf{1}_{P(x)}=
\begin{cases}
1,&P(x)\text{ is true},\\
0,&P(x)\text{ is false}.
\end{cases}
\]

Then the number of objects satisfying the condition can be written:

\[
\boxed{|V|=\sum_{x\in U}\mathbf{1}_{P(x)}}.
\]

Each valid candidate contributes 1 to the sum; each invalid candidate contributes 0.

If two conditions \(P\) and \(Q\) are both required to be true, we have:

\[
|V|=\sum_{x\in U}\mathbf{1}_{P(x)}\mathbf{1}_{Q(x)}.
\]

The product equals 1 only when both conditions are true.

This notation is very useful in discrete probability, algorithm analysis, and proving counting formulas. It also makes clear that counting is summing the contribution of each candidate, not counting how many times a candidate is described.

## 16. Modeling validity conditions in programs

A counting program usually has two separate parts:

1. Generate or describe the candidate domain.
2. Check the condition to decide whether to count a candidate or not.

For example, counting binary strings of length 8 with exactly three 1 bits:

```python
from itertools import product

def is_valid(bits):
    return len(bits) == 8 and sum(bits) == 3

count = 0

for bits in product((0, 1), repeat=8):
    if is_valid(bits):
        count += 1

print(count)  # 56
```

Direct enumeration is easy to understand and suitable for verifying small examples. It generates \(2^8\) strings and checks each string. For large \(n\), iterating over all \(2^n\) candidates can be too expensive; the combination formula \(\binom n3\) computes the result directly.

This example shows that we need to distinguish:

- The number of objects in the universe.
- The number of objects passing the checker.
- The algorithmic cost to generate and check the objects.

A correct counting algorithm that enumerates too many candidates may still be unsuitable in terms of performance.

## 17. Procedure for solving a counting problem

The following procedure can be used before applying a formula:

1. **State the object:** write clearly what components an outcome consists of.
2. **Determine the universe:** list all possible candidates before filtering by conditions.
3. **Write the validity conditions:** turn each requirement into a clear condition; distinguish local and global conditions.
4. **Determine order:** does swapping components create a new outcome?
5. **Determine repetition possibility:** can an element appear multiple times?
6. **Choose a strategy:** use the product rule, sum rule, complement, inclusion–exclusion, permutations, combinations, or a bijection.
7. **Check for double-counting and omissions:** confirm that the cases are exhaustive and disjoint, or have corrected for their intersection.
8. **Check with small examples:** manually list a small domain or write an enumeration program to compare.
9. **State clearly what is being counted:** explain which valid object each unit in the answer corresponds to.

## 18. Common mistakes

| Mistake | How to fix |
|---|---|
| Not defining the object before counting | Write clearly what components an outcome consists of. |
| Confusing a PIN with a number whose leading digit is nonzero | Read the first-position condition carefully and allow 0 if the problem permits it. |
| Counting permutations when order does not matter | Use sets or combinations for unordered groups. |
| Using combinations when roles differ | Use ordered tuples or permutations if positions/roles create different outcomes. |
| Assuming choices are independent | Check whether the number of choices at a later step depends on earlier steps. |
| Adding overlapping cases | Re-divide into disjoint cases or use inclusion–exclusion. |
| Counting an “at least one” condition directly and missing intersections | Consider complement counting. |
| Counting representations instead of objects | Determine whether two representations correspond to the same outcome. |
| Ignoring global conditions | Check relationships among components, such as distinctness or sum parity. |
| Believing a small enumeration program proves a general formula | Use enumeration to test examples; use mathematical reasoning to prove the formula. |

## 19. Self-check

**Question 1.** A four-digit PIN allows repetition and allows 0 at the beginning. How many codes are there?

**Hint:** Each position has 10 choices, so there are \(10^4\) codes.

**Question 2.** How many four-digit natural numbers are there?

**Hint:** The first digit has 9 choices; each of the remaining three digits has 10 choices. The result is \(9\cdot10^3\).

**Question 3.** Choose three people from eight people to form a group with no specific roles. How many ways are there?

**Hint:** Order does not matter, so use \(\binom83=56\).

**Question 4.** Choose a team leader, secretary, and tester from eight people, each holding one role. How many ways are there?

**Hint:** Roles are distinct and people cannot repeat, so there are \(8\cdot7\cdot6=336\) ways.

**Question 5.** How many strings of length six over the alphabet \(\{A,B\}\) contain at least one letter A?

**Hint:** Subtract the string with no A, consisting only of B's, from the total \(2^6\): \(2^6-1=63\).

**Question 6.** Why can we double-count when adding the number of strings with at least one uppercase letter and the number of strings with at least one digit?

**Hint:** A string containing both an uppercase letter and a digit belongs to both sets simultaneously. We must subtract the intersection or use inclusion–exclusion.

**Question 7.** How many subsets does a set with \(n\) elements have?

**Hint:** Each element has two independent decisions: being chosen or not being chosen. There are \(2^n\) subsets.

## 20. Connection to subsequent topics

Every counting formula is based on an object model and a set of validity conditions. The sum rule requires disjoint cases; the product rule is based on constructing objects through steps; combinations and permutations depend on whether order matters; while complement counting and inclusion–exclusion handle conditions that are hard to count directly.

In computer science, correctly identifying the object helps count input spaces, configurations, states, schedules, strings, and data structures. Describe the object first, write clear validity conditions, and only then choose the counting tool. When the model is accurate, the formula is both easy to explain and verifiable by reasoning or a program.