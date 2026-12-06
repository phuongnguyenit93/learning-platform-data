# Entropy and uncertainty of a distribution

When a system has many possible outcomes, we often want to know before observing it how uncertain the outcome still is. A distribution that concentrates almost all probability on one outcome gives us high predictability; a distribution that spreads probability evenly across many outcomes makes prediction harder. **Shannon entropy** is the quantity that measures the average uncertainty of a probability distribution.

Entropy does not merely count the number of possible outcomes. It also accounts for the probability of each outcome: rare outcomes carry more information when they appear, while nearly certain outcomes carry less information. This idea connects probability to data compression, coding, machine learning, and the analysis of stochastic systems.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Understanding entropy helps quantify the uncertainty of data, assess prediction difficulty, and explain why some representations can be compressed more effectively than others.

## 1. Amount of information of an outcome

Suppose a discrete random variable \(X\) can take value \(x\) with probability \(p(x)>0\). The **self-information** of outcome \(x\) is defined as:

\[
\boxed{I(x)=-\log_2 p(x).}
\]

The unit of information when using base-2 logarithm is the **bit**.

The rarer an outcome, the larger the amount of information upon observing it:

- If \(p(x)=1\), then \(I(x)=0\) bits: the outcome is already certain, and observing it brings no surprising information.
- If \(p(x)=1/2\), then \(I(x)=1\) bit.
- If \(p(x)=1/8\), then \(I(x)=3\) bits.

For example, if an error message appears in only 1 out of 16 runs, the self-information when that message appears is:

\[
I(\text{error})=-\log_2(1/16)=4\text{ bits}.
\]

Self-information is a quantity attached to a specific outcome. Entropy in the next section is the average of self-information over all possible outcomes.

## 2. Definition of Shannon entropy

Given a discrete random variable \(X\) with values \(x_1,\ldots,x_n\) and probabilities \(p_1,\ldots,p_n\), where:

\[
p_i\geq0,\qquad \sum_{i=1}^{n}p_i=1.
\]

The **Shannon entropy** of the distribution of \(X\) is:

\[
\boxed{
H(X)=-\sum_{i=1}^{n}p_i\log_2 p_i.
}
\]

Convention:

\[
0\log_2 0=0,
\]

following the limit \(\lim_{p\to0^+}p\log_2p=0\).

We can also write entropy as the expectation of self-information:

\[
\boxed{H(X)=E[I(X)]=E[-\log_2 p(X)].}
\]

Therefore, entropy measures the average amount of information received when observing an outcome generated from that distribution.

### Changing the logarithm base

- Using \(\log_2\): entropy is measured in bits.
- Using \(\ln\): entropy is measured in nats.
- Using \(\log_{10}\): entropy is measured in hartleys or dits.

Changing the base only changes the unit:

\[
H_{\ln}(X)=H_2(X)\ln2.
\]

In computer science and binary coding theory, the bit is usually the most convenient unit.

## 3. Examples of computing entropy

### Example 1: fair coin

A fair coin has two outcomes, heads and tails, each with probability \(1/2\):

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac12\log_2\frac12\\
&=\frac12+\frac12\\
&=1\text{ bit}.
\end{aligned}
\]

Before flipping, we have exactly 1 bit of uncertainty about the outcome.

### Example 2: biased coin

Suppose the probability of heads is \(0.9\), and the probability of tails is \(0.1\):

\[
\begin{aligned}
H(X)
&=-0.9\log_2(0.9)-0.1\log_2(0.1)\\
&\approx0.469\text{ bits}.
\end{aligned}
\]

The entropy is lower than 1 bit because heads is much more likely to appear. It is easier to predict the outcome than with a fair coin.

### Example 3: three state types

A service classifies requests into three states:

| State | Probability |
|---|---:|
| Success | 0.7 |
| Authentication error | 0.2 |
| Server error | 0.1 |

The entropy is:

\[
\begin{aligned}
H(X)
&=-0.7\log_2(0.7)
-0.2\log_2(0.2)
-0.1\log_2(0.1)\\
&\approx1.157\text{ bits}.
\end{aligned}
\]

If the three states had equal probabilities, the entropy would be:

\[
H(X)=\log_2 3\approx1.585\text{ bits}.
\]

The uniform distribution has higher entropy because it is harder to guess the next state.

### Example 4: four unequally likely outcomes

Given the distribution:

\[
(p_1,p_2,p_3,p_4)
=\left(\frac12,\frac14,\frac18,\frac18\right).
\]

We have:

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac14\log_2\frac14\\
&\quad-\frac18\log_2\frac18
-\frac18\log_2\frac18\\
&=\frac12+\frac12+\frac38+\frac38\\
&=1.75\text{ bits}.
\end{aligned}
\]

## 4. How does entropy measure uncertainty?

Entropy is the weighted average of self-information. A low-entropy distribution typically has one or a few outcomes accounting for most of the probability. A high-entropy distribution spreads probability more evenly across many outcomes.

~~~text
Phân phối tập trung                 Phân phối đều

Kết quả A: 0,90                    A: 0,25
Kết quả B: 0,05                    B: 0,25
Kết quả C: 0,03                    C: 0,25
Kết quả D: 0,02                    D: 0,25

Dễ dự đoán hơn                     Khó dự đoán hơn
Entropy thấp hơn                   Entropy cao hơn
~~~

Entropy does not say which outcome is semantically more valuable or important. It only describes the dispersion of probability under the chosen model.

### Zero entropy

If one outcome has probability 1 and all other outcomes have probability 0, then:

\[
H(X)=-1\log_2 1=0.
\]

There is no uncertainty left about the outcome.

### Maximum entropy at the uniform distribution

If \(X\) has \(n\) possible outcomes and all are equally probable:

\[
p_i=\frac1n,
\]

then:

\[
\begin{aligned}
H(X)
&=-\sum_{i=1}^{n}\frac1n\log_2\frac1n\\
&=\log_2 n.
\end{aligned}
\]

For a support of \(n\) outcomes, entropy does not exceed \(\log_2n\). Equality holds when the distribution is uniform over those outcomes.

## 5. Basic properties of entropy

For a discrete random variable with a finite number of values, entropy has the following important properties.

### Non-negativity

\[
\boxed{H(X)\geq0.}
\]

Since \(0\leq p_i\leq1\), we have \(\log_2p_i\leq0\), so each term \(-p_i\log_2p_i\) is non-negative.

### Bounded above by the logarithm of the number of outcomes

If \(X\) has at most \(n\) outcomes:

\[
\boxed{0\leq H(X)\leq\log_2 n.}
\]

The lower bound is achieved by a deterministic distribution; the upper bound is achieved when the distribution is uniform over \(n\) outcomes.

### Symmetry

Entropy depends only on the probabilities, not on the names or ordering assigned to the outcomes. Permuting the labels of the outcomes does not change the entropy.

### Continuity

Entropy changes continuously as the probabilities change. An outcome whose probability approaches 0 contributes an amount approaching 0 to the total entropy.

### Concavity

The entropy function is concave in the probability vector. Intuition: mixing distributions can make the resulting distribution more uncertain. Over the same set of outcomes, the uniform distribution is the point where the maximum is achieved.

## 6. Entropy of a binary variable

For a Bernoulli variable \(X\), the probability of success is \(p\) and the probability of failure is \(1-p\). The entropy is written:

\[
\boxed{
H_b(p)=-p\log_2p-(1-p)\log_2(1-p).
}
\]

Some values:

| \(p\) | \(H_b(p)\) |
|---:|---:|
| 0 | 0 bits |
| 0.1 | about 0.469 bits |
| 0.25 | about 0.811 bits |
| 0.5 | 1 bit |
| 0.75 | about 0.811 bits |
| 0.9 | about 0.469 bits |
| 1 | 0 bits |

Symmetric function:

\[
H_b(p)=H_b(1-p).
\]

Entropy reaches its maximum at \(p=1/2\), when the two outcomes are balanced. As \(p\) approaches 0 or 1, the outcome becomes nearly certain and the entropy approaches 0.

## 7. Joint entropy of two variables

For two discrete random variables \(X,Y\), the joint distribution is:

\[
p(x,y)=P(X=x,Y=y).
\]

**Joint entropy** is defined as:

\[
\boxed{
H(X,Y)=-\sum_x\sum_y p(x,y)\log_2p(x,y).
}
\]

It measures the average uncertainty when needing to know both \(X\) and \(Y\) simultaneously.

If \(X,Y\) are independent:

\[
p(x,y)=p_X(x)p_Y(y),
\]

then:

\[
\boxed{H(X,Y)=H(X)+H(Y).}
\]

### Example of two independent coin flips

Two fair coins are flipped independently. Each coin has an entropy of 1 bit. There are four equally likely pairs of outcomes, so:

\[
H(X,Y)=\log_2 4=2\text{ bits}.
\]

This result equals:

\[
H(X)+H(Y)=1+1=2\text{ bits}.
\]

If the two variables are dependent, the joint entropy is in general not equal to the sum of the individual entropies.

## 8. Conditional entropy

The **conditional entropy** of \(Y\) given \(X\), denoted \(H(Y\mid X)\), measures the remaining uncertainty about \(Y\) after \(X\) has been observed.

Definition:

\[
\boxed{
H(Y\mid X)=\sum_x p_X(x)H(Y\mid X=x).
}
\]

Where:

\[
H(Y\mid X=x)
=-\sum_y p(y\mid x)\log_2p(y\mid x).
\]

In other words, we compute the entropy of \(Y\) within each conditional group \(X=x\), and then average according to the probability of each value \(x\).

### Example

Suppose \(X\) is a sensor state and \(Y\) is an alert state. If \(X\) is known exactly, the system can predict \(Y\) better. Then the conditional entropy \(H(Y\mid X)\) can be smaller than the initial entropy \(H(Y)\).

If \(Y\) is completely determined by \(X\), then:

\[
H(Y\mid X)=0.
\]

If \(X\) and \(Y\) are independent, knowing \(X\) does not help predict \(Y\), so:

\[
H(Y\mid X)=H(Y).
\]

## 9. Chain rule of entropy

Joint entropy can be decomposed into the entropy of one variable plus the conditional entropy of the remaining variable:

\[
\boxed{H(X,Y)=H(X)+H(Y\mid X).}
\]

Similarly:

\[
H(X,Y)=H(Y)+H(X\mid Y).
\]

This is the **chain rule**.

### Interpretation

To fully describe the pair \((X,Y)\), we can:

1. Describe \(X\), needing on average \(H(X)\) bits.
2. After knowing \(X\), describe the remaining uncertainty of \(Y\), needing on average \(H(Y\mid X)\) bits.

The sum of the two parts equals the joint entropy.

### Example

A system has \(X\) as the request type and \(Y\) as the processing status. If the request type is known, the processing status may be easier to predict. The chain rule gives:

\[
H(X,Y)=H(X)+H(Y\mid X).
\]

We do not need to assume \(X\) and \(Y\) are independent to use this rule.

## 10. Knowing more information does not increase average conditional entropy

For discrete variables with finite entropy:

\[
\boxed{H(Y\mid X)\leq H(Y).}
\]

On average, observing \(X\) does not increase the remaining uncertainty about \(Y\). Equality holds when \(X\) and \(Y\) are independent.

This result does not mean that every specific observation decreases entropy. For a particular value \(x\), the entropy \(H(Y\mid X=x)\) may be larger or smaller than \(H(Y)\). The inequality is about the average over all values of \(X\).

## 11. Mutual information

The **mutual information** between \(X\) and \(Y\) measures the average amount of information that knowing one variable provides about the other:

\[
\boxed{
I(X;Y)=H(Y)-H(Y\mid X).
}
\]

By the chain rule:

\[
I(X;Y)=H(X)+H(Y)-H(X,Y).
\]

We also have:

\[
I(X;Y)=I(Y;X).
\]

For discrete variables:

\[
\boxed{I(X;Y)\geq0.}
\]

If \(X,Y\) are independent then \(I(X;Y)=0\). Conversely, for discrete distributions, mutual information is 0 if and only if the two variables are independent.

### Example

If \(Y=X\), meaning the two variables contain the same information, then:

\[
H(Y\mid X)=0
\]

and:

\[
I(X;Y)=H(Y).
\]

Knowing \(X\) allows \(Y\) to be determined completely.

Mutual information is used in feature selection, analyzing dependencies between input variables and classification labels, as well as evaluating the amount of information an observation provides.

## 12. Entropy and data coding

Entropy is directly connected to the limits of data compression.

Suppose a source emits discrete symbols with probabilities \(p_i\). If symbols are encoded using a binary code, a frequently occurring symbol can be assigned a shorter bit string, while a rare symbol can use a longer bit string.

Entropy:

\[
H(X)=-\sum_i p_i\log_2p_i
\]

is a lower bound on the average code length of a uniquely decodable binary code, in particular a prefix code:

\[
\boxed{H(X)\leq L,}
\]

where \(L\) is the average number of bits per symbol.

With an optimal prefix code, one can achieve:

\[
H(X)\leq L<H(X)+1.
\]

Huffman coding is a method for constructing a prefix code with optimal average length within the class of binary prefix codes for a known symbol distribution.

### Intuitive example

Suppose a source emits symbol A with probability 0.9 and B with probability 0.1. With exactly two symbols, a prefix code for each individual symbol requires at least one bit, whereas the source entropy is only about 0.469 bits per symbol. To approach the entropy limit, we encode blocks of symbols rather than encoding each symbol individually.

This shows that entropy sets a theoretical limit for average compression over long sequences, rather than meaning every single symbol can use less than one bit in a binary prefix code.

## 13. Entropy of continuous variables and differential entropy

For a continuous random variable \(X\) with density \(f_X(x)\), the corresponding quantity is called **differential entropy**:

\[
\boxed{
h(X)=-\int_{-\infty}^{\infty}
f_X(x)\log_2 f_X(x)\,dx.
}
\]

Differential entropy has a form similar to discrete entropy, but has important differences:

- It can be negative.
- Its value depends on the unit of measurement and scaling transformations.
- It cannot be interpreted directly as the number of bits needed to encode an exact continuous value.
- It should not be compared directly with discrete entropy without specifying the quantization method or coding model.

### Example: continuous uniform distribution

If \(X\) is uniformly distributed on the interval \([a,b]\), with \(b>a\), then:

\[
f_X(x)=\frac1{b-a},\qquad a\leq x\leq b.
\]

Differential entropy:

\[
\begin{aligned}
h(X)
&=-\int_a^b\frac1{b-a}
\log_2\frac1{b-a}\,dx\\
&=\log_2(b-a).
\end{aligned}
\]

If the interval length is smaller than 1 in the units used, this value is negative. That does not contradict the non-negativity of discrete entropy because it is a different quantity.

### Example: normal distribution

If \(X\sim\mathcal N(\mu,\sigma^2)\), the differential entropy is:

\[
\boxed{
h(X)=\frac12\log_2(2\pi e\sigma^2).
}
\]

Within the same normal distribution family, a larger variance gives a larger differential entropy. However, changing units from seconds to milliseconds changes the value of differential entropy; therefore it must be interpreted in the same unit of measurement.

### Change of units

If \(Y=aX+b\) with \(a\neq0\), then:

\[
h(Y)=h(X)+\log_2|a|.
\]

A translation \(b\) does not change differential entropy, whereas scaling changes the entropy. This is why differential entropy is not invariant like discrete entropy under arbitrary changes of variable.

## 14. Entropy is not the same as variance

Entropy and variance both describe an aspect of a distribution, but measure different things:

| Criterion | Entropy | Variance |
|---|---|---|
| Measures | Average uncertainty of outcomes | Dispersion around the expectation |
| Definition | \(-\sum p_i\log p_i\) | \(E[(X-E[X])^2]\) |
| Dependence on value labels | Depends only on probabilities | Depends on numerical distances between values |
| Unit | Bits or nats for discrete variables | Squared unit of \(X\) |
| Deterministic distribution | Equals 0 | Equals 0 |

For example, two variables with the same probabilities assigned to different numerical values will have the same entropy, while their variances can differ greatly. Entropy cares about the probabilities of labels; variance cares about the distances between numerical values.

Therefore, variance cannot replace entropy when measuring the uncertainty of a categorical distribution.

## 15. Computing entropy programmatically

Given a discrete probability vector, we can compute entropy by summing the terms with positive probability.

~~~python
import math

def shannon_entropy(probabilities):
    if any(p < 0 for p in probabilities):
        raise ValueError("Probabilities must be non-negative")

    total = sum(probabilities)
    if not math.isclose(total, 1.0, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError("Probabilities must sum to 1")

    return -sum(
        p * math.log2(p)
        for p in probabilities
        if p > 0
    )

print(shannon_entropy([0.5, 0.5]))       # 1.0
print(shannon_entropy([0.9, 0.1]))       # approximately 0.469
print(shannon_entropy([0.7, 0.2, 0.1]))  # approximately 1.157
~~~

The positive-probability condition avoids computing \(\log_2 0\). The function also checks that probabilities are non-negative and sum to 1 within an acceptable floating-point tolerance.

The time complexity is \(O(n)\) for \(n\) probability elements; auxiliary memory is \(O(1)\) excluding the storage for the input and summation generator.

## 16. Applications in computer science

### Uncertainty of classification labels

A classification model outputs a probability vector over classes. Low entropy means the model concentrates probability on a few classes; high entropy means the prediction is more dispersed.

For example:

- \((0.98,0.01,0.01)\): low entropy, the model leans strongly toward the first class.
- \((1/3,1/3,1/3)\): highest entropy among three classes, the model does not lean toward any class.

Entropy reflects the dispersion of predicted probabilities, and does not by itself prove that the prediction is correct or well-calibrated.

### Choosing questions in decision trees

In decision trees, an attribute can split data into groups. We can evaluate the reduction in entropy after splitting:

\[
\operatorname{Gain}(Y;A)
=H(Y)-H(Y\mid A).
\]

This quantity is the mutual information between label \(Y\) and attribute \(A\). A split with large information gain reduces the average uncertainty about the label significantly.

### Data compression

Symbol frequencies determine the entropy of a source. Coding algorithms such as Huffman coding exploit the distribution to assign short codes to common symbols and long codes to rare symbols, reducing average code length.

### Analysis of randomness

Entropy can describe the uncertainty of the output of a randomized algorithm, a number generator, or a state in a system. When the distribution is concentrated, the output is easier to predict; when the distribution is nearly uniform, uncertainty is higher.

### Security and unpredictability

If a key is generated uniformly from \(N\) possibilities, the entropy of the distribution is:

\[
H=\log_2N\text{ bits}.
\]

This is a way to quantify the uncertainty of a key under the generation model. If a key is chosen by humans or has a non-uniform distribution, the actual entropy can be much lower than the number of bits in the character string. The entropy of a distribution also does not replace analyzing implementation vulnerabilities or attack methods.

## 17. Procedure for reading and computing entropy

When given a distribution, follow these steps:

1. List the possible outcomes and their corresponding probabilities.
2. Check that all probabilities are non-negative and sum to 1.
3. Choose the logarithm base matching the desired unit.
4. Omit terms with probability 0 using the convention \(0\log 0=0\).
5. Compute each term \(-p_i\log p_i\).
6. Sum the terms to obtain the entropy.
7. Compare against the bound \(\log_2n\), where \(n\) is the number of possible outcomes.
8. Interpret the result as the average amount of information or the uncertainty level of the distribution.

If the problem involves conditioning, clearly identify whether you are computing joint entropy \(H(X,Y)\), conditional entropy \(H(Y\mid X)\), or mutual information \(I(X;Y)\). For continuous variables, distinguish differential entropy from discrete entropy.

## 18. Common mistakes

- **Confusing self-information with entropy:** \(-\log_2p(x)\) corresponds to one outcome; entropy is the average over the entire distribution.
- **Using a positive sign in front of the sum:** the formula is \(-\sum p_i\log p_i\).
- **Forgetting the logarithm base:** base 2 gives bits, natural logarithm gives nats.
- **Failing to handle zero probabilities:** use the convention \(0\log 0=0\), do not compute \(\log 0\) directly.
- **Thinking entropy equals the number of outcomes:** entropy also depends on the probabilities; only for a uniform distribution over \(n\) outcomes does it equal \(\log_2n\).
- **Treating high entropy as a good predictive model:** entropy only measures dispersion, not accuracy.
- **Confusing entropy with variance:** entropy does not use numerical distances between labels.
- **Applying the non-negativity of discrete entropy to differential entropy:** differential entropy can be negative.
- **Ignoring assumptions when interpreting coding entropy:** coding bounds depend on the code type and how the source is represented.
- **Treating key entropy by length as actual entropy:** the generation distribution is needed, not just the number of characters or possible symbols.

## 19. Self-check exercises

**Exercise 1.** A fair coin has two outcomes, heads and tails. Compute the entropy of the outcome.

**Exercise 2.** A variable has two outcomes with probabilities \(0.8\) and \(0.2\). Compute the approximate entropy in bits.

**Exercise 3.** A variable has four equally likely outcomes. What is the entropy?

**Exercise 4.** Given the distribution \((1/2,1/4,1/8,1/8)\). Compute the entropy.

**Exercise 5.** A variable has at most 8 outcomes. State the possible range of values of entropy in bits.

**Exercise 6.** If \(Y\) is completely determined by \(X\), what is the value of \(H(Y\mid X)\)?

**Exercise 7.** If \(X,Y\) are independent and have finite entropy, write the formula for joint entropy.

**Exercise 8.** With \(H(Y)=2.4\) bits and \(H(Y\mid X)=0.9\) bits, compute \(I(X;Y)\).

**Exercise 9.** Why can differential entropy be negative while discrete entropy is non-negative?

**Exercise 10.** A classifier outputs three-class probabilities \((1/3,1/3,1/3)\). Does this distribution have high or low entropy compared to distributions over the same three classes?

### Suggested answers

1. \(H=-2(1/2)\log_2(1/2)=1\) bit.
2. \(H=-0.8\log_2(0.8)-0.2\log_2(0.2)\approx0.722\) bits.
3. \(H=\log_2 4=2\) bits.
4. \(H=1.75\) bits.
5. \(0\leq H(X)\leq\log_2 8=3\) bits.
6. \(H(Y\mid X)=0\), because knowing \(X\) determines \(Y\).
7. \(H(X,Y)=H(X)+H(Y)\).
8. \(I(X;Y)=H(Y)-H(Y\mid X)=2.4-0.9=1.5\) bits.
9. Differential entropy integrates a continuous density, depends on the unit of measurement, and does not share the same non-negativity property as a discrete probability sum.
10. Highest: the uniform distribution achieves entropy \(\log_2 3\), which is greater than or equal to the entropy of any distribution over three classes.

## Conclusion

Shannon entropy \(H(X)=-\sum_i p_i\log_2p_i\) is the average amount of information of an outcome and is a measure of the uncertainty of a discrete distribution. Entropy equals 0 when the outcome is determined, and reaches its maximum \(\log_2n\) when the distribution is uniform over \(n\) outcomes. Joint entropy, conditional entropy, and mutual information describe how the information of variables relates to one another. In coding, entropy sets a lower bound on average code length; in machine learning, it helps measure prediction uncertainty and uncertainty reduction after splitting data. When working with continuous variables, one must distinguish differential entropy from discrete entropy because differential entropy can be negative and depends on the unit of measurement.
