# Data Error Checking: Parity Bits, Checksums, CRC, and Detection Limits

Data in computers is represented as bits, stored in memory, or transmitted across links. During storage and transmission, electrical noise, signal attenuation, hardware faults, collisions, or software glitches can flip one or more bits. A corrupted bit sequence can still look completely valid, so systems need a check to recognize when data may have been damaged.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners build foundational knowledge of computer systems from binary representation, digital logic, CPU, memory, and compilation to processes, threads, and operating systems; while connecting storage, networking, virtualization, containers, and distributed systems to explain performance, synchronization, and reliability. In the **Data Representation** chapter, this lesson focuses on three common error-detection techniques: **parity bits**, **checksums**, and **cyclic redundancy checks (CRC)**. These techniques add redundant information to data so the receiver can verify bit-sequence consistency.

## Learning Objectives

After this lesson, you will be able to:

- Explain why data needs redundant information to detect errors.
- Generate and verify even or odd parity bits.
- Describe how to compute one's-complement checksums over 16-bit words.
- Explain binary polynomial division in CRC and work through a simple example.
- Compare the error-detection capability, cost, and limitations of parity, checksums, and CRC.
- Choose an appropriate mechanism for a storage or transmission scenario, while distinguishing error detection from error correction and data authentication.

## 1. How Does Error Detection Work?

Suppose a sender needs to transmit a message consisting of bits \(m\). Rather than sending the message alone, the sender computes additional redundant bits \(r\) to form a codeword:

\[
c = \operatorname{encode}(m)
\]

The receiver recomputes check information from the received sequence and compares it against the accompanying redundancy. If the result violates the code's rules, the receiver knows the data has been corrupted. The better designed the redundancy, the broader the class of detectable errors.

You can think of sequences constructed according to the rules as **valid codewords**. When bits flip, the received sequence may fall outside the set of valid codewords and the error is detected. However, another error pattern could transform one valid codeword into a different valid codeword. In that case, the check will not detect the error.

Therefore, error detection always depends on the code and the error pattern. No general-purpose error-detection code guarantees catching every conceivable alteration to data.

Three goals must be distinguished:

- **Error detection:** determining whether data shows signs of alteration.
- **Error correction:** locating and recovering the original bits or data, usually requiring more redundant information.
- **Authentication:** verifying whether data came from a trusted source and has not been intentionally tampered with.

Parity, checksums, and CRC primarily serve the first goal. A system may combine them with retransmissions, error-correcting codes, or cryptographic mechanisms depending on requirements.

## 2. Parity Bit

Parity is a simple way to check the number of `1` bits in a group of data. The sender appends one bit called a **parity bit** so that the total count of `1` bits in the group satisfies a chosen property.

There are two common conventions:

- **Even parity:** the total number of `1` bits, including the parity bit, must be even.
- **Odd parity:** the total number of `1` bits, including the parity bit, must be odd.

### Parity Calculation Example

Given data:

\[
1011001
\]

The data has four `1` bits.

| Convention | Number of `1` bits in data | Parity bit to append | Transmitted sequence |
|---|---:|---:|---|
| Even | 4 | 0 | **10110010** |
| Odd | 4 | 1 | **10110011** |

With even parity, the sender appends 0 because the count of `1` bits is already even. With odd parity, the sender appends 1 to make the total count of `1` bits odd.

At the receiver, the system counts the `1` bits across the entire sequence. If using even parity and the total count of `1` bits is odd, the check flags an error. If using odd parity and the total count of `1` bits is even, the check also flags an error.

### Which Errors Does Parity Detect?

A single bit flip changes the parity of the count of `1` bits. Therefore, one-dimensional parity detects every error that flips an **odd number of bits**, such as one, three, or five flipped bits.

If an even number of bits flip together, parity does not change. For example, two `0` bits flipping to `1` increases the `1` count by two; two `1` bits flipping to `0` decreases the `1` count by two. In both cases, the check can still accept the corrupted sequence.

Parity also does not identify which bit failed. It only indicates that the parity rule was violated.

### Two-Dimensional Parity

Detection capability can be increased by arranging bits into a grid and adding parity for each row and each column. If exactly one bit flips, both the row and column containing that bit fail parity; their intersection pinpoints the erroneous bit's location.

This can support correcting a single-bit error in a data block, yet cannot resolve all multi-bit error patterns. Certain error combinations can cause row and column checks to balance out again.

Parity suits simple systems where hardware cost and redundant bit count must stay minimal. It is not strong enough as the sole protection mechanism for critical data.

## 3. Checksum

A checksum is a value computed from data contents. The sender divides the data into fixed-size chunks, combines those chunks via an arithmetic operation, and sends the result alongside the data. The receiver repeats the calculation to verify.

There are many checksum algorithms. A familiar one in network protocols is the **Internet checksum**, which uses one's-complement addition over 16-bit words.

### How the Internet Checksum Is Computed

Basic procedure:

1. Divide the data into 16-bit words. If the byte count is odd, pad a 0 byte at the end to form a complete word.
2. Sum the words using *one's-complement addition*.
3. If the sum generates a carry beyond 16 bits, wrap that carry back and add it to the lower 16 bits.
4. Invert all bits of the final sum to produce the checksum.

Example: suppose three data words are:

- **0x1234**
- **0x5678**
- **0x9ABC**

Ordinary addition:

\[
0x1234 + 0x5678 + 0x9ABC = 0x10368
\]

The result has a carry beyond 16 bits. Add the carry of 1 back into the lower 16 bits:

\[
0x0368 + 0x0001 = 0x0369
\]

Invert all bits of **0x0369** within 16 bits:

\[
\operatorname{checksum} = 0xFC96
\]

The sender places this checksum into the packet's corresponding field. Under the standard one's-complement verification check, the receiver sums the data words together with the checksum; a valid result is **0xFFFF**. If the result differs from the expected value, the packet is considered corrupted.

### Advantages and Limitations of Checksums

Checksums are generally simple to implement with integer addition, computationally cheap, and produce a compact check value. They are useful in protocols needing error checking at modest overhead.

However, checksums can miss compensating changes. For example, if one part of the data increases while another decreases in a way that preserves the sum, the checksum remains unchanged. With the Internet checksum, swapping the order of 16-bit words also leaves the sum unchanged because addition is commutative. This is one reason checksums cannot replace CRC in all environments.

Checksums also do not prove data authenticity. Anyone intentionally modifying data can recompute a new checksum if they know the algorithm and no secret key protects it.

## 4. CRC (Cyclic Redundancy Check)

CRC is a strong and widely used error-detection technique in communications, networking, and storage. Instead of summing data blocks like a checksum, CRC treats a bit sequence as the coefficients of a binary polynomial and performs polynomial division over the field \(GF(2)\).

In \(GF(2)\) arithmetic:

- Addition and subtraction are both equivalent to XOR.
- There are no carries during addition.
- Polynomial multiplication and division follow binary rules.

A CRC is defined by a **generator polynomial** \(G(x)\). If the generator polynomial has degree \(r\), the CRC produces \(r\) remainder bits.

### CRC Generation Procedure

Given a data bit sequence \(D\) and a generator polynomial of degree \(r\):

1. Append \(r\) zero bits to the end of \(D\).
2. Divide the new sequence by the generator polynomial using binary modulo-2 division.
3. Take the remainder \(R\), which has at most \(r\) bits.
4. Replace the appended zero bits with the remainder \(R\). The resulting sequence is the data followed by the CRC.

The receiver divides the entire received sequence by the same generator polynomial. If the remainder is 0, the sequence passes the CRC check. A nonzero remainder indicates an error was detected.

### Short Bit-Sequence CRC Example

Given data **1101** and generator polynomial **1011**. The generator has four bits, so its degree is 3; thus the CRC is 3 bits long.

Append three zero bits to the data:

\[
1101 \rightarrow 1101000
\]

Dividing **1101000** by **1011** via step-by-step XOR yields a remainder of **001**. The sender constructs the transmitted sequence:

\[
\text{Transmitted sequence} = 1101\,001 = 1101001
\]

The receiver divides **1101001** by **1011**. The remainder is **000**, so the sequence passes the check in this example.

A zero remainder only means no error was detected under the chosen polynomial. It does not prove with absolute certainty that the data was never altered.

### How Does CRC Detect Errors Better?

Exact detection capability depends on the generator polynomial and frame length. With a generator polynomial of degree \(r\) whose constant term is 1, CRC detects every single **burst error** of length not exceeding \(r\) bits. Carefully chosen CRC polynomials also provide additional multi-bit error-detection properties.

For longer, randomly distributed error patterns, the probability of an undetected error is commonly approximated as \(2^{-r}\). This is an estimate under random-error assumptions, not a guarantee that all longer errors have the same escape probability.

For instance, CRC-32 produces 32 remainder bits. Under standard random-error models, the probability of a random error escaping detection is roughly \(1/2^{32}\). CRC-32 is used in many frame and file formats, including Ethernet. Different CRC variants use different polynomials, initial values, and bit-processing rules; both sides must agree on the exact same variant to verify properly.

CRC is well suited when high-reliability burst error detection is required at low computational cost. Many network controllers and storage devices compute CRC in hardware.

## 5. Comparing Parity, Checksum, and CRC

| Criterion | Parity bit | Checksum | CRC |
|---|---|---|---|
| Redundant info | Usually 1 bit per group | A sum value, commonly 16 bits in Internet checksum | Remainder of length equal to polynomial degree, commonly 8, 16, or 32 bits |
| Computation | Count `1` bits or XOR | Sum data words, commonly using one's-complement addition | Binary polynomial division using XOR |
| Detection capability | Detects any odd number of bit flips in the group | Detects many errors, yet can miss compensating changes | Strong at multi-bit and burst errors; properties depend on polynomial |
| Cost | Very low | Low | Low to moderate; hardware-acceleratable |
| Example usage | Serial links and simple checks | Certain network protocol check fields | Ethernet, many storage and data-transfer formats |
| Main limitation | Misses any even number of flipped bits | Modifications can preserve the sum | Misses error patterns divisible by the generator polynomial; does not authenticate origin |

Do not judge one mechanism superior solely by counting redundant bits. Detection capability also depends on code structure, data length, common error patterns, and implementation. A well-chosen short CRC can outperform a longer checksum for specific error classes.

## 6. General Limitations of Error-Detection Techniques

### Some Errors Can Still Produce Valid Sequences

Every error-detection code checks only a set of rules. If data is altered into another sequence that still satisfies those rules, the check accepts it. This is a fundamental limit of error detection, not an implementation bug in a particular algorithm.

In coding theory, the minimum Hamming distance \(d_{\min}\) between valid codewords characterizes part of error-detection and correction capability. A code detects all errors flipping fewer than \(d_{\min}\) bits; to uniquely correct errors, the number of corrupted bits must be less than half the minimum distance. Single-bit parity has minimum distance 2, so it detects a single-bit flip without being able to locate and fix it.

### Error Detection Is Not Data Recovery

When a checksum or CRC flags an error, the receiver generally knows to discard or reprocess the data, yet does not know the original correct value. A system may request packet retransmission, re-read the storage block, or switch to a redundant replica.

If data must be recovered without retransmission, the system needs forward error correction (FEC), such as Hamming codes, Reed–Solomon codes, or LDPC codes in appropriate applications. These codes add enough redundancy to deduce the original data within a bounded error range.

### CRC and Checksums Do Not Prevent Intentional Tampering

CRC and checksums are designed primarily to detect accidental errors. They are not security mechanisms: anyone capable of altering the data can also recompute the corresponding check value.

When detecting intentional tampering or verifying sender identity is required, systems need keyed cryptographic mechanisms such as message authentication codes (MAC/HMAC) or authenticated encryption (AEAD). Digital signatures may be used when verification tied to public keys is needed. Never use CRC in place of these mechanisms.

### Protection Scope Must Be Defined Clearly

A check value protects only the data included in the calculation. If an important field is excluded from the check scope, errors in that field may go undetected. Similarly, both endpoints must agree on frame boundaries, bit ordering, padding, generator polynomial, and algorithm parameters.

## 7. Choosing a Technique in Practice

The following guidelines help in selection:

- Use parity when only a very cheap check over a small group of bits is needed and the system accepts its detection limits.
- Use a checksum when a simple, easy-to-compute check over data words matches the protocol's protection requirements.
- Use CRC when stronger burst-error detection is needed, especially at the data link layer or in storage formats.
- Use error-correcting codes when the system must recover data even when some bits are corrupted.
- Use MAC, HMAC, or AEAD when integrity must be protected against an adversary capable of actively modifying data.

In a typical data transmission flow, the sender frames the message and computes the check value; the receiver verifies the frame before passing data up to the next layer. If the check fails, the receiver may drop the frame or request retransmission depending on the protocol. For stored data, systems may verify on write, on read, or both, then retry reads or recover from another replica upon detecting corruption.

Reliable systems commonly layer multiple checks. Link-layer CRC can detect errors across a single hop, while transport-layer checksums verify data across a broader scope. Each layer protects a different scope; passing one check does not replace all others.

## 8. Self-Check Knowledge Quiz

1. A data sequence has 5 `1` bits. Under even parity, which bit should be appended? If two data bits flip simultaneously, will one-dimensional parity reliably detect it?
2. In the Internet checksum, why is a carry beyond 16 bits wrapped back and added to the lower 16 bits?
3. For a CRC with a degree-8 generator polynomial, how many bits long is the CRC remainder?
4. Why can a packet passing a CRC check still have been maliciously modified?
5. A system needs to recover corrupted data without being able to request retransmission. Does it need an error-detection mechanism or an error-correcting code?

**Answer hints:** Question 1: append 1; two flipped bits may go undetected because parity stays unchanged. Question 2: that is the one's-complement addition rule of the Internet checksum. Question 3: 8 bits. Question 4: CRC uses no secret key, so someone modifying the data can recompute the CRC. Question 5: it needs an error-correcting code, such as an FEC scheme matched to the error model.
