# Connections among information, probability, and representation

A rare message usually surprises us more than a message that appears frequently. In information theory, this intuition is described by a quantitative measure: the smaller the probability, the larger the self-information of the outcome. When considering the entire data source, the expectation of self-information forms entropy. Entropy in turn sets a fundamental limit on the average number of symbols needed to represent data without losing information.

The connection between probability and representation appears clearly in data compression. Frequently occurring symbols can be assigned short codes; rarer symbols usually require longer codes. A good encoding scheme exploits the probability distribution of the source to reduce average length, yet cannot compress every source below entropy while still preserving information under the model's assumptions.

This lesson belongs to the **Information Theory** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Explain why the probability of an outcome determines the self-information of that outcome.
- Compute self-information using logarithms and convert among bits, nats, and Hartley units.
- Define entropy as the expected self-information of a discrete source.
- Distinguish the information content of a single outcome from the average uncertainty of a source.
- Compute entropy, conditional entropy, and mutual information from probability distributions.
- Explain why one-to-one representations preserve information, while merging or data loss can reduce information.
- Compare fixed-length codes and variable-length codes.
- Use Kraft's inequality and the entropy bound to evaluate a code.
- Explain how probabilities guide the choice of code lengths, as well as the effect of a mismatched probability model.
- Recognize trade-offs among compression, decodability, latency, and simplicity of representation.

## 1. Data, information, and representation

Three concepts often appear together yet have different meanings.

- **Data** consists of symbols or values that are recorded, transmitted, or stored.
- **Information** describes the extent to which an outcome reduces uncertainty about the matter under consideration.
- **Representation** is the way an alphabet, string of symbols, or structure is used to encode data.

For example, a system logs server status with two values "OK" and "ERROR". If almost every log entry is "OK", seeing "OK" is less surprising than seeing "ERROR". However, when storing them, we still have to choose how to represent the two states: using a single bit, using character strings, or using a format with additional timestamp and server ID fields.

Information theory connects these three concepts:

1. Probability describes how frequently each outcome occurs.
2. Self-information measures the surprise of an outcome according to that probability.
3. Entropy averages self-information over the entire source.
4. Coding seeks to represent the source with an average length close to the entropy limit.

One must distinguish the amount of information under a probability model from the semantic meaning of a message. A rare string can have high Shannon information yet not necessarily have deeper practical significance than a common string.

## 2. Probability and self-information

Suppose \(X\) is a discrete random variable and \(x\) is an outcome with probability:

\[
P(X=x)=p(x)>0.
\]

The **self-information** (or surprisal) of outcome \(x\) is defined as:

\[
\boxed{
I(x)=-\log_b p(x)=\log_b\frac{1}{p(x)}.
}
\]

The base \(b\) of the logarithm determines the unit of measurement:

- \(b=2\): bit.
- \(b=e\): nat.
- \(b=10\): hartley, sometimes called dit.

In computer science, the bit is the most widely used unit.

### 2.1. Why does small probability yield more information?

If an outcome has large probability, we are little surprised when it happens. If an outcome has small probability, observing it reduces much uncertainty.

Example:

| Probability \(p(x)\) | Information content \(-\log_2p(x)\) |
|---:|---:|
| \(1\) | \(0\) bits |
| \(1/2\) | \(1\) bit |
| \(1/4\) | \(2\) bits |
| \(1/8\) | \(3\) bits |
| \(1/16\) | \(4\) bits |

A certain outcome has self-information equal to 0 because it creates no surprise. An outcome with probability \(1/8\) carries 3 bits of self-information.

### 2.2. Basic properties

For \(0<p(x)\leq1\):

\[
I(x)\geq0.
\]

If \(p(x)=1\), then \(I(x)=0\). As probability decreases, information content increases.

If two independent outcomes have probabilities \(p(x)\) and \(p(y)\), the joint probability equals the product:

\[
p(x,y)=p(x)p(y).
\]

Then:

\[
\begin{aligned}
I(x,y)
&=-\log_b(p(x)p(y))\\
&=-\log_b p(x)-\log_b p(y)\\
&=I(x)+I(y).
\end{aligned}
\]

Therefore, self-information is additive for independent outcomes.

### 2.3. Example: outcome of a trial

A sensor triggers an alarm with probability 0.01 in each observation interval. When an alarm occurs, the self-information is:

\[
I(\text{alarm})
=-\log_2(0.01)
\approx6.644\text{ bits}.
\]

If the normal state has probability 0.99:

\[
I(\text{normal})
=-\log_2(0.99)
\approx0.0145\text{ bits}.
\]

The rare alarm has much greater self-information than the normal state. This speaks to surprise under the probability model, without claiming that the alarm is always useful or accurate.

### 2.4. Outcomes with probability 0

If \(p(x)=0\), the expression \(-\log p(x)\) approaches infinity. An outcome with probability 0 does not occur in the model; therefore its self-information does not need to be used to describe ordinary observed outcomes.

When computing entropy, we use the convention:

\[
0\log_b0=0,
\]

following the limit \(\lim_{p\to0^+}p\log p=0\).

## 3. From self-information to entropy

Self-information describes a specific outcome. Yet before observing the source, we often want to know how much information is needed on average to describe a generated outcome.

The **Shannon entropy** of a discrete random variable \(X\) is the expectation of self-information:

\[
\boxed{
H(X)=E[I(X)]
=-\sum_{x\in\mathcal X}p(x)\log_b p(x).
}
\]

With base 2, entropy is measured in bits.

Entropy describes the average uncertainty of the source under its probability distribution. It is neither the self-information of every outcome nor the exact length of each individual encoded message.

### 3.1. Example: fair coin

For a fair coin:

\[
P(H)=P(T)=\frac12.
\]

Each outcome has 1 bit of self-information. Therefore:

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac12\log_2\frac12\\
&=1\text{ bit}.
\end{aligned}
\]

On average, each flip provides 1 bit of information.

### 3.2. Example: biased coin

Suppose:

\[
P(H)=0.9,\qquad P(T)=0.1.
\]

The entropy is:

\[
\begin{aligned}
H(X)
&=-0.9\log_2 0.9-0.1\log_2 0.1\\
&\approx0.469\text{ bits}.
\end{aligned}
\]

Entropy is smaller than 1 bit because the outcome is more predictable. The rare outcome \(T\) carries large self-information:

\[
I(T)=-\log_2 0.1\approx3.322\text{ bits},
\]

but it occurs only 10% of the time. The common outcome \(H\) carries little self-information:

\[
I(H)=-\log_2 0.9\approx0.152\text{ bits}.
\]

Entropy balances both surprise and occurrence probability.

### 3.3. Entropy of a deterministic source

If \(X\) always takes the same value \(x_0\), then:

\[
P(X=x_0)=1.
\]

Therefore:

\[
H(X)=-1\log_2 1=0.
\]

The source has no uncertainty: before observing, we already know the outcome.

## 4. Properties of entropy

### 4.1. Entropy is non-negative

Since \(0\leq p(x)\leq1\), we have \(-\log_b p(x)\geq0\) for every positive probability. Therefore:

\[
\boxed{H(X)\geq0.}
\]

### 4.2. Entropy is maximized at the uniform distribution

If \(X\) has \(n\) possible outcomes, then:

\[
\boxed{H(X)\leq\log_b n.}
\]

Equality holds when all outcomes have equal probability:

\[
p(x)=\frac1n.
\]

When the source is uniformly distributed, the outcome is hardest to predict and entropy reaches its maximum.

This bound can be proved using KL divergence. Let \(U\) be the uniform distribution over \(n\) outcomes, \(U(x)=1/n\). Since:

\[
D_{\mathrm{KL}}(P\|U)
=\sum_xp(x)\log_b\frac{p(x)}{1/n}
=\log_b n-H(X)\geq0,
\]

we have \(H(X)\leq\log_b n\). The divergence equals 0 when \(P=U\), i.e., all outcomes have equal probability.

### 4.3. Comparison example

A source has four symbols:

- If each symbol has probability \(1/4\), entropy equals \(2\) bits.
- If probabilities are \(0.7,0.1,0.1,0.1\), entropy is smaller than \(2\) bits.
- If one symbol has probability 1, entropy equals 0.

Having the same set of symbols does not mean having the same entropy. It is the probability distribution that determines entropy.

### 4.4. Entropy and effective number of states

One can interpret:

\[
2^{H(X)}
\]

as the equivalent number of equally likely states in terms of uncertainty, from an intuitive perspective. For example, an entropy of 2 bits corresponds to 4 equally likely states; an entropy of 1 bit corresponds to 2 equally likely states.

This quantity is sometimes called the effective number of states. It is not necessarily the actual number of elements in the value domain of \(X\).

## 5. Joint information of multiple variables

If two variables \(X,Y\) need to be described simultaneously, we use the joint distribution:

\[
p(x,y)=P(X=x,Y=y).
\]

Joint entropy is:

\[
\boxed{
H(X,Y)=-\sum_x\sum_y p(x,y)\log_2p(x,y).
}
\]

Joint entropy measures the uncertainty of the pair \((X,Y)\).

### 5.1. Chain rule

Joint entropy can be split into:

\[
\boxed{
H(X,Y)=H(X)+H(Y\mid X).
}
\]

Where \(H(Y\mid X)\) is conditional entropy: the average remaining uncertainty about \(Y\) after knowing \(X\).

Similarly:

\[
H(X,Y)=H(Y)+H(X\mid Y).
\]

### 5.2. Conditional entropy

For \(P(X=x)>0\), the entropy of \(Y\) given \(X=x\) is:

\[
H(Y\mid X=x)
=-\sum_yP(y\mid x)\log_2P(y\mid x).
\]

Averaging over values \(x\):

\[
\boxed{
H(Y\mid X)
=\sum_xP(x)H(Y\mid X=x).
}
\]

Knowing \(X\) does not on average increase the average uncertainty of \(Y\):

\[
\boxed{H(Y\mid X)\leq H(Y).}
\]

Equality holds when \(X,Y\) are independent.

### 5.3. Example: a bit transmitted over a noisy channel

Suppose \(X\) is the transmitted bit, uniformly distributed over 0 and 1. The channel flips the bit with probability \(\varepsilon\), independently of the transmitted bit. Let \(Y\) be the received bit.

Once \(X\) is known, the uncertainty of \(Y\) comes only from whether the channel flipped the bit:

\[
H(Y\mid X)=h_2(\varepsilon),
\]

with binary entropy:

\[
h_2(\varepsilon)
=-\varepsilon\log_2\varepsilon
-(1-\varepsilon)\log_2(1-\varepsilon).
\]

If \(\varepsilon=0\), the channel is error-free and \(H(Y\mid X)=0\). If \(\varepsilon=0.5\), the received bit is completely unpredictable from the transmitted bit and conditional entropy equals 1 bit.

## 6. Mutual information: how does knowing one variable help with another?

**Mutual information** measures the average amount of information one variable provides about the other:

\[
\boxed{
I(X;Y)=H(X)-H(X\mid Y).
}
\]

By the chain rule:

\[
\boxed{
I(X;Y)=H(X)+H(Y)-H(X,Y).
}
\]

It can also be written:

\[
I(X;Y)=H(Y)-H(Y\mid X).
\]

Mutual information is symmetric:

\[
I(X;Y)=I(Y;X).
\]

### 6.1. Meaning

- If knowing \(Y\) helps predict \(X\) better, mutual information is positive.
- If \(X,Y\) are independent, knowing \(Y\) does not reduce uncertainty about \(X\), so \(I(X;Y)=0\).
- Mutual information can measure nonlinear dependencies as well, not just linear relationships.

For discrete variables:

\[
\boxed{
I(X;Y)\geq0.
}
\]

Equality to 0 holds if and only if \(X,Y\) are independent.

Mutual information is also the divergence between the joint distribution and the product of the two marginal distributions:

\[
I(X;Y)
=D_{\mathrm{KL}}\left(P_{XY}\middle\|P_XP_Y\right).
\]

Since KL divergence is non-negative, mutual information is non-negative. It equals 0 precisely when the joint distribution factors into the product of the two marginal distributions, i.e., \(X,Y\) are independent.

### 6.2. XOR example

Let \(X,Y\) be two fair and independent bits, and set:

\[
Z=X\oplus Y,
\]

where \(\oplus\) is XOR.

Knowing \(X\) alone does not help predict \(Z\), because \(Y\) is still fair:

\[
I(X;Z)=0.
\]

Similarly:

\[
I(Y;Z)=0.
\]

Yet when both \(X,Y\) are known, \(Z\) is determined exactly. Therefore:

\[
H(Z\mid X,Y)=0.
\]

This example shows that pairwise mutual information can be 0 while a joint dependency still exists among three variables. One should not check only pairwise relationships when analyzing a multi-variable system.

## 7. Probability guides codeword length

One way to represent data is to assign each symbol a **codeword**. Codeword length is denoted \(\ell(x)\).

If using a code alphabet with \(D\) symbols, each position in a codeword has \(D\) possibilities. With a binary code, \(D=2\) and length is measured in bits.

The idea of probability-based compression:

- Frequent symbols can be assigned short codewords.
- Rare symbols can be assigned long codewords.
- Average length is computed according to occurrence probabilities.

The average code length is:

\[
\boxed{
L=E[\ell(X)]=\sum_xp(x)\ell(x).
}
\]

This is a quantity for comparing coding efficiency over many data generations, not the length of a single specific message.

### 7.1. Fixed-length codes

If a source has \(n\) symbols, a fixed-length code needs at least:

\[
\boxed{\ell=\lceil\log_D n\rceil}
\]

code symbols per element, with direct symbol encoding.

For example, four symbols can be encoded using two bits:

| Symbol | Code |
|---|---|
| A | 00 |
| B | 01 |
| C | 10 |
| D | 11 |

Each symbol always uses 2 bits, regardless of its probability.

### 7.2. Variable-length codes

Variable-length codes allow each symbol to have a different length. When probabilities are unequal, we can reduce average length by assigning short codes to common symbols.

However, the code must be uniquely decodable. A convenient condition is a **prefix-free** code: no codeword is a prefix of another codeword.

Example:

| Symbol | Codeword | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

This code is prefix-free. When reading the bit string from left to right, we can identify each symbol without needing delimiters between codewords.

## 8. Kraft's inequality and coding limits

For a prefix code over an alphabet with \(D\) symbols, codeword lengths \(\ell_1,\ldots,\ell_n\) must satisfy:

\[
\boxed{
\sum_{i=1}^{n}D^{-\ell_i}\leq1.
}
\]

This is **Kraft's inequality**. Conversely, if a set of positive integer lengths satisfies this inequality, one can construct a prefix code with those lengths over a \(D\)-symbol alphabet.

For binary codes:

\[
\sum_i2^{-\ell_i}\leq1.
\]

This inequality expresses that codewords must have enough space in the code tree so that no codeword lies inside the branch of another codeword.

### 8.1. Checking an example

With lengths \(1,2,3,3\):

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}
=\frac12+\frac14+\frac18+\frac18=1.
\]

The code achieves equality in Kraft's inequality, meaning the code tree is filled in such a way that no empty prefix branch remains usable while keeping the current lengths.

### 8.2. Entropy bound for average code length

For a uniquely decodable binary code, average length satisfies:

\[
\boxed{L\geq H(X).}
\]

In other words, a discrete source cannot be compressed to an average number of bits lower than entropy while encoding losslessly in the considered model.

We can see this bound from the Kraft–McMillan inequality. Given code lengths \(\ell_i\), set:

\[
K=\sum_i2^{-\ell_i}\leq1,\qquad
r_i=\frac{2^{-\ell_i}}K.
\]

The \(r_i\) form a probability distribution. Then:

\[
\begin{aligned}
L-H(X)
&=\sum_ip_i\ell_i+\sum_ip_i\log_2p_i\\
&=D_{\mathrm{KL}}(P\|R)-\log_2K\\
&\geq0.
\end{aligned}
\]

Here \(R\) is the distribution with probabilities \(r_i\). The final inequality holds because KL divergence is non-negative and \(K\leq1\). The argument applies to prefix codes; for uniquely decodable codes, the Kraft–McMillan inequality likewise guarantees the corresponding necessary condition.

One can construct a Shannon code with lengths:

\[
\ell(x)=\lceil-\log_2p(x)\rceil.
\]

The corresponding prefix code exists by Kraft's inequality, and its average length satisfies:

\[
\boxed{H(X)\leq L<H(X)+1.}
\]

Thus entropy is the lower bound, while practical codes can approach this bound.

Indeed, from the definition of Shannon lengths:

\[
\ell_i=\lceil-\log_2p_i\rceil
\]

we have \(2^{-\ell_i}\leq p_i\), so:

\[
\sum_i2^{-\ell_i}\leq\sum_ip_i=1.
\]

Hence a prefix code with these lengths exists. On the other hand:

\[
-\log_2p_i\leq\ell_i<-\log_2p_i+1.
\]

Multiplying by \(p_i\) and summing over \(i\), we obtain \(H(X)\leq L<H(X)+1\).

## 9. Complete example: choosing a representation by probability

Consider a source with four symbols and distribution:

\[
P(A)=0.5,\quad P(B)=0.25,\quad P(C)=0.125,\quad P(D)=0.125.
\]

### 9.1. Computing self-information

| Symbol | Probability | Self-information |
|---|---:|---:|
| A | 0.5 | 1 bit |
| B | 0.25 | 2 bits |
| C | 0.125 | 3 bits |
| D | 0.125 | 3 bits |

Symbol A is the most common and therefore needs the least self-information. C and D are rarer and have larger self-information.

### 9.2. Computing entropy

\[
\begin{aligned}
H(X)
&=0.5(1)+0.25(2)+0.125(3)+0.125(3)\\
&=0.5+0.5+0.375+0.375\\
&=1.75\text{ bits}.
\end{aligned}
\]

### 9.3. Comparing two encoding schemes

**Method 1: fixed-length code**

Use two bits for each symbol. Average length:

\[
L_{\text{fixed}}=2\text{ bits}.
\]

**Method 2: variable-length prefix code**

Use:

| Symbol | Code | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Average length:

\[
\begin{aligned}
L_{\text{variable}}
&=0.5(1)+0.25(2)+0.125(3)+0.125(3)\\
&=1.75\text{ bits}.
\end{aligned}
\]

In this example, the average length equals entropy. The variable-length code saves on average \(2-1.75=0.25\) bits per symbol compared to the fixed-length code.

The example illustrates how probabilities guide representation choice: common symbols get short codes, rare symbols get long codes. It also shows that entropy is not the length of each individual codeword; entropy is the average information length under the distribution.

## 10. Huffman coding and practical code selection

**Huffman coding** constructs a prefix code with the minimum average length in the class of symbol-by-symbol binary prefix codes.

Algorithm idea:

1. Create a node for each symbol, weighted by the symbol's probability.
2. Select the two nodes with the smallest weights.
3. Merge them into a parent node whose weight equals the sum of the two weights.
4. Repeat until one tree remains.
5. Assign 0 and 1 to the two branches of each node; the path from the root to a leaf is the codeword.

Low-probability symbols usually sit deeper in the tree and thus have longer codewords. High-probability symbols usually sit closer to the root and thus have shorter codewords.

### 10.1. Three-symbol example

Given:

\[
P(A)=0.8,\quad P(B)=0.1,\quad P(C)=0.1.
\]

A possible Huffman code is:

| Symbol | Code | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 11 | 2 |

Average length:

\[
L=0.8(1)+0.1(2)+0.1(2)=1.2\text{ bits}.
\]

Source entropy:

\[
\begin{aligned}
H(X)
&=-0.8\log_2 0.8-2(0.1\log_2 0.1)\\
&\approx0.922\text{ bits}.
\end{aligned}
\]

We have:

\[
0.922\leq1.2<1.922.
\]

Huffman coding lies within the entropy bounds yet does not necessarily achieve exact entropy for individual symbols.

### 10.2. When to use Huffman?

Huffman is suitable when:

- The source has a finite symbol set or can be modeled as a symbol alphabet.
- Relative symbol probabilities or frequencies can be estimated.
- Prefix codes, sequential decoding, and integer bit lengths are required.
- The cost of constructing the codebook is acceptable.

If the distribution varies with context, a static Huffman table may be inefficient. In such cases, adaptive codes, block codes, or arithmetic coding can be used.

## 11. Probability models and practical code length

Coding often relies on a probability model \(Q\). Yet real data may be generated according to distribution \(P\). If the coding model does not match the source, the average code length will increase.

The **cross-entropy** of \(P\) with respect to \(Q\) is:

\[
\boxed{
H(P,Q)
=-\sum_xP(x)\log_2Q(x).
}
\]

If a code assigns lengths close to \(-\log_2Q(x)\), then the average length when data actually follows \(P\) is close to cross-entropy.

### 11.1. Decomposition via KL divergence

The **Kullback–Leibler divergence** (KL divergence) is:

\[
\boxed{
D_{\mathrm{KL}}(P\|Q)
=
\sum_xP(x)\log_2\frac{P(x)}{Q(x)}.
}
\]

We have:

\[
\boxed{
H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q).
}
\]

KL divergence is non-negative and equals 0 when \(P=Q\) on the support. Therefore, the more the probability model differs from the true source, the higher the average code cost under that model can be above the true entropy.

If there exists \(x\) such that \(P(x)>0\) while \(Q(x)=0\), cross-entropy and KL divergence are infinite. The model has assigned probability 0 to an outcome that can actually occur, so it cannot be encoded by that model.

### 11.2. Mismatched model example

Suppose the true source is:

\[
P(A)=P(B)=0.5,
\]

but the coding model predicts:

\[
Q(A)=0.9,\qquad Q(B)=0.1.
\]

True entropy:

\[
H(P)=1\text{ bit}.
\]

Cross-entropy:

\[
\begin{aligned}
H(P,Q)
&=-0.5\log_2 0.9-0.5\log_2 0.1\\
&\approx1.737\text{ bits}.
\end{aligned}
\]

The extra cost due to model mismatch is:

\[
D_{\mathrm{KL}}(P\|Q)\approx0.737\text{ bits}.
\]

This explains why a good probability model is a critical component of a compressor. Choosing an optimal code under the wrong distribution can still yield poor results on real data.

## 12. Does representation choice change information?

One must distinguish the content of a source from how that content is represented.

### 12.1. One-to-one transformations do not lose information

If \(Y=g(X)\) is a one-to-one transformation on values with positive probability, we can recover \(X\) from \(Y\). Then:

\[
\boxed{H(Y)=H(X).}
\]

For example, renaming states "A", "B", "C" to "0", "1", "2" does not change entropy if the renaming is one-to-one and the distribution is preserved.

Another binary encoding may make the string longer or shorter, yet if decoding recovers the original symbols exactly, the information content is preserved.

### 12.2. Merging reduces or preserves entropy

If \(Y=g(X)\) is a deterministic transformation that is not one-to-one, some values of \(X\) are merged into the same value \(Y\). Then:

\[
\boxed{H(Y)\leq H(X).}
\]

For example, a source has four states A, B, C, D. If the representation only records "A or not A", the three states B, C, D are merged. The new representation may lose the ability to distinguish them and entropy does not increase.

This is lossy compression at the representation level; recovering the original data requires additional side information.

### 12.3. Lossless coding and lossy compression

- **Lossless compression** allows decoding to recover the input exactly. Algorithms such as Huffman, LZ, and arithmetic coding belong to this group when used in lossless designs.
- **Lossy compression** discards or approximates part of the information to reduce size, such as reducing image resolution or quantizing audio.

The entropy of a quantized variable may be lower because many original values map to the same level. In return, the original value cannot be recovered exactly from the compressed representation alone.

### 12.4. Data processing theorem

If \(X\to Y\to Z\) forms a Markov chain, meaning \(Z\) receives information about \(X\) only through \(Y\), then:

\[
\boxed{I(X;Z)\leq I(X;Y).}
\]

A deterministic or randomized data processing step cannot create new information about source \(X\) that the input \(Y\) did not already contain. It can preserve, reduce, or discard part of the information.

This theorem helps analyze transformation steps in systems: normalization, quantization, feature extraction, and format conversion.

## 13. Representation choices in computer systems

In practice, representation choice is influenced by probability, yet also depends on decodability, processing speed, memory, and compatibility requirements.

### 13.1. Fixed-length and variable-length codes

Fixed-length codes allow easy direct access because every element has the same number of bits. Variable-length codes can reduce average size when the distribution is non-uniform, but require a mechanism to determine boundaries between codewords.

For example, a state table with 256 values can use 8 fixed bits. If one state appears 99% of the time and the remaining states are very rare, a variable-length code can reduce average length, but decoding cost and codebook storage must be accounted for.

### 13.2. Binary and text representations

An integer can be stored in fixed binary form, decimal text form, or delimited text form. Different representations have different byte lengths.

If the conversion is one-to-one and decodable, the information content does not change; only storage and transmission costs change.

For example, Base64 converts byte groups into characters from a text alphabet. It is convenient when needing to transmit binary data through text-only systems, but typically increases size by about one-third, excluding padding. Base64 is a representation encoding, not compression.

### 13.3. Context-dependent representations

The probability of a symbol can depend on preceding symbols. For example, in Vietnamese text, the probability of a letter appearing depends on the preceding letter and word structure.

A context-free model uses:

\[
P(X_i=x)
\]

for each symbol. A context-aware model uses:

\[
P(X_i=x\mid X_1,\ldots,X_{i-1})
\]

or a portion of recent history.

If the model captures dependencies, conditional entropy can be lower than marginal entropy:

\[
H(X_i\mid X_{i-1})\leq H(X_i).
\]

Thanks to this, the encoder can exploit structure to reduce the average number of bits.

### 13.4. Block length and auxiliary overhead

Symbol-by-symbol coding may not get close to entropy if codewords must have integer lengths and use a fixed codebook. Block coding over multiple symbols can represent the joint distribution more efficiently, but requires:

- Memory to buffer blocks.
- Wait latency before encoding or decoding.
- Synchronization mechanisms and handling of the final block.
- Side information to describe the model or codebook.

For an independent and identically distributed source, the entropy of a block of \(n\) symbols equals \(nH(X)\). When encoding long blocks, the code-length rounding cost can be amortized over many symbols, helping the average length per symbol approach entropy more closely.

## 14. Source entropy and message length

Entropy is an average bound under the source model, not a promise that every message has length equal to entropy.

A message containing many common symbols can be encoded shorter than the average. A message containing many rare symbols can be longer than the average.

For an independent and identically distributed source, Shannon's source coding theorem states that long blocks can be encoded with an average number of bits per symbol arbitrarily close to \(H(X)\) as block size increases, within the limits of lossless coding and ignoring or separately handling auxiliary overhead.

This does not mean every finite string can be compressed. A specific string may already be hard to compress or even become longer after adding headers, codebooks, and synchronization information.

### 14.1. Compression does not reduce source entropy

Lossless compression changes the representation to reduce average length. It does not change the distribution of the original message and does not erase information from the message.

If lossless encoding is a one-to-one mapping between messages and codewords, the entropies of the two corresponding variables are equal. Savings come from variable-length codes exploiting unequal probabilities, not from discarding information.

## 15. Procedure for choosing a representation

When designing how to store or transmit data, the following procedure can be used:

1. **Identify the source.** Specify the symbol set, data unit, and operating conditions.
2. **Estimate the distribution.** Collect frequencies or build a grounded probability model.
3. **Compute entropy.** Use entropy to estimate a lower bound for lossless average length.
4. **Choose code style.** Compare fixed-length, prefix, Huffman, arithmetic, or block codes.
5. **Verify decoding.** Ensure the receiver can recover data as required.
6. **Evaluate the model.** Compare the predicted distribution with real data and estimate the mismatch cost.
7. **Measure system overhead.** Count headers, codebooks, memory, processing time, and latency.
8. **Clarify whether it is lossy.** If quantization or state merging is used, state clearly which information cannot be recovered.
9. **Test on representative data.** Evaluate actual length, not just theoretical entropy.
10. **Monitor as the source changes.** Update the model or choose an adaptive code if the distribution shifts over time.

## 16. Common mistakes

**Confusing self-information with entropy.** Self-information describes one outcome; entropy is the expectation of self-information over the entire distribution.

**Thinking common outcomes carry more information.** By Shannon's definition, the rarer an outcome, the larger its self-information.

**Treating entropy as the exact length of every message.** Entropy is an average bound under the source; codeword lengths of individual messages can vary.

**Forgetting the logarithm base.** Base-2 log gives bits, natural log gives nats. Failing to state the base easily causes unit confusion.

**Thinking entropy depends only on the number of symbols.** Entropy also depends on the probability distribution. The same symbol set with different distributions will have different entropies.

**Thinking arbitrarily short codes can be assigned to all symbols.** Codeword lengths must satisfy decoding conditions, such as Kraft's inequality for prefix codes.

**Confusing encoding with compression.** Base64 is a representation for transmitting data over a suitable character alphabet; it usually makes data longer rather than compressing it.

**Thinking a one-to-one transformation changes information content.** Renaming or changing formats can change byte counts while still preserving content if decoded accurately.

**Thinking every merging operation is lossless.** If multiple source values become the same target value, the original value cannot be recovered without side information.

**Using a mismatched probability model.** A code optimal under the wrong model can yield a higher average length than expected; cross-entropy and KL divergence help quantify this cost.

**Ignoring dependencies among symbols.** An independence model can miss contextual structure and make estimated entropy higher than conditional entropy.

**Comparing two compressors solely by compression ratio.** One must also consider input data, sample length, headers, speed, latency, and recovery requirements.

## 17. Self-check exercises

**Exercise 1 — Self-information.** An outcome has probability \(1/16\). Compute its self-information in bits.

**Exercise 2 — Comparing surprise.** Two events have probabilities 0.8 and 0.05, respectively. Which event has larger self-information? Explain.

**Exercise 3 — Binary entropy.** A source has two symbols with probabilities 0.75 and 0.25. Compute the entropy in bits.

**Exercise 4 — Maximum entropy.** A source has 8 equally likely symbols. Compute the entropy and explain why it reaches the maximum.

**Exercise 5 — Non-uniform distribution.** A source has probabilities \((0.5,0.25,0.125,0.125)\). Compute the entropy.

**Exercise 6 — Fixed-length code.** A source has 10 distinct symbols. What is the minimum number of fixed bits needed per symbol?

**Exercise 7 — Average code length.** With the distribution in Exercise 5 and codeword lengths \(1,2,3,3\), compute the average length.

**Exercise 8 — Checking Kraft.** A binary code has lengths \(1,2,3,3\). Compute the Kraft sum and state whether the prefix condition can be satisfied.

**Exercise 9 — Mutual information.** If \(X,Y\) are independent, what is \(I(X;Y)\)? Why?

**Exercise 10 — Mismatched model.** The true source has \(P(A)=P(B)=0.5\), while the coding model uses \(Q(A)=0.9,Q(B)=0.1\). Compute the approximate cross-entropy \(H(P,Q)\).

**Exercise 11 — Representation transformation.** A renaming assigns each state a unique and reversible code. Does entropy change? Explain.

**Exercise 12 — Merging states.** A representation only records "success" or "failure", where many different error types are merged into the second group. How can this affect information?

**Suggested answers:**

1. \(I=-\log_2(1/16)=4\) bits.
2. The event with probability 0.05 is rarer and thus has larger self-information: \(-\log_2(0.05)\approx4.322\) bits, compared to \(-\log_2(0.8)\approx0.322\) bits.
3. \(H=-0.75\log_2 0.75-0.25\log_2 0.25\approx0.8113\) bits.
4. \(H=\log_2 8=3\) bits; the uniform distribution achieves the maximum over 8 symbols.
5. \(H=0.5(1)+0.25(2)+0.125(3)+0.125(3)=1.75\) bits.
6. \(\lceil\log_2 10\rceil=4\) bits.
7. \(L=0.5(1)+0.25(2)+0.125(3)+0.125(3)=1.75\) bits.
8. \(2^{-1}+2^{-2}+2^{-3}+2^{-3}=1\). Kraft's condition is satisfied; a prefix code exists with those lengths.
9. Equals 0, because knowing one variable does not reduce uncertainty about the other when they are independent.
10. \(H(P,Q)=-0.5\log_2 0.9-0.5\log_2 0.1\approx1.737\) bits.
11. No. A one-to-one renaming is reversible, so it preserves the distribution up to relabeling and preserves entropy.
12. The entropy of the merged representation is no greater than the entropy of the detailed states. It decreases or stays the same because the receiver can no longer distinguish the merged error types.

## 18. Learning summary

Probability determines the self-information of an outcome:

\[
I(x)=-\log_2P(x).
\]

Entropy is the average self-information of the source:

\[
H(X)=-\sum_xP(x)\log_2P(x).
\]

Conditional entropy and mutual information describe the remaining uncertainty and the amount of information one variable provides for another. These quantities help understand the dependence structure of a source, including nonlinear relationships.

When choosing a representation, probabilities suggest how to assign codeword lengths: common outcomes can use short codes, rare outcomes use long codes. Kraft's inequality constrains decodable code lengths, while entropy sets a lower bound on the average length of lossless codes. A mismatched probability model increases coding cost, described by cross-entropy and KL divergence.

In computer science, these ideas support data compression, communications, format design, and symbol-sequence analysis. When comparing representations, one must separate source information from format byte count, while clearly identifying decoding requirements, permissible loss, and the suitability of the probability model.
