# Lossless compression limits and expected code length

Lossless compression transforms an information source into a shorter bit string while still allowing exact recovery of the original data. A good compression algorithm needs to assign short bit strings to frequently occurring symbols or patterns and longer strings to rarer cases. However, the choice of code must ensure that the decoder can distinguish code boundaries and uniquely recover the message.

Information theory tells us that there are fundamental limits on average code length. If a source has entropy \(H(X)\) bits per symbol, every uniquely decodable code has an average length of at least the entropy. On the other hand, one can construct a prefix code with an average length strictly less than \(H(X)+1\) bits per symbol. Huffman coding achieves the smallest average length in the class of binary prefix codes for a known symbol distribution. When encoding in longer blocks, the average length per symbol can approach entropy more closely.

## 1. Lossless compression and source coding

### 1.1. Goal of lossless compression

Lossless compression represents data using fewer bits while still recovering the original string exactly. If the encoder is \(E\) and the decoder is \(D\), the correctness requirement is:

\[
D(E(x))=x
\]

for every message x in the supported data domain.

Example:

- Text files may contain many space characters or common symbols.
- Lossless images may exploit repeated color regions.
- Server logs may contain repeated fields and message templates.
- Protocol data may have some values occurring much more frequently than others.

Lossless compression differs from lossy compression, in which the decoder only needs to produce an approximate version under some error criterion. With lossless compression, every bit of information needed to recover the original must be preserved.

### 1.2. Symbol coding

Suppose a source emits symbols from a finite alphabet:

\[
\mathcal{X}=\{x_1,x_2,\ldots,x_m\}.
\]

A binary code assigns each symbol \(x_i\) a codeword \(c_i\) consisting of bits 0 and 1. Codeword length:

\[
l_i=|c_i|.
\]

Example:

| Symbol | Codeword | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

The symbol string ABCD is encoded as:

~~~text
0 10 110 111
~~~

or the bit string 010110111.

### 1.3. Occurrence probabilities

Let:

\[
p_i=P(X=x_i),\qquad
\sum_{i=1}^{m}p_i=1.
\]

If symbol \(x_i\) appears frequently, we usually want to assign it a short codeword. If the symbol is rare, we can assign it a longer codeword.

Average code length:

\[
\boxed{
L=\sum_{i=1}^{m}p_i l_i.
}
\]

The quantity L has units of bits per source symbol. This is the average number of bits needed to encode one symbol when the probabilities \(p_i\) accurately describe the source.

### 1.4. Fixed-length and variable-length codes

With m symbols, a fixed-length code needs at least:

\[
\lceil\log_2m\rceil
\]

bits per symbol.

Variable-length codes allow symbols to have different lengths. When the distribution is non-uniform, this can reduce the average length.

For example, if A appears with probability 0.9 and B with probability 0.1, a one-bit-per-symbol fixed-length code has average length 1 bit. With more symbols and a skewed distribution, variable-length codes can save substantially.

## 2. When is an encoded string uniquely decodable?

### 2.1. Uniquely decodable codes

A code is uniquely decodable if every sequence of source symbols is encoded into a distinct bit string. In other words, from the received bit string, the decoder uniquely determines the original sequence of codewords.

If two segmentations of a bit string can produce two different source messages, the code is not uniquely decodable.

### 2.2. Example of a non-uniquely decodable code

Consider the code:

| Symbol | Codeword |
|---|---|
| A | 0 |
| B | 01 |
| C | 1 |

The bit string 01 can be segmented into:

- 01 → B.
- 0 then 1 → AC.

Therefore, the code is not uniquely decodable.

### 2.3. Prefix-free codes

A code is a **prefix-free code** if no codeword is a proper prefix of another codeword.

Example:

| Symbol | Codeword |
|---|---|
| A | 0 |
| B | 10 |
| C | 110 |
| D | 111 |

No codeword is a prefix of another codeword. Therefore, the decoder can read bits from left to right and stop immediately upon encountering a complete codeword.

### 2.4. Prefix codes are always uniquely decodable

Suppose a bit string begins with a codeword. Since no codeword is a prefix of another codeword, the first codeword must be uniquely determined. Removing that leading part, the same argument applies to the remainder. Repeating until the end of the string, we obtain a unique sequence of symbols.

Therefore:

\[
\boxed{\text{Prefix code}\Longrightarrow\text{uniquely decodable code}.}
\]

The converse does not hold for every specific codeword assignment: there exist uniquely decodable codes that are not prefix codes. However, for any set of lengths satisfying Kraft's condition, one can construct a prefix code with those same lengths.

### 2.5. Instantaneous codes

Prefix codes are also called instantaneous codes, because upon finishing reading a codeword, the decoder immediately knows the corresponding symbol without waiting for subsequent bits.

This property is advantageous for streaming data transmission and sequential decoding.

## 3. Binary code trees

### 3.1. Representing codewords with a tree

A binary prefix code can be represented by a binary tree:

- Each left edge is labeled 0.
- Each right edge is labeled 1.
- The path from the root to a node forms a bit string.
- Leaves are the codewords of symbols.

Example:

~~~text
             (root)
             /    \
          0 /      \ 1
           A        *
                   / \
                0 /   \ 1
                 B     *
                      / \
                   0 /   \ 1
                    C     D
~~~

Paths from the root to the leaves produce the codes 0, 10, 110, and 111, respectively.

### 3.2. Why cannot a leaf lie on the path to another leaf?

If a symbol is assigned to an internal node, the path to that node would be a prefix of the path to a descendant leaf. Then the codeword of the first symbol would be a prefix of the second codeword, violating the prefix property.

Therefore, in a prefix code tree, every codeword must lie at a leaf.

### 3.3. Codeword length and depth

Codeword length \(l_i\) is precisely the depth of the corresponding leaf in the tree. The longer a codeword, the deeper the leaf.

The code design problem becomes the problem of choosing leaf positions such that:

- Each symbol has exactly one leaf.
- The tree has no leaf that is an ancestor of another leaf.
- The weighted sum of depths is minimized:

\[
L=\sum_i p_i l_i.
\]

## 4. Kraft's inequality

### 4.1. Statement for binary prefix codes

If a binary prefix code has codeword lengths:

\[
l_1,l_2,\ldots,l_m,
\]

then:

\[
\boxed{
\sum_{i=1}^{m}2^{-l_i}\leq1.
}
\]

This is Kraft's inequality.

### 4.2. Intuition from binary trees

At depth l, a full binary tree has \(2^l\) positions. A leaf at depth \(l_i\) occupies the entire subtree starting at that leaf. When projecting all leaves down to a sufficiently large common depth, each leaf occupies a number of positions corresponding to a fraction \(2^{-l_i}\) of the entire tree.

The leaves of a prefix code do not lie on each other's ancestor–descendant paths, so the subtrees they occupy do not overlap. The total occupied fraction cannot exceed the entire tree. Therefore, the sum of the quantities \(2^{-l_i}\) does not exceed 1.

### 4.3. Sufficiency

For positive integers \(l_1,\ldots,l_m\), if:

\[
\sum_i2^{-l_i}\leq1,
\]

then there exists a binary prefix code with exactly those lengths.

Thus, for positive integer lengths, Kraft's condition is both necessary and sufficient for the existence of a prefix code.

### 4.4. Verification example

For lengths:

\[
(1,2,3,3),
\]

we have:

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}
=\frac12+\frac14+\frac18+\frac18=1.
\]

Kraft's condition is satisfied with equality. A corresponding code is:

\[
0,\quad10,\quad110,\quad111.
\]

### 4.5. Example that cannot be a prefix code

Consider three lengths:

\[
(1,1,2).
\]

Kraft sum:

\[
2^{-1}+2^{-1}+2^{-2}
=\frac54>1.
\]

No binary prefix code exists with these three lengths. By McMillan's inequality, no uniquely decodable code exists with that exact set of lengths either.

## 5. Kraft–McMillan inequality

### 5.1. Statement

Kraft's inequality extends to all uniquely decodable codes. For a uniquely decodable binary code with lengths \(l_1,\ldots,l_m\):

\[
\boxed{
\sum_i2^{-l_i}\leq1.
}
\]

This result is called McMillan's inequality or the Kraft–McMillan inequality.

### 5.2. Meaning

Prefix codes are a subclass of uniquely decodable codes. McMillan's inequality tells us that even if non-prefix codes are allowed, the lengths must still satisfy the exact same sum constraint.

Conversely, if a set of integer lengths satisfies Kraft's inequality, we can construct a prefix code with those lengths. Therefore, when only optimizing average length, there is no need to search for a uniquely decodable code more complex than a prefix code.

### 5.3. General alphabet size

For a code alphabet with D symbols (D-ary code), the corresponding inequality is:

\[
\boxed{
\sum_iD^{-l_i}\leq1.
}
\]

For example, a ternary code uses symbols 0, 1, 2 and has the condition:

\[
\sum_i3^{-l_i}\leq1.
\]

In this lesson, the primary examples use binary codes.

## 6. Source entropy

### 6.1. Definition

For a discrete random variable X with probabilities \(p_i=P(X=x_i)\), Shannon entropy is:

\[
\boxed{
H(X)=-\sum_{i=1}^{m}p_i\log_2p_i.
}
\]

Convention \(0\log_2 0=0\).

Entropy measures the average amount of information or average uncertainty of a source symbol, in units of bits per symbol.

### 6.2. Uniform case

If a source has m equally likely symbols:

\[
p_i=\frac1m,
\]

then:

\[
\begin{aligned}
H(X)
&=-\sum_{i=1}^{m}\frac1m\log_2\frac1m\\
&=\log_2m.
\end{aligned}
\]

Entropy is largest when the symbols are equally likely.

### 6.3. Skewed case

If one symbol appears with probability close to 1, the source is easier to predict and entropy is small. If many symbols have nearly equal probabilities, the source is harder to predict and entropy is larger.

Example:

\[
P(A)=0.9,\qquad P(B)=0.1.
\]

Entropy:

\[
H(X)=-0.9\log_2 0.9-0.1\log_2 0.1
\approx0.469.
\]

The source has only two symbols, yet the entropy is lower than 1 bit because A appears overwhelmingly.

### 6.4. Entropy is not code length

Entropy is determined by the probability distribution of the source. Average code length depends on how we assign codewords. Entropy is the theoretical limit below which the average code length of a uniquely decodable code cannot fall under the given source model.

## 7. Lower bound: average code length is no less than entropy

### 7.1. Statement

For a discrete source with probabilities \(p_i\) and a uniquely decodable binary code with lengths \(l_i\), the average code length:

\[
L=\sum_i p_i l_i
\]

satisfies:

\[
\boxed{L\geq H(X).}
\]

This is the fundamental lower bound for lossless source coding in terms of average length.

### 7.2. Proof using the Kraft–McMillan inequality

Set:

\[
K=\sum_i2^{-l_i}.
\]

By the Kraft–McMillan inequality:

\[
0<K\leq1.
\]

Define an auxiliary probability distribution:

\[
q_i=\frac{2^{-l_i}}{K}.
\]

Then \(\sum_iq_i=1\). By the non-negativity of Kullback–Leibler divergence:

\[
D(p\|q)=\sum_i p_i\log_2\frac{p_i}{q_i}\geq0.
\]

Substituting \(q_i\):

\[
\begin{aligned}
D(p\|q)
&=\sum_i p_i\log_2p_i
-\sum_i p_i\log_2q_i\\
&=-H(X)
+\sum_i p_i(l_i+\log_2K)\\
&=-H(X)+L+\log_2K.
\end{aligned}
\]

Since \(K\leq1\), \(\log_2K\leq0\). From \(D(p\|q)\geq0\):

\[
L-H(X)+\log_2K\geq0.
\]

It follows that:

\[
L\geq H(X)-\log_2K\geq H(X).
\]

Thus:

\[
\boxed{L\geq H(X).}
\]

### 7.3. Meaning

If the source entropy is 1.8 bits per symbol, no uniquely decodable code has an average length smaller than 1.8 bits per symbol when encoding symbol by symbol under that exact distribution model.

No lossless compression algorithm can surpass this information limit on average without using additional assumptions, structure, side data, or changing how the source is modeled.

### 7.4. Why can a specific file still be shorter than the expected entropy?

The bound \(L\geq H(X)\) speaks about the expectation under the source distribution and coding model. A specific string can be shorter or longer than the average length. Some files with special structure can compress very well; some nearly random files may not compress or may even grow larger due to headers and model overhead.

The bound does not claim that every individual message requires at least \(nH\) bits.

## 8. Upper bound: Shannon code

### 8.1. Choosing lengths from probabilities

For each symbol with probability \(p_i>0\), choose length:

\[
\boxed{
l_i=\left\lceil-\log_2p_i\right\rceil.
}
\]

The length is shorter when the probability is larger.

### 8.2. Checking Kraft's condition

Since:

\[
l_i\geq-\log_2p_i,
\]

we have:

\[
2^{-l_i}\leq p_i.
\]

Summing over i:

\[
\sum_i2^{-l_i}\leq\sum_ip_i=1.
\]

By the sufficiency of Kraft's condition, a prefix code exists with these lengths. This is the basis of the Shannon code.

### 8.3. Average length bound

Since:

\[
\left\lceil x\right\rceil<x+1,
\]

we have:

\[
l_i<-\log_2p_i+1.
\]

Multiplying by \(p_i\) and summing:

\[
\begin{aligned}
L
&=\sum_ip_il_i\\
&<-\sum_ip_i\log_2p_i+\sum_ip_i\\
&=H(X)+1.
\end{aligned}
\]

Therefore, one can construct a prefix code satisfying:

\[
\boxed{
H(X)\leq L<H(X)+1.
}
\]

This is an important result: variable-length codes can approach the entropy limit within less than one bit per symbol in the case of symbol-by-symbol Shannon coding.

### 8.4. Two-symbol distribution example

With:

\[
P(A)=0.9,\qquad P(B)=0.1,
\]

Shannon lengths:

\[
l_A=\lceil-\log_2 0.9\rceil=1,
\]

\[
l_B=\lceil-\log_2 0.1\rceil=4.
\]

A possible prefix code is A = 0, B = 1000. Average length:

\[
L=0.9\cdot1+0.1\cdot4=1.3.
\]

The entropy is about 0.469 bits. The Shannon code satisfies the bound \(H\leq L<H+1\), yet the gap is still quite large; Huffman coding gives A = 0, B = 1 with L = 1 bit.

This shows that the Shannon bound guarantees the existence of a good code, though it does not necessarily produce an optimal code.

## 9. Huffman coding and average length optimality

### 9.1. Optimization problem

Given symbols with probabilities \(p_i\). We want to choose binary prefix codewords to minimize:

\[
\boxed{
L=\sum_i p_i l_i.
}
\]

Because codeword lengths must be integers and satisfy Kraft's condition, choosing lengths is a discrete optimization problem.

### 9.2. Huffman's algorithm

Huffman's algorithm builds a code tree iteratively:

1. Create a leaf node for each symbol, weighted by the symbol's probability.
2. Select the two nodes with the smallest weights.
3. Merge them into a parent node whose weight is the sum of the two weights.
4. Put the parent node back into the active set.
5. Repeat until only one root node remains.
6. Assign 0 and 1 to the two branches of each node; the path from the root to a leaf is the codeword.

The two symbols with the smallest probabilities are placed deeper in an optimal code tree. Merging them as two children of the same parent allows reducing the problem to a smaller problem.

### 9.3. Example

Given distribution:

| Symbol | Probability |
|---|---:|
| A | 0.40 |
| B | 0.30 |
| C | 0.20 |
| D | 0.10 |

Merge D and C:

\[
0.10+0.20=0.30.
\]

Then merge the node of weight 0.30 with B of weight 0.30:

\[
0.30+0.30=0.60.
\]

Finally merge the 0.60 node with A of weight 0.40.

A corresponding code tree has lengths:

| Symbol | Length |
|---|---:|
| A | 1 |
| B | 2 |
| C | 3 |
| D | 3 |

Average length:

\[
\begin{aligned}
L
&=0.40\cdot1+0.30\cdot2\\
&\quad+0.20\cdot3+0.10\cdot3\\
&=1.90\text{ bits/symbol}.
\end{aligned}
\]

Source entropy:

\[
\begin{aligned}
H(X)
={}&-0.4\log_2 0.4-0.3\log_2 0.3\\
&-0.2\log_2 0.2-0.1\log_2 0.1\\
\approx{}&1.8464\text{ bits/symbol}.
\end{aligned}
\]

The Huffman code has average length 1.90 bits, larger than entropy yet close to the lower bound.

### 9.4. Optimality of Huffman coding

For known symbol probabilities and binary prefix codes, Huffman's algorithm produces a code with the minimum average length within that class of codes.

By McMillan's inequality and Kraft's condition, optimality in length cannot be improved upon even by a uniquely decodable code under the same source model. Therefore, Huffman is the optimal choice for symbol-by-symbol binary prefix coding.

### 9.5. Limitations of Huffman coding

- Codeword lengths are integers, so it generally cannot achieve the exact entropy.
- Classical Huffman coding uses individual symbol probabilities and does not automatically exploit dependencies between symbols.
- The source distribution must be known or estimated.
- If probabilities change over time, a static code can become inefficient.
- For sources with low entropy but strong sequential dependencies, block coding or arithmetic coding can approach the limit more closely.

## 10. Block coding and approaching entropy

### 10.1. Symbol-by-symbol coding

Symbol-by-symbol Huffman coding assigns one codeword per source symbol. The discrepancy between integer lengths and the ideal value \(-\log_2p_i\) can make the average length larger than entropy.

### 10.2. Grouping multiple symbols into a block

Instead of encoding each symbol individually, we can encode blocks of length n:

\[
(X_1,X_2,\ldots,X_n).
\]

If the source is independent and identically distributed (i.i.d.), the probability of a block is:

\[
P(x_1,\ldots,x_n)=\prod_{j=1}^{n}P(X_j=x_j).
\]

Entropy of the block:

\[
H(X_1,\ldots,X_n)=nH(X).
\]

### 10.3. Using Shannon coding for blocks

Applying the Shannon code bound to the block variable:

\[
L_n<nH(X)+1,
\]

where \(L_n\) is the average number of bits to encode an n-symbol block.

Dividing by n:

\[
\boxed{
H(X)\leq\frac{L_n}{n}<H(X)+\frac1n.
}
\]

As \(n\to\infty\):

\[
\frac{L_n}{n}\to H(X)
\]

under this upper bound. Therefore, block coding can make the length-rounding cost per symbol arbitrarily small.

### 10.4. Skewed binary source example

Suppose:

\[
P(0)=0.9,\qquad P(1)=0.1.
\]

Entropy per source bit is approximately:

\[
H(X)\approx0.469.
\]

If encoding symbol by symbol with a prefix code, each symbol in a two-element alphabet requires at least one bit, so the minimum average length for symbol coding is 1 bit. If encoding blocks of length n, we can assign codewords to patterns of differing probabilities and make the average length per symbol approach 0.469 bits.

## 11. Shannon–Fano coding and comparison with Huffman

### 11.1. Shannon–Fano idea

Another way to construct a prefix code is Shannon–Fano:

1. Sort symbols in descending order of probability.
2. Split the list into two groups with nearly equal total probability.
3. Assign bit 0 to one group and bit 1 to the other group.
4. Recursively split each group until each group has only one symbol.

The resulting code is a prefix code because the groups are split according to a binary tree.

### 11.2. Comparison

| Feature | Shannon–Fano | Huffman |
|---|---|---|
| Construction method | Split into nearly balanced probability groups | Merge the two smallest weights |
| Prefix code | Yes | Yes |
| Average length optimality | Not guaranteed | Yes |
| Code length | Depends on the split | Optimal in the class of binary prefix codes |

Shannon–Fano has historical significance and helps understand code tree structure. In problems requiring minimization of average length for a known distribution, Huffman is the better choice.

## 12. Redundancy and code efficiency

### 12.1. Absolute redundancy

Code redundancy per symbol is defined as:

\[
\boxed{R=L-H(X).}
\]

By the lower bound, \(R\geq0\) for uniquely decodable codes under the source model.

R measures the average number of bits exceeding entropy.

### 12.2. Code efficiency

When \(H(X)>0\), code efficiency can be defined as:

\[
\boxed{\eta=\frac{H(X)}{L}.}
\]

We have \(0<\eta\leq1\). The closer efficiency is to 1, the closer the code comes to using the full theoretical compression capacity of the source.

### 12.3. Example

With the Huffman code in the previous example:

\[
H(X)\approx1.8464,\qquad L=1.90.
\]

Redundancy:

\[
R\approx1.90-1.8464=0.0536.
\]

Efficiency:

\[
\eta\approx\frac{1.8464}{1.90}\approx0.972.
\]

That is, the code achieves about 97.2% efficiency under the definition of entropy over average length.

### 12.4. Compression ratio in real files

For a file with original size \(B_{\text{in}}\) bits and compressed size \(B_{\text{out}}\) bits, one can define:

\[
\text{Compression ratio}
=\frac{B_{\text{in}}}{B_{\text{out}}}.
\]

Or saving ratio:

\[
\text{Saving}
=1-\frac{B_{\text{out}}}{B_{\text{in}}}.
\]

These metrics measure actual file size, differing from code efficiency \(H/L\) based on a symbol probability model. Real size also includes headers, codebooks, model information, and padding.

## 13. Arithmetic coding and coding near the limit

### 13.1. Idea

Arithmetic coding does not necessarily assign a separate integer codeword to each symbol. Instead, it represents the entire sequence by a subinterval within \([0,1)\). Each symbol narrows the current interval according to the conditional probability of that symbol.

As the sequence gets longer, the interval becomes smaller; the encoder outputs enough bits to identify a number inside the final interval. The decoder uses the same probability model to recover the symbols one by one.

### 13.2. Intuitive example

Suppose a source has two symbols:

\[
P(A)=0.75,\qquad P(B)=0.25.
\]

Partition \([0,1)\) into:

- A corresponds to \([0,0.75)\).
- B corresponds to \([0.75,1)\).

Each subsequent symbol continues subdividing the current interval in proportion to probabilities. Frequent sequences produce intervals that can be described with fewer bits than rare sequences.

### 13.3. Advantage over symbol codes

Arithmetic coding can achieve an average length closer to entropy because it encodes the whole sequence, without being forced to give each individual symbol an integer length. The rounding cost is amortized across the entire message.

In practical implementations, one must handle finite-precision arithmetic, interval renormalization, stream termination, transmission errors, and the probability model. Some systems use range coding variants with similar implementation characteristics.

## 14. Sources with dependencies and block entropy

### 14.1. Entropy of a sequence

For a sequence of random variables \(X_1,\ldots,X_n\), the joint entropy:

\[
H(X_1,\ldots,X_n)
\]

measures the uncertainty of the entire block.

By the entropy chain rule:

\[
\boxed{
H(X_1,\ldots,X_n)
=\sum_{i=1}^{n}H(X_i\mid X_1,\ldots,X_{i-1}).
}
\]

If the symbols are independent:

\[
H(X_1,\ldots,X_n)=\sum_iH(X_i).
\]

If the source is dependent, the joint entropy can be smaller than the sum of marginal entropies because earlier symbols provide information about later symbols.

### 14.2. Exploiting dependencies

For example, in Vietnamese text, one character or word can make certain subsequent characters much more likely to appear. If we encode each symbol using only the marginal distribution, we ignore contextual information.

A predictive model can use:

\[
P(X_i\mid X_1,\ldots,X_{i-1})
\]

to estimate the probability of the next symbol. Encoding according to conditional probabilities can reduce the average length.

### 14.3. Entropy rate

For a stationary source with appropriate limits, the entropy rate is defined as:

\[
\boxed{
H_\infty
=\lim_{n\to\infty}
\frac1nH(X_1,\ldots,X_n).
}
\]

The entropy rate measures the average amount of new information per symbol when considering long blocks. This is a more appropriate theoretical limit than marginal entropy when the source has dependencies.

### 14.4. Source coding theorem

The lossless source coding theorem states that for a discrete memoryless source or stationary sources satisfying appropriate conditions, one can encode in blocks so that the average length per symbol approaches entropy or the entropy rate depending on the model.

One cannot compress long-term at an average rate below the entropy rate while guaranteeing unique decodability with zero error probability in the ideal model.

## 15. Source model and model transmission cost

### 15.1. Knowing the distribution is an assumption

Shannon and Huffman codes require symbol probabilities. In practice, an encoder may:

- Know the distribution in advance from a specification.
- Estimate probabilities from training data.
- Update the model while compressing.
- Send the frequency table or model to the decoder.

If the decoder does not have the same model, it cannot interpret the encoded string accurately.

### 15.2. Header overhead

A Huffman code can be very efficient per symbol, yet requires transmitting the code tree or codebook. For short files, the header portion can be larger than the bits saved.

Total size:

\[
B_{\text{total}}
=B_{\text{payload}}+B_{\text{model}}+B_{\text{header}}.
\]

When evaluating a real compressor, all of these components must be counted.

### 15.3. Adaptive models

Adaptive codes update probabilities or the code tree as they read data. This reduces the need to send the entire initial frequency table, but the encoder and decoder must update the model according to the exact same rule and in the exact same order.

Adaptive models can adapt when source statistics change, though update cost and latency must also be considered.

## 16. Comprehensive example: building and evaluating a code

### 16.1. Source distribution

Given four symbols:

| Symbol | Probability |
|---|---:|
| A | 0.5 |
| B | 0.25 |
| C | 0.125 |
| D | 0.125 |

Entropy:

\[
\begin{aligned}
H(X)
&=-0.5\log_2 0.5
-0.25\log_2 0.25\\
&\quad-2(0.125\log_2 0.125)\\
&=0.5+0.5+0.75\\
&=1.75\text{ bits/symbol}.
\end{aligned}
\]

### 16.2. Prefix code

Choose:

| Symbol | Codeword | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Check Kraft:

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}=1.
\]

The code is a prefix code and uniquely decodable.

### 16.3. Average length

\[
\begin{aligned}
L
&=0.5\cdot1+0.25\cdot2\\
&\quad+0.125\cdot3+0.125\cdot3\\
&=1.75\text{ bits/symbol}.
\end{aligned}
\]

In this example:

\[
L=H(X).
\]

The code achieves the exact entropy lower bound.

### 16.4. Why can it achieve the exact entropy?

All probabilities are negative powers of 2:

\[
p_i=2^{-l_i}.
\]

Therefore, the ideal length \(-\log_2p_i\) is already an integer for every symbol. There is no length-rounding overhead, so the prefix code achieves exact entropy.

## 17. Procedure for choosing a compression method

When designing a lossless code:

1. **Identify the source unit:** character, byte, word, data sample, or block.
2. **Estimate the distribution:** are symbol probabilities uniform or skewed; does the source have dependencies?
3. **Determine decoding requirements:** do you need instantaneous decoding, unique decodability, or can external length framing be used?
4. **Choose the code class:** fixed-length code, prefix code, block code, or arithmetic code.
5. **Compute entropy:** determine the theoretical limit under the source model.
6. **Generate the code:** use Shannon for a simple bound, Huffman for optimal symbol length, or arithmetic coding to approach the limit over sequences.
7. **Check Kraft:** verify that the lengths can form a prefix code.
8. **Compute average length:** \(L=\sum_i p_il_i\).
9. **Compute redundancy and efficiency:** compare L with H.
10. **Account for practical overhead:** add headers, model, buffers, stream termination, and synchronization requirements.
11. **Verify decoding:** confirm \(D(E(x))=x\) on data and edge cases.

## 18. Common mistakes

- **Confusing entropy with actual code length:** entropy is a bound under the source model, while a concrete code may be longer.
- **Ignoring unique decodability:** a short yet ambiguous code cannot recover the message.
- **Thinking every uniquely decodable code is a prefix code:** being a prefix code is a sufficient condition, not a necessary condition.
- **Checking Kraft in the wrong direction:** the sum \(\sum_i2^{-l_i}\) must not exceed 1.
- **Forgetting that lengths must be integers:** the ideal formula \(-\log_2p_i\) is usually not an integer.
- **Using the wrong probabilities:** average length is only meaningful under an appropriate source distribution.
- **Claiming Shannon codes are always optimal:** they guarantee \(L<H+1\), but Huffman can be shorter.
- **Confusing Huffman as optimal for all compression:** Huffman optimizes symbol-by-symbol binary prefix codes for a known distribution; it does not automatically exploit all sequential dependencies.
- **Ignoring codebook overhead:** the model and header can make a short file larger after compression.
- **Comparing bits per symbol with bits per byte:** units must be consistent.
- **Assuming an individual file must meet the entropy bound:** the bound is an average result under the model, not a guarantee for each individual message.
- **Ignoring conditional entropy:** dependent sources require contextual or block models to exploit redundant information.

## 19. Self-check

1. What does lossless compression require between the encoder and decoder?
2. How is average code length \(L\) computed?
3. How does a uniquely decodable code differ from a prefix code?
4. State Kraft's inequality for binary codes.
5. Is Kraft's condition necessary or sufficient for the existence of a prefix code?
6. What does McMillan's inequality extend?
7. How is the entropy of a discrete source defined?
8. Why can the average length of a uniquely decodable code not be smaller than entropy?
9. By what formula does a Shannon code choose lengths from probabilities?
10. What is the upper bound on the average length of a Shannon code?
11. What operation does Huffman's algorithm repeat?
12. Why can block coding approach entropy closer than symbol-by-symbol coding?
13. Distinguish redundancy from code efficiency.
14. Why does compressed file size also depend on model overhead?

**Suggested answers:**

1. For every valid message x, we must have \(D(E(x))=x\).
2. \(L=\sum_i p_i l_i\).
3. A prefix code has no codeword that is a prefix of another codeword and is always uniquely decodable; a uniquely decodable code does not necessarily have the prefix property.
4. \(\sum_i2^{-l_i}\leq1\).
5. For integer lengths, it is both a necessary and sufficient condition for the existence of a prefix code.
6. It proves the same Kraft condition is necessary for every uniquely decodable code.
7. \(H(X)=-\sum_i p_i\log_2p_i\).
8. From Kraft–McMillan and the non-negativity of KL divergence, it follows that \(L\geq H(X)\).
9. \(l_i=\lceil-\log_2p_i\rceil\).
10. \(H(X)\leq L<H(X)+1\).
11. Select the two nodes with the smallest weights and merge them into a node with weight equal to their sum.
12. The length-rounding overhead is amortized over a longer block; the upper bound on excess per symbol decreases as \(1/n\).
13. \(R=L-H\) is the average excess bits; \(\eta=H/L\) is the efficiency ratio.
14. The decoder must receive or know the model; the codebook, header, and termination markers also take up bits.

## 20. Connections to subsequent topics

Lossless compression limits start from the requirement of unique decodability. The Kraft–McMillan condition constrains codeword lengths; entropy sets the lower bound \(H(X)\leq L\); Shannon coding guarantees a prefix code with \(L<H(X)+1\); Huffman optimizes average length in the class of symbol-by-symbol binary prefix codes.

Block coding and arithmetic coding exploit the structure of the entire sequence to reduce rounding overhead, approaching entropy or the entropy rate. When evaluating a real compressor, one must consider the source distribution, dependencies among symbols, model cost, and exact recoverability. The goal is to achieve low average length while maintaining unique decodability for all valid messages.
