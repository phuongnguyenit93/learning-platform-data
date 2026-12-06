# Binary codes, codeword lengths, and unique decodability

Computers store and transmit data as bits 0 and 1. When we want to represent a set of symbols such as letters, commands, states, or measurement outcomes, we assign each symbol a bit string. The bit string assigned to a symbol is called a **codeword**; the set of codewords forms a **binary code**.

A code may use codewords of the same length or different lengths. Fixed-length codes make it easy to split a bitstream into blocks. Variable-length codes can use short codewords for frequent symbols and long codewords for rare symbols, but must ensure that the receiver can segment the bitstream into codewords uniquely. If a bit string has two valid ways to be parsed into codewords, the message cannot be recovered reliably.

This lesson belongs to the **Information Theory** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. Its content connects how data is represented in computers with code lengths and unique decodability. We will establish definitions, examine examples, study prefix codes, and use Kraft's inequality to evaluate the existence of binary codes.

After this lesson, you can:

- Describe a binary code as a mapping from a source alphabet to bit strings.
- Compute codeword lengths and the average length under a symbol distribution.
- Distinguish fixed-length codes from variable-length codes.
- Explain why fixed-length codes can be decoded by splitting into blocks.
- Check unique decodability by searching for multiple parsings of a bit string.
- Recognize prefix codes and explain why prefix codes are always uniquely decodable.
- Use a code tree to represent and decode prefix codewords.
- State Kraft's inequality for binary codes and understand its scope properly.

## 1. Source symbols and codewords

Let `S` be a finite source alphabet, for example:

\[
S=\{A,B,C,D\}.
\]

A **binary code** assigns each symbol `s∈S` a finite string consisting of bits 0 and 1. We denote the encoding mapping by:

\[
\boxed{c:S\to\{0,1\}^{+}.}
\]

Here `\{0,1\}^{+}` is the set of bit strings of positive length. The string `c(s)` is called the codeword of symbol s. The codeword length is denoted:

\[
\boxed{\ell(s)=|c(s)|.}
\]

Example:

| Source symbol | Codeword | Length |
|---|---|---:|
| A | `00` | 2 bits |
| B | `01` | 2 bits |
| C | `10` | 2 bits |
| D | `11` | 2 bits |

Each symbol is assigned a distinct codeword. When encoding a sequence of symbols `s₁s₂...sₙ`, we concatenate the codewords in order:

\[
c(s_1)c(s_2)\cdots c(s_n).
\]

For example, the message `CAB` is encoded as:

\[
c(C)c(A)c(B)=10\,00\,01=100001.
\]

The receiver needs a rule for splitting the string `100001` into codewords in order to recover `CAB` accurately.

## 2. Fixed-length codes

A fixed-length code is a code in which every source symbol is represented by a codeword with the same number of bits `r`:

\[
\ell(s)=r\quad\text{for all }s\in S.
\]

If the source alphabet has q symbols, the number of bit strings of length r is `2ʳ`. Therefore, to assign a distinct codeword to each symbol, we need:

\[
2^r\ge q.
\]

The smallest integer length satisfying this condition is:

\[
\boxed{r=\lceil\log_2q\rceil.}
\]

### Example

If a source has 5 symbols, 2 bits can only form 4 codewords (`00`, `01`, `10`, `11`), which is not enough. At least 3 bits are required since `2³=8`.

With a fixed-length code, the receiver only needs to know r and then split the bitstream into r-bit blocks. For example, if r=3:

```text
Luồng bit:  010 111 001 000
Chia khối:  010 | 111 | 001 | 000
```

If every block corresponds to a valid source symbol, decoding is straightforward. A block not assigned to any symbol can signal corrupted data or an invalid code.

### Advantages and limitations

- Easy to encode, decode, and determine codeword boundaries.
- No need to look ahead at subsequent bits to know when a codeword has ended.
- The length does not exploit differences in symbol occurrence frequencies.
- If q is not a power of 2, some bit strings of length r go unused.

## 3. Variable-length codes

In a variable-length code, symbols may be assigned codewords of different lengths. A common design approach is to use short codewords for frequently occurring symbols and long codewords for rare symbols.

Example:

| Symbol | Codeword | Length |
|---|---|---:|
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

If the symbol probabilities are:

\[
P(A)=\frac12,\quad P(B)=\frac14,
\quad P(C)=\frac18,\quad P(D)=\frac18,
\]

then the average code length is:

\[
\begin{aligned}
L&=\sum_{s\in S}P(s)\ell(s)\\
&=\frac12\cdot1+\frac14\cdot2
+\frac18\cdot3+\frac18\cdot3\\
&=\frac74=1.75\text{ bits/symbol}.
\end{aligned}
\]

This code uses on average 1.75 bits per symbol, whereas a fixed-length code for four symbols requires 2 bits per symbol. This result makes sense because symbol A appears more frequently than the other symbols.

However, variable-length codes require a clear rule for segmenting the bitstream. Otherwise, the receiver may not know where one codeword ends.

## 4. Unique decodability

A code is called **uniquely decodable** (UD) if every finite sequence of source symbols produces a distinct bit string. In other words, no two different sequences of source symbols produce the same bit string after encoding.

For a code `c`, the condition is that the extension of the encoding to symbol sequences must be injective:

\[
c(s_1)c(s_2)\cdots c(s_m)
=c(t_1)c(t_2)\cdots c(t_n)
\]

only when the two source sequences `s₁...sₘ` and `t₁...tₙ` are identical.

This does not merely require individual codewords to be distinct. Concatenations of multiple codewords must also be unambiguous.

### Example of a non-uniquely decodable code

Consider the code with three codewords:

\[
C=\{0,01,10\}.
\]

The bit string `010` has two parsings:

\[
010=0\mid10,
\]

and:

\[
010=01\mid0.
\]

The two parsings correspond to two different sequences of source symbols. Therefore, this code is not uniquely decodable.

When a code is not UD, the receiver cannot determine the source message with certainty from the bitstream alone, even without transmission errors.

### Example of a uniquely decodable code

Consider:

\[
C=\{0,10,11\}.
\]

Every codeword begins with 0 or 1. If the first bit is 0, the codeword must end right there because no codeword begins with `00` or `01`. If the first bit is 1, one more bit must be read to determine `10` or `11`. After identifying the first codeword, we repeat on the remainder.

This rule uniquely determines each boundary, so the code is UD. This is also a prefix code.

## 5. Prefix codes

A codeword u is a **prefix** of codeword v if v starts with the entire string u. For example, `10` is a prefix of `1011`; `1` is a prefix of `10`.

A code is called a **prefix code** if no codeword is a proper prefix of another codeword in the same code.

For example, `C={0,10,11}` is a prefix code:

- `0` is not a prefix of `10` or `11` because those two strings start with 1.
- `10` and `11` have the same length and thus cannot be proper prefixes of each other.

Conversely, in the code `{0,01,10}`, the codeword `0` is a prefix of `01`, so the code is not a prefix code.

### Why are prefix codes uniquely decodable?

Suppose there are two ways to parse the same bit string into codewords. Consider the first codeword of each parsing.

- If the two first codewords are different, one codeword must be a prefix of the other since both are initial segments of the same bit string.
- That contradicts the prefix property.
- Therefore, the two first codewords must be identical.

Removing the identical first codeword from both parsings and repeating the argument on the remaining string, eventually the two parsings must have the same number of codewords and each corresponding codeword must be equal.

Therefore:

\[
\boxed{\text{Every prefix code is uniquely decodable.}}
\]

The converse is not true: there exist codes that are UD yet not prefix codes. Thus, being a prefix code is a convenient sufficient condition for unique decodability, not a necessary condition.

### A UD code that is not a prefix code

Consider:

\[
C=\{0,01\}.
\]

Codeword `0` is a prefix of `01`, so the code is not a prefix code. Nevertheless, the code is still UD: after reading bit 0, if the next bit is 1 then the string must start with codeword `01`, because no codeword starts with 1; if the next bit is 0 or the string ends, then the first codeword is `0`. This rule uniquely determines the parsing.

This example shows that one should not equate the two concepts of UD and prefix codes.

## 6. Instantaneous decoding and code trees

Prefix codes also have the **instantaneous** decoding property: as soon as the end of a codeword is read, the receiver knows the corresponding symbol with certainty and does not need to look at subsequent bits.

One way to represent a prefix code is a binary tree:

- Each left downward edge carries bit 0.
- Each right downward edge carries bit 1.
- Each codeword corresponds to a path from the root to a node.
- Leaf nodes hold source symbols.

For example, the code `A→0`, `B→10`, `C→110`, `D→111` has the tree:

```text
                 (gốc)
                /     \
              0         1
             [A]       / \
                     0     1
                    [B]   / \
                         0   1
                        [C] [D]
```

No leaf node lies on the path to another leaf node. That is precisely the prefix property: one codeword cannot be the start of another codeword.

### Tree-based decoding algorithm

```text
decodePrefixCode(bitstream, root):
    node = root
    output = []

    for bit in bitstream:
        if bit == 0:
            node = node.left
        else:
            node = node.right

        if node does not exist:
            báo chuỗi bit không hợp lệ

        if node is a leaf:
            thêm ký hiệu tại node vào output
            node = root

    if node != root:
        báo luồng bit kết thúc giữa một từ mã

    return output
```

The algorithm starts at the root and follows each bit. When it reaches a leaf, it emits the symbol and returns to the root to decode the next codeword. If the bitstream ends while not back at the root, the trailing portion does not form a complete codeword.

## 7. Kraft's inequality for binary codes

Codeword lengths cannot be chosen arbitrarily. For a binary prefix code with lengths:

\[
\ell_1,\ell_2,\ldots,\ell_q,
\]

we have **Kraft's inequality**:

\[
\boxed{\sum_{i=1}^{q}2^{-\ell_i}\le1.}
\]

This condition is necessary for every binary prefix code. Kraft's theorem also states the converse: if a sequence of positive integer lengths satisfies the inequality above, then there exists at least one binary prefix code with exactly those lengths.

### Intuition from binary trees

A codeword of length `ℓ` corresponds to a node at depth ℓ in a binary tree. That node occupies a fraction `2⁻ℓ` of the space of sufficiently long paths.

If the code is prefix-free, no codeword is a prefix of another, so the path regions corresponding to different codewords do not overlap. The total fraction of space occupied cannot exceed 1:

\[
\sum_i2^{-\ell_i}\le1.
\]

### Verification examples

For lengths `1,2,2`:

\[
2^{-1}+2^{-2}+2^{-2}
=\frac12+\frac14+\frac14=1.
\]

We can construct the prefix code `{0,10,11}`.

For lengths `1,1,2`:

\[
2^{-1}+2^{-1}+2^{-2}=1.25>1.
\]

No binary prefix code exists with these three lengths.

### Do not use Kraft to conclude a specific set of codewords is UD

Kraft's inequality speaks to the possibility of a prefix code existing for a set of lengths, and is a necessary condition on the lengths of a UD code by McMillan's theorem. It does not claim that every assignment of bit strings having those lengths is UD.

For example, the code `{0,01,10}` has lengths `1,2,2`, a Kraft sum equal to 1, yet the code is not UD because the string `010` has two parsings. With the same set of lengths, the code `{0,10,11}` is a prefix code and UD.

## 8. Average length and code efficiency

If source symbol s has probability `p(s)` and its codeword has length `ℓ(s)`, the average length per source symbol is:

\[
\boxed{L=\sum_{s\in S}p(s)\ell(s).}
\]

Where:

\[
p(s)\ge0,\qquad \sum_{s\in S}p(s)=1.
\]

The unit of L is bits per source symbol. For a message of length N symbols, the expected number of bits is approximately `NL` if the symbols are generated according to the given distribution.

### Example comparing fixed-length and variable-length codes

A source has four symbols with distribution:

\[
p(A)=0.7,\quad p(B)=0.1,\quad
p(C)=0.1,\quad p(D)=0.1.
\]

A 2-bit fixed-length code for all symbols has:

\[
L_{fixed}=2\text{ bits/symbol}.
\]

The prefix code `A→0`, `B→10`, `C→110`, `D→111` has:

\[
\begin{aligned}
L_{variable}
&=0.7\cdot1+0.1\cdot2
+0.1\cdot3+0.1\cdot3\\
&=1.5\text{ bits/symbol}.
\end{aligned}
\]

Under the assumed distribution, the variable-length code reduces the average length from 2 to 1.5 bits per symbol. If the source distribution changes, the average efficiency can also change.

## 9. Fixed-length condition and Kraft's inequality

With q source symbols, a fixed-length code of length r has q distinct codewords. The condition is:

\[
q\le2^r.
\]

This is also consistent with Kraft's inequality: if all q codewords have length r then:

\[
q\cdot2^{-r}\le1.
\]

This implies `q≤2ʳ`. Therefore:

\[
r\ge\lceil\log_2q\rceil.
\]

With variable-length codes, different lengths can satisfy Kraft even though some codewords are shorter than `ceil(log₂q)`. In return, a symbol distribution and a suitable decoding structure are needed.

## 10. Checking unique decodability by parsing

For a small code, one can test UD by looking for a bit string with two parsings. If such a string is found, the code is definitely not UD.

For example, with:

\[
C=\{0,01,10\},
\]

we have:

```text
010
├── 0 | 10
└── 01 | 0
```

Two different parsings prove the code is not UD.

If no ambiguity is found in a few short strings, that is not sufficient to prove the code is UD in general. For larger codes or non-prefix codes, a systematic checking method is needed. One theoretical method is the Sardinas–Patterson algorithm, based on the suffixes left over when one codeword is a prefix of another.

### Idea of Sardinas–Patterson

Suppose C is the set of codewords. Start with set `S₁` consisting of the non-empty suffixes remaining when one codeword is a proper prefix of another codeword. Then repeatedly compare suffixes against codewords:

- If a suffix equals a codeword, an ambiguity is detected and the code is not UD.
- If a codeword is a prefix of a suffix, add the remainder of the suffix to the next set.
- If a suffix is a proper prefix of a codeword, add the remainder of the codeword to the next set.
- If the suffix sets become empty without detecting an ambiguity, the code is UD.
- Because the codeword set is finite and there are only finitely many suffixes of codewords, the process can be checked using a finite number of states.

At an introductory level, the important thing is to understand the goal: tracking the leftover bits between two potential parsings, rather than just testing a few arbitrary messages.

## 11. Common mistakes

- **Confusing codeword with message:** a codeword represents one source symbol; a message is a sequence of many symbols and is encoded by concatenating codewords.
- **Thinking distinct codewords guarantee a UD code:** individually distinct codewords can still concatenate into an ambiguous string.
- **Thinking variable-length codes are always undecodable:** variable-length codes can still be UD, especially if they are prefix codes.
- **Thinking every UD code is a prefix code:** being a prefix code is a sufficient condition, not a necessary condition.
- **Confusing a prefix code with the prefix of a message string:** the prefix condition applies among codewords within the same code.
- **Forgetting to check the trailing boundary:** a bitstream may end in the middle of a codeword, signaling incomplete or corrupted data.
- **Treating `ceil(log₂q)` as the optimal length for every code:** this is the minimum fixed length; variable-length codes can have smaller average length.
- **Using Kraft's inequality as a UD test for a specific set of codewords:** Kraft constrains lengths and the existence of a prefix code; it does not prove a given set of codewords is UD.
- **Ignoring the source distribution when comparing efficiency:** average length depends on the occurrence probabilities of symbols.
- **Assuming trailing extra bits are always valid:** padding conventions or message length framing must be specified to distinguish complete data from truncated data.
- **Using a prefix code without a consistent codebook:** the sender and receiver must use the same symbol–codeword mapping.

## 12. Procedure for designing and checking a binary code

When designing a code for a source alphabet, follow these steps:

1. **Identify the source alphabet:** list the symbols to be represented and verify that they are distinct.
2. **Determine the distribution:** if optimizing average length, estimate or specify the probability of each symbol.
3. **Choose the code type:** fixed-length or variable-length; determine whether instantaneous decoding is required or only UD.
4. **Assign codewords:** ensure each symbol has a distinct codeword and do not use the empty codeword.
5. **Check decodability:** try parsing strings, check the prefix property, or use a suitable UD method.
6. **Check lengths:** compute the `ℓᵢ` and the Kraft sum `Σ2⁻ˡⁱ`.
7. **Compute efficiency:** if the source distribution is known, compute `L=Σpᵢℓᵢ`.
8. **Check the bitstream:** specify how to handle termination, transmission errors, and message boundaries.
9. **Check both sides:** ensure the encoder and decoder use the same codebook and the same conventions.

| Question | What to check |
|---|---|
| Are there enough codewords for q symbols? | For fixed-length code of length r: `q≤2ʳ` |
| Is the code uniquely decodable? | No two distinct symbol sequences produce the same bit string |
| Is decoding instantaneous? | Prefix code: no codeword is a prefix of another |
| Can the length sequence form a prefix code? | `Σ2⁻ˡⁱ≤1` |
| Does the code save bits on average? | Compute `L=Σpᵢℓᵢ` and compare with alternatives |

## 13. Self-check exercises

**Exercise 1 – Fixed length.** A source alphabet has 9 symbols. At least how many bits per symbol are needed if using a fixed-length code? Explain using the number of bit strings that can be formed.

**Exercise 2 – Encoding a message.** Given `A→00`, `B→01`, `C→10`, `D→11`. Encode the message `CADB` and explain how to split the bitstream to decode it.

**Exercise 3 – Variable-length code.** With the code `A→0`, `B→10`, `C→110`, `D→111`, decode the string `01101110`.

**Exercise 4 – Ambiguity.** With the code `{0,01,10}`, find a bit string with two parsings and conclude about its UD property.

**Exercise 5 – Prefix property.** Check whether `{0,10,110,111}` is a prefix code. Use the prefix property to explain why the code is UD.

**Exercise 6 – UD but not prefix.** Consider the code `{0,01}`. Explain why the code is not a prefix code yet is still uniquely decodable.

**Exercise 7 – Kraft.** Check whether the length tuples `(1,2,2)`, `(1,1,2)`, and `(2,2,2,2)` can be the lengths of a binary prefix code. For each tuple, compute the Kraft sum and state the conclusion.

**Exercise 8 – Average length.** A source has four symbols with probabilities `0,5; 0,25; 0,125; 0,125`. Use a code with lengths `1;2;3;3` to compute the average length. Compare with a 2-bit fixed-length code.

**Exercise 9 – Code tree.** Draw the binary tree for the code `A→00`, `B→01`, `C→10`, `D→11`. Point out the leaf nodes and explain why this is a prefix code.

**Comprehensive exercise:** An encoder needs to represent 6 types of events. The probabilities are respectively `0,4; 0,25; 0,15; 0,1; 0,06; 0,04`. (a) Determine the minimum fixed length; (b) propose a variable-length tuple satisfying Kraft's inequality; (c) construct a prefix code with those lengths or describe how to build it on a tree; (d) compute the average length; (e) explain why knowing only the Kraft sum is not enough to assert that a specific set of codewords is UD; (f) state how to detect if a bit string has two ways to be decoded.

A binary code assigns a bit string to each source symbol; the codeword length determines the number of bits used for that symbol. Fixed-length codes are easy to split into blocks, while variable-length codes can reduce average length but require clear segmentation rules. Unique decodability guarantees that messages can be recovered, prefix codes provide instantaneous decoding, and Kraft's inequality constrains which length tuples can be used to build a prefix code.
