# Binary counter and total bit flips

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Amortized Analysis** chapter. The binary counter is a classic example showing that a single operation can take a lot of time, yet a long sequence of operations still has a constant amortized average cost per operation.

When incrementing the counter by one unit, the lowest bit always changes. If that bit is already 1, the carry must continue propagating to the next bit. In the worst case, a single increment can flip many bits, up to Θ(log n) bits when the counter consists entirely of 1-bits. However, higher bits only change after increasingly long intervals of increments. The total number of flips in n increments is strictly less than 2n.

This lesson will count the exact number of bit flips, prove the linear bound using the aggregate method, and then use the accounting method and potential function to explain why the amortized cost of each increment is constant.

## 1. The binary counter model

A binary counter stores a non-negative integer using bits. The bit at index 0 is the least significant bit (LSB); bits at higher indices represent higher powers of 2.

Example:

| Decimal value | Binary representation |
|---:|---|
| 0 | 0000 |
| 1 | 0001 |
| 2 | 0010 |
| 3 | 0011 |
| 4 | 0100 |
| 5 | 0101 |
| 6 | 0110 |
| 7 | 0111 |
| 8 | 1000 |

We consider the INCREMENT operation: increasing the counter value by 1. Assume the counter has enough bits to represent all values from 0 to n; no overflow occurs beyond the allocated width.

Pseudocode in the bit-by-bit flip model:

~~~text
INCREMENT(bits):
    i = 0

    while bits[i] == 1:
        bits[i] = 0
        i = i + 1

    bits[i] = 1
~~~

Consecutive 1-bits from low to high are set to 0; the first 0-bit is set to 1. This is binary addition by 1.

### 1.1. How is cost measured?

In this lesson, we use the bit-level model: each bit changing from 0 to 1 or from 1 to 0 counts as one bit flip with cost 1.

If the counter currently has t consecutive trailing 1-bits, the increment will:

- Flip the t 1-bits to 0.
- Flip the next 0-bit to 1.

The total number of flipped bits is:

\[
c=t+1
\]

If the current value is \(2^k-1\), the binary representation has all k low bits equal to 1. The increment turns it into \(2^k\), so it flips the k low bits to 0 and flips the new bit at position k to 1. The cost is k+1.

### 1.2. Assumptions about counter width

To analyze n increments starting from 0, enough bits must be allocated to store the value n. The required number of bits is:

\[
w=\lfloor\log_2 n\rfloor+1
\]

for n ≥ 1. If a fixed w-bit counter is used and incremented past \(2^w-1\), the counter will overflow and wrap around to 0 in modulo \(2^w\) arithmetic. Then the state sequence differs from the non-overflowing counter model being examined.

### 1.3. Bit-level and word-RAM are two different models

On ordinary computers, incrementing an integer that fits inside a machine word can be done with a single hardware instruction and is considered O(1) in the word-RAM model.

The bit-flip analysis here uses a more detailed model: we count the bits that actually change in the binary representation, or the steps an algorithm takes to simulate carry propagation. This model is useful for studying a data structure composed of many cells or bits, where an update operation can propagate across multiple positions.

One should not mix the two models without stating assumptions. The O(1) amortized conclusion under the bit-flip model says that the total number of changed bits is linear; it does not deny that a single increment can flip many bits.

## 2. Cost of an individual increment

Let t be the number of consecutive 1-bits at the lowest positions of the counter before incrementing. The bit immediately following that run must be 0, otherwise the counter would have one more consecutive 1-bit.

The actual cost of the operation is:

\[
c=t+1
\]

Examples:

| Value before | Binary before | Value after | Binary after | Bits flipped |
|---:|---|---:|---|---:|
| 0 | 0000 | 1 | 0001 | 1 |
| 1 | 0001 | 2 | 0010 | 2 |
| 2 | 0010 | 3 | 0011 | 1 |
| 3 | 0011 | 4 | 0100 | 3 |
| 4 | 0100 | 5 | 0101 | 1 |
| 5 | 0101 | 6 | 0110 | 2 |
| 6 | 0110 | 7 | 0111 | 1 |
| 7 | 0111 | 8 | 1000 | 4 |

A single increment can flip 1 bit, 2 bits, 3 bits, or more.

### 2.1. Best case

If the current lowest bit is 0, the increment only flips that bit to 1:

\[
c_{\mathrm{best}}=1=\Theta(1)
\]

This is the situation that occurs when the number of consecutive trailing 1-bits is 0.

### 2.2. Worst case

If the counter currently has k low bits all equal to 1, the increment flips those k bits to 0 and flips the k-th bit to 1. For a counter representing values not exceeding n, k can be \(\lfloor\log_2 n\rfloor\).

Therefore:

\[
c_{\mathrm{worst}}(n)=\Theta(\log n)
\]

An increment from 7 to 8 in the example above flips four bits. For a larger counter, an increment from \(2^k-1\) to \(2^k\) flips k+1 bits.

### 2.3. Why doesn't the worst-case describe the whole sequence?

States with many consecutive trailing 1-bits appear periodically. A bit at a higher position only changes after more increments than a bit at a lower position.

Example:

- Bit 0 changes at every increment.
- Bit 1 changes once every 2 increments.
- Bit 2 changes once every 4 increments.
- Bit 3 changes once every 8 increments.

Therefore, one cannot take the worst-case cost Θ(log n) of a single increment and multiply by n to conclude the total cost is Θ(n log n). One must count the flip frequency of each bit across the entire sequence.

## 3. Counting the total flips of each bit

Consider n consecutive increment operations, starting from counter 0. Number the bits starting from 0 at the lowest position.

Bit i changes value once every \(2^i\) increments. Therefore, in n increments, the number of times bit i is flipped is:

\[
F_i(n)=\left\lfloor\frac{n}{2^i}\right\rfloor
\]

Example with n = 13:

- Bit 0 flips 13 times.
- Bit 1 flips \(\lfloor13/2\rfloor=6\) times.
- Bit 2 flips \(\lfloor13/4\rfloor=3\) times.
- Bit 3 flips \(\lfloor13/8\rfloor=1\) time.
- Higher bits do not flip.

The total number of flips is:

\[
F(13)=13+6+3+1=23
\]

### 3.1. General formula

Summing the flips of all bits:

\[
F(n)=\sum_{i=0}^{\lfloor\log_2 n\rfloor}
\left\lfloor\frac{n}{2^i}\right\rfloor
\]

We can write the sum to infinity because terms where \(2^i>n\) are all 0:

\[
F(n)=\sum_{i=0}^{\infty}
\left\lfloor\frac{n}{2^i}\right\rfloor
\]

Drop the floor to get an upper bound:

\[
\begin{aligned}
F(n)
&\leq\sum_{i=0}^{\infty}\frac{n}{2^i}\\
&=n\left(1+\frac12+\frac14+\frac18+\cdots\right)\\
&=2n
\end{aligned}
\]

Because n ≥ 1, for sufficiently large indices i, n/2^i is still positive while its integer part is 0. Therefore, when dropping the floor, the geometric series includes extra positive terms that do not appear in F(n), so the inequality above is strict: F(n) < 2n.

Since each increment always flips at least bit 0 once, there are at least n flips:

\[
n\leq F(n)<2n
\]

Therefore:

\[
\boxed{F(n)=\Theta(n)}
\]

The total number of flips for n increments is linear, even though a single increment may require Θ(log n) flips.

### 3.2. Exact formula via the number of 1-bits

Let \(s_2(n)\) be the number of 1-bits in the binary representation of n, also called popcount(n).

We have the identity:

\[
\boxed{F(n)=2n-s_2(n)}
\]

Proof:

Write n in binary form:

\[
n=\sum_{j\geq0}b_j2^j
\]

where \(b_j\) is 0 or 1. For i ≥ 1:

\[
\left\lfloor\frac{n}{2^i}\right\rfloor
=\sum_{j\geq i}b_j2^{j-i}
\]

Sum over i from 1 to infinity and swap the order of summation:

\[
\begin{aligned}
\sum_{i=1}^{\infty}
\left\lfloor\frac{n}{2^i}\right\rfloor
&=\sum_{j\geq1}b_j
\sum_{i=1}^{j}2^{j-i}\\
&=\sum_{j\geq1}b_j(2^j-1)\\
&=n-\sum_{j\geq0}b_j\\
&=n-s_2(n)
\end{aligned}
\]

The i = 0 term equals n, so:

\[
F(n)=n+(n-s_2(n))=2n-s_2(n)
\]

Since \(1\leq s_2(n)\leq\lfloor\log_2 n\rfloor+1\) for n ≥ 1, the exact formula also shows that F(n) lies between n and close to 2n.

### 3.3. Example with n = 13

The number 13 has binary representation 1101, containing three 1-bits:

\[
s_2(13)=3
\]

Therefore:

\[
F(13)=2\cdot13-3=23
\]

The result matches summing bit by bit: 13 + 6 + 3 + 1 = 23.

### 3.4. Example when n is a power of two

If n = \(2^k\), the binary representation has only one 1-bit. Therefore:

\[
F(2^k)=2^{k+1}-1
\]

With n = 8, the total number of flips in eight increments is:

\[
8+4+2+1=15
\]

This is an example that comes close to the upper bound 2n, yet remains smaller than 2n.

## 4. Aggregate method (aggregate analysis)

The aggregate method directly computes the total cost of a sequence of n operations, and then divides by n to find the average amortized cost per operation.

Let \(c_i\) be the number of bits flipped during the i-th increment. The actual cost of the sequence is:

\[
C_n=\sum_{i=1}^{n}c_i
\]

From the bit-wise count:

\[
C_n=F(n)<2n
\]

Therefore, the average amortized cost per increment does not exceed:

\[
\frac{C_n}{n}<2
\]

It follows that:

\[
\hat c=O(1)
\]

This is a bound for every sequence of n increments starting from 0, regardless of whether that sequence contains many long flips.

### 4.1. Amortized is not probabilistic average

The result above does not assume that increments are chosen randomly. The counter performs a deterministic sequence of operations: incrementing 0 to 1, 1 to 2, and so on.

Probabilistic analysis usually computes the expectation under a random distribution of inputs or operations. Amortized analysis bounds the total cost of a valid sequence of operations, even when that sequence is chosen in an adversarial way.

Therefore, the statement “each increment costs O(1) amortized” does not mean every increment performs O(1) bit flips. It means the total cost of every sequence of n increments is bounded by O(n).

### 4.2. Why not multiply worst-case by n?

A worst-case increment can flip Θ(log n) bits. But to have an increment that flips k bits, the counter must pass through a range of preceding values; increments that flip many bits do not occur continuously at high frequency.

The bit-by-bit sum accurately accounts for that frequency. Bit 0 flips n times, bit 1 flips roughly n/2 times, bit 2 flips roughly n/4 times, and so forth. The sum is a decreasing geometric series:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

This is why the total cost is linear rather than n log n.

## 5. Accounting method

The accounting method assigns an amortized charge to each operation. Part of the charge pays the current actual cost; the remainder is kept as credit to pay for expensive operations in the future.

For the binary counter, we charge 2 units of credit for each increment.

Rules:

1. One unit pays for flipping the first 0-bit from 0 to 1.
2. The remaining one unit is placed as credit on the bit that just turned into 1.
3. When a 1-bit turns back to 0 in a later increment, use the credit stored on that bit to pay the flip cost.

Each bit that is currently 1 has exactly one unit of credit attached to it. When that bit changes from 1 back to 0, the credit is spent and the bit no longer holds credit.

### 5.1. Why are 2 units sufficient?

Every increment always has exactly one 0-bit turned into 1: the first 0-bit from low to high that the carry encounters.

Flipping the lower 1-bits to 0 is paid by the credit already stored on those exact bits from the previous time they were turned into 1.

Therefore, a charge of 2 for the current operation is enough to:

- Pay for one flip from 0 to 1.
- Store one credit for the newly set 1-bit.

No new charge is needed to pay for the 1-bits cleared in the same operation, because each such bit already had credit from before.

Since each operation is charged 2 units, the total amortized charge for n operations is:

\[
\widehat C_n=2n
\]

The total actual cost does not exceed the total charges collected, so:

\[
C_n\leq2n
\]

### 5.2. Illustration over eight increments

Start from 0000 and perform eight increments. Each time charge 2 credits.

| Increment | Before | After | Bits flipped | Newly stored credit |
|---:|---|---|---:|---|
| 1 | 0000 | 0001 | 1 | 1 on bit 0 |
| 2 | 0001 | 0010 | 2 | 1 on bit 1; spend bit 0 credit |
| 3 | 0010 | 0011 | 1 | 1 on bit 0 |
| 4 | 0011 | 0100 | 3 | 1 on bit 2; spend bit 0 and 1 credits |
| 5 | 0100 | 0101 | 1 | 1 on bit 0 |
| 6 | 0101 | 0110 | 2 | 1 on bit 1; spend bit 0 credit |
| 7 | 0110 | 0111 | 1 | 1 on bit 0 |
| 8 | 0111 | 1000 | 4 | 1 on bit 3; spend bit 0, 1, and 2 credits |

The total number of flips is 15. The total charge collected is 16. After the eighth increment, the counter 1000 has one 1-bit and one credit remains stored on bit 3.

The 1-unit difference is precisely the remaining credit. It will be spent when bit 3 flips back to 0 in a later increment.

### 5.3. Condition for the accounting method to be valid

Total stored credit must always be non-negative. One must not “borrow” credit from the future to pay for a current operation.

In this example, every 1-bit always has its own credit, so when it is necessary to flip a 1-bit to 0, we know for sure the credit was created when that bit previously turned into 1.

## 6. Potential method

The potential method models accumulated credit as a function on the state of the data structure.

Let:

- \(D_i\) be the counter state after i increments.
- \(c_i\) be the actual cost of the i-th increment.
- \(\Phi(D_i)\) be the potential of the state after the i-th increment.

The amortized cost of operation i is defined as:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

If the potential increases, the current operation is assessed an extra amortized cost to accumulate credit. If the potential decreases, the operation can have a high actual cost yet be offset by credit accumulated earlier.

### 6.1. Choosing a potential function for the counter

Choose the potential equal to the current number of 1-bits:

\[
\Phi(D)=\text{popcount}(D)
\]

This function is always non-negative:

\[
\Phi(D)\geq0
\]

Initially the counter equals 0, so:

\[
\Phi(D_0)=0
\]

Suppose before an increment there are t consecutive trailing 1-bits. The operation flips those t bits from 1 to 0 and flips the next bit from 0 to 1.

Actual cost:

\[
c_i=t+1
\]

Change in number of 1-bits:

- Loses t 1-bits in the tail.
- Gains one 1-bit at a higher position.

Therefore:

\[
\Phi(D_i)-\Phi(D_{i-1})=1-t
\]

Substituting into the amortized formula:

\[
\begin{aligned}
\hat c_i
&=(t+1)+(1-t)\\
&=2
\end{aligned}
\]

Thus, each increment has an amortized cost equal to exactly 2 under this potential function.

### 6.2. Summing amortized cost over the entire sequence

Summing from step 1 to step n:

\[
\sum_{i=1}^{n}\hat c_i
=
\sum_{i=1}^{n}c_i+
\Phi(D_n)-\Phi(D_0)
\]

Since each \(\hat c_i=2\), we have:

\[
2n=C_n+\Phi(D_n)
\]

because \(\Phi(D_0)=0\). It follows that:

\[
C_n=2n-\Phi(D_n)
\]

And the final potential is simply the number of 1-bits of n:

\[
\Phi(D_n)=s_2(n)
\]

Therefore:

\[
C_n=2n-s_2(n)
\]

We recover the exact formula for total flips already proved by the bit-counting method.

### 6.3. Why is non-negative potential needed?

From the general equation:

\[
C_n=\sum_{i=1}^{n}\hat c_i+\Phi(D_0)-\Phi(D_n)
\]

If \(\Phi(D_0)=0\) and \(\Phi(D_n)\geq0\), then:

\[
C_n\leq\sum_{i=1}^{n}\hat c_i
\]

Therefore, total actual cost does not exceed total amortized cost.

If a potential function could become unboundedly negative, this conclusion would no longer hold automatically. When choosing a potential function, one must check the initial value and ensure the potential always has a suitable lower bound.

### 6.4. Comparing the three methods

| Method | Style of argument | Result for the counter |
|---|---|---|
| Aggregate | Count total times each bit flips | \(C_n<2n\) |
| Accounting | Charge 2 credits per increment, store credit on 1-bits | \(C_n\leq2n\) |
| Potential | Choose \(\Phi=\) number of 1-bits, compute amortized cost | \(\hat c_i=2\) |

The three methods describe the same mechanism from three perspectives. Aggregate counts directly; accounting tracks concrete credits; potential encodes credits into a function on the state.

## 7. Time and memory bounds of the counter

In the bit-flip model:

- A single increment has worst-case cost O(log n).
- n consecutive increments have total cost Θ(n).
- Amortized cost per increment is O(1).
- The counter needs O(log n) bits to store values up to n.

One must distinguish the total number of flips from the number of allocated bits. Storage bits grow as log n, but each bit is flipped with a different frequency. Low bits are flipped often; high bits are flipped less often.

### 7.1. If only the current value is needed

The counter stores an integer from 0 to n. The number of bits needed is:

\[
\lfloor\log_2 n\rfloor+1
\]

Thus, representation memory is O(log n) bits. If the machine uses a fixed machine word large enough to hold n, the increment operation can be viewed as O(1) in the word-RAM model; the bit-level amortized result under discussion describes the detailed number of bit changes.

### 7.2. If every state is recorded

If the program stores all n+1 counter values in an array, memory will be much larger than keeping only the current state. If each value is stored using just enough bits, the total stored bits can be:

\[
\sum_{i=0}^{n}\Theta(\log(i+1))
=\Theta(n\log n)
\]

This is the cost of storing history, not the memory required by the active counter. When analyzing space, one must state clearly whether old states are stored.

### 7.3. If there is a reset operation

The O(1) amortized result is proved for a sequence consisting only of increment operations starting from 0. If the program interleaves resets to 0, arbitrary value assignments, or direct bit modifications, the new operation sequence must be analyzed.

A reset operation can change many bits at once. If that operation is counted as one operation, its actual cost can be Θ(log n). One must not automatically apply the bound of an increment-only sequence to an API that includes other operations.

## 8. Extension: multi-digit counters and similar structures

The bit-frequency argument is an example of a general pattern: low positions change frequently, while high positions change exponentially less often.

A base-b counter has digits from 0 to b−1. When incrementing by 1:

- The lowest digit always increases.
- If that digit reaches b−1, it returns to 0 and carries to the next digit.
- The process continues until a digit has not reached its maximum value.

If we count digit changes under the same model, the digit at position i changes with period b^i. In n increments, the number of changes at position i is bounded by:

\[
\left\lfloor\frac{n}{b^i}\right\rfloor
\]

Total number of changes:

\[
\sum_{i\geq0}\left\lfloor\frac{n}{b^i}\right\rfloor
\leq n\sum_{i\geq0}\frac1{b^i}
=\frac{b}{b-1}n
\]

For a constant b greater than 1, the sum is O(n). Since each increment changes at least one digit, the total is also Ω(n), so it is Θ(n).

### 8.1. Significance of decaying periods

A high position does not change on every operation. It only changes after lower positions complete a full cycle.

In base 2, bit i changes every \(2^i\) increments. In base b, digit i changes every \(b^i\) increments. The sum of frequencies is a convergent geometric series when b > 1.

This is the source of the constant amortized bound.

## 9. Common mistakes

**Multiplying the worst-case cost of a single operation by the number of operations.** A single increment can flip log n bits, but such increments become sparse. One must sum the actual cost of the entire sequence.

**Saying every increment always flips O(1) bits.** This is false in the worst case. The accurate statement is that each increment has O(1) amortized cost on an increment-only sequence.

**Confusing amortized with probabilistic expectation.** The aggregate proof does not require assuming bit positions or operations are chosen randomly.

**Forgetting that bit 0 flips on every increment.** The lowest bit contributes exactly n flips in n increments.

**Counting bit i as changing every \(2^{i+1}\) times.** Bit i changes every \(2^i\) increments in the model starting from 0; bit 0 changes every time.

**Ignoring newly expanded bits.** When incrementing from \(2^k-1\) to \(2^k\), bit k is newly used and is also flipped from 0 to 1.

**Applying the sum formula to a sequence starting at an arbitrary value without adjustment.** The formula \(F(n)=2n-s_2(n)\) assumes starting from 0 and performing n consecutive increments.

**Using a potential without a lower bound.** To deduce that total actual cost is bounded by total amortized cost, the final potential must be no lower than a known bound.

**Confusing stored bits with flip counts.** The counter only needs O(log n) bits to store value n, yet the total number of flips in n increments is Θ(n).

**Ignoring overflow.** The analysis assumes enough bits. A fixed-width counter will wrap around when exceeding the maximum value.

**Equating the bit-level model with the integer increment instruction.** A machine instruction can be viewed as O(1) if the integer fits in a machine word. Bit-flip analysis describes the detailed cost of representation and updates.

## 10. Procedure for analyzing a data structure with amortized analysis

When an operation has a cost that varies with state, analyze in order:

1. **Identify valid operation sequences:** increment-only, or also reset, delete, or arbitrary updates?
2. **Choose a cost model:** count bit flips, writes, comparisons, allocations, or word operations?
3. **Find the worst-case state:** for the counter, this is a state with many trailing 1-bits.
4. **Find the change period:** determine after how many operations each position or component changes.
5. **Count totals by component:** sum the number of times bit 0, bit 1, bit 2... change.
6. **Use geometric series or exact formulas:** derive the total bound.
7. **Compute amortized cost:** divide the total bound by the number of operations.
8. **If using accounting:** specify where credits are charged, stored, and spent; ensure non-negativity.
9. **If using potential:** choose a non-negative potential function and compute its change across one operation.
10. **State the limits of the conclusion:** the bound only applies to the assumed types of operation sequences and cost model.

### 10.1. How to present the conclusion

A complete conclusion for the binary counter should state:

- Worst-case of one increment: O(log n) bit flips.
- Total for n increments from 0: \(2n-s_2(n)\) bit flips.
- Total time: Θ(n).
- Amortized cost per increment: O(1).
- Counter memory: O(log n) bits.
- Assumptions: sufficient width, no overflow, and sequence consists only of increment operations.

## 11. Self-check exercises

**Exercise 1.** A binary counter starts from 0 and performs n increments. How many times is bit 0 flipped?

**Exercise 2.** How many times is bit i flipped in n consecutive increments?

**Exercise 3.** Write the total number of bit flips in terms of n as a sum of integers taking floors.

**Exercise 4.** Use a geometric series to prove the total number of flips is less than 2n.

**Exercise 5.** For n = 13, compute the total number of flips bit by bit and using the popcount formula.

**Exercise 6.** Why can a single increment cost Θ(log n) bit flips while the amortized cost remains O(1)?

**Exercise 7.** Choose a suitable potential function for the binary counter and compute the amortized cost of an increment with t trailing 1-bits.

**Exercise 8.** In the accounting method, where is credit stored and when is it spent?

**Exercise 9.** Why is an O(1) amortized conclusion not an average conclusion under a probability distribution?

**Exercise 10.** A counter has a fixed width w and performs increments past \(2^w-1\). Which assumption of the lesson no longer holds?

### Suggested answers

1. n times, because the lowest bit changes on every increment.
2. \(\lfloor n/2^i\rfloor\) times, because bit i changes once every \(2^i\) increments.
3. \(F(n)=\sum_{i=0}^{\infty}\lfloor n/2^i\rfloor\).
4. Drop the floor to get \(F(n)\leq n(1+1/2+1/4+\cdots)=2n\). Since each increment also flips bit 0, the total is at least n; hence F(n)=Θ(n).
5. Bit 0: 13; bit 1: 6; bit 2: 3; bit 3: 1; total 23. The number 13 is 1101, which has popcount 3, so \(2\cdot13-3=23\).
6. Increments that flip many bits occur infrequently. The total frequency of bit i is \(n/2^i\), and the sum over all bits is less than 2n.
7. Choose \(\Phi=\) number of 1-bits. The actual cost is t+1, and the potential change is 1−t, so the amortized cost equals 2.
8. Each bit currently equal to 1 holds one credit. When that bit changes from 1 to 0, its own credit is used to pay the flip cost.
9. An amortized proof bounds the total cost for every valid increment sequence; it does not require assuming randomness or an input distribution.
10. The assumption that the counter has enough bits to represent all values no longer holds. The counter will overflow and wrap back to 0 modulo \(2^w\).

## Conclusion

A single binary counter increment can flip Θ(log n) bits in the worst case, but n consecutive increments from 0 only produce a total of:

\[
F(n)=\sum_{i\geq0}\left\lfloor\frac{n}{2^i}\right\rfloor
=2n-s_2(n)=\Theta(n)
\]

Therefore, the amortized cost per increment is O(1). The aggregate method proves this by counting each bit's frequency; the accounting method stores one credit on each 1-bit; the potential method uses the number of 1-bits as the potential function and yields an amortized cost equal to exactly 2.

The conclusion applies only to consecutive increment sequences in the sufficient-width and per-bit flip cost model. Always distinguish the worst-case of a single operation from the total cost of the entire sequence, and distinguish amortized analysis from probabilistic expectation and the machine-word instruction model.
