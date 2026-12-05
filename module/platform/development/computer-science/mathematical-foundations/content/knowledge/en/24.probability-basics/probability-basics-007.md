# Multiplication rule and chain rule of probability

In many situations, an outcome occurs only when multiple events occur together: a component must work, a signal must transmit successfully across each hop, or a sequence of operations must pass all checks. To compute the probability of the combined event, we need to know the probability of one event and the probability of the next event given that the preceding events have occurred.

The **multiplication rule** relates the probability of the intersection of two events to conditional probability. Extending this rule to multiple events forms the **chain rule**, a foundational tool in probability, statistics, sequence models, and machine learning.

It is important to distinguish conditional probability from independent probability. We can always decompose an intersection into conditional probabilities when the necessary conditions are defined; only in the independent case may conditional probabilities be replaced by their corresponding marginal probabilities.

## 1. Intersection of events

### 1.1. Simultaneous events

Given two events \(A\) and \(B\). The event:

\[
A\cap B
\]

is the event that both \(A\) and \(B\) occur together.

For example, when drawing a card:

- \(A\): the card is red.
- \(B\): the card is an Ace.
- \(A\cap B\): the card is both red and an Ace.

For three events:

\[
A\cap B\cap C
\]

is the event that all three occur together. In general, the intersection of \(n\) events represents all conditions in the sequence being satisfied.

### 1.2. Intersection differs from union

Two event operations that are often confused:

- \(A\cap B\): A and B occur together.
- \(A\cup B\): at least one of A or B occurs.

The multiplication rule uses the intersection. The addition formula of probability uses the union and must handle the intersection to avoid double counting:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

### 1.3. Probability of a sequence of successes

If a process succeeds only when all steps succeed, the overall success event is the intersection of the step-by-step success events.

For example, a data packet must traverse three links \(A_1,A_2,A_3\). Without retransmission or alternate routing mechanisms, the packet reaches the destination when:

\[
A_1\cap A_2\cap A_3
\]

occurs. We need to compute the probability of this intersection, not the probability of the union.

## 2. Conditional probability

### 2.1. Definition

For two events \(A,B\) with \(P(B)>0\), the probability of A given that B has occurred is defined as:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
}
\]

Condition B restricts the space under consideration to outcomes belonging to B. Within that new space, we measure the proportion of outcomes that also belong to A.

### 2.2. Example using a die

Roll a fair die. Let:

- \(A\): the outcome is an even number, \(A=\{2,4,6\}\).
- \(B\): the outcome is greater than 3, \(B=\{4,5,6\}\).

Once B is known to have occurred, the remaining space is \(\{4,5,6\}\). Within it, A occurs at \(\{4,6\}\). Therefore:

\[
P(A\mid B)=\frac{2}{3}.
\]

Computing by definition:

\[
P(A\cap B)=P(\{4,6\})=\frac{2}{6},
\qquad
P(B)=\frac{3}{6},
\]

\[
P(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

### 2.3. Role of the condition

Saying \(P(A\mid B)\) is the probability of A given B does not mean B causes A. The condition simply describes the information currently known.

Information B can:

- Increase the probability of A.
- Decrease the probability of A.
- Leave the probability of A unchanged.

The last case happens when A and B are independent.

### 2.4. When the conditioning probability equals 0

If \(P(B)=0\), the expression:

\[
\frac{P(A\cap B)}{P(B)}
\]

is undefined. By the basic definition, \(P(A\mid B)\) is undefined when condition B has probability 0.

Therefore, multiplication formulas written via \(P(A\mid B)\) require the assumption \(P(B)>0\). In finite discrete problems, this usually means B contains at least one outcome with positive probability.

## 3. Multiplication rule for two events

### 3.1. Derived from the definition

From:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

with \(P(B)>0\), multiplying both sides by \(P(B)\) gives:

\[
\boxed{
P(A\cap B)=P(B)P(A\mid B).
}
\]

This is the multiplication rule. Swapping the roles of the two events, if \(P(A)>0\), we also have:

\[
\boxed{
P(A\cap B)=P(A)P(B\mid A).
}
\]

Both expressions are equivalent because the intersection \(A\cap B\) does not depend on order.

### 3.2. Interpretation

For both A and B to occur together, we can:

1. Compute the probability that B occurs.
2. Within the cases where B has occurred, compute the proportion in which A also occurs.
3. Multiply those two quantities.

The order can be reversed: consider A first, then consider B given A.

### 3.3. Example: drawing two balls without replacement

A box has 3 red balls and 2 blue balls. Draw two balls randomly in succession, without replacement. Let:

- \(R_1\): the first draw is a red ball.
- \(X_2\): the second draw is a blue ball.

We have:

\[
P(R_1)=\frac35.
\]

After drawing one red ball, the box has 2 red balls and 2 blue balls remaining out of 4 total balls. Therefore:

\[
P(X_2\mid R_1)=\frac24.
\]

By the multiplication rule:

\[
\begin{aligned}
P(R_1\cap X_2)
&=P(R_1)P(X_2\mid R_1)\\
&=\frac35\cdot\frac24\\
&=\frac{3}{10}.
\end{aligned}
\]

### 3.4. Do not multiply two marginal probabilities arbitrarily

In the example above:

\[
P(X_2)=\frac25,
\]

but:

\[
P(X_2\mid R_1)=\frac12.
\]

Drawing a red ball first changes the composition of the box, so the two events are not independent. If we compute:

\[
\frac35\cdot\frac25=\frac{6}{25},
\]

we will get the wrong result for the probability of drawing red then blue.

## 4. Chain rule for multiple events

### 4.1. Three events

When the conditional probability conditions are defined, applying the multiplication rule gives:

\[
P(A\cap B\cap C)
=P(A\cap B)P(C\mid A\cap B).
\]

Further decomposing the first intersection:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Combining:

\[
\boxed{
P(A\cap B\cap C)
=P(A)P(B\mid A)P(C\mid A\cap B).
}
\]

### 4.2. General form

For \(n\) events \(A_1,A_2,\ldots,A_n\), we have:

\[
\boxed{
\begin{aligned}
P\left(\bigcap_{i=1}^{n}A_i\right)
={}&P(A_1)\\
&\cdot P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\\
&\cdots\\
&\cdot P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
}
\]

This is the **chain rule of probability**. It decomposes a joint probability into an initial probability and subsequent conditional probabilities.

### 4.3. Conditions for writing the chain

By the basic definition, every conditional probability in the product must have a positive denominator. Therefore, the form above is written directly when:

\[
P(A_1)>0
\]

and for each \(j=2,\ldots,n\):

\[
P(A_1\cap\cdots\cap A_{j-1})>0.
\]

If a prefix intersection has probability 0, the intersection of all events also has probability 0. In that case, one can conclude the joint probability equals 0 without using an undefined conditional probability at that step.

### 4.4. Chain conditioned on another event

If an event \(D\) is known to have occurred and \(P(D)>0\), the chain rule takes the form:

\[
\boxed{
\begin{aligned}
P(A\cap B\cap C\mid D)
={}&P(A\mid D)\\
&\cdot P(B\mid A\cap D)\\
&\cdot P(C\mid A\cap B\cap D),
\end{aligned}
}
\]

provided the conditional probabilities on the right-hand side are defined. This form is useful when the entire process is being considered within a known context, such as a system already in an operational state.

## 5. Example of a three-draw chain

### 5.1. Problem

A box has 5 red balls, 3 blue balls, and 2 yellow balls. Draw three balls sequentially without replacement. Compute the probability of drawing red, then blue, then yellow in order.

Let:

- \(R_1\): the first draw is red.
- \(X_2\): the second draw is blue.
- \(V_3\): the third draw is yellow.

### 5.2. Compute each conditional probability

Initially there are 10 balls:

\[
P(R_1)=\frac5{10}.
\]

After drawing red, 9 balls remain, of which 3 are blue:

\[
P(X_2\mid R_1)=\frac39.
\]

After drawing red then blue, 8 balls remain and there are still 2 yellow balls:

\[
P(V_3\mid R_1\cap X_2)=\frac28.
\]

### 5.3. Apply the chain rule

\[
\begin{aligned}
P(R_1\cap X_2\cap V_3)
&=\frac5{10}\cdot\frac39\cdot\frac28\\
&=\frac{30}{720}\\
&=\boxed{\frac1{24}}.
\end{aligned}
\]

Each denominator changes according to the number of remaining balls. That is a sign that the conditions of later draws depend on prior history.

## 6. Probability trees

### 6.1. Idea

A probability tree represents a multi-stage process:

- Each node is a state or history that has occurred.
- Each branch is a possible outcome at the next step.
- The label on a branch is the conditional probability of that outcome given the prior path.
- A path from root to leaf is a sequence of outcomes.

The probability of a path equals the product of the probabilities written on the branches of that path.

### 6.2. Example: two ball draws

A box has 2 red balls and 1 blue ball. Draw two balls sequentially without replacement.

~~~mermaid
flowchart TD
    S["Bắt đầu"] -->|Đỏ: 2/3| R["Lần 1: Đỏ"]
    S -->|Xanh: 1/3| B["Lần 1: Xanh"]
    R -->|Đỏ: 1/2| RR["Đỏ, Đỏ"]
    R -->|Xanh: 1/2| RB["Đỏ, Xanh"]
    B -->|Đỏ: 1| BR["Xanh, Đỏ"]
~~~

There cannot be a Blue branch on the second draw after the sole blue ball was drawn on the first draw.

Probability of the Red then Blue path:

\[
P(R_1\cap X_2)=\frac23\cdot\frac12=\frac13.
\]

Probability of the Blue then Red path:

\[
P(X_1\cap R_2)=\frac13\cdot1=\frac13.
\]

### 6.3. Adding probabilities of multiple paths

If multiple distinct paths lead to the same final result, and those paths are mutually exclusive, the probability of the result is the sum of the path probabilities.

For example, the probability of drawing exactly one red ball in two draws:

\[
\begin{aligned}
P(\text{exactly one red})
&=P(R_1\cap X_2)+P(X_1\cap R_2)\\
&=\frac13+\frac13\\
&=\frac23.
\end{aligned}
\]

Disjoint paths must be added; if paths are not disjoint, overlaps must be handled to avoid double counting.

### 6.4. Checking the sum of probabilities at each node

At a node, outgoing branches must cover all possible outcomes and be mutually exclusive. Therefore, the sum of the conditional probabilities of the branches leaving that node equals 1:

\[
\sum_j P(\text{branch }j\mid\text{history at node})=1.
\]

If the sum does not equal 1, an outcome may have been omitted, double-counted, or given the wrong denominator.

## 7. Independence and the multiplication rule

### 7.1. Independence of two events

Two events \(A,B\) are independent if:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

If \(P(A)>0\), this is equivalent to:

\[
P(B\mid A)=P(B).
\]

In other words, knowing A occurred does not change the probability of B.

### 7.2. Multiplication rule in the independent case

For two independent events:

\[
P(A\cap B)=P(A)P(B).
\]

This is a special case of the multiplication rule. The general formula remains:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Independence does not need to be assumed to use the general formula.

### 7.3. Example: two coin tosses

Toss a fair coin twice. Let:

- \(A\): the first toss is heads.
- \(B\): the second toss is heads.

The two tosses are independent:

\[
P(A)=P(B)=\frac12.
\]

Therefore:

\[
P(A\cap B)=\frac12\cdot\frac12=\frac14.
\]

### 7.4. Example: drawing without replacement is not independent

If drawing two cards sequentially without returning the first card to the deck, the first outcome changes the deck composition for the second draw. The events are usually dependent.

If the first card is returned and the deck is shuffled thoroughly before the next draw, the two draws can be independent under the standard drawing model.

Whether there is replacement or not is an important modeling assumption, not a detail to be ignored.

### 7.5. Independence of multiple events

Events \(A_1,\ldots,A_n\) are mutually independent if for every index subset \(I\):

\[
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
\]

Checking only pairwise independence is not enough to conclude mutual independence when there are three or more events.

For example, take two independent random bits \(X,Y\), each taking 0 or 1 with equal probability, and set \(Z=X\oplus Y\). The three events:

- \(A=\{X=0\}\),
- \(B=\{Y=0\}\),
- \(C=\{Z=0\}\)

are pairwise independent, but:

\[
P(A\cap B\cap C)=\frac14
\ne\frac18=P(A)P(B)P(C).
\]

Therefore, they are not mutually independent.

## 8. Conditional independence

### 8.1. Definition

Two events \(A,B\) are conditionally independent given \(C\), with \(P(C)>0\), if:

\[
\boxed{
P(A\cap B\mid C)=P(A\mid C)P(B\mid C).
}
\]

When the necessary conditional probabilities are positive, this can be written equivalently as:

\[
P(A\mid B\cap C)=P(A\mid C).
\]

This means that once C is known, information B does not change the probability of A.

### 8.2. Conditional independence differs from ordinary independence

Two events can be dependent across the entire dataset yet become independent once another variable or state is known.

For example, the results of two medical tests may both be influenced by disease status \(D\). If it is known with certainty whether the tested person has or does not have the disease, the two results can be modeled as conditionally independent given D. When D is unknown, they may be correlated because both depend on the disease status.

### 8.3. Conditional chain

For three events:

\[
\begin{aligned}
P(A\cap B\cap C\mid D)
={}&P(A\mid D)\\
&\cdot P(B\mid A\cap D)\\
&\cdot P(C\mid A\cap B\cap D).
\end{aligned}
\]

If B and C are conditionally independent given A and D, we can simplify:

\[
P(B\cap C\mid A\cap D)
=P(B\mid A\cap D)P(C\mid A\cap D).
\]

One must state the exact condition under which independence is assumed.

## 9. Chain rule in data models

### 9.1. Decomposing joint distributions

For discrete random variables \(X_1,\ldots,X_n\), the chain rule takes the form:

\[
\boxed{
\begin{aligned}
&P(X_1=x_1,\ldots,X_n=x_n)\\
&=P(X_1=x_1)
P(X_2=x_2\mid X_1=x_1)\\
&\quad\cdots
P(X_n=x_n\mid X_1=x_1,\ldots,X_{n-1}=x_{n-1}).
\end{aligned}
}
\]

This is a general decomposition of the joint distribution. It does not require the variables to be independent.

### 9.2. Markov assumption

If a sequence of variables has the first-order Markov property, the next state depends only on the current state given the entire past:

\[
P(X_i\mid X_1,\ldots,X_{i-1})
=P(X_i\mid X_{i-1}).
\]

Then the chain rule simplifies to:

\[
P(X_1,\ldots,X_n)
=P(X_1)\prod_{i=2}^{n}P(X_i\mid X_{i-1}).
\]

This is an additional assumption about dependency structure, not an automatic consequence of the chain rule.

### 9.3. Example of a state chain

A machine has two states: Operational (H) and Failed (L). A Markov model may specify:

\[
P(X_{i+1}=H\mid X_i=H)=0.98,
\]

\[
P(X_{i+1}=H\mid X_i=L)=0.30.
\]

If the machine is known to start at H, the probability of the sequence H, H, L, H is:

\[
P(H)\cdot P(H\mid H)\cdot P(L\mid H)\cdot P(H\mid L),
\]

where \(P(H)\) is the initial state probability according to the model. If the initial state is fixed at H, the first factor equals 1.

### 9.4. Language models and Naive Bayes

In sequence models, the chain rule decomposes the probability of a word sequence into conditional probabilities. A language model may approximate:

\[
P(w_1,\ldots,w_n)
\approx
\prod_{i=1}^{n}P(w_i\mid w_1,\ldots,w_{i-1}).
\]

In Naive Bayes, assuming features are conditionally independent given label \(Y\) allows writing:

\[
P(X_1,\ldots,X_m\mid Y)
=\prod_{j=1}^{m}P(X_j\mid Y).
\]

This is a modeling assumption that can simplify computation; real-world data does not necessarily satisfy it completely.

## 10. Combining the multiplication rule with total probability

### 10.1. Partitioning the sample space

Suppose \(B_1,\ldots,B_k\) is a partition of the sample space:

- The events are pairwise disjoint.
- Their union is the entire sample space.
- Each event has positive probability if the corresponding conditional probability is needed.

For an event A:

\[
A=(A\cap B_1)\cup\cdots\cup(A\cap B_k).
\]

These intersections are pairwise disjoint. By the addition rule and multiplication rule:

\[
\boxed{
P(A)=\sum_{i=1}^{k}P(B_i)P(A\mid B_i).
}
\]

This is the law of total probability.

### 10.2. Example: products from two production lines

A factory has two production lines:

- Line 1 produces 60% of the output, with a 2% defect rate.
- Line 2 produces 40% of the output, with a 5% defect rate.

Let \(D_1,D_2\) be the events that a product comes from each line, and \(L\) be the event that the product is defective.

\[
\begin{aligned}
P(L)
&=P(D_1)P(L\mid D_1)
+P(D_2)P(L\mid D_2)\\
&=0.6\cdot0.02+0.4\cdot0.05\\
&=0.032.
\end{aligned}
\]

The overall defect rate is 3.2%.

### 10.3. Bayes' theorem

From the multiplication rule:

\[
P(A\cap B)=P(A)P(B\mid A)
=P(B)P(A\mid B).
\]

If \(P(B)>0\), we have:

\[
\boxed{
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}.
}
\]

Combining with total probability, if \(B_1,\ldots,B_k\) is a partition:

\[
\boxed{
P(B_j\mid A)
=\frac{P(A\mid B_j)P(B_j)}
{\sum_{i=1}^{k}P(A\mid B_i)P(B_i)}.
}
\]

Bayes' theorem reverses the conditioning: from the probability of observing A given cause \(B_j\), we deduce the probability of the cause after observing A.

## 11. Multi-step verification example

### 11.1. Request processing pipeline

A request is processed through three steps:

- \(A\): the request passes authentication.
- \(B\): the request passes data validation, given that it passed authentication.
- \(C\): the request is processed successfully, given that it passed the first two steps.

Suppose:

\[
P(A)=0.95,\quad
P(B\mid A)=0.90,\quad
P(C\mid A\cap B)=0.98.
\]

The probability that the request passes the entire pipeline:

\[
\begin{aligned}
P(A\cap B\cap C)
&=0.95\cdot0.90\cdot0.98\\
&=0.8379.
\end{aligned}
\]

The overall success rate is 83.79%.

### 11.2. Why not multiply unconditional probabilities?

The information \(P(B\mid A)\) and \(P(C\mid A\cap B)\) already reflects the pipeline state at earlier steps. If replaced by \(P(B)\) or \(P(C)\), we would be using a different model and could ignore dependencies between steps.

### 11.3. Which step to improve?

If the step probabilities are:

\[
0.95,\quad0.90,\quad0.98,
\]

then the second step has the lowest pass rate. However, improvement priority should not rely solely on this number: one must consider bug-fixing costs, the step's impact on subsequent steps, and business goals.

## 12. System reliability models

### 12.1. Series system

A system with three components connected in series operates only if all three components operate. Let \(A_i\) be the event that component i operates:

\[
S=A_1\cap A_2\cap A_3.
\]

If the components operate independently with reliabilities \(p_1,p_2,p_3\), then:

\[
\boxed{P(S)=p_1p_2p_3.}
\]

If the components are dependent, the conditional chain must be used:

\[
P(S)=P(A_1)P(A_2\mid A_1)
P(A_3\mid A_1\cap A_2).
\]

### 12.2. Parallel system

A parallel system operates if at least one of the components operates:

\[
S=A_1\cup A_2\cup A_3.
\]

If the components are independent, the probability that the system fails is the probability that all fail:

\[
P(S^c)=\prod_{i=1}^{3}(1-p_i).
\]

Therefore:

\[
\boxed{
P(S)=1-\prod_{i=1}^{3}(1-p_i).
}
\]

One must not use the series system formula for a parallel system; the success conditions of the two structures differ.

### 12.3. Common-cause dependence

If multiple components are affected by the same power supply or environment, failure events can be dependent. Assuming independence can overestimate system reliability.

In that case, a common-cause variable must be modeled, or conditional probabilities given the power supply state must be used.

## 13. Strategy for solving problems with the multiplication rule

When encountering a problem with multiple simultaneous events, perform the following steps:

1. **Define events:** clearly write what \(A_i\) represents.
2. **Identify the intersection to compute:** which events must occur simultaneously?
3. **Choose an order:** choose a decomposition order that makes conditional probabilities easiest to compute.
4. **Write the chain before substituting numbers:** avoid confusing marginal probability with conditional probability.
5. **Identify known information:** after each step, update the space or state.
6. **Check denominators:** every conditional probability must have a condition occurring with positive probability.
7. **Use independence when justified:** replace \(P(B\mid A)\) with \(P(B)\) only if A and B are known or assumed to be independent.
8. **Add paths if needed:** if the result can occur through multiple mutually exclusive sequences, add the probability of each sequence.
9. **Check the result:** probabilities must lie in \([0,1]\) and agree with boundary cases.

## 14. Common mistakes

- **Confusing intersection with union:** the multiplication rule is used for events occurring together.
- **Multiplying marginal probabilities when events are dependent:** conditional probability must be used.
- **Reversing the conditioning:** \(P(A\mid B)\) generally differs from \(P(B\mid A)\).
- **Ignoring a zero denominator:** basic conditional probability is undefined if the conditioning event has probability 0.
- **Forgetting to update composition after drawing without replacement:** probability at a later step must be based on the remaining quantities.
- **Using pairwise independence instead of mutual independence:** three events can be pairwise independent yet not mutually independent.
- **Confusing conditional independence with ordinary independence:** an additional condition can change dependency relationships.
- **Adding non-disjoint paths:** one must avoid counting an outcome multiple times.
- **Forgetting branch probabilities in a tree:** the probability of a path is the product of branch probabilities, not their sum.
- **Assuming Markov property without basis:** reducing conditioning to the previous state is valid only when the model satisfies the Markov property.
- **Ignoring common causes:** components sharing an influence can be dependent.
- **Failing to define step order:** conditional formulas depend on the history that has occurred.

## 15. Self-check

1. How is the conditional probability \(P(A\mid B)\) defined?
2. State the multiplication rule for two events.
3. Write the chain rule for three events \(A,B,C\).
4. What assumption does the chain rule for \(n\) events need for the conditional probabilities to be defined?
5. Why does drawing without replacement create different conditional probabilities?
6. When can \(P(B\mid A)\) be replaced by \(P(B)\)?
7. Does pairwise independence guarantee mutual independence?
8. What does conditional independence mean?
9. In a probability tree, how is the probability of a path computed?
10. When multiple disjoint paths lead to the same outcome, what should be done?
11. How does the chain rule simplify for a first-order Markov sequence?
12. How do series and parallel systems differ in their success conditions?

**Suggested answers:**

1. \(P(A\mid B)=P(A\cap B)/P(B)\), with \(P(B)>0\).
2. \(P(A\cap B)=P(A)P(B\mid A)\), if \(P(A)>0\); the roles of A and B can also be swapped.
3. \(P(A\cap B\cap C)=P(A)P(B\mid A)P(C\mid A\cap B)\), when the necessary conditions have positive probability.
4. The prefix conditioning events in the denominators must have positive probability.
5. Because the previous outcome changes the composition of the remaining set.
6. When A and B are independent and the conditional probability is defined.
7. No. All subsets must be checked to establish mutual independence.
8. Once C is known, information B does not change the probability of A; \(P(A\cap B\mid C)=P(A\mid C)P(B\mid C)\).
9. Multiply the conditional probabilities written on each branch of the path.
10. Add the probabilities of the paths if they are mutually exclusive.
11. \(P(X_1,\ldots,X_n)=P(X_1)\prod_{i=2}^{n}P(X_i\mid X_{i-1})\).
12. Series requires all components to operate; parallel requires at least one component to operate.

## 16. Connections to subsequent topics

The multiplication rule shows how to compute the probability of simultaneous events. The chain rule extends that calculation to a multi-step sequence by conditioning each step on the entire prior history. Probability trees turn algebraic decomposition into a visual branching diagram, making it easy to see paths and update probabilities after each outcome.

Independence is a special assumption that simplifies a product of conditional probabilities into a product of marginal probabilities. Conditional independence, total probability, Bayes' theorem, and the Markov property extend this tool to data models, multi-stage systems, and prediction. When solving problems, always write the correct conditions before substituting numbers and explicitly state any independence assumptions if used.
