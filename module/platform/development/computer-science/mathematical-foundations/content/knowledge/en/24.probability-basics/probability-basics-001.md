# Random experiments, sample spaces, and events

In computer science, many outcomes cannot be predicted with certainty before a system runs: a packet may arrive or be lost, a request may complete in different amounts of time, a randomized algorithm may take different branches, or sampled data may fall into different groups. To model these situations, we use **random experiments**, **sample spaces**, and **events**.

These three concepts form the basic language of probability. An experiment describes a process whose outcome is not known in advance; a sample space lists all possible outcomes; an event describes a condition that an outcome may or may not satisfy. Once these three components are properly identified, we can ask quantitative questions such as "what is the probability of getting an even outcome?" or "what is the probability that at least one packet is lost?".

## 1. Random experiments

A **random experiment** is a process or operation that can be repeated under described conditions, but whose specific outcome in a single trial cannot be determined with certainty before observation.

Examples:

- Tossing a coin and observing which face lands up.
- Rolling a die and recording the number of dots.
- Selecting an element uniformly at random from a dataset.
- Sending a packet over a channel that can lose packets.
- Running a randomized algorithm and recording the number of steps or the returned result.

An experiment must clearly describe what is being observed. For example, "tossing two coins" may record the ordered sequence of faces, or only record the number of heads. These two descriptions create two different sample spaces, even for the same physical action.

### 1.1. Outcome of an experiment

An **outcome** is a specific possibility that can occur in a single trial of the experiment.

When rolling a six-sided die, one possible outcome is the number 4. When tossing two coins and recording them in order, one possible outcome is "heads then tails".

A single outcome is neither the entire experiment nor necessarily a probability. It is simply one specific possibility in the set of possibilities.

## 2. Sample spaces

The **sample space**, denoted \(\Omega\) or \(S\), is the set of all possible outcomes of the experiment under consideration.

\[
\boxed{\Omega=\{\text{all possible outcomes of the experiment}\}}
\]

A good model must ensure:

1. **Exhaustiveness:** every possible outcome belongs to \(\Omega\).
2. **Mutual exclusivity:** in a single trial, only one elementary outcome is recorded according to the chosen description.
3. **Clarity:** each element of \(\Omega\) is described clearly enough to distinguish it from all other elements.

### 2.1. Example: tossing one coin

If a coin has two sides and we record the face that appears:

\[
\Omega=\{H,T\},
\]

where \(H\) is heads and \(T\) is tails.

A single toss yields only one of the two outcomes. If the model needs to compute probabilities, we must also state assumptions about the tossing mechanism or probability distribution; having two possible outcomes does not automatically prove that each outcome has probability \(1/2\).

### 2.2. Example: rolling one die

For a six-sided die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

The sample space has 6 elements:

\[
|\Omega|=6.
\]

Each element is an observed number of dots.

### 2.3. Example: tossing two coins with order considered

We record the outcome of the first coin first, and the second coin second:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Where:

- \(HH\): both tosses are heads.
- \(HT\): the first toss is heads, the second is tails.
- \(TH\): the first toss is tails, the second is heads.
- \(TT\): both tosses are tails.

There are 4 elementary outcomes. The two outcomes \(HT\) and \(TH\) are considered distinct because order is recorded.

### 2.4. Sample spaces depend on the observation method

If we only care about the number of heads when tossing two coins, we can choose:

\[
\Omega'=\{0,1,2\}.
\]

The two sample spaces \(\Omega\) and \(\Omega'\) describe the same experiment while retaining different levels of information. The ordered sample space is appropriate when we need to distinguish the first and second tosses; the sample space \(\{0,1,2\}\) is appropriate when we only need to count the number of heads.

When choosing a sample space, determine the quantity to be observed first. Do not merge distinct outcomes if merging removes information needed for the question.

## 3. Classification of sample spaces

Depending on the experiment, a sample space may have a finite, countably infinite, or uncountably infinite number of elements.

### 3.1. Finite sample spaces

A finite sample space has a limited number of outcomes:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

This case is convenient for listing outcomes and counting elements.

### 3.2. Countably infinite sample spaces

For example, tossing a coin until the first heads appears. If \(k\) is the number of tosses:

\[
\Omega=\{H,TH,TTH,TTTH,\ldots\}.
\]

We can number the outcomes using positive integers, so the sample space is countably infinite.

### 3.3. Continuous sample spaces

For example, the waiting time until a request is processed can be modeled as:

\[
\Omega=[0,\infty).
\]

Or the position of a point chosen at random on the unit interval has:

\[
\Omega=[0,1].
\]

With continuous sample spaces, we cannot list individual outcomes as in the finite case. We usually consider intervals or measurable subsets, such as the event that the waiting time is at most 5 seconds:

\[
A=[0,5].
\]

## 4. An event as a subset of the sample space

An **event** is a set of outcomes of an experiment. In a basic finite model, an event \(A\) is a subset of the sample space:

\[
\boxed{A\subseteq\Omega}.
\]

The event occurs when the observed outcome belongs to the set \(A\). If the outcome lies outside \(A\), the event does not occur.

Example with a die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Let \(A\) be the event "an even number appears":

\[
A=\{2,4,6\}.
\]

If the outcome is 4, event \(A\) occurs because \(4\in A\). If the outcome is 5, event \(A\) does not occur because \(5\notin A\).

For continuous sample spaces, an event is also a subset, but in a general probability model we only assign probabilities to sets belonging to an appropriately chosen family of sets (a sigma-algebra). At an introductory level, we usually consider well-described events such as intervals, unions of intervals, or measurable sets.

## 5. Basic types of events

### 5.1. Elementary events

An elementary event contains only a single outcome:

\[
\{\,\omega\,\},\qquad \omega\in\Omega.
\]

For example, when rolling a die, the event "rolling a 3" is:

\[
A=\{3\}.
\]

### 5.2. Certain event

The certain event always occurs and is the entire sample space:

\[
\boxed{A=\Omega}.
\]

For example, when rolling a six-sided die, the event "rolling a number from 1 to 6" is the certain event.

### 5.3. Impossible event

The impossible event contains no outcomes:

\[
\boxed{A=\varnothing}.
\]

For example, when rolling a six-sided die, the event "rolling an 8" is the impossible event.

### 5.4. Complementary event

The complement of \(A\), denoted \(A^c\) or \(\overline A\), consists of all outcomes in \(\Omega\) that do not belong to \(A\):

\[
\boxed{A^c=\Omega\setminus A}.
\]

The event \(A^c\) occurs if and only if \(A\) does not occur.

For example, if \(A=\{2,4,6\}\) is the event of rolling an even number, then:

\[
A^c=\{1,3,5\}
\]

is the event of rolling an odd number.

## 6. Operations on events

Since events are sets, we use set operations to combine them.

### 6.1. Union: \(A\cup B\)

The union of two events occurs when at least one of the two events occurs:

\[
A\cup B=\{\omega\in\Omega\mid \omega\in A\text{ or }\omega\in B\}.
\]

### 6.2. Intersection: \(A\cap B\)

The intersection of two events occurs when both events occur together:

\[
A\cap B=\{\omega\in\Omega\mid \omega\in A\text{ and }\omega\in B\}.
\]

### 6.3. Difference: \(A\setminus B\)

The difference \(A\setminus B\) consists of outcomes belonging to \(A\) but not to \(B\):

\[
A\setminus B=\{\omega\in A\mid \omega\notin B\}.
\]

### 6.4. Mutually exclusive events

Two events \(A,B\) are **mutually exclusive** if they cannot occur together:

\[
\boxed{A\cap B=\varnothing}.
\]

For example, when rolling a die:

- \(A=\{1,3,5\}\): rolling an odd number.
- \(B=\{2,4,6\}\): rolling an even number.

These two events are mutually exclusive and \(A\cup B=\Omega\).

### 6.5. Algebraic laws of events

Event operations obey the laws of sets:

\[
A\cup B=B\cup A,\qquad A\cap B=B\cap A.
\]

\[
A\cup(B\cup C)=(A\cup B)\cup C.
\]

\[
A\cap(B\cap C)=(A\cap B)\cap C.
\]

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

De Morgan's laws:

\[
(A\cup B)^c=A^c\cap B^c,
\]

\[
(A\cap B)^c=A^c\cup B^c.
\]

These laws help rewrite a complex event into simpler conditions.

## 7. Describing events in words and notation

When solving a probability problem, clearly write out:

1. How the experiment is performed.
2. What outcomes the sample space contains.
3. Which subset represents the event under consideration.

Example, rolling a die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Let:

- \(A\): "rolling a number greater than 3", \(A=\{4,5,6\}\).
- \(B\): "rolling an even number", \(B=\{2,4,6\}\).

Then:

\[
A\cap B=\{4,6\},
\]

which means "rolling a number greater than 3 and even".

\[
A\cup B=\{2,4,5,6\},
\]

which means "rolling a number greater than 3 or an even number".

\[
A\setminus B=\{5\},
\]

which means "rolling a number greater than 3 but not even".

And:

\[
A^c=\{1,2,3\}.
\]

## 8. Probability of an event

Once we have a sample space and events, we can assign probabilities to events. The probability \(P(A)\) is a number in the interval \([0,1]\), indicating the likelihood that \(A\) occurs according to the model:

\[
0\le P(A)\le1.
\]

- \(P(A)=0\): the event has probability 0.
- \(P(A)=1\): the event is certain according to the model.
- Values close to 1 indicate that the event has high probability.

Probability 0 does not necessarily mean an event is impossible in a continuous sample space; for example, choosing one exact specific point on the interval \([0,1]\) under a uniform distribution has probability 0, even though that point still belongs to the sample space.

### 8.1. Classical model: equally likely outcomes

If the sample space is finite and all elementary outcomes are equally likely, the probability of event \(A\) is:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}}.
\]

Where:

- \(|A|\): the number of outcomes favorable to the event.
- \(|\Omega|\): the total number of possible outcomes.

Example, rolling a fair die. The event of rolling an even number:

\[
A=\{2,4,6\}.
\]

Since there are 3 favorable outcomes out of 6 equally likely outcomes:

\[
P(A)=\frac36=\frac12.
\]

The equally likely condition is essential. One must not use the simple counting formula if outcomes have different probabilities.

## 9. Probability axioms

In a general probability model, probability is a function \(P\) that assigns a real number to each event and satisfies the Kolmogorov axioms:

**Axiom 1 — Non-negativity**

\[
P(A)\ge0.
\]

**Axiom 2 — Normalization**

\[
P(\Omega)=1.
\]

**Axiom 3 — Countable additivity**

If \(A_1,A_2,\ldots\) are pairwise mutually exclusive, then:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(A_i).
\]

For finite experiments, we commonly use the finite additivity corollary for a finite number of mutually exclusive events.

### 9.1. Some corollaries

From the axioms:

\[
P(\varnothing)=0.
\]

For the complementary event:

\[
\boxed{P(A^c)=1-P(A)}.
\]

If \(A\subseteq B\), then:

\[
P(A)\le P(B).
\]

For any two events:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B)}.
\]

If \(A,B\) are mutually exclusive, \(A\cap B=\varnothing\), so:

\[
P(A\cup B)=P(A)+P(B).
\]

## 10. Comprehensive example with a die

Roll a fair die. Sample space:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Let:

\[
A=\{2,4,6\}\quad\text{(rolling an even number)},
\]

\[
B=\{4,5,6\}\quad\text{(rolling a number greater than 3)}.
\]

We have:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac36=\frac12.
\]

Intersection:

\[
A\cap B=\{4,6\}
\Rightarrow P(A\cap B)=\frac26=\frac13.
\]

Union:

\[
A\cup B=\{2,4,5,6\}
\Rightarrow P(A\cup B)=\frac46=\frac23.
\]

Verify using the addition formula:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=\frac12+\frac12-\frac13\\
&=\frac23.
\end{aligned}
\]

Subtracting the intersection is necessary because outcomes 4 and 6 belong to both \(A\) and \(B\); if we only added \(P(A)+P(B)\), they would be counted twice.

## 11. Example with two coin tosses

Toss two fair coins, recording the order:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Assume the four outcomes are equally likely. Let:

- \(A\): exactly one heads appears, \(A=\{HT,TH\}\).
- \(B\): the first toss is heads, \(B=\{HH,HT\}\).

Then:

\[
P(A)=\frac24=\frac12,\qquad
P(B)=\frac24=\frac12.
\]

Intersection:

\[
A\cap B=\{HT\},
\qquad P(A\cap B)=\frac14.
\]

Union:

\[
A\cup B=\{HH,HT,TH\},
\qquad P(A\cup B)=\frac34.
\]

This example shows that an ordered sample space helps accurately describe events that depend on position or time.

## 12. Sample spaces and events in computer science

### 12.1. Packets over a transmission channel

Suppose a single packet transmission considers only two outcomes:

\[
\Omega=\{\text{received},\text{lost}\}.
\]

The event \(L=\{\text{lost}\}\) describes a packet loss incident. When extending the experiment to send multiple packets, an outcome can be a sequence of statuses for each packet. For instance, sending three packets:

\[
\Omega=\{0,1\}^3,
\]

where 1 denotes packet loss and 0 denotes received. The event "at least one packet is lost" is the set of sequences containing at least one 1 bit.

### 12.2. Randomized algorithms

An algorithm may randomly choose an element, a pivot, or a branch. The sample space describes the possible choices of the random generator; the event describes the outcome to analyze, such as "choosing a pivot that lies in the middle half of the array".

To compute probabilities, one must describe the distribution used by the algorithm. Knowing only the possible choices is not enough to determine their probabilities.

### 12.3. Data sampling

When selecting a record from a dataset, the sample space can be the set of records or the set of record indices. An event can be "the record belongs to the observed group". If sampling is non-uniform, the probability of the event must be computed using the weight of each record, not merely by counting elements.

### 12.4. System testing

In testing, an experiment can be a single run with randomly chosen inputs. The sample space consists of the observable outcomes under the model, while an event can be "the system raises an error", "response time exceeds a threshold", or "output fails to satisfy a condition".

Probability models help define testing questions clearly, but empirical results and theoretical probabilities must be distinguished.

## 13. Process for modeling a probability problem

When starting a problem, carry out the following steps:

1. **Describe the experiment:** specify the operation, repetition conditions, and observed information.
2. **Choose the outcome unit:** determine what constitutes an elementary outcome; whether order needs to be recorded.
3. **Construct the sample space:** list or describe the set of all possible outcomes.
4. **Define events:** translate verbal conditions into subsets of \(\Omega\).
5. **Specify the probability model:** state the distribution or the equally likely assumption.
6. **Compute or deduce:** use counting, set operations, and the appropriate probability axioms.
7. **Check:** probabilities must lie in \([0,1]\), the certain event has probability 1, and the impossible event has probability 0.

If the sample space is incomplete or elementary outcomes are not clearly defined, subsequent calculations may be algebraically correct yet wrong for the actual experiment.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Omitting a possible outcome | The sample space is incomplete | Consider all possibilities according to the experiment description |
| Merging two outcomes that need to be distinguished | The event depends on order or information was lost | Choose an appropriate outcome unit |
| Confusing an outcome with an event | An outcome is an element, an event is a set of outcomes | Use \(\omega\in\Omega\) for outcomes and \(A\subseteq\Omega\) for events |
| Assuming all outcomes are equally likely | A sample space does not determine a distribution by itself | Explicitly state the assumption or probability distribution |
| Treating the impossible event and probability-0 event as always identical | In a continuous space, a non-empty event can have probability 0 | Distinguish set structure from probability value |
| Adding probabilities of two overlapping events without subtracting the intersection | Elements in the intersection are counted twice | Use the union formula for two events |
| Using element counts to compute probability in a non-uniform model | The classical formula does not apply | Sum the probabilities of the favorable outcomes |
| Failing to state whether order is considered | Can lead to different sample spaces and outcome counts | State the ordering convention from the start |
| Confusing inclusive "or" with exclusive "or" | \(A\cup B\) allows both to occur together | If exactly one event is needed, describe \(A\triangle B\) or the corresponding condition |

## 15. Self-check exercises

**Question 1.** What is a random experiment? Give two examples in computer science.

**Question 2.** Write the sample space when rolling a six-sided die.

**Question 3.** Toss two coins and record them in order. Write the sample space and the event "there is exactly one heads".

**Question 4.** For a six-sided die, write the complement of the event "rolling a number greater than 4".

**Question 5.** Given \(A=\{2,4,6\}\) and \(B=\{4,5,6\}\) in \(\Omega=\{1,2,3,4,5,6\}\). Find \(A\cap B\), \(A\cup B\), and \(A\setminus B\).

**Question 6.** When may the formula \(P(A)=|A|/|\Omega|\) be used?

**Question 7.** What properties do two mutually exclusive events have regarding their intersection and the probability of their union?

**Question 8.** Why is an event with probability 0 in a continuous space not necessarily the impossible event?

### Suggested answers

1. It is a process whose outcome is not known in advance but can be described and repeated under specified conditions. Examples: randomly choosing a pivot in an algorithm; sending a packet over a channel that can lose packets.
2. \(\Omega=\{1,2,3,4,5,6\}\).
3. \(\Omega=\{HH,HT,TH,TT\}\); the event is \(\{HT,TH\}\).
4. The event "rolling a number greater than 4" is \(\{5,6\}\); its complement is \(\{1,2,3,4\}\).
5. \(A\cap B=\{4,6\}\); \(A\cup B=\{2,4,5,6\}\); \(A\setminus B=\{2\}\).
6. When \(\Omega\) is finite and all elementary outcomes are equally likely.
7. \(A\cap B=\varnothing\) and \(P(A\cup B)=P(A)+P(B)\).
8. A single point in a continuous distribution may belong to the sample space yet have probability 0; probability 0 is not synonymous with the empty set.

## Conclusion

A random experiment is a process whose outcome is not known in advance; the sample space \(\Omega\) contains all possible outcomes; an event \(A\) is a subset describing outcomes that satisfy a condition. Union, intersection, difference, and complement operations help combine conditions in the language of sets. When the sample space is finite and outcomes are equally likely, probability is computed as the ratio of favorable outcomes to total outcomes; in a general model, probability obeys the axioms of non-negativity, normalization, and countable additivity. Clearly specifying the experiment, the outcome unit, and the distributional assumptions is the first step toward accurate probabilistic reasoning in computer science.
