# Cross-entropy and distributional mismatch

## 1. From entropy to cross-entropy

In information theory, **entropy** measures the average uncertainty of a random variable. For a discrete distribution \(P=(p_1,\ldots,p_m)\), Shannon entropy is defined by

\[
\boxed{H(P)=-\sum_{i=1}^{m}p_i\log p_i.}
\]

Convention \(0\log0=0\). If base-2 logarithm is used, the unit is bits; if natural logarithm \(\ln\) is used, the unit is nats.

In many problems, we know that data is generated according to a distribution \(P\), but we use a model distribution \(Q=(q_1,\ldots,q_m)\) to predict or encode the data. In this setting, the key quantity is **cross-entropy**:

\[
\boxed{H(P,Q)=-\sum_{i=1}^{m}p_i\log q_i.}
\]

Here:

- \(P\) is the true distribution or target distribution, used for taking the average.
- \(Q\) is the model distribution that we use for prediction or encoding.
- \(H(P,Q)\) is the average amount of information that model \(Q\) assigns to an outcome generated under \(P\).

Entropy \(H(P)\) evaluates the uncertainty when describing data using the distribution \(P\) itself. Cross-entropy \(H(P,Q)\) evaluates the average cost when data follows \(P\) but we use \(Q\) to describe it.

If there exists an index \(i\) such that \(p_i>0\) while \(q_i=0\), cross-entropy equals \(+\infty\): the model assigns probability 0 to an outcome that can still occur under the true distribution. Terms with \(p_i=0\) are taken to contribute 0.

## 2. Decomposing cross-entropy into entropy and KL divergence

An important way to understand cross-entropy is to decompose it into the entropy of the true distribution and the **Kullback–Leibler divergence** (KL divergence):

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q).}
\]

For discrete distributions,

\[
D_{\mathrm{KL}}(P\|Q)
=\sum_{i=1}^{m}p_i\log\frac{p_i}{q_i}.
\]

We can prove this directly:

\[
\begin{aligned}
H(P)+D_{\mathrm{KL}}(P\|Q)
&=-\sum_i p_i\log p_i
+\sum_i p_i\log\frac{p_i}{q_i}\\
&=-\sum_i p_i\log q_i\\
&=H(P,Q).
\end{aligned}
\]

This identity shows that cross-entropy consists of two parts:

- \(H(P)\): the inherent uncertainty of the data under the true distribution.
- \(D_{\mathrm{KL}}(P\|Q)\): the extra cost incurred because the model uses \(Q\) instead of \(P\).

If \(P\) is held fixed, entropy \(H(P)\) does not depend on the model \(Q\). Therefore, minimizing cross-entropy with respect to \(Q\) is equivalent to minimizing \(D_{\mathrm{KL}}(P\|Q)\).

### 2.1. KL divergence is non-negative

For distributions on the same value domain with \(P\) absolutely continuous with respect to \(Q\), we have Gibbs' inequality:

\[
\boxed{D_{\mathrm{KL}}(P\|Q)\ge0.}
\]

Equality holds if and only if \(P=Q\) on the possible outcomes (considering discrete distributions on the same space).

Non-negativity can be seen using the inequality \(\ln u\le u-1\). For indices with \(p_i>0\) and \(q_i>0\),

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=-\sum_i p_i\ln\frac{q_i}{p_i}\\
&\ge-\sum_i p_i\left(\frac{q_i}{p_i}-1\right)\\
&=1-\sum_{i:p_i>0}q_i\\
&\ge0.
\end{aligned}
\]

If \(q_i=0\) where \(p_i>0\), KL divergence is infinite and still non-negative. The condition for achieving equality requires the two distributions to coincide.

From the cross-entropy decomposition and the non-negativity of KL divergence:

\[
\boxed{H(P,Q)\ge H(P).}
\]

A model using \(Q\) cannot achieve a smaller average information cost than using \(P\) itself, when both quantities are defined under the same conditions and have finite values.

## 3. Numerical example: uniform model predicting a skewed dataset

Suppose a variable has two outcomes \(A,B\), and the true distribution is

\[
P(A)=0.7,\qquad P(B)=0.3.
\]

A model predicts both outcomes with equal probability:

\[
Q(A)=0.5,\qquad Q(B)=0.5.
\]

Using base-2 logarithm, the entropy of the true distribution is

\[
\begin{aligned}
H(P)
&=-0.7\log_2 0.7
-0.3\log_2 0.3\\
&\approx0.8813\text{ bits}.
\end{aligned}
\]

Cross-entropy when using model \(Q\):

\[
\begin{aligned}
H(P,Q)
&=-0.7\log_2 0.5
-0.3\log_2 0.5\\
&=1\text{ bit}.
\end{aligned}
\]

Therefore,

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=H(P,Q)-H(P)\\
&\approx1-0.8813\\
&=0.1187\text{ bits}.
\end{aligned}
\]

The \(0.1187\) bits portion is the extra cost due to the model using the uniform distribution instead of the true distribution. If the model uses the exact \(Q=P\), KL divergence equals 0 and cross-entropy equals the entropy of \(P\).

## 4. Directed distributional mismatch

KL divergence is often used to measure the mismatch between two distributions, but it is **not a metric distance**. In particular, it is not symmetric:

\[
D_{\mathrm{KL}}(P\|Q)
\ne D_{\mathrm{KL}}(Q\|P)
\]

in general.

In the example above, if we reverse the roles of the two distributions:

\[
\begin{aligned}
D_{\mathrm{KL}}(Q\|P)
&=0.5\log_2\frac{0.5}{0.7}
+0.5\log_2\frac{0.5}{0.3}\\
&\approx0.1260\text{ bits}.
\end{aligned}
\]

This value differs from \(D_{\mathrm{KL}}(P\|Q)\approx0.1187\) bits. Therefore, when using the notation \(D_{\mathrm{KL}}(P\|Q)\), one must state clearly which distribution is the averaging distribution and which is the reference distribution.

Asymmetry is also manifested in the support condition. If \(P\) assigns positive probability to an outcome to which \(Q\) assigns probability 0, \(D_{\mathrm{KL}}(P\|Q)\) is infinite. Reversing the direction may give a finite value if \(Q\) does not place probability where \(P\) is 0.

KL divergence also does not satisfy the triangle inequality, so it should not be called a distance in the strict mathematical sense. Calling it a "divergence" reflects the properties of this quantity more accurately.

## 5. The direction of KL divergence affects how distributions are compared

The two directions \(D_{\mathrm{KL}}(P\|Q)\) and \(D_{\mathrm{KL}}(Q\|P)\) can emphasize different forms of mismatch.

- \(D_{\mathrm{KL}}(P\|Q)\) averages under \(P\). Any region with substantial probability under \(P\) that is ignored by \(Q\) is heavily penalized; if \(Q=0\) in that region, the value is infinite.
- \(D_{\mathrm{KL}}(Q\|P)\) averages under \(Q\). Regions where model \(Q\) places probability while \(P\) is near 0 can be heavily penalized.

Therefore, the choice of KL direction must match the question. When evaluating a predictive model on data generated under \(P\), the natural quantity in the cross-entropy decomposition is \(D_{\mathrm{KL}}(P\|Q)\).

A commonly used symmetric quantity is the **Jensen–Shannon divergence**:

\[
\operatorname{JS}(P,Q)
=\frac12D_{\mathrm{KL}}(P\|M)
+\frac12D_{\mathrm{KL}}(Q\|M),
\qquad
M=\frac12(P+Q).
\]

Jensen–Shannon divergence is symmetric and finite for two discrete distributions on the same space when using base-2 logarithm. Its square root is a metric. However, in standard classification model training, the cross-entropy loss function is usually used directly because of its clear connection to log-likelihood.

## 6. Cross-entropy in multi-class classification

In a classification problem with \(m\) classes, the true label can be represented by a one-hot vector \(y=(y_1,\ldots,y_m)\), where \(y_i=1\) at the true class and 0 at the remaining classes. The model returns a predicted distribution \(q=(q_1,\ldots,q_m)\).

Cross-entropy for one sample is

\[
\boxed{
L_{\mathrm{CE}}(y,q)
=-\sum_{i=1}^{m}y_i\log q_i.
}
\]

With a one-hot label, only the term for the true class remains:

\[
\boxed{L_{\mathrm{CE}}=-\log q_{\text{true}}.}
\]

For example, if the model predicts probability \(0.9\) for the true class, the loss is \(-\ln0.9\approx0.1054\) nats. If it only predicts probability \(0.2\) for the true class, the loss is \(-\ln0.2\approx1.6094\) nats. The model is penalized much more when it assigns low probability to the actual label.

If the label is a soft distribution \(p=(p_1,\ldots,p_m)\), such as smoothed labels or representations of multiple degrees of class membership, the loss is

\[
L_{\mathrm{CE}}(p,q)
=-\sum_{i=1}^{m}p_i\log q_i.
\]

This is precisely the cross-entropy between the target distribution and the predicted distribution.

### 6.1. Loss over a dataset

Given \(n\) samples with one-hot labels \(y^{(1)},\ldots,y^{(n)}\), the model predicts \(q^{(j)}\) for sample \(j\). The average cross-entropy is

\[
\boxed{
\mathcal L_{\mathrm{CE}}
=-\frac1n\sum_{j=1}^{n}
\sum_{i=1}^{m}y_i^{(j)}\log q_i^{(j)}.
}
\]

For hard labels, the formula simplifies to

\[
\mathcal L_{\mathrm{CE}}
=-\frac1n\sum_{j=1}^{n}
\log q_{\text{true label of sample }j}^{(j)}.
\]

Minimizing this loss encourages the model to assign high probability to the true class. It evaluates the quality of probability predictions, not merely whether the class with the highest probability matches the label.

### 6.2. Connection to maximum likelihood

Suppose observed labels are conditionally independent given the inputs and model parameters \(\theta\). The model predicts \(q_\theta(y_j\mid x_j)\). The likelihood of all labels is

\[
L(\theta)=\prod_{j=1}^{n}q_\theta(y_j\mid x_j).
\]

Average negative log-likelihood:

\[
-\frac1n\log L(\theta)
=-\frac1n\sum_{j=1}^{n}
\log q_\theta(y_j\mid x_j).
\]

This is precisely the average cross-entropy for one-hot labels. Therefore, minimizing cross-entropy is equivalent to maximizing the log-likelihood of the classification model on the dataset, when using the same model and sampling scheme.

## 7. Binary cross-entropy

For a binary classification problem, the label is \(y\in\{0,1\}\) and the model predicts probability \(q=P(Y=1\mid x)\). The target distribution is \((y,1-y)\) when \(y\) is a hard label. The binary cross-entropy (BCE) loss is

\[
\boxed{
L_{\mathrm{BCE}}(y,q)
=-y\log q-(1-y)\log(1-q).
}
\]

Two cases:

- If \(y=1\), the loss is \(-\log q\).
- If \(y=0\), the loss is \(-\log(1-q)\).

For example, with \(y=1\), predicting \(q=0.8\) gives loss \(-\ln0.8\approx0.2231\) nats. Predicting \(q=0.1\) gives loss \(-\ln0.1\approx2.3026\) nats, because the model is very confident in the wrong class.

Over \(n\) samples, the average BCE is

\[
\mathcal L_{\mathrm{BCE}}
=-\frac1n\sum_{j=1}^{n}
\left[
y_j\log q_j+(1-y_j)\log(1-q_j)
\right].
\]

BCE is the two-class special case of multi-class cross-entropy.

## 8. Numerical stability when computing cross-entropy

If a model outputs logits \(z_1,\ldots,z_m\), the softmax probabilities are

\[
q_i=\frac{e^{z_i}}{\sum_{k=1}^{m}e^{z_k}}.
\]

For true label \(c\), the cross-entropy loss can be written directly from logits:

\[
\boxed{
-\log q_c
=\log\left(\sum_{k=1}^{m}e^{z_k}\right)-z_c.
}
\]

When computing on a computer, one should not always compute softmax and then take the log, because exponentials can overflow or very small probabilities can round to 0. A stable approach is to use the log-sum-exp function:

\[
\operatorname{LSE}(z)
=a+\log\sum_{k=1}^{m}e^{z_k-a},
\qquad a=\max_k z_k.
\]

Then the loss equals \(\operatorname{LSE}(z)-z_c\). Subtracting the maximum value \(a\) does not change the mathematical result, but keeps the exponentials within a safer range.

In practical implementations, one should use the machine learning library's combined loss function from logits if available. If computing probabilities manually, zero values and appropriate numerical limits must be handled; one should not silently replace all probabilities with an arbitrary constant without understanding the effect on the optimization objective.

## 9. Coding and the meaning of cross-entropy cost

In information coding, if a source generates symbols according to distribution \(P\), while the code is designed according to distribution \(Q\), the ideal average code length is the cross-entropy \(H(P,Q)\) when using a code optimal for \(Q\) under suitable coding conditions.

If the true source distribution is used, the ideal average cost is \(H(P)\). The extra cost due to the mismatched model is

\[
H(P,Q)-H(P)=D_{\mathrm{KL}}(P\|Q).
\]

For example, if actual data appears according to \(P\) but we design the code according to \(Q\), the more the model differs from the source, the higher the average cost grows. With integer-length codes, there can also be a rounding cost due to code-length constraints, yet cross-entropy remains the fundamental average information quantity.

In machine learning, the interpretation is analogous: a probabilistic model that poorly fits the true data receives a larger average log loss.

## 10. Continuous distributions and cross-entropy

For two continuous distributions with densities \(p(x)\) and \(q(x)\), cross-entropy is written

\[
H(P,Q)=-\int p(x)\log q(x)\,dx.
\]

KL divergence:

\[
D_{\mathrm{KL}}(P\|Q)
=\int p(x)\log\frac{p(x)}{q(x)}\,dx.
\]

If the integrals are well-defined and \(P\) is absolutely continuous with respect to \(Q\), we still have the decomposition

\[
H(P,Q)=h(P)+D_{\mathrm{KL}}(P\|Q),
\]

where \(h(P)=-\int p(x)\log p(x)\,dx\) is differential entropy.

Note that differential entropy differs from discrete entropy: it can be negative and depends on the unit of measurement of the variable. Therefore, one should not mechanically apply every interpretation of discrete entropy to differential entropy. KL divergence remains non-negative and does not depend on unit changes in the same way differential entropy does.

## 11. Common misconceptions

- **Confusing entropy with cross-entropy:** entropy uses distribution \(P\) in both places; cross-entropy draws data from \(P\) but evaluates it using probabilities \(Q\).
- **Treating cross-entropy as a symmetric distance:** \(H(P,Q)\) and \(H(Q,P)\) generally differ.
- **Thinking KL divergence is a metric:** KL is not symmetric and does not satisfy the triangle inequality.
- **Ignoring the direction of KL:** \(D_{\mathrm{KL}}(P\|Q)\) averages under \(P\), while \(D_{\mathrm{KL}}(Q\|P)\) averages under \(Q\).
- **Letting a model assign probability 0 to a possible outcome:** this makes cross-entropy and KL in the corresponding direction infinite.
- **Evaluating classification solely by accuracy:** two models with the same predicted labels but different confidence probabilities can have very different cross-entropies.
- **Computing softmax then log unstably:** use log-softmax or log-sum-exp to avoid overflow and underflow.
- **Confusing base-2 log with natural log:** numerical values change with the log base; base 2 gives bits, natural log gives nats.

## 12. Self-check exercises

**Exercise 1.** Given \(P=(0.8,0.2)\) and \(Q=(0.6,0.4)\). Write the formulas for entropy \(H(P)\), cross-entropy \(H(P,Q)\), and KL divergence \(D_{\mathrm{KL}}(P\|Q)\). Explain the relationship among the three quantities.

**Exercise 2.** Why can \(D_{\mathrm{KL}}(P\|Q)\) be infinite if there exists an outcome with \(p_i>0\) but \(q_i=0\)?

**Exercise 3.** A classification problem has true label class 2. Two models predict class 2 probabilities of 0.9 and 0.3, respectively. Compare their cross-entropy losses using the natural logarithm.

**Exercise 4.** Prove that minimizing cross-entropy with respect to \(Q\) is equivalent to minimizing \(D_{\mathrm{KL}}(P\|Q)\) when \(P\) is fixed.

**Exercise 5.** Distinguish \(D_{\mathrm{KL}}(P\|Q)\) and \(D_{\mathrm{KL}}(Q\|P)\). Why can the two distributions not be swapped arbitrarily?

**Exercise 6.** For the binary problem, write the binary cross-entropy formula and explain the two cases: label 0 and label 1.

**Check answers:**

- Exercise 1:

\[
H(P)=-0.8\log 0.8-0.2\log 0.2,
\]

\[
H(P,Q)=-0.8\log 0.6-0.2\log 0.4,
\]

\[
D_{\mathrm{KL}}(P\|Q)
=0.8\log\frac{0.8}{0.6}
+0.2\log\frac{0.2}{0.4}.
\]

The three quantities satisfy \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\).

- Exercise 2: When \(p_i>0\) but \(q_i=0\), the model assigns probability 0 to a possible outcome. The term \(p_i\log(p_i/q_i)\) is understood as \(+\infty\).
- Exercise 3: With natural log, the first model has loss \(-\ln0.9\approx0.1054\) nats; the second model has loss \(-\ln0.3\approx1.2040\) nats. The first model assigns higher probability to the true class and thus has lower loss.
- Exercise 4: Because \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\) and \(H(P)\) does not depend on \(Q\), the two optimization problems have the same solution in \(Q\).
- Exercise 5: KL in direction \(P\|Q\) takes the expectation of the log-ratio under \(P\); direction \(Q\|P\) takes the expectation under \(Q\). The two values generally differ, especially when the two distributions have different supports.
- Exercise 6:

\[
L_{\mathrm{BCE}}(y,q)
=-y\log q-(1-y)\log(1-q).
\]

If \(y=1\), the loss is \(-\log q\); if \(y=0\), the loss is \(-\log(1-q)\).

Cross-entropy evaluates the cost of describing data from a target distribution using a model distribution. The decomposition \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\) shows that the excess over optimal entropy is precisely the divergence between the two distributions. This connection explains why cross-entropy is widely used in information coding, distribution estimation, and training classification models.
