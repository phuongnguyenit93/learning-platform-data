# Information Content, Entropy, and Their Relationship to Uncertainty

A message saying "the server is still running normally" may be highly predictable, whereas "the server just went down" may be rare. In terms of wording length, the two messages do not necessarily differ. Yet regarding **how surprising the outcome is**, they do not carry the same amount of information.

That is the central idea of **information theory**: when an event is less probable under a probability model, learning that it happened yields more *Shannon information*. Before observing the outcome of a source with multiple possibilities, **entropy** measures the *average* uncertainty about that outcome.

In the *Information and Representation* chapter of Computer Science Fundamentals, these concepts connect probability, logic, bit representation, data encoding, compression algorithms, database analysis, and state prediction in networked systems. They help answer questions like: "How unpredictable is an outcome?", "How far can this data source be compressed?", and "How much uncertainty does knowing one more attribute eliminate?"

## 1. Starting from Possible Outcomes

Suppose a measurement or experiment has outcome set:

\[
\Omega=\{x_1,x_2,\ldots,x_n\}.
\]

A **discrete random variable** `X` takes one of those values with probability:

\[
p_i=P(X=x_i),\qquad p_i\ge 0,\qquad\sum_{i=1}^{n}p_i=1.
\]

For example, let `X` be the outcome of tossing a coin:

| Outcome | Symbol | Probability in fair model |
| --- | --- | ---: |
| Heads | `N` | 0.5 |
| Tails | `S` | 0.5 |

Before observing, both outcomes are equally likely. Once we see the outcome, uncertainty about **that single toss** vanishes. Yet if the coin is biased with `P(N)=0.9` and `P(S)=0.1`, we already have reason to expect "heads" beforehand. The exact outcome is still unknown, yet **average uncertainty is lower**.

Distinguish two objects:

1. **A specific event:** e.g., the last toss landed tails. Its information content depends on that event's probability.
2. **The source generating events:** e.g., a coin tossed repeatedly. Entropy is the average uncertainty over the distribution of possible outcomes.

Probabilities are not something computers "know on their own." They come from physical models, business rules, prior knowledge, or observed data. If the probability model is wrong, information measures computed from it will not reflect the true source under study.

## 2. Self-Information of an Event

For an outcome `x` with probability `p(x)>0`, **self-information** — also called **surprisal** — is defined as:

\[
I(x)=-\log_2 p(x)=\log_2\frac{1}{p(x)}.
\]

Using base-2 logarithms gives units in **bits of information**.

| Event probability `p(x)` | Information `I(x)` | Interpretation |
| ---: | ---: | --- |
| 1 | 0 bits | Certain outcome; zero surprise under the model. |
| 1/2 | 1 bit | One of two equally likely outcomes. |
| 1/4 | 2 bits | Event with probability one-quarter. |
| 1/8 | 3 bits | Event with probability one-eighth. |
| 1/16 | 4 bits | Event with probability one-sixteenth. |

Easy rule of thumb: **Halving probability adds one bit of information**.

### Example: Biased Coin

With `P(N)=0.9` and `P(S)=0.1`:

\[
\begin{aligned}
I(N)&=-\log_2(0.9)\approx0.152\text{ bits},\\
I(S)&=-\log_2(0.1)\approx3.322\text{ bits}.
\end{aligned}
\]

**Tails** is rarer and therefore far more surprising. The figure 3.322 bits **does not mean** one toss creates more than three physical bits in a storage cell; it measures the event's surprise under the assumed distribution.

### Why Choose a Logarithm?

If two events `A` and `B` are **independent**, then:

\[
P(A\cap B)=P(A)P(B).
\]

Therefore:

\[
\begin{aligned}
I(A\cap B)
&=-\log_2[P(A)P(B)]\\
&=I(A)+I(B).
\end{aligned}
\]

Because of this property, the information content of independent events **adds up**. This is crucial when analyzing symbol sequences, messages, and data blocks.

**Boundary case:** `p=1` gives 0 information. If a model assigns `p=0` to an outcome yet that outcome occurs, the model is falsified or incomplete; `-\log_2 0` has no finite value. Never plug `p=0` into the formula as ordinary arithmetic.

## 3. Entropy: Average Uncertainty Before Observing Outcomes

A rare event can be very surprising, yet source entropy must weigh **all possibilities by their probabilities**. **Shannon entropy** of a discrete variable `X` is defined as:

\[
\boxed{H(X)=-\sum_{i=1}^{n}p_i\log_2 p_i
=\sum_{i=1}^{n}p_i I(x_i)}
\]

By mathematical convention, the term `0\log_2 0` is taken as 0 via the limit `\lim_{p\to0^+}p\log_2p=0`.

Thus, entropy is the **expected value (probability-weighted average)** of self-information:

\[
H(X)=\mathbb{E}[I(X)].
\]

This clarifies the difference:

- **`I(x)`**: we already observed outcome `x`; how surprising was it?
- **`H(X)`**: before observing the outcome, how uncertain are we on average?

When `I` is in bits, entropy has units of **bits per source outcome/symbol**. When computing entropy of a multi-symbol block, units may be stated as bits per block. Always specify **which unit is being measured**.

### 3.1. Fair Coin

\[
\begin{aligned}
H(X)
&=-0.5\log_2 0.5-0.5\log_2 0.5\\
&=0.5+0.5=1\text{ bit/toss}.
\end{aligned}
\]

### 3.2. Biased Coin

With heads probability 0.9 and tails 0.1:

\[
\begin{aligned}
H(X)
&=-0.9\log_2 0.9-0.1\log_2 0.1\\
&\approx0.9(0.152)+0.1(3.322)\\
&\approx0.469\text{ bits/toss}.
\end{aligned}
\]

Even though **landing tails** carries about 3.322 bits of information, tails occurs only with probability 0.1. Averaged over all tosses, entropy is only about **0.469 bits/toss**.

### 3.3. Fair Six-Sided Die

Each face has probability `1/6`, so:

\[
H(X)=-6\left(\frac16\log_2\frac16\right)
=\log_2 6\approx2.585\text{ bits/roll}.
\]

This is the average uncertainty of **one fair die outcome**, not a claim that each roll is stored in literally 2.585 bits in computer memory. Fixed-length encoding can use 3 bits/face; coding many consecutive outcomes together can approach the average entropy limit under suitable conditions.

## 4. How Does Entropy Relate to Uncertainty?

For a variable with `n` distinct possible outcomes under the same model, entropy satisfies:

\[
0\le H(X)\le\log_2 n.
\]

- **Zero entropy** occurs when one outcome has probability 1: the outcome is completely certain.
- **Maximum entropy** `\log_2 n` occurs when all `n` outcomes are **equally likely**: no outcome is favored.
- **Intermediate entropy** occurs when multiple outcomes are possible, with some more likely than others.

Suppose there are only two outcomes, with probabilities `p` and `1-p`. The function:

\[
h_2(p)=-p\log_2p-(1-p)\log_2(1-p)
\]

is called **binary entropy**.

| `p` | `1-p` | `h_2(p)` (bits) | Observation |
| ---: | ---: | ---: | --- |
| 1 | 0 | 0 | Completely certain. |
| 0.99 | 0.01 | ≈ 0.081 | Nearly predictable. |
| 0.9 | 0.1 | ≈ 0.469 | Clearly skewed. |
| 0.75 | 0.25 | ≈ 0.811 | Substantial uncertainty remains. |
| 0.5 | 0.5 | 1 | Maximum average uncertainty for two outcomes. |

Binary entropy is symmetric: `h_2(p)=h_2(1-p)`. In other words, a 90% success / 10% failure source and a 10% success / 90% failure source share the **exact same entropy** if we only track outcome frequencies. Operationally, those two systems differ enormously! Entropy **does not** evaluate outcome quality or desirability.

### More Outcomes Do Not Necessarily Mean Higher Entropy

Source A has two equally likely outcomes: 1 bit of entropy. Source B has four outcomes with probabilities `(0.97, 0.01, 0.01, 0.01)`: almost every time we can predict the first outcome nearly for sure, so B's entropy is below 1 bit. **The count of possible outcomes is not enough**; we must know the probability distribution.

Among sources with the same number of outcomes, the more uniform the distribution, the higher the entropy. Yet never turn that observation into "higher entropy means more valuable data": **statistical uncertainty** and **practical utility** are distinct concepts.

## 5. Four-Message Example: Same Symbol Count, Different Information Content

A service emits one of four status codes:

| Status | Symbol | Probability | Event Information |
| --- | --- | ---: | ---: |
| Operating normally | `A` | 1/2 | 1 bit |
| High load | `B` | 1/4 | 2 bits |
| Transient network error | `C` | 1/8 | 3 bits |
| Memory error | `D` | 1/8 | 3 bits |

Entropy:

\[
\begin{aligned}
H(X)
&=\frac12(1)+\frac14(2)+\frac18(3)+\frac18(3)\\
&=0.5+0.5+0.375+0.375\\
&=\boxed{1.75\text{ bits/message}}.
\end{aligned}
\]

If all four states were equally likely, entropy would be `\log_2 4=2` bits. Here state A is more probable and can be represented shorter when encoding many messages, if the format permits.

One prefix encoding (no codeword is a prefix of another) is:

| Symbol | Bit code | Length |
| --- | --- | ---: |
| A | `0` | 1 bit |
| B | `10` | 2 bits |
| C | `110` | 3 bits |
| D | `111` | 3 bits |

Average code length:

\[
\begin{aligned}
L&=\frac12(1)+\frac14(2)+\frac18(3)+\frac18(3)\\
&=1.75\text{ bits/symbol}.
\end{aligned}
\]

In this special distribution, the prefix code achieves exact equality with entropy. That is a **very convenient example** because all probabilities are negative powers of 2. For other distributions, the average length of a single-symbol prefix code typically **does not equal exact entropy**; block coding or arithmetic coding can get closer to the bound.

```mermaid
flowchart TD
    R["Start reading code"] -->|0| A["A"]
    R -->|1| B0["Read second bit"]
    B0 -->|0| B["B"]
    B0 -->|1| C0["Read third bit"]
    C0 -->|0| C["C"]
    C0 -->|1| D["D"]
```

Given a symbol stream, the decoder reads bits until hitting a complete codeword, then starts the next symbol. The prefix property prevents ambiguity over where codewords end.

## 6. Entropy and Data Compression Limits

In **lossless source coding**, the goal is converting data into a shorter representation while recovering original symbols exactly. Entropy provides a **theoretical bound on average code length** once a suitable probability model is given.

In the standard result for a discrete source encoded with uniquely decodable binary prefix codes, the average code length `L` per symbol for a well-chosen code satisfies:

\[
H(X)\le L < H(X)+1
\]

(under standard source coding assumptions and known probabilities). The upper bound does not mean every encoding satisfies it; it guarantees that suitably constructed codes exist.

If symbols occur **independently and identically distributed** (i.i.d.), the entropy of an `m`-symbol block is:

\[
H(X_1,\ldots,X_m)=mH(X).
\]

When encoding sufficiently long blocks or using suitable source coding methods, average bits **per symbol** can approach `H(X)`. Still, real files must carry structure, headers, probability models, block boundaries, and sometimes error-checking data.

### Why Do Repeated Sequences Compress Well?

Suppose a file consists of many consecutive `A` characters. Even though each character is stored in a fixed-size format, the data is **highly predictable**: after seeing a long run, one easily predicts the next character. Compressors can represent repeated runs with much shorter structures.

Conversely, if a bit string is generated **independently and fairly**, each next bit has 1 bit of entropy; on average, no lossless, uniquely decodable system can represent all strings from that distribution in under 1 bit per bit.

This does not mean "any file that looks random cannot compress" or "any small compressed file is meaningless." Compressibility depends on **probability models, repetition structure, context, and the compression algorithm**. A source that appears complex byte-by-byte may have long-range dependencies exploitable by a better model.

### Encoding Is Not Compression

Storing a status code in an 8-bit byte is a **storage format** choice. An entropy of 1.75 bits/symbol does not mean stored records occupy only 1.75 bits per row. Compressing across records introduces metadata overhead, random-access constraints, update complications, and decode latency.

In databases, a status column with only four values might use dictionary encoding, run-length encoding, or columnar compression if distribution and ordering suit it. Entropy **explains statistical limits**, while format selection depends on query and update requirements.

## 7. When Outcomes Are Related: Conditional Entropy

Given two discrete random variables `X` and `Y`, if we know `Y`'s value before predicting `X`, uncertainty may change.

**Conditional entropy**:

\[
H(X\mid Y)=\sum_y P(Y=y)\,H(X\mid Y=y).
\]

This is the remaining average uncertainty about `X` given `Y`. It relies on the conditional probability distribution `P(X=x\mid Y=y)`.

For discrete variables with finite entropy:

\[
0\le H(X\mid Y)\le H(X).
\]

**Note on "on average":** knowing one specific value `Y=y` can yield `H(X\mid Y=y)` higher than `H(X)`. The inequality above holds **on average across all values `y`**, not claiming every single observation shrinks uncertainty.

### Two Contrasting Examples

**Case 1 — Independence.** `X` and `Y` are outcomes of two fair coins tossed independently:

\[
H(X)=1,\quad H(Y)=1,\quad H(X\mid Y)=1.
\]

Knowing whether the second coin is heads or tails gives zero help in predicting the first coin.

**Case 2 — Complete dependence.** `Y=X`, meaning both variables always match:

\[
H(X)=1,\quad H(Y)=1,\quad H(X\mid Y)=0.
\]

Knowing `Y` determines `X` immediately. Both cases involve two binary variables, yet the **additional** information from the second variable differs completely.

## 8. Joint Entropy and Mutual Information

**Joint entropy** `H(X,Y)` measures uncertainty of the **outcome pair** `(X,Y)`:

\[
H(X,Y)=-\sum_x\sum_y P(x,y)\log_2 P(x,y).
\]

A key identity is the **chain rule**:

\[
\boxed{H(X,Y)=H(Y)+H(X\mid Y)}
\]

and symmetrically:

\[
H(X,Y)=H(X)+H(Y\mid X).
\]

In the two independent coins example, `H(X,Y)=2` bits. When `Y=X`, `H(X,Y)=1` bit because the pair has only two outcomes (`(heads, heads)` and `(tails, tails)`), each with probability 1/2.

### Mutual Information: How Much Does Knowing Y Help Understand X?

**Mutual information** is defined as:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y)}
\]

which can also be written:

\[
I(X;Y)=H(X)+H(Y)-H(X,Y).
\]

This is the **average** reduction in uncertainty about `X` when `Y` is known.

- If `X` and `Y` are independent, `I(X;Y)=0`.
- If `Y` completely determines `X`, `I(X;Y)=H(X)`.
- For discrete variables, `0\le I(X;Y)\le\min\{H(X),H(Y)\}`.

| Case | `H(X)` | `H(X\mid Y)` | `I(X;Y)` |
| --- | ---: | ---: | ---: |
| Two independent fair coin outcomes | 1 | 1 | 0 |
| `Y=X` with fair `X` | 1 | 0 | 1 |

Mutual information is **symmetric**: `I(X;Y)=I(Y;X)`. However, two variables having positive mutual information does not prove one **causes** the other: both might depend on a shared third cause.

### Concept Map

```mermaid
flowchart TD
    A["Distribution P(X)"] --> B["Event information I(x)"]
    A --> C["Entropy H(X): average uncertainty"]
    D["Additional variable Y"] --> E["Conditional entropy H(X|Y)"]
    C --> F["I(X;Y) = H(X) - H(X|Y)"]
    E --> F
    C --> G["Lossless source coding bound"]
```

## 9. Conditional Information in Decision Trees and Data Analysis

A classification algorithm can choose features by measuring how much knowing a feature reduces the entropy of the target label.

Suppose label `Y` has two equally likely outcomes. Knowing no features:

\[
H(Y)=1\text{ bit}.
\]

If attribute `A` determines the label exactly, `H(Y\mid A)=0`. **Information gain**:

\[
IG(Y;A)=H(Y)-H(Y\mid A)=1\text{ bit}.
\]

If `A` is completely independent of the label, `IG(Y;A)=0`. Mutual information and information gain here express the **same idea**: average reduction in label uncertainty upon learning the attribute.

On real datasets, we typically **estimate** probabilities from observed counts and compute entropy before/after splitting. An attribute that splits into tiny groups can look artificially useful merely by chance on the training sample; validate on unseen data and watch out for overfitting.

A practical operations question: when reviewing logs, we might ask "How well does knowing the HTTP error type predict task failure status?" Conditional entropy and mutual information help quantify statistical association. They do not by themselves prove root causes; timestamps, traces, deployment changes, and other evidence remain necessary.

## 10. Per-Symbol Distributions vs. Temporal Structure

A common mistake is computing the entropy of **each individual symbol** and treating that as the exact compression limit for the whole sequence. If symbols are correlated, that ignores information already provided by earlier symbols.

Consider two bit sources:

- **Source A:** each bit is 0 or 1 with probability 1/2, independent across bits.
- **Source B:** the first bit is 0 or 1 with probability 1/2, and every subsequent bit **repeats the first bit**.

At any single fixed position, both sources have:

\[
P(X_t=0)=P(X_t=1)=\frac12,\qquad H(X_t)=1\text{ bit}.
\]

Yet for an `m`-bit block:

\[
\begin{aligned}
H(X_1,\ldots,X_m)&=m &&\text{(Source A)},\\
H(X_1,\ldots,X_m)&=1 &&\text{(Source B)}.
\end{aligned}
\]

In Source B, once the first bit is known, all remaining bits **are completely predictable**. A block representation can store the first bit plus repeat count, paying only the count/format overhead; for large `m`, average bits per source bit becomes very small.

For sources where the limit exists, we can examine the **entropy rate**:

\[
\bar H=\lim_{m\to\infty}\frac{H(X_1,\ldots,X_m)}{m}.
\]

In the two examples above, `\bar H_A=1` bit/symbol and `\bar H_B=0` bits/symbol. This distinguishes **marginal entropy** at a single instant from **remaining uncertainty per symbol across the sequence**.

That explains why compression algorithms exploit **context, repeated strings, sequential correlation, and data structure**, rather than just counting single-byte frequencies.

## 11. Computing Entropy Yourself in Python

The snippet below computes entropy for a discrete probability distribution. It skips zero-probability outcomes via `0\log 0=0` and checks that probabilities sum to 1.

```python
from math import isfinite, log2


def shannon_entropy(probabilities: list[float]) -> float:
    if not probabilities:
        raise ValueError("Must have at least one probability")
    if any((not isfinite(p)) or p < 0 for p in probabilities):
        raise ValueError("Probabilities must be finite and non-negative")
    if abs(sum(probabilities) - 1.0) > 1e-9:
        raise ValueError("Probabilities must sum to 1")

    return -sum(p * log2(p) for p in probabilities if p > 0)


print(round(shannon_entropy([0.5, 0.5]), 3))       # 1.000
print(round(shannon_entropy([0.9, 0.1]), 3))       # 0.469
print(round(shannon_entropy([1 / 6] * 6), 3))      # 2.585
print(round(shannon_entropy([0.5, 0.25, 0.125, 0.125]), 3))  # 1.750
```

This function uses floating-point arithmetic and a tolerance for summing to 1; it is **educational code illustrating the principle**, not an exact numerical library for arbitrary probability models.

### Estimating Entropy from Observed Data

Given `N` observations where outcome `x_i` occurs `n_i` times, empirical frequency estimates are:

\[
\hat p_i=\frac{n_i}{N},\qquad
\hat H(X)=-\sum_i\hat p_i\log_2\hat p_i.
\]

For instance, 100 service status observations with 50 A's, 25 B's, 13 C's, and 12 D's yield an estimate close to the illustrative distribution `(1/2, 1/4, 1/8, 1/8)`. Smaller samples or shifting distributions can yield markedly different values.

Key points with real data:

1. **Sample must match the source:** collecting logs only during peak hours may misrepresent the whole day.
2. **Sufficient sample size:** rare events may miss small samples; unseen does not mean true probability is 0.
3. **Account for temporal drift:** network error probabilities shift with configs, load, and software versions.
4. **Define the observation unit:** a log line, request, session, or user can yield very different distributions.
5. **Do not ignore dependencies:** single-event code entropy differs from sequence entropy when events cluster or depend on prior state.

Plugging empirical frequencies directly into the formula can also exhibit **finite-sample bias**, especially with many rare outcomes. For serious analysis, consider confidence intervals, smoothing methods, or dedicated estimators matching data assumptions.

## 12. Shannon Entropy, Bit Counts, and Information Security

"Entropy" is used across many contexts, inviting confusion.

### 12.1. Entropy Is Not the Byte Length of a Message

A character stored in 8 bits in a given format may carry far less than 8 bits of entropy if strongly predictable from context. Conversely, an outcome with 10 bits of surprisal can still sit inside a short field if the system pre-assigned a code to that outcome; **surprisal** is not the fixed length of the field storing it.

Actual codeword length also depends on unique decodability, message volume, header costs, and accommodating all other outcomes.

### 12.2. Entropy Does Not Measure Truth or Meaning of a Message

A completely false sentence can be rare and have high self-information under a language distribution. A critical alert message can repeat often and be highly predictable yet immensely useful to operations. Shannon theory quantifies **statistical uncertainty of a symbol source**, not factual truth, speaker reliability, or practical value of content.

### 12.3. Shannon Entropy Differs from Security Metrics

In security, how easily a secret can be guessed often depends on the **maximum probability of a single choice**, rather than average entropy alone.

A common metric is **min-entropy**:

\[
H_{\infty}(X)=-\log_2\left(\max_x P(X=x)\right).
\]

For a binary variable with probabilities `0.9` and `0.1`:

- Shannon entropy `H(X)\approx0.469` bits.
- Min-entropy `H_\infty(X)=-\log_2 0.9\approx0.152` bits.

These two metrics answer **different questions**. When evaluating secrets or random number generators for security, never inspect Shannon entropy alone and conclude "hard to guess" or "secure enough." Model how secrets are generated and the attacker's capabilities.

### 12.4. Do Not Mechanically Apply Discrete Formulas to Continuous Signals

In this lesson, the main formulas apply to **discrete random variables**. For continuous variables with probability density functions, one uses **differential entropy**, which behaves differently: it can be negative and depends on choice of units/scale. It cannot be interpreted as "minimum bits to store an exact real number," because continuous reals in mathematics have infinitely many values.

To represent physical signals in computers, specify **sampling and quantization**, target precision, and noise models; entropy of the resulting quantized codes then belongs to the discrete setting.

## 13. Common Misconceptions

| Misconception | Why It Is Not Accurate | Accurate Understanding |
| --- | --- | --- |
| "Rare events have high entropy." | Entropy is a property of a **source distribution**, not a single event. | Rare events have high **surprisal**; entropy is average surprisal. |
| "More possible values always mean higher entropy." | The distribution may be heavily skewed. | Consider both outcome count and probability distribution. |
| "Higher entropy means a more important message." | Entropy does not measure value, meaning, or truth. | Distinguish statistical uncertainty from business value. |
| "Entropy 1.75 bits means storing each message in 1.75 bits." | Memory and physical codes use integer bits and carry structural overhead. | 1.75 is an achievable **average length** in suitable coding contexts. |
| "Knowing one more variable always reduces uncertainty in every case." | A specific observed value can make the conditional distribution less predictable. | `H(X\mid Y)\le H(X)` holds **on average**. |
| "Single-byte frequencies suffice to assess whole-file compressibility." | Bytes can correlate across time or position. | Analyze joint entropy, conditional entropy, or entropy rate. |
| "Small-sample frequencies equal true probabilities." | Data suffers from sampling error, selection bias, and time variation. | Treat `\hat p` as an estimate with assumptions and uncertainty. |
| "High mutual information proves causation." | Two variables can share a common cause. | Mutual information measures **statistical association**, not causality. |

## 14. Practice Exercises with Guided Solutions

Try solving before reading the hints.

**Exercise 1 — Biased coin toss.** Given `P(N)=3/4`, `P(S)=1/4`. Compute the information when landing N, when landing S, and the coin's entropy. Compare with a fair coin.

**Exercise 2 — Four states.** Variable `X` takes A, B, C, D with probabilities `1/2, 1/4, 1/8, 1/8` respectively. Find a binary prefix code whose average length equals entropy, and explain why fixed 2-bit/symbol coding is less efficient in **average length**.

**Exercise 3 — Error prediction.** A service succeeds on 80% of requests and fails on 20%. Tracking only success/failure labels, what is entropy in bits/request? How many bits of surprisal does a single failure carry? Why shouldn't failure surprisal be treated as source entropy?

**Exercise 4 — Conditional information.** Two fair bits `X` and `Y` are always equal. Compute `H(X)`, `H(Y)`, `H(X,Y)`, `H(X\mid Y)`, and `I(X;Y)`.

**Exercise 5 — Dependent sequence.** A 100-bit string is created by picking the first bit fairly and repeating it 99 times. What is the entropy at each position? What is the entropy of the entire 100-bit string? Explain why multiplying single-position entropy by 100 gives the wrong answer.

**Exercise 6 — Log analysis.** You have 10,000 service status logs from one day and see only 1 critical error. List at least three questions about data collection before using `1/10,000` as tomorrow's predicted error probability.

### Reference Hints

**Exercise 1.** `I(N)=-\log_2(3/4)\approx0.415` bits; `I(S)=-\log_2(1/4)=2` bits.

\[
H(X)=-\frac34\log_2\frac34-\frac14\log_2\frac14
\approx0.811\text{ bits}.
\]

Entropy is lower than the fair coin's 1 bit because one outcome is favored.

**Exercise 2.** One valid code: A = `0`, B = `10`, C = `110`, D = `111`; average length `1.75` bits/symbol, while fixed `00, 01, 10, 11` needs 2 bits/symbol. Both allow decoding once the convention is agreed.

**Exercise 3.**

\[
H(X)=-(0.8\log_2 0.8+0.2\log_2 0.2)
\approx0.722\text{ bits/request}.
\]

Surprisal of one failure is `-\log_2(0.2)\approx2.322` bits; that is only the failure event's information, whereas average entropy must also weight successful requests by 0.8.

**Exercise 4.** `H(X)=H(Y)=1`, `H(X,Y)=1`, `H(X\mid Y)=0`, `I(X;Y)=1` bit. The pair has only two outcomes `(0,0)` and `(1,1)`, equally likely.

**Exercise 5.** At each position `t`, `H(X_t)=1` bit. The entire string has only two equally likely possibilities (all 100 zeros or all 100 ones), so `H(X_1,\ldots,X_{100})=1` bit. Multiplying by 100 is valid only for independent symbols under matching assumptions.

**Exercise 6.** You could ask: do logs capture all requests or only a sample? Are records independent, or did one incident cause clustered failures? Will tomorrow's system, load, software version, and timing match today's? How is "critical error" defined? Could errors be dropped or certain cohorts go unlogged? Such questions assess **distribution and generalizability** instead of blindly trusting one observed frequency.

## 15. Self-Check List When Using Entropy

Before applying formulas to a data problem or program design, ask yourself:

1. **What is the random variable?** A message, a byte, a reading, or a sequence of events?
2. **Is the outcome set defined?** Are outcomes distinct and exhaustive of relevant possibilities?
3. **Where do probabilities come from?** Assumptions, models, or observed data? Are they valid and summing to 1?
4. **Do I need surprisal or entropy?** Am I evaluating an observed event or the source prior to observation?
5. **Did I state the right unit?** Bits per event, per symbol, or per block?
6. **Are outcomes independent?** If correlated, have conditional or joint/sequence entropy been considered?
7. **Is there contextual information?** Which variable reduces uncertainty, and by how much on average?
8. **Is this a theoretical bound or practical storage size?** Have formats, headers, block lengths, and compression costs been considered?
9. **Do conclusions exceed formula scope?** Entropy alone does not prove value, predictive quality, causality, or security level.

Self-information `I(x)` answers **"how surprising was learning this specific event occurred?"**. Entropy `H(X)` answers **"before observing, how uncertain are we on average about the outcome?"**. Conditional entropy `H(X\mid Y)` and mutual information `I(X;Y)` tell us **how much additional data reduces average uncertainty**. Mastering these three levels underpins analyzing data sources, selecting encodings, compressing information, and building statistically grounded algorithms.
