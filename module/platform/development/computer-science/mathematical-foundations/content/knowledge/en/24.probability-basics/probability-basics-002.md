# Event operations and correspondence with set operations

In probability, an event is a set of possible outcomes of a random experiment. Therefore, operations on events are precisely operations on sets: union represents "A or B", intersection represents "A and B", complement represents "not A", and difference represents "A occurs but B does not".

Translating verbal descriptions into set operations helps compute probabilities accurately, avoid double counting, and recognize relationships between events. This lesson belongs to the **Probability Fundamentals** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where logic, sets, and mathematical structures are used to model problems. We will start from the sample space, build event operations, connect them to probability, and practice through examples.

## 1. Sample spaces and events

A **random experiment** is a process whose outcome is not known in advance, though the set of possible outcomes is clearly described. The **sample space**, denoted `Ω` (read as Omega), is the set of all possible outcomes of the experiment.

For example, when rolling a die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

An **event** `A` is a subset of the sample space:

\[
A\subseteq\Omega.
\]

An event occurs if and only if the actual outcome belongs to the set `A`.

Examples:

- `A`: rolling an even number, `A={2,4,6}`.
- `B`: rolling a number greater than 3, `B={4,5,6}`.
- `C`: rolling a prime number, `C={2,3,5}`.

If the outcome is 4, then `A` and `B` occur; `C` does not occur. We write `4∈A`, `4∈B`, `4∉C`.

Two special events:

- `∅`: the impossible event, containing no outcomes.
- `Ω`: the certain event, containing all possible outcomes.

Every event is a subset of `Ω`, including `∅` and `Ω`.

## 2. Events as sets of outcomes

The relationship between probability and sets can be summarized as follows:

| Probability concept | Set language | Meaning |
|---|---|---|
| Sample space | `Ω` | All possible outcomes |
| Event | `A⊆Ω` | Outcomes that make the event occur |
| Impossible event | `∅` | No matching outcomes |
| Certain event | `Ω` | Every outcome matches |
| Outcome belongs to event | `ω∈A` | Outcome `ω` makes `A` occur |
| Two equal events | `A=B` | They contain the exact same outcomes |

Two events are equal if they consist of the same outcomes, even when described by different sentences. For instance, when rolling a die, "rolling an even number" and "rolling a number divisible by 2" describe the same set `{2,4,6}`.

In finite models, listing sets makes it clear which outcomes cause an event to occur. For large or continuous sample spaces, we usually describe events by conditions, such as `A={x∈R: 0≤x≤1}`.

## 3. Union: the event "A or B"

The **union** of two events `A` and `B`, denoted `A∪B`, is the set of outcomes belonging to `A`, to `B`, or to both:

\[
\boxed{A\cup B=\{\omega\in\Omega:\omega\in A\text{ or }\omega\in B\}.}
\]

In probability, `A∪B` occurs if at least one of the two events occurs. The word "or" here is **inclusive or**: both A and B occurring together is still counted.

Example with a die:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\}.
\]

Then:

\[
A\cup B=\{2,4,5,6\}.
\]

Outcomes 4 and 6 belong to both events but appear only once in the union set.

### Union of multiple events

For events `A₁,...,Aₙ`:

\[
\bigcup_{i=1}^{n}A_i
\]

is the event that at least one of the events `Aᵢ` occurs. The union of a family of events can be extended to infinity, though in this section we mainly consider finite families.

## 4. Intersection: the event "A and B"

The **intersection** of two events `A` and `B`, denoted `A∩B`, is the set of outcomes simultaneously belonging to both `A` and `B`:

\[
\boxed{A\cap B=\{\omega\in\Omega:\omega\in A\text{ and }\omega\in B\}.}
\]

In probability, `A∩B` occurs when both events occur.

With the two events in the die example:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\},
\]

we have:

\[
A\cap B=\{4,6\}.
\]

### Intersection of multiple events

\[
\bigcap_{i=1}^{n}A_i
\]

is the event that all `A₁,...,Aₙ` occur together. For example, if `A` is "even number", `B` is "greater than 3", and `C` is "prime", then:

\[
A\cap B\cap C=\{\omega\in\Omega:\omega\text{ satisfies all three conditions}\}.
\]

For a six-sided die, this intersection equals `∅` because no number is simultaneously even, greater than 3, and prime.

## 5. Complement: the event "not A"

The **complement** of event `A`, denoted `Aᶜ` or `\overline A`, is the set of all outcomes in the sample space not belonging to `A`:

\[
\boxed{A^c=\Omega\setminus A.}
\]

In probability, `Aᶜ` occurs when `A` does not occur.

For example, if `A={2,4,6}` is the event of rolling an even number on a die, then:

\[
A^c=\{1,3,5\}.
\]

Two important identities:

\[
\boxed{A\cup A^c=\Omega,\qquad A\cap A^c=\varnothing.}
\]

Every outcome in `Ω` either belongs to `A` or does not belong to `A`; it cannot belong to both simultaneously.

## 6. Difference of two events: "A but not B"

The **difference** of `A` and `B`, denoted `A\setminus B` or `A-B`, is the set of outcomes belonging to `A` but not to `B`:

\[
\boxed{A\setminus B=A\cap B^c.}
\]

Example:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\},
\]

then:

\[
A\setminus B=\{2\}.
\]

This is the event "rolling an even number that is not greater than 3".

Order in set difference matters:

\[
A\setminus B\ne B\setminus A
\]

in general. With the example above, `B\setminus A={5}`.

## 7. Symmetric difference: exactly one of two events

The **symmetric difference** of two sets, denoted `A△B`, consists of outcomes belonging to exactly one of the two sets:

\[
\boxed{A\triangle B=(A\setminus B)\cup(B\setminus A).}
\]

Equivalently:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

In probability, this is the event "only A occurs or only B occurs", but not both together.

With the die example:

\[
A\triangle B=\{2,5\}.
\]

Outcome 2 belongs only to A; outcome 5 belongs only to B; outcomes 4 and 6 belong to both and are therefore excluded.

## 8. Inclusion relation between events

We say `A` is a subset of `B`, written `A⊆B`, if every outcome in `A` also belongs to `B`:

\[
\boxed{A\subseteq B\iff
\forall\omega\in\Omega,\;\omega\in A\Rightarrow\omega\in B.}
\]

In probability, `A⊆B` means **if A occurs then B certainly occurs**. We also say A implies B.

Example when rolling a die:

\[
A=\{6\},\qquad B=\{2,4,6\}.
\]

We have `A⊆B`: if the outcome is 6, then the outcome is certainly an even number.

Two sets are equal if and only if they contain each other:

\[
\boxed{A=B\iff(A\subseteq B\text{ and }B\subseteq A).}
\]

If `A⊆B`, then:

\[
A\cap B=A,\qquad A\cup B=B.
\]

These are useful checks when proving relationships between events.

## 9. Mutually exclusive events

Two events `A` and `B` are **mutually exclusive** (*mutually exclusive* or *disjoint*) if they cannot occur together:

\[
\boxed{A\cap B=\varnothing.}
\]

Example in a single roll of a die:

- `A`: rolling an even number, `{2,4,6}`.
- `B`: rolling an odd number, `{1,3,5}`.

These two events are mutually exclusive because no outcome is both even and odd.

Mutually exclusive does not mean the two events are complements of each other. Two events are complements when:

\[
B=A^c,
\]

that is, they are both mutually exclusive and have union equal to the entire sample space. For example, "rolling a 1" and "rolling a 2" are mutually exclusive but are not complementary events, because outcomes 3, 4, 5, 6 belong to neither event.

## 10. Operations and propositional logic

Each outcome `ω` determines a true/false value for event `A`: true if `ω∈A`, false if `ω∉A`. Therefore, event operations correspond to logical operations.

| Set operation | Logical operation | Reading |
|---|---|---|
| `A∪B` | `A OR B` | A or B |
| `A∩B` | `A AND B` | A and B |
| `Aᶜ` | `NOT A` | Not A |
| `A\B` | `A AND NOT B` | A but not B |
| `A△B` | XOR | Exactly one of A, B |
| `A⊆B` | `A ⇒ B` | A implies B |
| `A∩B=∅` | `NOT(A AND B)` | A and B cannot occur together |

### Truth table for union, intersection, and symmetric difference

| A | B | `A∪B` | `A∩B` | `A△B` |
|---:|---:|---:|---:|---:|
| False | False | False | False | False |
| False | True | True | False | True |
| True | False | True | False | True |
| True | True | True | True | False |

This table examines the truth state of two propositions at a specific outcome. Event operations apply simultaneously to all outcomes in `Ω`.

## 11. Set algebraic identities

Operations on events obey the algebraic laws of sets. We can use them to transform expressions without listing every individual outcome.

### Commutative

\[
A\cup B=B\cup A,
\qquad
A\cap B=B\cap A.
\]

### Associative

\[
(A\cup B)\cup C=A\cup(B\cup C),
\]

\[
(A\cap B)\cap C=A\cap(B\cap C).
\]

### Distributive

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C),
\]

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C).
\]

### Idempotent

\[
A\cup A=A,\qquad A\cap A=A.
\]

### Identity and domination

\[
A\cup\varnothing=A,\qquad A\cap\Omega=A,
\]

\[
A\cup\Omega=\Omega,\qquad A\cap\varnothing=\varnothing.
\]

### Double complement and complement laws

\[
(A^c)^c=A,
\]

\[
A\cup A^c=\Omega,\qquad A\cap A^c=\varnothing.
\]

### Absorption laws

\[
A\cup(A\cap B)=A,
\]

\[
A\cap(A\cup B)=A.
\]

The identities above also hold for events because events are subsets of the sample space.

## 12. De Morgan's laws

De Morgan's laws describe the relationship between complementation and union and intersection:

\[
\boxed{(A\cup B)^c=A^c\cap B^c,}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Interpretation:

- "Neither A nor B occurs" as the negation of the union means that neither A nor B occurs.
- "A and B do not both occur simultaneously" means that at least one of the two events does not occur.

For multiple events:

\[
\left(\bigcup_{i=1}^{n}A_i\right)^c
=\bigcap_{i=1}^{n}A_i^c,
\]

\[
\left(\bigcap_{i=1}^{n}A_i\right)^c
=\bigcup_{i=1}^{n}A_i^c.
\]

For example, if `A` is "the system receives the packet" and `B` is "the system writes the log", then the event "not both events occur together" is `Aᶜ∪Bᶜ`: at least one event does not occur. Distinguish this from the event "neither occurs", which is `Aᶜ∩Bᶜ`.

## 13. From set operations to probability formulas

A probability `P` assigns each event a number in `[0,1]`. The basic axioms include:

1. **Non-negativity:** `P(A)≥0`.
2. **Normalization:** `P(Ω)=1`.
3. **Additivity:** for pairwise mutually exclusive events, the probability of their union equals the sum of their probabilities; for countable families, countable additivity applies.

From the axioms, we have:

\[
P(\varnothing)=0.
\]

For event `A`, since `A` and `Aᶜ` are mutually exclusive and their union equals `Ω`:

\[
P(A)+P(A^c)=P(\Omega)=1.
\]

Therefore:

\[
\boxed{P(A^c)=1-P(A).}
\]

Complementation is often the quickest way to compute the probability of events like "none", "never occurs", or "belongs to no case".

## 14. Probability formula for the union of two events

For any two events:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

We subtract the intersection because outcomes belonging to both A and B were added twice in `P(A)+P(B)`.

If A and B are mutually exclusive, `A∩B=∅`, so:

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

For three events:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

This is the probability version of the inclusion–exclusion principle. It applies whether or not the events are dependent.

## 15. Monotonicity of probability

If `A⊆B`, every outcome causing A to occur also causes B to occur. Therefore:

\[
\boxed{P(A)\le P(B).}
\]

From the inclusion relation, we also have:

\[
P(A\cap B)\le P(A),\qquad
P(A\cap B)\le P(B),
\]

and:

\[
P(A)\le P(A\cup B),\qquad
P(B)\le P(A\cup B).
\]

General bounds:

\[
\boxed{\max(P(A),P(B))\le P(A\cup B)
\le\min(1,P(A)+P(B)).}
\]

For the intersection:

\[
\boxed{\max(0,P(A)+P(B)-1)
\le P(A\cap B)\le\min(P(A),P(B)).}
\]

These bounds are useful when the exact probability of the intersection is unknown but the probabilities of the individual events are known.

## 16. Distinguishing mutual exclusivity and independence

Two events are mutually exclusive if:

\[
P(A\cap B)=0
\]

(in a finite space with positive-probability outcomes, this corresponds to `A∩B=∅`). Two events are independent if:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

These are two different concepts:

- **Mutually exclusive:** cannot occur together.
- **Independent:** knowing that one event occurred does not change the probability of the other event.

If two events are mutually exclusive and both have positive probability, they are not independent. Indeed, mutual exclusivity gives `P(A∩B)=0`, whereas independence would require `P(A∩B)=P(A)P(B)>0`.

Example when rolling a die:

- `A`: rolling an even number.
- `B`: rolling an odd number.

These two events are mutually exclusive and both have probability `1/2`, so they are not independent.

Conversely, when rolling two independent dice, the events "the first die shows an even number" and "the second die shows an even number" are independent; their intersection has probability `1/4`, equal to the product `1/2·1/2`.

## 17. Conditional probability and intersection

When `P(B)>0`, the conditional probability of A given that B has occurred is:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}.}
\]

This gives the multiplication rule:

\[
\boxed{P(A\cap B)=P(A\mid B)P(B).}
\]

If `P(B)=0`, the expression above is undefined by this basic formula; division by 0 is not allowed.

The set meaning remains unchanged: the intersection `A∩B` is the part of outcomes belonging to both A and B. Conditional probability simply changes how the observed space is normalized: we treat B as the domain under consideration and measure the proportion of outcomes in B that also belong to A.

Two events A, B are independent when (with conditional probability defined) `P(A|B)=P(A)`, equivalent to `P(A∩B)=P(A)P(B)`.

## 18. Comprehensive example: rolling a die

Sample space:

\[
\Omega=\{1,2,3,4,5,6\},
\]

assume the die is fair so each outcome has probability `1/6`.

Let:

\[
A=\{2,4,6\}\quad\text{(rolling an even number)},
\]

\[
B=\{4,5,6\}\quad\text{(rolling a number greater than 3)}.
\]

We have:

| Event | Outcome set | Probability |
|---|---|---:|
| `A` | `{2,4,6}` | `3/6=1/2` |
| `B` | `{4,5,6}` | `3/6=1/2` |
| `A∩B` | `{4,6}` | `2/6=1/3` |
| `A∪B` | `{2,4,5,6}` | `4/6=2/3` |
| `Aᶜ` | `{1,3,5}` | `3/6=1/2` |
| `A\B` | `{2}` | `1/6` |
| `A△B` | `{2,5}` | `2/6=1/3` |

Check the union formula:

\[
P(A\cup B)=\frac12+\frac12-\frac13=\frac23.
\]

Check the complement:

\[
P(A^c)=1-P(A)=1-\frac12=\frac12.
\]

In this example A and B are not mutually exclusive because `A∩B={4,6}` is non-empty.

## 19. Example: at least one event occurs

Suppose a system has two sensors. Over a period of time:

- `A`: sensor 1 detects an error, `P(A)=0.08`.
- `B`: sensor 2 detects an error, `P(B)=0.05`.
- Both detect an error together, `P(A∩B)=0.02`.

The probability that at least one sensor detects an error is:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=0.08+0.05-0.02\\
&=0.11.
\end{aligned}
\]

Thus the probability that at least one sensor detects an error is 11%. If we ignored the intersection, we would get 13% and double-count the case where both detect an error.

The probability that neither sensor detects an error is:

\[
P((A\cup B)^c)=1-0.11=0.89.
\]

By De Morgan's law, this event is also `Aᶜ∩Bᶜ`: neither sensor detects an error.

## 20. Finite model with equally likely outcomes

If the sample space is finite and all outcomes are equally likely, the probability of event A is computed by:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Then, set operations can solve probability problems by counting elements:

\[
P(A\cup B)
=\frac{|A|+|B|-|A\cap B|}{|\Omega|}.
\]

For example, drawing one card at random from a standard 52-card deck, let A be "drawing a heart" and B be "drawing a face card J, Q, or K". Then `|A|=13`, `|B|=12`, `|A∩B|=3`, so:

\[
P(A\cup B)=\frac{13+12-3}{52}=\frac{22}{52}=\frac{11}{26}.
\]

The equally likely assumption is very important. If outcomes are not equally likely, one cannot simply divide the number of elements in the event by the number of elements in the sample space; one must sum the probabilities of individual outcomes or use an appropriate probability model.

## 21. Representing event operations in a program

For a finite sample space, each event can be represented by a set of outcomes. In Python, `set` directly supports the corresponding operations:

```python
omega = {1, 2, 3, 4, 5, 6}
A = {2, 4, 6}  # even
B = {4, 5, 6}  # greater than 3

union = A | B
intersection = A & B
complement_A = omega - A
difference = A - B
symmetric_difference = A ^ B

print(union)                 # {2, 4, 5, 6}
print(intersection)          # {4, 6}
print(complement_A)          # {1, 3, 5}
print(difference)            # {2}
print(symmetric_difference)  # {2, 5}
```

If outcomes are equally likely, probability can be computed as the ratio of set sizes:

```python
def probability(event, sample_space):
    if not sample_space:
        raise ValueError("Sample space must be non-empty")
    return len(event) / len(sample_space)

print(probability(union, omega))  # 2/3
```

The code snippet assumes `omega` is a finite, non-empty sample space with equally likely outcomes. For outcomes that are not equally likely, weights or individual probabilities must be stored for each outcome; simple element counting will no longer be valid.

## 22. Common mistakes

**Interpreting "A or B" as only one of the two.** In union, "or" includes the case where both A and B occur together. If exactly one event is required, use the symmetric difference `A△B`.

**Adding `P(A)+P(B)` without subtracting the intersection.** The direct addition formula holds only when A and B are mutually exclusive. In general, `P(A∩B)` must be subtracted.

**Confusing mutual exclusivity with independence.** Mutual exclusivity means two events cannot occur together; independence means the probability of the intersection equals the product of the individual probabilities. Two mutually exclusive events with positive probabilities are not independent.

**Forgetting the sample space when taking complements.** Complements are always understood relative to a specific `Ω`. Changing the sample space can change the complement.

**Reversing the order of difference.** `A\B` means A occurs but B does not; in general it differs from `B\A`.

**Assuming A non-empty implies positive probability.** In infinite spaces or continuous models, a non-empty set can still have probability 0. Only in a finite equally likely space where all outcomes have positive probability does every non-empty event have positive probability.

**Using the equally likely formula when outcomes have different weights.** `P(A)=|A|/|Ω|` is only used when every outcome in the sample space has equal probability.

**Getting the sign/operator wrong in De Morgan's laws.** The complement of a union is the intersection of the complements; the complement of an intersection is the union of the complements.

## 23. Process for converting descriptions into event operations

When encountering a verbal probability question, follow these steps:

1. **Identify the experiment and sample space `Ω`:** list or describe all possible outcomes.
2. **Define each event:** clearly write the condition for an outcome to belong to A, B, C, ...
3. **Identify logical keywords:** "or" corresponds to union; "and" corresponds to intersection; "not" corresponds to complement; "but not" corresponds to difference.
4. **Determine relationships:** check inclusion, equality, mutual exclusivity, or independence.
5. **Simplify using set algebra:** use distributive laws, De Morgan's laws, absorption, and appropriate identities.
6. **Choose a probability formula:** complement, union probability, additivity for mutually exclusive events, or conditional probability.
7. **Check assumptions:** are outcomes equally likely, is the intersection probability known, is the sample space non-empty?
8. **Check the value range:** probabilities must lie in `[0,1]` and be consistent with known inclusion relations.

## 24. Self-check

1. An experiment has sample space `Ω={1,2,3,4,5,6}`. Write the event "rolling a number less than 4".
2. Given `A={1,2,3}` and `B={3,4,5}`, compute `A∪B` and `A∩B`.
3. With the same A and B, compute `A\B`, `B\A`, and `A△B`.
4. If `A={2,4,6}` in the die sample space, find `Aᶜ`.
5. Express the relation `A⊆B` in words.
6. Can two mutually exclusive events occur together? Write the condition in set notation.
7. Write the two De Morgan's laws for A and B.
8. If `P(A)=0.4`, `P(B)=0.5`, `P(A∩B)=0.2`, compute `P(A∪B)`.
9. If `P(A)=0.3`, compute `P(Aᶜ)`.
10. Are two mutually exclusive events, each with positive probability, independent? Explain.
11. A finite sample space has 20 equally likely outcomes; event A contains 7 outcomes. Compute `P(A)`.
12. If `P(B)>0`, write the formula for `P(A|B)` in terms of the intersection probability.

**Suggested answers:**

1. `{1,2,3}`.
2. `A∪B={1,2,3,4,5}` and `A∩B={3}`.
3. `A\B={1,2}`, `B\A={4,5}`, `A△B={1,2,4,5}`.
4. `{1,3,5}`.
5. If A occurs then B certainly occurs; every outcome in A also belongs to B.
6. No; the condition is `A∩B=∅`.
7. `(A∪B)ᶜ=Aᶜ∩Bᶜ` and `(A∩B)ᶜ=Aᶜ∪Bᶜ`.
8. `0.4+0.5-0.2=0.7`.
9. `1-0.3=0.7`.
10. No. The intersection has probability 0 while the product of the two probabilities is positive, contradicting the independence condition.
11. `7/20=0.35`.
12. `P(A|B)=P(A∩B)/P(B)`.

## Conclusion

Events are subsets of the sample space, so union, intersection, complement, difference, and symmetric difference operations can be used directly to express probabilistic conditions. Inclusion corresponds to implication; an empty intersection corresponds to mutual exclusivity; complements depend on the chosen sample space. Set algebraic identities, especially De Morgan's laws, help transform event expressions. At the probability level, they lead to the complement formula, the union formula with intersection correction, and probability bounds. One must clearly distinguish mutual exclusivity from independence, and verify the equally likely assumption before using element-count ratios. These tools form the foundation for systematically modeling and solving probability problems.
