# Amortized Cost and How It Differs from Average Cost

A dynamic array typically allows appending an element at the end very quickly. However, when its memory region is full, it must allocate a larger region and **copy all existing elements**. Such an insertion can take time proportional to the array size. So why is appending to the end of a dynamic array still commonly described as having **`O(1)` amortized cost**?

The answer lies in **analyzing a sequence of operations**, rather than looking only at individual operations in isolation. Expensive copies do not occur on every append; if capacity grows geometrically, the total number of elements ever copied across many appends remains linearly bounded in the number of operations. This result is a **mathematical guarantee**, requiring no assumption that input data arrives randomly.

That differs from **average-case analysis**, which requires specifying a probability distribution over the inputs or cases considered. This lesson clarifies the distinction through dynamic arrays, binary counters, stacks, two-stack queues, and examples close to data structures in real programs.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **per-operation cost**, **single-operation worst-case cost**, **total cost of an operation sequence**, **amortized cost**, and **probabilistic average cost**.
2. Explain accurately what "`append` has `O(1)` amortized cost" means without mistakenly thinking every `append` is fast.
3. Apply three amortization methods: **aggregate method**, **accounting/credit method**, and **potential method**.
4. Analyze capacity-doubling dynamic arrays, binary counters, `MULTIPOP`, and a queue built from two stacks.
5. Spot situations where an amortized claim breaks down, such as changing growth/shrinking policies.
6. Connect theoretical results to memory, runtime, performance testing, and real API/system design.

## 1. First Define What "Cost" Is Being Counted

**Cost analysis** is meaningful only when we know which basic operations are counted and how large the input is.

For dynamic arrays, we choose an **illustrative cost model**:

- Writing one element into a memory slot costs **1 unit**.
- Copying one element to a new memory region costs **1 unit**.
- OS allocation overhead, CPU caches, and implementation constants are excluded for now.

Under that model:

| Situation | Work | Actual operation cost in model |
| --- | --- | --- |
| Space remains in array | Write one new element | `1` |
| Array full, holding `k` elements | Copy `k` elements then write new element | `k+1` |
| Looking at result after `m` appends | Sum all costs of `m` operations | `\sum_{i=1}^{m}c_i` |

Let `c_i` denote the **actual cost** of the `i`-th operation in the model. Here "actual" contrasts with the **amortized cost assigned to the operation by the proof method**; it does not necessarily mean milliseconds measured on a real machine.

### Different Levels of Evaluation

```mermaid
flowchart TD
    A["Operation spec and data state"] --> B["Choose cost model"]
    B --> C["Count actual cost c_i per operation"]
    C --> D["Examine total cost of whole sequence"]
    D --> E["Prove amortized bound"]
    B --> F["If probability distribution exists"]
    F --> G["Compute expected / average cost"]
    E --> H["Cross-check with empirical benchmarks"]
    G --> H
```

You cannot freely swap **copy counts**, **CPU instructions**, **disk accesses**, and **response time** while keeping the same conclusion. An `O(1)` analysis in memory-slot operations may not reflect allocation overhead, I/O services, or copying very large element payloads.

## 2. What Exactly Is Amortized Cost?

**Amortized analysis** seeks to guarantee the total cost of **any valid sequence of operations** under the stated initialization conditions and data-structure rules.

A typical statement:

> For every integer `m\ge 1` and every sequence of `m` valid operations starting from the specified state, total cost is at most `Cm+B`, where `C` and `B` are constants independent of `m`.

Written concisely:

$$
\forall \sigma=(op_1,\ldots,op_m),\qquad
\sum_{i=1}^{m}c_i(\sigma)\le Cm+B.
$$

Then the **average amortized cost per operation** is bounded by:

$$
\frac{1}{m}\sum_{i=1}^{m}c_i
\le C+\frac{B}{m}.
$$

We typically call this **`O(1)` amortized cost per operation**. This does **not** mean `c_i=O(1)` for *each* operation independently; a single operation can still be very expensive.

### Why Is It Called "Amortized"?

We imagine lightweight operations building up a **reserve** to pay for a heavy operation occurring later. The large cost is **spread across** many operations in the sequence.

This is an analogy in algorithm analysis, **not fixed-asset depreciation/amortization in financial accounting**. The word "amortized" here describes **distributing computational cost** to prove a total bound.

### Limits of the Guarantee

Amortized guarantees depend on:

- **The considered operation set:** insertions only, or deletions and shrinking too?
- **Initial state:** empty array, empty stack, or an already populated structure?
- **Execution policy:** doubling capacity or adding one slot each time?
- **Cost model:** does copying one element count as one unit?

Changing any of these can cause the old proof **no longer to apply**.

## 3. How Does Amortized Differ from Average-Case?

The following three statements sound similar yet differ in **subject and quantifiers**:

| Analysis type | Question | Needs probability distribution? | Type of guarantee |
| --- | --- | --- | --- |
| **Worst-case per operation** | At most how much can a single operation cost in a valid state? | No | Upper bound on each individual step |
| **Average-case** | When inputs or scenarios are drawn from a stated distribution, what is the expected cost? | **Yes** | Bound on expectation under distribution |
| **Amortized** | Over **any sequence** of valid operations, how is total cost bounded? | **No** | Total bound distributed over operation count |

For a capacity-doubling dynamic array, one append may have to copy `k` elements, so **worst case is `\Theta(k)`** in current size. Yet **`m` consecutive appends from an empty array** have `O(m)` total cost; hence the amortized average is `O(1)` per append.

**No contradiction:** a sequence can contain a few expensive operations and many cheap ones. An amortized bound constrains only **total cost**, not requiring every individual step's cost to be small.

### Amortized Is Not "Averaging a Set of Measured Results"

If we run nine appends and observe a total of 24 units, we can compute the **observed mean** `24/9\approx2.67` units. That number accurately describes **the sequence that was run**, yet by itself proves nothing about all sequences of larger lengths.

Amortized analysis takes a stronger step: **proving a total bound for every valid sequence**. Probabilistic average-case analysis takes a different step: **assuming a distribution**, then taking the expectation of cost. Both can be true simultaneously without being equated.

## 4. Aggregate Method

This is the most direct approach: **sum the total cost** of a sequence of `m` operations, then divide by `m`.

### 4.1. Capacity-Doubling Dynamic Array

Suppose a dynamic array initially has **capacity 1** and holds **0 elements**. On each append to the end:

1. If space remains, just write the new element, cost `1`.
2. If full, allocate a new region of **double the old capacity**, copy all existing elements, then write the new element. With `k` old elements, modeled cost is `k+1`.

An example with 9 appends:

| Append | Elements before | Capacity before | Elements copied | Cost `c_i` | Capacity after |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 2 | 1 | 1 | 1 | 2 | 2 |
| 3 | 2 | 2 | 2 | 3 | 4 |
| 4 | 3 | 4 | 0 | 1 | 4 |
| 5 | 4 | 4 | 4 | 5 | 8 |
| 6 | 5 | 8 | 0 | 1 | 8 |
| 7 | 6 | 8 | 0 | 1 | 8 |
| 8 | 7 | 8 | 0 | 1 | 8 |
| 9 | 8 | 8 | 8 | 9 | 16 |

Total new element writes are `9`. Total elements copied during expansions:

```text
1 + 2 + 4 + 8 = 15

Total cost = 9 + 15 = 24
Sequence average = 24 / 9 ≈ 2.67
```

The 9th step costs **9 units**, far more than ordinary steps, yet the total for the whole sequence stays below `3\times9=27`.

### 4.2. Proving `O(m)` Total Cost

Once `m` elements have been appended, capacity expansions occurred only when the prior element count was:

```text
1, 2, 4, 8, 16, ...
```

Let `k` be the number of elements copied at the **final expansion** before or during the `m`-th append. Then `k` is a power of 2 and `k<m`.

Total copied elements never exceed:

$$
1+2+4+\cdots+k=2k-1<2m.
$$

Each new element is also written exact once, totaling `m` writes. Thus:

$$
\underbrace{\sum_{i=1}^{m}c_i}_{\text{total cost}}
=m+\underbrace{\text{total copies}}_{<2m}
<3m.
$$

If `m=1`, no expansion occurs, total is `1`, and the upper bound still holds. Therefore, **`m` `append` calls from an empty array cost `O(m)`**, yielding **`O(1)` amortized per `append`**.

**What has NOT been proved:** that each individual append runs in `O(1)` worst case. Actually, appending to a full array can still cost `\Theta(k)` because `k` elements must be copied.

### 4.3. Simulating Cost Counting in Python

The following code simulates **exact write/copy counts in the model**, not measuring real `list` allocation runtime in CPython:

```python
def chi_phi_them_mang_dong(m: int) -> list[int]:
    if type(m) is not int or m < 0:
        raise ValueError("m must be a non-negative integer")

    size = 0
    capacity = 1
    costs = []

    for _ in range(m):
        copies = 0
        if size == capacity:
            copies = size
            capacity *= 2

        costs.append(copies + 1)  # Copies + write new element.
        size += 1

    return costs


costs = chi_phi_them_mang_dong(9)
print(costs)         # [1, 2, 3, 1, 5, 1, 1, 1, 9]
print(sum(costs))    # 24
print(len(costs))    # 9
```

Running the simulation with `m=9` cross-checks the table. The **aggregate proof** is what establishes the `O(m)` bound for arbitrary `m`.

## 5. Accounting Method: Pay Early, Spend Later

The accounting method assigns each operation an **amortized fee** `\hat c_i`, which may be larger or smaller than actual cost `c_i`. The surplus charged is stored as **credit** to pay for expensive operations later.

Crucial condition: total unused credit must **never become negative** on any prefix of the sequence, if we want total amortized fees to upper-bound total actual cost.

Let `B_t` be the remaining credit balance after `t` operations. In a simple bank model:

$$
B_0=0,\qquad
B_t=B_{t-1}+\hat c_t-c_t.
$$

To guarantee no invalid "borrowing" against future costs, we need:

$$
B_t\ge 0 \qquad\text{for all }t.
$$

Then:

$$
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i-B_m
\le\sum_{i=1}^{m}\hat c_i.
$$

### 5.1. Charging 3 Units per Dynamic Array Append

In the capacity-doubling array model:

- **1 unit** immediately pays for writing the new element.
- **2 units** are saved to pay for future copying during expansion.

Upon expanding from capacity `k` to `2k`, `k` elements must be copied. Since the previous expansion (from `k/2` to `k`), `k/2` appends occurred; each saved **2** units, totaling `k` to pay for the upcoming copy pass. The first expansion from 1 to 2 is covered by the first append's credit. Some credit may remain left over.

For the nine appends above, charging `3` units each time:

| Append | Actual cost `c_i` | Charged `\hat c_i` | Balance after op |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 3 | 2 |
| 2 | 2 | 3 | 3 |
| 3 | 3 | 3 | 3 |
| 4 | 1 | 3 | 5 |
| 5 | 5 | 3 | 3 |
| 6 | 1 | 3 | 5 |
| 7 | 1 | 3 | 7 |
| 8 | 1 | 3 | 9 |
| 9 | 9 | 3 | 3 |

The balance is **nonnegative** at every step. Total fee collected is `27`, total actual cost is `24`, remaining credit is `3`. Hence an amortized charge of **3 units per append** suffices in this model.

### 5.2. Meaning of Credit

Credit is a **proof tool**, not required to be stored as a variable in the running program. It is neither real CPU cost nor financial accounting money. Accounting analysis helps answer: "How much can a cheap operation pre-pay to cover the future work it creates?"

The assigned fee **need not equal the observed average cost**. We deliberately pick a fee large enough to **guarantee non-negativity across all prefixes** of any valid sequence.

## 6. Potential Method

Instead of attaching discrete credits to individual elements, the potential method assigns a value `\Phi(D)` to the **data structure state** `D`.

Let:

- `D_{i-1}` be the state before the `i`-th operation.
- `D_i` be the state after the operation.
- `c_i` be the actual cost of the operation.
- `\Phi(D)` be our chosen **potential function**.

Amortized cost is defined as:

$$
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
$$

**How to read it:** if an operation builds up potential, amortized cost exceeds actual cost; if an operation releases potential, amortized cost can be lower than actual cost. The potential function is crafted so accumulated potential "pays" for future work.

### 6.1. Telescoping Sum Across the Sequence

Summing over `m` operations:

$$
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}\bigl(\Phi(D_i)-\Phi(D_{i-1})\bigr)\\
&=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\end{aligned}
$$

Hence:

$$
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m).
$$

If we choose `\Phi(D_0)=0` and `\Phi(D_i)\ge0` across all reachable states, then:

$$
\sum_{i=1}^{m}c_i\le\sum_{i=1}^{m}\hat c_i.
$$

That is why **initial-potential and non-negative-potential conditions** regularly appear in amortized proofs. If `\Phi(D_0)` is nonzero, keep the `\Phi(D_0)` term in the total bound; do not drop it arbitrarily.

Not every arbitrary potential function yields a good bound. We must choose `\Phi` to reflect **work that can be stored up or released** within the state.

## 7. Potential Example: Binary Counter

Consider a nonnegative binary counter, initially `0`. The `INCREMENT` operation increments the counter by one. **Actual cost** is measured by the **number of bits flipped** during the increment.

Examples:

```text
0000 -> 0001 : flip 1 bit
0001 -> 0010 : flip 2 bits
0011 -> 0100 : flip 3 bits
0111 -> 1000 : flip 4 bits
```

Assume the representation can expand to enough bits as needed, without overflowing a fixed width. An increment following a long trailing run of `1` bits can be expensive, yet other increments are very cheap.

### 7.1. Counting Bit Flips

Let `t` be the number of consecutive trailing `1` bits **before incrementing**.

- Those `t` trailing `1` bits flip to `0`.
- The next `0` bit flips to `1` (or a new higher-order bit is added if needed).

Thus actual cost:

$$
c_i=t+1.
$$

### 7.2. Choosing Potential as the Number of 1-Bits

Define:

$$
\Phi(D)=\text{number of 1-bits in the counter}.
$$

Initial potential is 0 and is always nonnegative. When incrementing:

- `t` 1-bits are cleared, decreasing potential by `t`.
- One 0-bit becomes 1, increasing potential by `1`.

Therefore:

$$
\Delta\Phi=1-t.
$$

Amortized cost of each increment:

$$
\hat c_i=(t+1)+(1-t)=2.
$$

**Conclusion:** every increment has an **amortized cost of exact 2 units** in the bit-flip model, even though a single increment can flip very many bits.

| Transition | Bits flipped, `c_i` | `\Phi` before → after | `\Delta\Phi` | `\hat c_i` |
| --- | ---: | --- | ---: | ---: |
| `0 → 1` | 1 | `0 → 1` | +1 | 2 |
| `1 → 2` | 2 | `1 → 1` | 0 | 2 |
| `3 → 4` | 3 | `2 → 1` | -1 | 2 |
| `7 → 8` | 4 | `3 → 1` | -2 | 2 |

A sequence of `m` increments from 0 flips **at most `2m` bits in total**, because `\Phi(D_m)\ge0`.

### 7.3. Alternative Proof by Summing Flips

Over `m` increments, the lowest bit flips on every increment; the next bit flips at most roughly every two increments; the third bit at most every four increments. Thus:

$$
\text{total bit flips}
\le m+\left\lfloor\frac m2\right\rfloor+
\left\lfloor\frac m4\right\rfloor+\cdots
<2m.
$$

This is the **aggregate method** giving the same `O(1)` amortized conclusion per increment. The two proofs differ yet both explain why **large-flip steps happen rarely**.

### 7.4. Illustrative Code Counting Bit Flips

```python
def chi_phi_tang_nhi_phan(steps: int) -> list[int]:
    if type(steps) is not int or steps < 0:
        raise ValueError("steps must be a non-negative integer")

    value = 0
    costs = []
    for _ in range(steps):
        before = value
        value += 1
        # XOR has 1-bits at exact positions that changed.
        flips = (before ^ value).bit_count()
        costs.append(flips)
    return costs


print(chi_phi_tang_nhi_phan(8))
# [1, 2, 1, 3, 1, 2, 1, 4]
```

The code counts changed bits to verify the example; it **does not measure CPU time** of XOR or `bit_count`, as those also have costs depending on integer representation at implementation level.

## 8. Potential for the Doubling Dynamic Array Itself

We can also use the potential method to analyze the section 4 dynamic array, rather than relying on geometric sums or credits.

Let:

- `s` be the current element count.
- `c` be the current capacity.
- The array starts at `s=0`, `c=1`, **append-only** and **doubling when full**, with no deletions/shrinking.

Choose:

$$
\Phi(D)=\max(0,2s-c).
$$

This function is always nonnegative and initially `\Phi(D_0)=0`.

### 8.1. No Expansion Needed

If `s<c`, appending an element costs actual `1`. Capacity `c` is unchanged and element count rises from `s` to `s+1`, so potential increases by **at most 2**:

$$
\Delta\Phi
=\max(0,2(s+1)-c)-\max(0,2s-c)
\le2.
$$

Thus `\hat c_i\le1+2=3`.

### 8.2. Doubling Required

When the array is full, `s=c=k`. The operation copies `k` elements and writes one new element, so `c_i=k+1`.

Before appending:

$$
\Phi_{\text{before}}=\max(0,2k-k)=k.
$$

After expanding capacity `k\to2k` and adding the element, the new element count is `k+1`:

$$
\Phi_{\text{after}}
=\max(0,2(k+1)-2k)=2.
$$

Hence:

$$
\hat c_i=(k+1)+(2-k)=3.
$$

**Both cases have amortized cost at most 3.** Therefore `m` appends from the initial state cost at most `3m` actual units in the model, matching the conclusions from the aggregate and accounting methods.

The potential function in this example is tailored **specifically** to the doubling policy **without element deletion**. If the allocation policy changes or shrinking is added, do not keep the same function and assume the old bound still holds.

## 9. Stack with `MULTIPOP` Example

Consider an initially empty stack supporting:

- `PUSH(x)`: push one element, cost 1 unit.
- `POP()`: pop the top element when non-empty, cost 1 unit.
- `MULTIPOP(k)`: pop up to `k` elements from the top, cost equal to **number of elements actually popped**.

A single `MULTIPOP(k)` call can remove many elements, so its single-call worst-case cost can be `O(n)` where `n` is the current stack size.

### 9.1. Aggregate Over Any Sequence of Operations

Starting from an **empty stack**, each element can only be:

1. Pushed **once**.
2. Popped **at most once** before no longer being in the stack.

If a sequence has `m` valid calls, let `p` be the number of `PUSH` calls. Total pops — across both `POP` and `MULTIPOP` — cannot exceed `p`.

Thus:

$$
\text{total cost}\le
\underbrace{p}_{\text{pushes}}+
\underbrace{p}_{\text{pops}}
\le2m.
$$

Hence amortized cost is **`O(1)` per call** in this model, even though a single `MULTIPOP` call can be `\Theta(n)`.

### 9.2. Credit Proof

Charge **2 units** for each `PUSH`:

- 1 unit pays for the push itself.
- 1 unit stays attached as credit on the newly pushed element.

When an element is popped by `POP` or `MULTIPOP`, use the credit attached to **that very element** to pay for the work. Because each element is popped at most once, nothing ever needs to be paid twice.

**Note:** this analysis omits a constant condition-check fee per call. If each call incurs an extra `O(1)` dispatch cost, the total remains `O(m)`; only the constant in the bound changes.

### 9.3. Why This Example Matters

It shows that **an operation doing lots of work does not necessarily break an amortized guarantee**, provided that work only processes objects created by earlier operations and **cannot be repeatedly re-processed expensively without bound**.

## 10. Two-Stack Queue: A Single Dequeue Can Be Expensive

We can build a **FIFO** (*first-in, first-out*) queue using two **LIFO** (*last-in, first-out*) stacks:

- `in_stack` holds newly enqueued elements.
- `out_stack` holds elements ready to be dequeued in FIFO order.
- When `dequeue` is needed and `out_stack` is empty, move all elements from `in_stack` to `out_stack` via `pop` then `push`. This reversal puts the earliest-inserted element on top of `out_stack`.

```mermaid
flowchart TD
    A["enqueue(x)"] --> B["Push x onto in_stack"]
    C["dequeue()"] --> D{"Does out_stack have elements?"}
    D -- "Yes" --> E["Pop from out_stack"]
    D -- "No" --> F["Transfer all of in_stack to out_stack"]
    F --> G{"Is out_stack still empty?"}
    G -- "No" --> E
    G -- "Yes" --> H["Raise empty queue error"]
```

### 10.1. Python Implementation

```python
class HangDoiHaiStack:
    def __init__(self) -> None:
        self.in_stack: list[int] = []
        self.out_stack: list[int] = []

    def enqueue(self, x: int) -> None:
        self.in_stack.append(x)

    def dequeue(self) -> int:
        if not self.out_stack:
            while self.in_stack:
                self.out_stack.append(self.in_stack.pop())
        if not self.out_stack:
            raise IndexError("Cannot dequeue from an empty queue")
        return self.out_stack.pop()


q = HangDoiHaiStack()
q.enqueue(10)
q.enqueue(20)
q.enqueue(30)
print(q.dequeue())  # 10
q.enqueue(40)
print(q.dequeue())  # 20
print(q.dequeue())  # 30
print(q.dequeue())  # 40
```

### 10.2. Aggregate Analysis

Each element has a maximum lifecycle of:

1. Pushed onto `in_stack` **once**.
2. Popped from `in_stack` **once**.
3. Pushed onto `out_stack` **once**.
4. Popped from `out_stack` **once**.

In a model where each stack operation costs 1 unit, each element causes at most **4 stack operations** across its entire lifetime. Thus any valid sequence of `m` queue operations has `O(m)` total cost (even including constant per-call checks).

A `dequeue` that must transfer `k` elements can take `2k+1` stack operations, i.e., **`O(k)` single-call worst case**. Yet elements moved to `out_stack` are **never moved back to `in_stack`**, so total transfers across the sequence remain linearly bounded.

### 10.3. Potential Method Analysis

Set:

$$
\Phi(D)=2\cdot|\texttt{in\_stack}|.
$$

Initial potential is 0 and always nonnegative.

| Operation | Actual cost | Potential change | Amortized cost |
| --- | --- | --- | --- |
| `enqueue` | 1 `push` | `+2` | `3` |
| `dequeue` when `out_stack` non-empty | 1 `pop` | 0 | `1` |
| `dequeue` transferring `k` elements | `2k+1` stack ops | `-2k` | `1` |

Hence every successful call has **amortized cost bounded by a constant**. This is a crystal-clear example: **most of the transfer work was pre-paid via potential accumulated on enqueue**.

The analysis assumes underlying stack operations cost `O(1)` in the appropriate model. With Python `list`, `append` itself uses dynamic array allocation; when analyzing all the way from hardware up to program level, the underlying structure's allocation policy must also be considered rather than treating modeled results as absolute runtime.

## 11. Probabilistic Average-Case Analysis: Linear Search Example

To see clearly that **average-case** is a different question, consider linear search on a list of `n\ge1` elements. It compares `x` sequentially against elements from the start until a match is found or the end is reached.

Suppose it is **guaranteed to be found**, exact one position holds `x`, and that position is chosen **uniformly at random** from `0` to `n-1`.

- If `x` is at index `0`, `1` comparison is needed.
- If at index `1`, `2` comparisons are needed.
- If at index `n-1`, `n` comparisons are needed.

Let `C` be the number of comparisons. Expected cost:

$$
\begin{aligned}
\mathbb{E}[C\mid\text{found}]
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac{n+1}{2}.
\end{aligned}
$$

Thus in the **stated probability model**, average comparisons are `(n+1)/2=\Theta(n)`. Yet a case needing **`n` comparisons** still exists; if `x` does not appear, all `n` elements must also be compared.

### 11.1. If There Is a Probability of Not Finding It

Further suppose:

- Probability a query **succeeds** is `p`.
- When found, the unique match position is **uniformly distributed** as above.
- When not found, the algorithm uses exact `n` comparisons.

Then:

$$
\mathbb{E}[C]
=p\cdot\frac{n+1}{2}+(1-p)\cdot n.
$$

Changing `p` or the match position distribution changes the expectation. For example, queries usually seeking the first element will have a different expected cost from queries usually seeking the last element, even though **the search algorithm has not changed at all**.

### 11.2. Side-by-Side Comparison of the Two Claim Types

| Capacity-doubling dynamic array | Linear search |
| --- | --- |
| "For **every** sequence of `m` appends from standard state, total cost is `O(m)`." | "Under the **assumed match-position distribution**, expected comparisons are `(n+1)/2`." |
| Needs no probability. | Must state a probability model. |
| A single append can be very expensive. | A single query can take `n` comparisons. |
| Bound describes **total cost over an operation sequence**. | Bound describes **expectation over inputs/cases**. |

**Caution:** both places use the word "average", yet **with different quantifiers**. Amortized cost is a way of distributing a total bound proved for every sequence; average-case is an expectation dependent on a probability distribution.

## 12. Three Amortization Methods Sharing the Same Goal

An amortized problem can be proved using several methods:

| Method | Proof idea | When easiest to use |
| --- | --- | --- |
| **Aggregate** | Directly sum all work across a sequence of `m` operations | When reallocations, bit flips, or pushes/pops can be counted |
| **Accounting** | Charge a fee per operation, saving credit for future expensive work | When credit can be attached to elements or steps |
| **Potential** | Assign potential to state; potential drops cover expensive cost | When state has a clean global measurable quantity |

For dynamic arrays:

- Aggregate: copy counts form a geometric series, summing below `2m`.
- Accounting: charge 3 units per `append`, saving surplus for copies.
- Potential: `\Phi(D)=\max(0,2s-c)`, every `append` has `\hat c_i\le3`.

For binary counters:

- Aggregate: bit `j` flips exponentially less frequently.
- Potential: current count of 1-bits, each increment has `\hat c_i=2`.

For two-stack queues:

- Aggregate: each element undergoes at most four stack operations.
- Potential: `2|in\_stack|` covers bulk transfers.

A good proof is one that is **easy to check, preserves initial conditions, and hides no costs**. Every problem does not have to use all three methods.

## 13. When Amortized Analysis Breaks Due to Update Policies

Amortized analysis **does not claim that any data structure with rare expensive operations automatically achieves `O(1)`**. You must prove expensive operations **cannot happen too frequently relative to the cheap work funding them**.

### 13.1. Array Growing by Exact One Slot Each Time

Suppose the array starts at capacity 1. When full, instead of doubling, we **grow capacity by only 1**.

On the `i`-th append (for `i\ge2`), the array may have to copy `i-1` elements. After `m` appends:

$$
\text{total copies}
=1+2+3+\cdots+(m-1)
=\frac{m(m-1)}2.
$$

Total cost is `\Theta(m^2)`; amortized cost is **`\Theta(m)` per append** averaged over the sequence of `m` appends. You cannot slap an `O(1)` amortized label onto **every growth policy** just because the structure is called a "dynamic array".

### 13.2. Shrinking Too Early Can Cause *Thrashing*

Consider the policy:

- When full, **double** capacity.
- When a deletion leaves elements at exact **half capacity**, immediately shrink capacity by **half**.

If there are `k+1` elements in capacity `2k`:

1. Delete one element leaving `k`, immediately shrink from `2k` to `k`, copying `k` elements.
2. Append one element when capacity `k` is full, expanding from `k` to `2k`, again copying `k` elements.
3. Repeat those two operations.

Each delete–append pair changes size only around `k` yet can force copying `\Theta(k)` elements **every time**. This is allocation **thrashing**.

A common design is to **use a shrinking threshold lower than the expansion threshold**, such as shrinking only when elements drop to roughly **one-quarter of capacity**, leaving a buffer between allocations. Still, to claim an amortized bound for a specific policy, you must prove it for both **insertions and deletions** using a suitable potential function or credit scheme.

### 13.3. Costs Outside the Structure

Even when copy counts are `O(m)`, real runtime may incur:

- Memory allocation and deallocation overhead.
- Differences between copying raw bytes and copying complex objects.
- CPU caches, non-contiguous memory accesses, or page faults.
- Garbage-collector pause latencies or synchronization operations.
- Other workloads running on the machine.

**Amortized results are statements within the defined cost model**, not promises that no single operation causes high latency. For **hard real-time** systems, **per-operation** worst-case bounds can matter more than amortized bounds.

## 14. Amortization Does Not Replace Measurement and Testing

To evaluate a real implementation, combine **theoretical proofs** with **empirical measurement**.

### 14.1. What to Measure?

| Metric | What does it answer? | Limitations |
| --- | --- | --- |
| Total operations/copies | Total work in theoretical model | Does not directly reflect milliseconds |
| Whole-sequence time | Total work on real hardware | Can mask unusually slow single steps |
| Per-operation latency | Which steps cause long pauses? | Affected by environment and measurement noise |
| Latency percentiles (p95, p99) | At what level do most operations respond? | Depends on sample set and measurement rules |
| Peak memory and reserve capacity | How is memory traded for speed? | Allocation policies differ across implementations |

A dynamic array with `O(1)` amortized `append` still has appends that must move large amounts of data. If an application needs every operation to finish under a strict latency threshold, an amortized proof alone is **insufficient**.

### 14.2. Lab Exercise Measuring Modeled Cost

Using `chi_phi_them_mang_dong` from section 4:

```python
for m in (1, 2, 3, 5, 9, 17, 33):
    costs = chi_phi_them_mang_dong(m)
    total = sum(costs)
    mean_observed = total / m
    print(m, total, mean_observed, max(costs))
```

Observe:

- How does total cost grow with append count?
- Why does `max(costs)` jump at expansions while `total/m` stays bounded?
- Do values of `m` right after an expansion have higher or lower observed mean than values of `m` just before an expansion?

**Note:** simulation helps visualize copy counts; it does not by itself prove the total bound. Do not rely solely on a few experiments as proof of `O(1)` amortized cost.

### 14.3. Do Not Infer Correctness from Speed

A program can run very fast while **returning wrong results**. Cost analysis must follow or accompany:

1. Input/output specification and edge cases.
2. Correctness proofs or testing.
3. Appropriate cost model.
4. Worst-case, amortized, or expected evaluation depending on goal.
5. Measurement in the target environment.

For stateful data structures, test **operation sequences** rather than isolated calls; a bug in shrinking or stack transfers may surface only after many interleaved operations.

## 15. Common Misconceptions

| Misconception | Why wrong | Better statement |
| --- | --- | --- |
| "`O(1)` amortized means every op is `O(1)`" | A reallocation can copy `k` elements | `O(1)` bound applies after spreading total cost over sequence |
| "Amortized is probabilistic average" | No input distribution is needed | Bound must be proved for every valid sequence |
| "Average cost is just total divided by ops" | Empirical mean is not expectation over a distribution | Distinguish *observed mean* from *average-case* |
| "One expensive op breaks amortized guarantee" | What matters is frequency and total cost of expensive ops | Examine total cost of the entire sequence |
| "Any capacity growth gives `O(1)` amortized" | Growing by 1 slot each time gives `\Theta(m^2)` total cost | Depends on growth policy and copy model |
| "Caching always makes algorithms faster" | Cache management costs resources; repeated states may be rare | Analyze reuse count and memory cost |
| "A potential function just needs to look plausible" | Must check initial state, non-negativity, and every operation type | Prove potential change for every case |
| "`O(1)` amortized ensures no high latency" | Individual operations can still be slow | For hard deadlines, examine per-operation worst case |
| "One quick experiment proves asymptotic bound" | Experiments only probe tested sizes and environment | Combine counting, proofs, and empirical measurement |
| "Algorithmic amortization and financial accounting are identical" | This is an algorithm-analysis term | Understand it as distributing computational cost across a sequence |

## 16. Self-Practice Exercises with Hints

### Exercise 1 — Counting Dynamic Array Costs

An array starts empty with capacity 1, doubling when full. Copying an element costs 1 unit, writing a new element costs 1 unit. Compute the cost of **5 appends**.

**Reference answer:** costs are `[1,2,3,1,5]`; total `12`. Two expansions copy 1 and 2 elements before the next expansion copies 4 elements on the 5th append; total copies `1+2+4=7`, plus 5 new writes equals `12`.

### Exercise 2 — Aggregate Proof

With `m` appends and capacity doubling, why is total copies less than `2m`? Use a geometric series sum.

**Hint:** copy sizes are `1,2,4,\ldots,k` with `k<m`. Sum equals `2k-1<2m`; adding `m` new writes yields total cost less than `3m`.

### Exercise 3 — Building a Credit Table

Charge `3` amortized units per array append. Start with balance 0. Given the cost sequence `[1,2,3,1,5,1,1,1,9]`, compute the balance after each step.

**Answer:** `[2,3,3,5,3,5,7,9,3]`. No prefix has a negative balance; total fee 27, actual cost 24, remaining 3.

### Exercise 4 — Binary Counter Potential

A counter currently holds `15` (binary `1111`), then increments to `16`. What is the actual cost in bit flips? If potential is the **number of 1-bits**, compute the amortized cost.

**Answer:** 5 bits must flip (four `1` bits to `0` and one new high bit to `1`), so `c_i=5`. Potential drops from 4 to 1, `\Delta\Phi=-3`; amortized cost `5-3=2`.

### Exercise 5 — Amortized or Average-Case?

Classify these statements:

1. "For every sequence of `m` array appends, total writes/copies are less than `3m`."
2. "Assuming match position is uniformly distributed, linear search uses `(n+1)/2` comparisons on average."
3. "A single array expansion can copy `n` elements."

**Answer:** (1) **amortized/sequence bound**; (2) **average-case under probability model**; (3) **single-operation worst case**.

### Exercise 6 — Analyzing `MULTIPOP`

Start with an empty stack. After 100 `PUSH` calls, run `MULTIPOP(100)`. How much does the final call cost in popped elements? What is the sequence total? Does the average amortized cost across 101 calls grow with 100?

**Answer:** `MULTIPOP` pops 100 elements, costing 100; total cost `100+100=200`; average `200/101<2`, consistent with the linear total bound. The final single operation remains expensive.

### Exercise 7 — Two-Stack Queue

Execute `enqueue(1)`, `enqueue(2)`, `enqueue(3)`, `dequeue()`, `enqueue(4)`, `dequeue()`. Trace `in_stack`, `out_stack`, and returned values.

**Hint:** the first `dequeue` moves three elements to `out_stack`, then returns `1`; the next pops `2` directly from `out_stack`, leaving `4` untouched in `in_stack`. The two returned values are **1, 2**, proper FIFO.

### Exercise 8 — Broken Guarantee When Growing by One Slot

If every time the array is full, capacity increases by only 1 and all `k` existing elements must be copied, compute total copies across `m` appends.

**Answer:** `1+2+\cdots+(m-1)=m(m-1)/2=\Theta(m^2)`. Hence average amortized cost over `m` appends is `\Theta(m)` in this model, not `O(1)`.

### Exercise 9 — Shrinking Too Early

An array has capacity `2k` and `k+1` elements. Policy shrinks when exact half full. Repeatedly delete one element then append one element. Show which copies occur.

**Hint:** deleting down to `k` shrinks to capacity `k` and copies `k` elements; appending to full capacity `k` grows to `2k` and copies `k` elements again. Repeating makes every operation pair expensive; a different shrinking threshold or a fresh proof under the new policy is needed.

### Exercise 10 — Choosing Bounds for a Real System

A service must respond to **every request under a hard latency limit**, even when an internal list happens to be full. Is an `O(1)` amortized bound for `append` sufficient to guarantee that?

**Hint:** no. Amortization guarantees **total cost**, not per-reallocation latency. You need per-operation worst-case bounds, suitable allocation strategies, memory control, and testing/measurement on target hardware.

## 17. Checklist for Amortized Cost Analysis

1. **Cost model:** counting copied elements, bit flips, stack ops, or real time?
2. **Initial state:** empty structure or pre-populated; what is initial potential/credit?
3. **Operation set:** does the proof cover inserts, deletes, lookups, transfers, or which combinations?
4. **Individual worst case:** which operations can be expensive, and how expensive?
5. **Total cost:** can we count how often expensive work occurs or how many times each element is handled?
6. **Proof method:** aggregate, credit, or potential — which fits best?
7. **Validity:** if using credits, is balance nonnegative on all prefixes; if using potential, do conditions suffice to bound the total?
8. **Probability distribution:** when saying "average", did we clarify expectation over a distribution vs. observed mean of one sequence?
9. **Update policies:** does changing growth/shrink rules or adding operation types invalidate the proof?
10. **Product requirements:** must the system optimize total throughput, long-run cost, or per-call worst-case latency?

**Key takeaway:** **amortized analysis** proves a **total cost bound across every valid sequence of operations**, then spreads that bound across the operations; it **needs no probability distribution** and **does not guarantee every single operation is cheap**. **Average-case analysis** is the expectation of cost under **a stated distribution**. The three methods — aggregate, accounting, and potential — explain why rare or "pre-paid" expensive operations yield low amortized cost, yet every conclusion remains tied to its specific **cost model, initial state, and operation policy**.
