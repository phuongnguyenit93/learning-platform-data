# Finite uniform probability spaces and counting

Many probability problems begin with an experiment that has a listable set of outcomes: tossing coins, rolling dice, drawing cards, selecting a group of people, or generating a code. If all elementary outcomes have the same likelihood of occurring, the probability of an event is computed by counting the number of favorable outcomes and dividing by the total number of outcomes. This model is called the **finite uniform probability model**.

Counting is the core of this calculation. We need to properly identify what an elementary outcome is, ensure that the outcomes considered are equally likely, and then use the addition rule, multiplication rule, permutations, or combinations to count without having to list every case.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. The finite uniform probability model and counting techniques support randomized analysis, testing, sampling, and evaluating configurations in programs.

## 1. Sample spaces and events

A **random experiment** is a process whose specific outcome is not known in advance, even though we can describe the possible outcomes.

The **sample space**, denoted \(\Omega\), is the set of all elementary outcomes that can occur in the model.

Examples:

- Tossing one coin: \(\Omega=\{\text{Heads},\text{Tails}\}\).
- Rolling a six-sided die: \(\Omega=\{1,2,3,4,5,6\}\).
- Tossing two distinct coins: \(\Omega=\{HH,HT,TH,TT\}\), where \(H\) is heads and \(T\) is tails.
- Rolling two distinct dice: outcomes can be modeled by ordered pairs \((i,j)\), where \(i,j\in\{1,2,3,4,5,6\}\).

In this lesson, we consider finite sample spaces, meaning \(\Omega\) has a finite number of elements.

An **event** is a subset \(A\subseteq\Omega\). The event occurs when the outcome of the experiment belongs to the set \(A\).

For example, when rolling a die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

The event "rolling an even number" is:

\[
A=\{2,4,6\}.
\]

The event "rolling a number greater than 4" is:

\[
B=\{5,6\}.
\]

The certain event is \(\Omega\); the impossible event is the empty set \(\varnothing\).

## 2. Equal likelihood is the decisive condition

A finite sample space is **equally likely** (uniform) if every elementary outcome has the same probability:

\[
P(\{\omega\})=\frac{1}{|\Omega|}
\quad\text{for all }\omega\in\Omega.
\]

When this condition holds, we have the formula:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Where:

- \(|\Omega|\) is the total number of elementary outcomes.
- \(|A|\) is the number of elementary outcomes favorable to event \(A\).

For example, with a fair die, the six faces have equal probability of appearing. The event of rolling an even number has three favorable outcomes:

\[
P(A)=\frac{3}{6}=\frac{1}{2}.
\]

### Why is the formula a ratio?

Suppose there are \(N=|\Omega|\) equally likely elementary outcomes. Each outcome has probability \(1/N\). Event \(A\) contains \(M=|A|\) disjoint outcomes, so:

\[
P(A)=\underbrace{\frac{1}{N}+\cdots+\frac{1}{N}}_{M\text{ times}}
=\frac{M}{N}.
\]

Therefore, the formula of the ratio of favorable cases to total cases follows directly from the equally likely assumption.

### Not every listable set of outcomes allows dividing counts

If elementary outcomes have different probabilities, one cannot mechanically apply \(|A|/|\Omega|\). Instead, one must sum the probabilities of each outcome in the event:

\[
P(A)=\sum_{\omega\in A}P(\{\omega\}).
\]

For example, a spinner with regions of different areas may have visible outcomes of red, blue, and yellow, but the three colors are not necessarily equally likely. Counting three colors and choosing one will not automatically yield probability \(1/3\).

## 3. Constructing the sample space correctly

Before counting, one must decide what counts as an elementary outcome. A good model must meet three requirements:

1. **Exhaustive:** every possible outcome is represented.
2. **Non-overlapping:** a single physical outcome is not represented as multiple identical elements in the sample space.
3. **Equally likely:** the elements used in the ratio formula have equal probabilities.

### Keep order when order creates distinct outcomes

When rolling two distinct dice, the outcomes \((2,5)\) and \((5,2)\) are different because the first and second dice produce different outcomes. The sample space consists of:

\[
\Omega=\{(i,j)\mid 1\leq i\leq6,\ 1\leq j\leq6\}.
\]

Therefore:

\[
|\Omega|=6\cdot6=36.
\]

If we only record the sum of the two faces, the sums from 2 to 12 are not equally likely. A sum of 7 has six pairs producing it, whereas a sum of 2 has only one pair. Thus, the probability of a sum cannot be taken as \(1/11\).

### Drop order when only the chosen group matters

If choosing two people from a group without assigning roles, the pair An–Binh is the same as the pair Binh–An. Then an elementary outcome is a set of two people, not an ordered pair.

If choosing two people for two different positions, who holds which position matters; in that case, ordered outcomes must be used.

### Elementary outcomes must reflect the random mechanism

When drawing two cards sequentially from a deck without replacement, one can model outcomes as ordered pairs if interested in the first and second card. If only interested in which two cards are drawn, one can use a set of two cards. Both models can be used if counting is consistent and the elementary outcomes in the corresponding model have equal probabilities.

A sample space does not always have a unique representation. What matters is not changing probabilities when switching from one representation to another.

## 4. Addition rule and multiplication rule

Two basic counting principles help compute the number of outcomes without listing every element.

### Addition rule

If an outcome is formed by one of two mutually exclusive options:

- The first option has \(m\) ways.
- The second option has \(n\) ways.

then the total number of ways is:

\[
m+n.
\]

The mutual exclusivity condition is crucial: an outcome must not be counted in both options.

For example, a single-character code is chosen from 4 letters or 6 digits, and the two symbol groups are disjoint. The number of codes is:

\[
4+6=10.
\]

If the two options overlap, the double-counted part must be removed:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

### Multiplication rule

If an outcome is formed through multiple steps:

- The first step has \(m_1\) choices.
- For each previous choice, the second step has \(m_2\) choices.
- Continuing to step \(k\), there are \(m_k\) choices.

then the number of choice sequences is:

\[
\boxed{m_1m_2\cdots m_k.}
\]

For example, a code consisting of two letters followed by three digits, allowing repetition, has:

\[
26^2\cdot10^3
=676,000
\]

codes.

If letter repetition is not allowed, the numbers of choices for the first two positions are 26 and 25, respectively. If digits also cannot repeat, the three digit positions have 10, 9, and 8 choices. Then the number of codes is:

\[
26\cdot25\cdot10\cdot9\cdot8.
\]

The multiplication rule still applies when the number of choices at a later step depends on previous steps, provided we multiply the correct number of choices for each branch or classify cases appropriately.

## 5. Permutations and k-permutations

When arranging distinct elements, order matters.

### Permutations of n elements

The number of ways to arrange \(n\) distinct elements in a row is:

\[
\boxed{n!=n(n-1)\cdots2\cdot1.}
\]

By convention, \(0!=1\).

For example, arranging 5 different books on a shelf has:

\[
5!=120
\]

ways.

### Selecting and arranging k elements from n elements

If selecting \(k\) distinct elements from \(n\) elements and arranging them into \(k\) positions, the number of ways is:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}},
\qquad 0\leq k\leq n.
\]

This is the number of \(k\)-permutations of \(n\) elements.

For example, from 8 candidates, select a team lead, secretary, and treasurer. Three different roles, and one person cannot hold two roles:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

If merely selecting three people for a group without assigning roles, use combinations in the next section.

## 6. Combinations: choosing without regard to order

If selecting \(k\) distinct elements from \(n\) elements without caring about the selection order, the number of ways is:

\[
\boxed{\binom{n}{k}=\frac{n!}{k!(n-k)!}},
\qquad 0\leq k\leq n.
\]

This is the number of \(k\)-combinations of \(n\) elements.

### Why divide by k!?

If we choose and then arrange \(k\) elements, each group of \(k\) distinct elements has exactly \(k!\) orderings. However, the problem does not distinguish those orderings. Therefore:

\[
\binom{n}{k}=\frac{P(n,k)}{k!}.
\]

For example, selecting 3 people from 8 people to form a team without roles:

\[
\binom{8}{3}
=\frac{8!}{3!\,5!}
=56.
\]

### Symmetry of binomial coefficients

We have:

\[
\boxed{\binom{n}{k}=\binom{n}{n-k}.}
\]

Choosing \(k\) elements to include in the group is equivalent to choosing \(n-k\) elements to leave outside the group. Both views define the exact same partition of the set.

## 7. Choosing with repetition and combinations with repetition

Two questions must be separated:

- Does the order of choices matter?
- Can an element or a type be chosen multiple times?

### Ordered sequences with repetition

If each position has \(n\) independent choices and repetition is allowed, a sequence of length \(k\) has:

\[
\boxed{n^k}
\]

ways.

For example, a 4-digit PIN allowing repeated digits and allowing the first digit to be 0 has:

\[
10^4=10,000
\]

codes.

### Unordered selection with repetition

If choosing \(k\) items from \(n\) types, where multiple items of the same type may be taken and order does not matter, the number of ways is:

\[
\boxed{\binom{n+k-1}{k}.}
\]

This is a combination with repetition. It can be explained by counting non-negative integer solutions to:

\[
x_1+x_2+\cdots+x_n=k,
\]

where \(x_i\) is the number of times the \(i\)-th type is chosen. The stars and bars method gives the result above.

For example, choosing 4 candies from 3 types, where multiple candies of the same type may be chosen and order is ignored:

\[
\binom{3+4-1}{4}=\binom{6}{4}=15.
\]

## 8. Computing probability by counting

Once we have a finite equally likely sample space, the process for computing probability consists of:

1. Describe the experiment and elementary outcomes.
2. Check whether the elementary outcomes are equally likely.
3. Identify the desired event as a subset \(A\subseteq\Omega\).
4. Compute the total number of outcomes \(|\Omega|\).
5. Count the number of favorable outcomes \(|A|\).
6. Compute \(P(A)=|A|/|\Omega|\) and simplify the fraction if needed.

### Example 1: tossing three coins

Toss three distinct coins; each coin has two outcomes, heads or tails. The sample space has:

\[
|\Omega|=2^3=8
\]

equally likely outcomes.

The event "exactly two heads" requires choosing 2 out of 3 positions for heads. The number of favorable outcomes:

\[
|A|=\binom{3}{2}=3.
\]

Thus:

\[
\boxed{P(A)=\frac{3}{8}.}
\]

### Example 2: sum of two dice equals 8

Roll two fair and distinct dice. There are:

\[
|\Omega|=6\cdot6=36
\]

equally likely ordered pairs.

The pairs whose sum equals 8 are:

\[
(2,6),(3,5),(4,4),(5,3),(6,2).
\]

There are 5 favorable outcomes, so:

\[
\boxed{P(\text{sum equals }8)=\frac{5}{36}.}
\]

If one counts the sums from 2 to 12 as 11 equally likely outcomes, the calculation will be wrong because the sums do not occur with equal frequency.

### Example 3: drawing one card

Draw one card at random from a standard 52-card deck, assuming every card is equally likely to be chosen. There are 4 Aces, therefore:

\[
P(\text{drawing an Ace})=\frac{4}{52}=\frac{1}{13}.
\]

### Example 4: choosing two people of different genders from two groups of given sizes

Suppose a group has 5 women and 3 men. Choose 2 people at random without roles and without replacement. All pairs of people are equally likely, so the total number of pairs is:

\[
|\Omega|=\binom{8}{2}=28.
\]

To have exactly one woman and one man, choose one person from the 5 women and one person from the 3 men:

\[
|A|=\binom{5}{1}\binom{3}{1}=15.
\]

Thus:

\[
\boxed{P(A)=\frac{15}{28}.}
\]

This example uses the multiplication rule to count favorable pairs and combinations to ignore selection order.

## 9. Complementary events and the complement principle

For event \(A\), the complementary event \(A^c\) consists of all outcomes in \(\Omega\) that do not belong to \(A\). The two events \(A\) and \(A^c\) are disjoint and their union is the entire sample space.

Therefore:

\[
\boxed{P(A^c)=1-P(A).}
\]

In the equally likely model:

\[
|A^c|=|\Omega|-|A|.
\]

Counting the complementary event is often easier than directly counting the original event.

### Example: at least one 6 appears

Roll two fair dice. The event "at least one die shows a 6" can be counted directly, but counting the complement is usually shorter.

The complementary event is "neither die shows a 6". Each die has 5 choices other than 6, so:

\[
P(A^c)=\frac{5\cdot5}{6\cdot6}=\frac{25}{36}.
\]

Thus:

\[
\boxed{P(A)=1-\frac{25}{36}=\frac{11}{36}.}
\]

## 10. Union of two events and counting the intersection

For two events \(A,B\):

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

In a finite equally likely model, this is a corollary of the set counting formula:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

We subtract the intersection because outcomes belonging to both events were counted twice.

If \(A\) and \(B\) are mutually exclusive, meaning \(A\cap B=\varnothing\), then:

\[
P(A\cup B)=P(A)+P(B).
\]

For example, roll a die:

- \(A\): rolling an even number, \(A=\{2,4,6\}\).
- \(B\): rolling a number greater than 4, \(B=\{5,6\}\).

Then \(A\cap B=\{6\}\), so:

\[
P(A\cup B)=\frac{3}{6}+\frac{2}{6}-\frac{1}{6}
=\frac{4}{6}=\frac{2}{3}.
\]

## 11. Sample space after knowing a condition

If an event \(B\) is known to have occurred and \(P(B)>0\), the conditional probability of \(A\) given \(B\) is:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

In a finite equally likely sample space, one can understand this as considering only the remaining outcomes in \(B\). Then:

\[
\boxed{P(A\mid B)=\frac{|A\cap B|}{|B|}.}
\]

For example, roll a fair die and know that the outcome is greater than 3. The conditioned sample space is:

\[
B=\{4,5,6\}.
\]

Among these outcomes, the event "rolling an even number" has two outcomes \(\{4,6\}\). Therefore:

\[
P(\text{even}\mid\text{greater than }3)=\frac{2}{3}.
\]

We no longer divide by 6 because the known information eliminates outcomes 1, 2, and 3.

## 12. When is the finite uniform probability model inappropriate?

Not every random experiment can directly use the ratio of element counts formula.

### Elementary outcomes have unequal probabilities

If a coin is biased, the two outcomes heads and tails are not equally likely. Then:

\[
P(\text{Heads})\neq\frac{1}{2}
\]

if the probability of heads differs from \(1/2\).

### Merging elementary outcomes into groups of different sizes

When rolling two dice, the 36 ordered pairs are equally likely. But if we merge them into sums 2, 3, ..., 12, these 11 sums are not equally likely. The number of ways to get a sum of 7 is 6, whereas the number of ways to get a sum of 2 is 1.

### Choosing the wrong sampling mechanism

Drawing two cards without replacement and drawing two cards with replacement are two different experiments. The sample space and the number of favorable outcomes can change. One must model the mechanism correctly before counting.

### Confusing labeled outcomes

When randomly choosing two people for two different roles, the assignments An–Binh and Binh–An are distinct. If combinations are used instead of \(k\)-permutations, two physically distinct outcomes are merged.

## 13. Using systematic enumeration to verify counting

For small sample spaces, all outcomes can be listed to verify a formula. For large spaces, use counting rules to avoid generating the entire list.

For example, one can list the outcome pairs when rolling two dice:

~~~text
for first in 1..6:
    for second in 1..6:
        record (first, second)
~~~

There are 36 pairs. Counting those with a sum equal to 8 yields 5 cases.

The following Python snippet illustrates how to check the example:

~~~python
outcomes = [
    (first, second)
    for first in range(1, 7)
    for second in range(1, 7)
]

favorable = [
    pair for pair in outcomes
    if sum(pair) == 8
]

probability = len(favorable) / len(outcomes)
print(len(outcomes), len(favorable), probability)
~~~

The result is 36 elementary outcomes, 5 favorable outcomes, and probability \(5/36\). A program helps verify enumeration and counting; mathematical reasoning is still needed to explain why the 36 pairs are equally likely.

## 14. Common mistakes

- **Not clearly defining elementary outcomes:** if an actual outcome appears multiple times in the listing, the counting ratio can be wrong.
- **Using the equally likely formula when outcomes are uneven:** one must check the assumption before dividing the number of favorable cases by the total number of cases.
- **Merging outcomes with different probabilities:** the sum of two dice is not 11 equally likely outcomes.
- **Dropping order when roles or positions differ:** choosing a team and assigning offices are two different problems.
- **Keeping order when order has no meaning:** if choosing a group without roles, permutations of the same group are not new outcomes.
- **Forgetting repetition conditions:** a PIN allowing repetition has a different number of cases from one prohibiting repetition.
- **Using the addition rule for overlapping cases:** the intersection must be subtracted to avoid double counting.
- **Forgetting the complement:** sometimes counting "at least one" is easier by counting "none".
- **Confusing sampling with replacement and without replacement:** the two mechanisms create different sample spaces.
- **Treating program output as proof:** finite enumeration assists verification, but does not replace proving the model and counting formulas.

## 15. Self-check exercises

**Exercise 1.** Roll a fair die. Compute the probability of rolling a prime number.

**Exercise 2.** Toss 4 distinct coins. Compute the probability of getting exactly 3 heads.

**Exercise 3.** Roll two fair and distinct dice. Compute the probability that the sum equals 9.

**Exercise 4.** From 10 students, select 3 people for a group without roles. How many groups are there?

**Exercise 5.** From 10 students, select a team lead, secretary, and treasurer, with each person holding at most one role. How many assignments are there?

**Exercise 6.** A 3-digit code allows repetition and allows the first digit to be 0. How many codes are there? If repetition is prohibited, how many codes are there?

**Exercise 7.** Choose 2 people at random from a group of 4 women and 6 men. Compute the probability of choosing exactly one woman and one man.

**Exercise 8.** Roll a fair die. Let \(A\) be the event of rolling an even number, and \(B\) be the event of rolling a number greater than 3. Compute \(P(A\cup B)\).

**Exercise 9.** Roll two fair dice. Compute the probability of getting at least one 6 using the complementary event.

**Exercise 10.** When rolling two dice, why are the 11 sums from 2 to 12 not 11 equally likely outcomes?

### Suggested answers

1. The prime numbers are 2, 3, 5; probability \(3/6=1/2\).
2. Choose 3 out of 4 positions to be heads: \(\binom{4}{3}=4\) favorable outcomes out of \(2^4=16\), so probability \(1/4\).
3. The pairs summing to 9 are \((3,6),(4,5),(5,4),(6,3)\). Probability \(4/36=1/9\).
4. \(\binom{10}{3}=120\) groups.
5. \(P(10,3)=10\cdot9\cdot8=720\) ways.
6. Repetition allowed: \(10^3=1000\). Repetition prohibited: \(10\cdot9\cdot8=720\).
7. Total pairs is \(\binom{10}{2}=45\). Favorable pairs is \(\binom{4}{1}\binom{6}{1}=24\). Probability \(24/45=8/15\).
8. \(A=\{2,4,6\}\), \(B=\{4,5,6\}\), \(A\cap B=\{4,6\}\). Thus \(P(A\cup B)=(3+3-2)/6=2/3\).
9. Probability of no 6 is \((5/6)^2=25/36\). Probability of at least one 6 is \(1-25/36=11/36\).
10. Each sum has a different number of ordered pairs producing it. Sum 2 only has \((1,1)\), whereas sum 7 has six pairs; therefore the probabilities of the sums are unequal.

## Conclusion

In a finite uniform probability model, the probability of an event equals the number of favorable elementary outcomes divided by the total number of elementary outcomes. This formula holds only when the sample space is constructed exhaustively, without double counting, and with elementary outcomes having equal probabilities. The addition rule, multiplication rule, permutations, \(k\)-permutations, and combinations enable efficient counting; complementary events and the inclusion–exclusion principle help handle cases that are hard to count directly. The quality of the calculation depends first and foremost on properly modeling the experiment and choosing the right outcome unit.
