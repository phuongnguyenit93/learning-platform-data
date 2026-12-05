# Prefix-free codes and Kraft's inequality

When compressing data, we assign each source symbol a bit string to represent it. A good code needs to both save storage length and allow exact recovery of the original symbol sequence. If a codeword is not a prefix of any other codeword, the decoder can recognize immediately when a codeword ends without needing a delimiter. This structure is called a **prefix code**.

**Kraft's inequality** specifies what condition the codeword lengths must satisfy in order to construct a prefix code. For a binary code alphabet, the condition is that the sum of powers \(2^{-l_i}\) does not exceed 1. For a code alphabet with \(r\) symbols, base 2 is replaced by \(r\). This inequality connects code tree structure with code design feasibility and average length limits in data compression.

## 1. Coding and codewords

Suppose the source has a set of symbols:

\[
\mathcal S=\{s_1,s_2,\ldots,s_n\}.
\]

A **code** assigns each source symbol \(s_i\) a finite string over a code alphabet \(\mathcal A\). If the code alphabet has \(r\) symbols, we have:

\[
|\mathcal A|=r.
\]

In a binary code:

\[
\mathcal A=\{0,1\},\qquad r=2.
\]

The string assigned to a source symbol is called a **codeword**. The length of codeword \(c_i\) is denoted \(l_i\).

Example:

| Source symbol | Codeword | Length |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 11 | 2 |

Here, the set of codewords is \(\{0,10,11\}\), with lengths \(1,2,2\).

When encoding a sequence of source symbols, we concatenate the corresponding codewords together. For example, the sequence ABC is encoded as:

\[
0\;10\;11=01011.
\]

The problem to solve is: upon receiving the bit string 01011, how does the decoder know to split it into \(0|10|11\) if there are no delimiters?

## 2. Prefix of a string

A string \(u\) is called a **prefix** of string \(v\) if there exists a string \(w\), possibly empty, such that:

\[
v=uw.
\]

Example:

- 0 is a prefix of 01.
- 10 is a prefix of 1011.
- 101 is a prefix of 101.
- 11 is not a prefix of 1011.

A string is a proper prefix of another string if it is shorter than that string. In the definition of a prefix code, the key condition is that no codeword is a proper prefix of another codeword.

## 3. Prefix code

A code is called a **prefix code** if no codeword is a proper prefix of another codeword.

Example:

\[
\mathcal C=\{0,10,11\}
\]

is a prefix code:

- Codeword 0 is not a prefix of 10 or 11.
- Codewords 10 and 11 have the same length and thus cannot be proper prefixes of each other.

Conversely:

\[
\mathcal D=\{0,01,11\}
\]

is not a prefix code because codeword 0 is a prefix of 01.

### 3.1. Why can a prefix code be decoded immediately?

Consider the code \(\{0,10,11\}\). When reading a bit string from left to right:

1. If the first bit is 0, we immediately recognize codeword 0.
2. If the first bit is 1, we need to read one more bit: 10 or 11.
3. After recognizing a codeword, start reading from the next bit.

There is no need to look ahead at subsequent bits to decide whether the current codeword has ended. Therefore, a prefix code is an **instantaneous code**.

### 3.2. Prefix codes and uniquely decodable codes

A prefix code is always uniquely decodable, but the converse is not true: a code can be uniquely decodable while still having a codeword that is a prefix of another codeword.

Example:

\[
\{0,01\}
\]

is not a prefix code because 0 is a prefix of 01. However, this code is still uniquely decodable: when reading the encoded string, if a 1 is encountered it can only be the continuation of codeword 01; a 0 preceding 1 forms 01, and a 0 at the end of the string is codeword 0. One can check that every encoded string has a unique parsing.

Difference:

- Prefix code: can be decoded instantaneously, without waiting for additional symbols to determine boundaries.
- Uniquely decodable code: the entire encoded string has a unique parsing, but the decoder may have to wait for more data.

## 4. Tree representation of a code

A prefix code can be represented by an \(r\)-ary tree:

- The root represents the empty string.
- Each edge is labeled with a symbol from the code alphabet.
- A path from the root to a node represents a string.
- Each codeword is placed at a leaf node chosen as a code-terminating node.

For a binary code, each node has at most two branches, labeled 0 and 1.

Example code \(\{0,10,11\}\):

~~~text
          (root)
          /    \
        0       1
       [A]     / \
             0   1
            [B] [C]
~~~

The codewords correspond to the leaves marked A, B, C. No codeword is a prefix of another codeword because no chosen leaf lies on the path to another chosen leaf.

### 4.1. Prefix corresponds to the ancestor relation

In a code tree:

- If codeword \(u\) is a prefix of \(v\), the node for \(u\) is an ancestor of the node for \(v\).
- If no codeword is a prefix of another codeword, no code-terminating node is an ancestor of another code-terminating node.

Therefore, a prefix code corresponds to selecting terminating nodes such that no node is an ancestor of another. Such nodes form a set of leaves disjoint with respect to the ancestor relation.

## 5. Kraft's inequality

Given a code alphabet with \(r\) symbols and codewords of lengths:

\[
l_1,l_2,\ldots,l_n.
\]

If a prefix code with these lengths exists, then:

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

This is **Kraft's inequality**.

For a binary code \(r=2\):

\[
\boxed{
\sum_{i=1}^{n}2^{-l_i}\le1.
}
\]

Each term \(r^{-l_i}\) can be understood as the fraction of capacity of the code tree at depth \(l_i\) occupied by the \(i\)-th codeword. The total capacity of the codewords cannot exceed the entire tree.

## 6. Proof of necessity of Kraft's inequality

Suppose there is a prefix code over an \(r\)-symbol alphabet, with codewords of lengths \(l_1,\ldots,l_n\).

Let:

\[
L=\max_i l_i.
\]

Consider the \(r\)-ary tree down to depth \(L\). The total number of nodes at level \(L\) is:

\[
r^L.
\]

A codeword of length \(l_i\) determines a node at level \(l_i\). From that node down to level \(L\), there are exactly:

\[
r^{L-l_i}
\]

descendant nodes.

Because the code is a prefix code, no codeword is an ancestor of another codeword. Therefore, the sets of descendants at level \(L\) corresponding to different codewords are disjoint.

The total number of nodes at level \(L\) occupied by the codewords does not exceed \(r^L\):

\[
\sum_{i=1}^{n}r^{L-l_i}\le r^L.
\]

Dividing both sides by \(r^L\):

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

Thus, Kraft's inequality is a necessary condition on the lengths of any prefix code.

### 6.1. Intuition with binary codes

A first bit occupies half of the code tree, corresponding to \(2^{-1}=1/2\). A codeword of length 2 occupies a quarter, corresponding to \(2^{-2}=1/4\). A codeword of length 3 occupies an eighth, corresponding to \(2^{-3}=1/8\).

The chosen regions must not overlap if the code is prefix-free. The total fraction of capacity therefore cannot be greater than 1.

## 7. Sufficiency of Kraft's inequality

Kraft's theorem states that the above condition is also sufficient for the **existence** of a prefix code:

> For positive integers \(l_1,\ldots,l_n\), there exists an \(r\)-ary prefix code with exactly these lengths if and only if
>
> \[
> \sum_{i=1}^{n}r^{-l_i}\le1.
> \]

Sufficiency can be understood by constructing the codewords in non-decreasing order of length. We can place codewords into the tree from shallow to deep, always choosing a node that is unoccupied and does not lie beneath a previously chosen node.

### 7.1. Constructing a canonical code

One concrete construction is to create a canonical code (canonical prefix code):

1. Sort the symbols in non-decreasing order of codeword length; break ties using a fixed symbol order.
2. Assign the first codeword to consist of \(l_1\) zero digits.
3. For the next codeword of length \(l_i\), increment the integer value of the previous codeword by 1 and then shift left (multiply by \(r^{l_i-l_{i-1}}\)) to extend the length.
4. Write the resulting value in base \(r\), padded to exactly \(l_i\) digits by adding leading zeros.

When the Kraft sum does not exceed 1, the generated codes do not exceed the tree capacity and no codeword is a prefix of another.

Binary example with lengths:

\[
(l_1,l_2,l_3)=(1,2,2).
\]

We obtain:

| Symbol | Length | Canonical codeword |
|---|---:|---|
| A | 1 | 0 |
| B | 2 | 10 |
| C | 2 | 11 |

Kraft sum:

\[
2^{-1}+2^{-2}+2^{-2}
=\frac12+\frac14+\frac14=1.
\]

The constructed code is a prefix code.

## 8. Examples of checking Kraft's inequality

### 8.1. A length tuple that can form a prefix code

Consider the binary lengths:

\[
(1,2,3,3).
\]

We have:

\[
\begin{aligned}
\sum_i2^{-l_i}
&=2^{-1}+2^{-2}+2^{-3}+2^{-3}\\
&=\frac12+\frac14+\frac18+\frac18\\
&=1.
\end{aligned}
\]

Since the sum equals 1, a prefix code with these lengths exists. One example:

\[
\{0,10,110,111\}.
\]

No codeword is a prefix of another.

### 8.2. A length tuple with unused capacity

Consider:

\[
(2,2,2).
\]

We have:

\[
\sum_i2^{-l_i}
=3\cdot\frac14=\frac34\le1.
\]

A suitable prefix code is:

\[
\{00,01,10\}.
\]

The branch 11 remains unused. The Kraft sum equals \(3/4\), so there is still capacity in the code tree.

### 8.3. A length tuple that cannot form a prefix code

Consider:

\[
(1,1,2).
\]

Kraft sum:

\[
\frac12+\frac12+\frac14=\frac54>1.
\]

No binary prefix code exists with these three lengths. Two codewords of length 1 already occupy both branches at level 1, leaving no place to put the third codeword.

## 9. Kraft's inequality does not verify a specific assignment

Kraft's inequality addresses a **set of lengths** and the existence of at least one prefix code with those lengths. It does not guarantee that a specific set of codewords is prefix-free.

For example, the length tuple:

\[
(1,2,2)
\]

satisfies:

\[
2^{-1}+2^{-2}+2^{-2}=1.
\]

Yet the codeword set:

\[
\{0,01,11\}
\]

is not a prefix code because 0 is a prefix of 01.

Meanwhile:

\[
\{0,10,11\}
\]

is a prefix code with the exact same length tuple above.

Therefore, one must distinguish:

- Checking the Kraft sum: determines whether the length tuple is feasible.
- Checking the prefix relation: determines whether a specific codeword assignment is a prefix code.

## 10. Complete codes and Kraft sum equal to 1

For a finite prefix code, if:

\[
\sum_{i=1}^{n}r^{-l_i}=1,
\]

then the code uses up the capacity of the code tree in the sense that no new codeword can be added while preserving the prefix property. Such a code is often called a **complete prefix code**.

If the Kraft sum is less than 1, the tree has unoccupied regions and there may still be room to add codewords, depending on the current code structure.

Example:

- \(\{0,10,11\}\) has Kraft sum equal to 1 and is a complete code.
- \(\{00,01,10\}\) has Kraft sum \(3/4\), and branch 11 can still be used.

One should not infer that any code with Kraft sum less than 1 can accept a new codeword of arbitrary length; the new length must still fit within the remaining capacity.

## 11. Connection to the Kraft–McMillan inequality

Kraft's inequality originally described the lengths of prefix codes. A stronger result, called the **Kraft–McMillan inequality**, states that every uniquely decodable code over an \(r\)-symbol alphabet must also satisfy:

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

Difference:

- Kraft: necessary and sufficient condition for the existence of a prefix code with a given set of lengths.
- Kraft–McMillan: necessary condition for a uniquely decodable code; if the inequality holds, one can always construct a prefix code with the same set of lengths.

Therefore, if a length tuple violates Kraft's inequality, not only can no prefix code exist, but no uniquely decodable code can have those lengths either.

## 12. Average length and source entropy

Suppose source symbol \(s_i\) occurs with probability \(p_i\), where:

\[
\sum_{i=1}^{n}p_i=1.
\]

If the corresponding codeword has length \(l_i\), the average code length is:

\[
\boxed{\overline L=\sum_{i=1}^{n}p_i l_i}.
\]

Source entropy in base-\(r\) code alphabet:

\[
\boxed{
H_r(S)=-\sum_{i=1}^{n}p_i\log_r p_i.
}
\]

For uniquely decodable codes, the Kraft–McMillan inequality leads to the bound:

\[
\boxed{H_r(S)\le\overline L}.
\]

That is, the average code length cannot be smaller than the source entropy when using lossless symbol-by-symbol coding.

For binary codes, entropy is measured in bits. For a code alphabet with \(r\) symbols, entropy is measured in units of base-\(r\) digits.

### 12.1. Example

Suppose a source has three symbols:

| Symbol | Probability | Codeword | Length |
|---|---:|---|---:|
| A | 0.5 | 0 | 1 |
| B | 0.25 | 10 | 2 |
| C | 0.25 | 11 | 2 |

Average length:

\[
\overline L=0.5\cdot1+0.25\cdot2+0.25\cdot2=1.5
\]

bits/symbol.

Entropy:

\[
\begin{aligned}
H(S)
&=-0.5\log_2 0.5\\
&\quad-0.25\log_2 0.25
-0.25\log_2 0.25\\
&=0.5+0.5+0.5\\
&=1.5\text{ bits}.
\end{aligned}
\]

In this example:

\[
\overline L=H(S)=1.5.
\]

The code achieves the exact entropy bound.

## 13. Applications in data compression

### 13.1. Variable-length coding

If source symbols have different probabilities, we can assign shorter codewords to frequent symbols and longer codewords to rare symbols. Prefix codes allow concatenating codewords while still decoding instantaneously.

For example, in the code:

\[
A\mapsto0,\quad B\mapsto10,\quad C\mapsto11,
\]

if A occurs more frequently than B and C, the code can save average length compared to a fixed-length code.

### 13.2. Huffman's algorithm

Huffman's algorithm constructs a prefix code with optimal average length for a known symbol probability distribution, within the class of binary prefix codes. The idea is to merge the two symbols with the smallest probabilities into a new node, repeating until a code tree is formed.

Once the tree is built, the depth of a leaf corresponds to the codeword length. Because symbols are placed at the leaves, the resulting code is a prefix code. Kraft's inequality ensures the tree's length tuple is valid.

### 13.3. Data transmission and stream decoding

With a prefix code, the decoder can process the bitstream from left to right and emit a symbol as soon as it reaches a leaf node. This is useful in data transmission, stream reading, and sequential decoding.

If using a code that is only uniquely decodable but not prefix-free, the decoder may need to look ahead at more bits or know the end of the entire message.

## 14. Procedure for checking and designing prefix codes

When given a length tuple or a codeword set:

1. Determine the code alphabet with \(r\) symbols.
2. Record the length \(l_i\) of each codeword.
3. Compute the Kraft sum:
   \[
   K=\sum_i r^{-l_i}.
   \]
4. If \(K>1\), the length tuple cannot form a prefix code.
5. If \(K\le1\), a prefix code with those lengths can be constructed.
6. If a specific codeword set is already given, check separately whether any codeword is a prefix of another.
7. If source probabilities are given, compute the average length \(\overline L\) and compare with entropy.

For canonical codes, sort symbols by length and then generate codewords in a fixed order. This allows storing the codebook compactly: the decoder can reconstruct the codewords from the list of lengths and symbol order without storing the entire bit strings.

## 15. Common mistakes

| Mistake | Why is it wrong | How to fix |
|---|---|---|
| Thinking a prefix code only needs unique decodability | Unique decodability does not guarantee instantaneous decoding | Check that no codeword is a proper prefix of another |
| Using \(2^{-l_i}\) for a code alphabet with \(r\) symbols | The base must equal the size of the code alphabet | Use \(r^{-l_i}\) |
| Treating a Kraft sum less than 1 as an invalid code | This is a feasible length tuple, just with unused capacity | Use the condition \(\le1\) |
| Thinking a satisfied Kraft sum guarantees a specific codeword set is prefix-free | The inequality only checks the length tuple | Check the prefix relation separately |
| Thinking a Kraft sum greater than 1 can still be fixed by rearranging codewords | No assignment can overcome insufficient capacity | Choose a different length tuple |
| Confusing code length with symbol probability | \(l_i\) is the number of code symbols, \(p_i\) is the source probability | Distinguish the two quantities in formulas |
| Thinking the code with minimum average length always has each codeword shortest | Optimality is a probability-weighted sum | Consider both \(p_i\) and \(l_i\) |
| Applying base-2 entropy to an \(r\)-ary code without changing units | Entropy units depend on the logarithm base | Use \(\log_r\) for lengths measured in base-\(r\) digits |
| Forgetting that codewords lie at tree leaves | Internal nodes have descendants and create prefix relations | Choose only terminating nodes with no ancestor relation |
| Using Kraft's inequality as proof that a specific code is uniquely decodable | Kraft–McMillan is a condition on lengths, not a substitute for checking decoding | Distinguish length feasibility from properties of the assignment |

## 16. Self-check exercises

**Question 1.** Define a prefix code. Why can a prefix code be decoded instantaneously?

**Question 2.** Is the codeword set \(\{0,10,11\}\) a prefix code? Explain.

**Question 3.** Is the codeword set \(\{0,01,11\}\) a prefix code? Does Kraft's inequality hold for its length tuple?

**Question 4.** Check whether the binary length tuple \((2,2,2,3)\) can form a prefix code.

**Question 5.** A binary code has lengths \((1,1,2)\). Prove that no prefix code exists with this length tuple.

**Question 6.** Write Kraft's inequality for a code alphabet with 4 symbols.

**Question 7.** Distinguish Kraft's inequality from Kraft–McMillan's inequality.

**Question 8.** A source has probabilities \((0.5,0.25,0.25)\) and a code has lengths \((1,2,2)\). Compute the average length and the binary entropy.

### Suggested answers

1. No codeword is a proper prefix of another codeword. When reading from left to right, as soon as a codeword ends, no lookahead is needed to determine the boundary.
2. Yes. No codeword is a prefix of another codeword.
3. No, because 0 is a prefix of 01. However, the length tuple \((1,2,2)\) satisfies Kraft with sum equal to 1; another assignment such as \(\{0,10,11\}\) is a prefix code.
4. \(2^{-2}+2^{-2}+2^{-2}+2^{-3}=3/4+1/8=7/8\le1\), so a prefix code exists.
5. \(2^{-1}+2^{-1}+2^{-2}=5/4>1\), violating Kraft.
6. \(\sum_i4^{-l_i}\le1\).
7. Kraft gives the necessary and sufficient condition for the existence of a prefix code with a length tuple; Kraft–McMillan gives the necessary condition for any uniquely decodable code.
8. \(\overline L=0.5(1)+0.25(2)+0.25(2)=1.5\) bits; \(H=-0.5\log_2 0.5-2(0.25\log_2 0.25)=1.5\) bits.

## Conclusion

A prefix code is a code in which no codeword is a proper prefix of another codeword, allowing instantaneous decoding. For an \(r\)-ary code alphabet and codeword lengths \(l_i\), Kraft's inequality \(\sum_i r^{-l_i}\le1\) is the necessary and sufficient condition for the existence of a prefix code with those lengths. Code trees visually explain the Kraft sum as the fraction of capacity used; canonical codes provide a concrete construction. Kraft–McMillan extends the necessary condition to uniquely decodable codes, while entropy sets the lower bound on average length. These results form the mathematical foundation for lossless data compression and efficient code design.
