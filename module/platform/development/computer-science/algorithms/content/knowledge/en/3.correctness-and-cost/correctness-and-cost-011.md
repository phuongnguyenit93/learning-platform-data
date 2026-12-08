# Amortized Cost and Operation Sequences

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **actual cost of a single operation**, **worst-case cost of an operation**, **amortized cost**, and **expected/average cost**.
2. Evaluate the total cost of **a valid sequence of operations** instead of multiplying a single operation's worst-case cost by the call count.
3. Apply three amortized analysis methods: **aggregate**, **accounting (credit)**, and **potential function**.
4. Explain and prove `O(1)` amortized append time for exponentially resizing dynamic arrays; analyze binary counters and stacks with `MULTIPOP`.
5. Identify cases where an amortized analysis fails due to changed operation rules, costs, or initial states.

## 1. What Is Amortized Cost?

In some data structures, most operations are cheap yet occasionally one operation is very expensive. For instance, a dynamic array with free space only needs to write the new element into one slot, whereas when **out of space**, it must allocate a larger region and copy all existing elements before appending.

**Amortized analysis** asks:

> Across **every valid sequence of `m` operations**, starting from a specified state, what is the maximum total work that may have to be paid?

If we prove total cost `T(m) = O(m)`, we say the **amortized cost per operation is `O(1)`**. That does **not** mean every call takes `O(1)` actual time. One array expansion may copy `n` elements, taking `Θ(n)` for that call itself; however, expensive expansions cannot occur arbitrarily often in a row under a reasonable growth policy.

Comparing four evaluation styles:

| Evaluation style | Question | Role of probability |
| --- | --- | --- |
| **Worst-case of one operation** | How expensive can a single call be in a state of size `n`? | Not needed |
| **Worst-case of a sequence** | What is the maximum total cost across any valid sequence of `m` operations? | Not needed |
| **Amortized per operation** | Can total sequence cost be distributed as a small budget per operation? | Not needed |
| **Average-case / expected cost** | What is the average or expected cost under a specified input distribution or random source? | **Requires** probability assumptions when speaking of expectation |

Amortized analysis is a **deterministic guarantee over valid sequences**, not averaging runtimes from a few trials and not assuming data arrives randomly.

### Notation and Cost Model

Let `D_0` be the initial state. A sequence of operations `op_1, op_2, \ldots, op_m` produces states `D_1, D_2, \ldots, D_m`. Denote:

- `c_i \ge 0`: **actual cost** of the `i`-th operation under a declared model, e.g., number of element writes or copies.
- `T(m) = \sum_{i=1}^{m} c_i`: total actual cost of the entire sequence.
- `\hat c_i`: **amortized cost** (budget used to account and pay for costs, depending on the method).

The goal is usually proving `\sum_{i=1}^{m} c_i \le \sum_{i=1}^{m} \hat c_i` with each `\hat c_i` bounded by a constant, or directly proving `T(m) \le K m + b` with constants independent of `m`.

**Scope must be stated clearly:** permitted operation types (`append` only or `remove` too), starting state (empty or pre-populated), allocation policy, trigger conditions for expensive operations, and cost unit. A proof for `append` alone does not automatically apply to interleaved `append`/`remove` sequences.

## 2. Why Analyze Sequences Instead of Individual Operations?

Consider a dynamic array starting with **capacity = 1**, **size = 0**. Each `append(x)`:

1. If space remains, write the element at the end; conventional cost `1`.
2. If full with `n = capacity`, allocate a region of double capacity, copy `n` old elements, then write the new element; conventional cost `n + 1`.

We count **each write of a new element** and **each copy of an old element** as one unit. To focus on the algorithm, ignore fixed allocation overhead, bounds checks, and garbage collection; assume allocations succeed and capacity stays within representation limits. The rule in this example is **defined by us**, not claiming all libraries use this exact growth policy.

| `append` call | Size after | Capacity after | Elements copied | Cost `c_i` | Cumulative total |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 0 | 1 | 1 |
| 2 | 2 | 2 | 1 | 2 | 3 |
| 3 | 3 | 4 | 2 | 3 | 6 |
| 4 | 4 | 4 | 0 | 1 | 7 |
| 5 | 5 | 8 | 4 | 5 | 12 |
| 6 | 6 | 8 | 0 | 1 | 13 |
| 7 | 7 | 8 | 0 | 1 | 14 |
| 8 | 8 | 8 | 0 | 1 | 15 |
| 9 | 9 | 16 | 8 | 9 | 24 |

The 9th append costs 9 units because it copies 8 elements, yet the total for all 9 calls is only 24 units. We cannot conclude the whole sequence costs `O(m^2)` merely because **one** `append` can take `O(m)`. We must also consider the states that allow the next expansion: capacity doubles, so many more elements must be added before the next large copy occurs.

This is the core intuition of amortized analysis: **expensive operations are separated by cheap operations that can "save up" cost**.

## 3. The Aggregate Method

We sum the cost of all operations first, then divide by the operation count.

For `m \ge 1` calls to `append` starting from an empty array, there are always `m` writes of new elements. Each expansion occurs when capacity equals `1, 2, 4, 8, \ldots`; copy counts at those events are also `1, 2, 4, 8, \ldots`.

Suppose the last expansion event (if any) copied `R` elements. Then:

```text
Total elements copied
= 1 + 2 + 4 + ... + R
= 2R - 1.
```

Since that event occurred at the `(R+1)`-th `append` operation, we have `R < m`. Hence:

```text
Copy count < 2m.
Total cost T(m) = m new writes + copy count < 3m.
Amortized cost per append < 3 units = O(1).
```

If no expansion ever occurred, copy count is 0, so the conclusion still holds. When `m = 0`, total cost is 0.

**This proof holds for every prefix** of `m` appends, regardless of the appended values; no probability distribution or machine measurement is needed. The key is the geometric sum, **not that individual expansions have constant cost**.

> Note on coefficients: With 9 operations, total copies are `1 + 2 + 4 + 8 = 15`, which exceeds 9. Therefore you must not claim "total copies are always less than `m`" in this model. The proven safe inequality is **copy count `< 2m`**; the total is still `O(m)`.

### Comparison with Unit-Step Capacity Growth

If the array only grows capacity from `n` to `n+1` each time it fills, adding `m` elements must copy:

```text
0 + 1 + 2 + ... + (m - 1)
= m(m - 1)/2
= Θ(m²).
```

Thus adding `m` elements totals `Θ(m^2)` under this cost model, or **`Θ(m)` amortized per append**. It is the **expansion policy** that determines the analysis result, not the name "dynamic array."

## 4. The Accounting (Credit) Method

This method assigns an **amortized charge** to each operation. Cheap operations pay less actual work than their charge, keeping the remainder as **credit**; expensive operations spend accumulated credit. Credit is a mathematical proof tool, not physical memory or time "borrowed" from the CPU.

For the doubling array in Section 2, try charging **3 units per `append`**:

- Spend 1 unit to write the new element.
- Keep the rest to pay for copying during expansions.
- Upon expansion, draw from reserved credit to pay for copying old elements.

| After append | Accumulated fee (3 each) | Accumulated actual cost | Remaining credit |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 1 | 2 |
| 2 | 6 | 3 | 3 |
| 3 | 9 | 6 | 3 |
| 4 | 12 | 7 | 5 |
| 5 | 15 | 12 | 3 |
| 8 | 24 | 15 | 9 |
| 9 | 27 | 24 | 3 |

To constitute a **proof** rather than an example table, you must show **credit is never negative across any prefix**. From the aggregate bound `T(k) < 3k` for all `k \ge 1`, the balance `3k - T(k) \ge 0`; hence a 3-unit fee schedule always suffices. This condition can also be proven via an invariant on the credit attached to elements added since the previous expansion.

If an "accounting" scheme allows negative balance while promising to pay it back later, it **has not** proven an upper bound for every prefix: the operation sequence could stop while in debt. A nonnegativity invariant or an explicit constraint on the initial state is required.

**Application:** accounting fits well when you have the intuition "cheap operations prepay for expensive ones," such as batch index updates or periodic cleanup. Still, you must specify the work unit, where imaginary credit resides, and why spending never exceeds accumulated credit.

## 5. The Potential Method

The potential method makes the "stored work" idea algebraic. Choose a function `\Phi(D) \ge 0` on valid states, with `\Phi(D_0) = 0`. High potential represents stored work available to offset an expensive operation.

Define the amortized cost of the `i`-th operation:

\[
\hat c_i = c_i + \Phi(D_i) - \Phi(D_{i-1}).
\]

Summing across all operations, intermediate terms telescope:

\[
\sum_{i=1}^{m}\hat c_i
= \sum_{i=1}^{m}c_i + \Phi(D_m)-\Phi(D_0).
\]

Because `\Phi(D_0) = 0` and `\Phi(D_m) \ge 0`, it follows that:

\[
T(m) = \sum_{i=1}^{m} c_i \le \sum_{i=1}^{m}\hat c_i.
\]

An expensive operation can **decrease potential** substantially, keeping its own amortized cost small. Unlike "actual cost," `\hat c_i` in a general potential analysis can even be negative; what must hold are the summation inequality and the conditions on the potential function.

### Choosing a Potential for an Append-Only Dynamic Array

Let `n` be the element count and `C` the capacity (`C \ge 1`). Choose:

\[
\Phi(n,C) = \max(0,\;2n-C).
\]

Initially `(n,C)=(0,1)` so `\Phi=0`. The potential function is nonnegative on all states.

**Case 1 — append while space remains (`n < C`):**

- Actual cost `c_i = 1`.
- Capacity is unchanged; size rises from `n` to `n+1`.
- Because `\max(0,2n-C)` increases by at most 2 when `n` increases by 1, we have `\Delta\Phi \le 2`.

Therefore `\hat c_i = 1 + \Delta\Phi \le 3`.

**Case 2 — array is full (`n = C`), must double:**

- Copy `C` old elements and write the new element: `c_i = C+1`.
- Before appending: `\Phi_{\text{before}} = \max(0,2C-C)=C`.
- After appending: `n'=C+1`, `C'=2C`, so `\Phi_{\text{after}} = \max(0,2(C+1)-2C)=2`.
- Change `\Delta\Phi = 2-C`.

Hence:

\[
\hat c_i = (C+1)+(2-C)=3.
\]

**Both cases have amortized cost at most 3**, so for any `m` consecutive appends:

\[
T(m) \le \sum_{i=1}^{m}\hat c_i \le 3m,
\]

or `O(1)` amortized per `append`.

For example, at the 9th append: beforehand `n=C=8`, potential is `8`; after doubling capacity to `16` and adding the 9th element, potential becomes `2`. Actual cost `9` is offset by a `6`-unit drop in potential, giving amortized cost `9-6=3`.

| Operation | Actual cost | `\Phi` before | `\Phi` after | Amortized cost |
| --- | ---: | ---: | ---: | ---: |
| `append(1)` | 1 | 0 | 1 | 2 |
| `append(2)` | 2 | 1 | 2 | 3 |
| `append(3)` | 3 | 2 | 2 | 3 |
| `append(4)` | 1 | 2 | 4 | 3 |
| `append(5)` | 5 | 4 | 2 | 3 |
| `append(9)` (right after 8 appends) | 9 | 8 | 2 | 3 |

The table lists only selected calls, yet the two-case argument above covers **every append**.

## 6. Java 17+ Example: Observing Each Expansion

This is a **standalone runnable** program named `AmortizedDemo.java`. It implements a dynamic array following the exact capacity rule `1, 2, 4, 8, \ldots` to measure **new element writes** and **copied elements**. Since it observes only 9 elements, it does not need to handle capacity doubling past `int` limits; a production dynamic array must handle size limits and allocation failures.

```java
public class AmortizedDemo {
    private static final class IntVector {
        private int[] elements = new int[1];
        private int size = 0;
        private int lastCost = 0;
        private long writes = 0;
        private long copies = 0;

        void append(int value) {
            int copiedThisTime = 0;

            if (size == elements.length) {
                int[] expanded = new int[elements.length * 2];
                for (int i = 0; i < size; i++) {
                    expanded[i] = elements[i];
                    copies++;
                    copiedThisTime++;
                }
                elements = expanded;
            }

            elements[size] = value;
            size++;
            writes++;
            lastCost = copiedThisTime + 1;
        }

        int size() {
            return size;
        }

        int capacity() {
            return elements.length;
        }

        int lastCost() {
            return lastCost;
        }

        long writes() {
            return writes;
        }

        long copies() {
            return copies;
        }
    }

    public static void main(String[] args) {
        IntVector vector = new IntVector();

        for (int value = 1; value <= 9; value++) {
            vector.append(value);
            System.out.printf(
                    "append %d: size=%d, capacity=%d, cost=%d%n",
                    value, vector.size(),
                    vector.capacity(), vector.lastCost());
        }

        System.out.printf(
                "writes=%d, copies=%d, total=%d%n",
                vector.writes(), vector.copies(),
                vector.writes() + vector.copies());
    }
}
```

Compile and run with JDK 17+ from the directory containing the file:

```bash
javac AmortizedDemo.java
java AmortizedDemo
```

Exact standard output:

```text
append 1: size=1, capacity=1, cost=1
append 2: size=2, capacity=2, cost=2
append 3: size=3, capacity=4, cost=3
append 4: size=4, capacity=4, cost=1
append 5: size=5, capacity=8, cost=5
append 6: size=6, capacity=8, cost=1
append 7: size=7, capacity=8, cost=1
append 8: size=8, capacity=8, cost=1
append 9: size=9, capacity=16, cost=9
writes=9, copies=15, total=24
```

The program shows that the **9th append is the costliest in the sample**, yet total cost stays nearly linear in the number of appends. This is an empirical illustration of the operation-count model; the **amortized proof** lies in the inequalities for all `m` in Sections 3 and 5. Do not infer an `O(1)` bound merely from running 9 elements. Actual millisecond runtime also depends on the JVM, hardware, memory, and garbage collection.

## 7. Example 2: Binary Counter

Suppose a nonnegative counter starts at `0`, with enough bits to increment without overflow. An `INCREMENT` operation adds 1 by the rule:

1. Flip trailing `1` bits to `0`.
2. Flip the first `0` bit immediately preceding them to `1`; add a new high bit if needed.

The cost model is **number of flipped bits**, with each `0↔1` flip costing 1 unit. Example:

```text
0000 -> 0001 : 1 bit
0001 -> 0010 : 2 bits
0010 -> 0011 : 1 bit
0011 -> 0100 : 3 bits
...
0111 -> 1000 : 4 bits
```

Incrementing from `2^k-1` to `2^k` flips `k+1` bits, costing `Θ(k)`, i.e., `Θ(\log v)` for appropriate counter value `v`. However, flips of very many bits do not happen often.

**Aggregate analysis:** across `m` increments starting from 0, bit `j` (counting from least significant bit `j=0`) changes state at most `\lfloor m/2^j\rfloor` times. Thus total bit flips do not exceed:

\[
\sum_{j\ge0}\left\lfloor\frac{m}{2^j}\right\rfloor
< m+\frac m2+\frac m4+\cdots
= 2m.
\]

Hence total cost is `O(m)`, meaning **`O(1)` amortized per `INCREMENT`**, even though an individual increment can flip many bits.

**Potential analysis:** choose `\Phi` equal to the **current count of 1 bits**. If there are `t` trailing 1 bits, an increment will:

- Flip `t+1` bits so `c_i=t+1`.
- Clear `t` 1 bits and set one new 1 bit so `\Delta\Phi=1-t`.

Thus `\hat c_i=(t+1)+(1-t)=2` for every increment. From state 0 with `\Phi_0=0`, total cost is at most `2m`. There is no need to predict which operations will hit long runs of 1 bits.

The **no-overflow** condition must be stated: if using a fixed-width integer type and addition overflows, the postcondition and bit-flip counts must be redefined for the new model.

## 8. Example 3: Stack with MULTIPOP

Consider an initially **empty** stack supporting three operations:

- `PUSH(x)`: push one element onto the top; cost 1.
- `POP()`: remove the top element if present; cost 1 when actually removing, 0 when the stack is empty under this counting model.
- `MULTIPOP(k)`: remove up to `k` elements from the top; cost equals the number of elements actually removed.

Assume basic node insertion/deletion incurs no reallocation cost (e.g., an appropriate linked stack). One `MULTIPOP(k)` call can cost `Θ(k)` if enough elements exist. Yet for a sequence starting from empty:

**Aggregate argument:** each element is `PUSH`ed **once** and removed by `POP` or `MULTIPOP` **at most once**. Removals cannot exceed insertions. If a sequence has `m` API calls, total insertions cannot exceed `m`; hence total primitive cost is `≤ 2m`.

**Potential argument:** choose `\Phi(D)=\text{size(stack)}`, initially 0:

| Operation | Actual cost | `\Delta\Phi` | Amortized cost |
| --- | ---: | ---: | ---: |
| `PUSH(x)` | 1 | +1 | 2 |
| `POP()` removing an element | 1 | −1 | 0 |
| `POP()` when empty | 0 | 0 | 0 |
| `MULTIPOP(k)` actually removing `t` elements | `t` | `-t` | 0 |

Thus each call has amortized cost at most 2, and a sequence of `m` calls has total cost `O(m)`. A large `MULTIPOP` is "paid for" by potential accumulated during earlier `PUSH`es.

If the stack **does not start empty**, elements existing prior to the sequence can be removed without ever paying a `PUSH` cost within the sequence. In that case, cost corresponding to the initial state must be added, or an appropriate initial potential/input constraint must be set. Do not copy the `≤2m` conclusion while dropping the initialization condition.

## 9. Operation Sequences That Can Break an Amortized Proof

Amortized complexity is a property of **data structure + operational rules + valid sequence set**, not merely of an operation name.

### Example: Shrinking the Array Too Soon

Suppose an array:

- **Doubles** when `append` hits a full array.
- **Halves** capacity when a removal makes `size \le capacity/2`.
- Every capacity change must copy the remaining elements.

Consider state `size=k+1`, `capacity=2k` (with `k` sufficiently large). One removal reduces `size=k`, triggering capacity shrinkage to `k` and copying `k` elements. Immediately on the next append, the array has `size=capacity=k`, so it must expand back to `2k`, copying `k` elements again before writing. Alternating `remove, append` can repeat forever around size `k`: **every operation triggers `Θ(k)` copies**.

Thus, the rule "grow at 100% full, shrink immediately at 50%" can cause **capacity thrashing**, breaking the `O(1)` amortized conclusion derived for `append` alone. A common strategy creates a **threshold gap**: shrink only when load is substantially lower, such as around `1/4`, and re-analyze the potential function for **both operation types**. Do not mechanically apply the append-only potential `\max(0,2n-C)` to a program that also supports deletion/shrinking.

### Other Factors That Also Change Bounds

- **Backing storage:** `PUSH` on a stack with reallocation and copying requires adding reallocation cost to the analysis.
- **Initial state:** a pre-populated array/stack may incur cost right on the first operation; adding `O(n_0)` or constraining initial capacity may be needed.
- **Cost rules:** array assignment count differs from nanosecond runtime; comparing long strings or I/O operations does not have constant cost.
- **Environment limits:** allocations may fail or integer sizes may overflow; proofs on an ideal model must state applicability limits when moved to real code.
- **Randomized behavior:** a hash table with good average/expected cost does not automatically have a deterministic amortized bound for arbitrary adversarial key sequences without appropriate assumptions on the hash function and key distribution.

In particular, do not infer from "dynamic array append is amortized `O(1)`" that "every dynamic array operation is `O(1)`": inserting/deleting at the front shifts many elements, usually `O(n)` per call, and is not covered by the `append` proof above.

## 10. Choosing a Method and Presenting a Sound Proof

| Method | What does it do? | When is it usually easiest? |
| --- | --- | --- |
| **Aggregate** | Sum all work directly across `m` operations; divide by `m`. | Copy counts or bit flips are easily bounded by a geometric series or frequency count. |
| **Accounting** | Assign amortized charges, save credit during cheap ops; prove nonnegativity. | Prepayments naturally attach to objects or future events to be processed. |
| **Potential** | Choose `\Phi` over state, analyze `c_i+\Delta\Phi`, then telescope. | State changes are complex; need to balance multiple cheap/expensive op types in one sequence. |

Recommended procedure:

1. **Specify operations:** how do `append`, `remove`, `increment`, `multipop` modify state; are operations allowed on an empty structure?
2. **Declare the cost model:** are we counting assignments, copies, bit flips, comparisons, or what metric?
3. **Fix the initial state:** empty or having `n_0` elements; if nonempty, how is initial work accounted for?
4. **Consider an arbitrary valid sequence of `m` operations:** not just a favorable sequence. If operation cost depends on state, state before/after states explicitly.
5. **Choose aggregate, accounting, or potential:** for accounting, prove credit is nonnegative on every prefix; for potential, prove `\Phi(D_i)\ge0` and handle `\Phi(D_0)`.
6. **Sum and derive the total bound:** prove `T(m)` first, then state the amortized cost per operation.
7. **Check counterexamples:** interleaved operations, small sizes, grow/shrink thresholds, and nonempty initial states.

If the potential function does not start at 0 yet stays nonnegative, the general formula is:

\[
T(m)\le\sum_{i=1}^{m}\hat c_i+\Phi(D_0).
\]

The value `\Phi(D_0)` may be a constant for a fixed initial state, or a term that must be stated explicitly when initial size varies.

## 11. Common Misconceptions

1. **"Amortized `O(1)` means there is never a large latency spike."** False: resizing can still cost `Θ(n)`, affecting latency-sensitive paths; amortized bounds only control total sequence cost.
2. **"Amortized is average-case based on probability."** False: the proofs above apply to every valid sequence from the specified state without needing distributions.
3. **"Taking worst-case `O(n)` times `m` is the best answer."** That is a coarse upper bound, often ignoring constraints preventing expensive events from happening back-to-back.
4. **"A few measurements prove `O(1)` amortized."** False: measurements verify implementations, yet a sound argument for all considered lengths `m` is needed.
5. **"Credits can go negative as long as they are repaid later."** False for prepaid accounting arguments; a sequence may stop at any prefix.
6. **"Any potential function works."** The function must be well-defined on states, control cost differences, and satisfy proper start/end conditions; an unbounded negative potential easily yields false conclusions.
7. **"Since append is fast, interleaved append and remove are also fast."** False: shrinking policies and capacity-oscillating sequences must also be analyzed.
8. **"Element/bit cost equals actual runtime."** Not necessarily; it is a complexity model with chosen units for proof purposes.

## 12. Self-Check Exercises

**Exercise 1 — Dynamic array.** Starting at capacity 1 with a doubling policy, list the costs of the 1st through 5th `append` under the model of 1 unit per new write + 1 unit per old element copied. What are the total and actual average cost of the 5 appends? Does this break the `O(1)` amortized bound?

**Exercise 2 — Comparing growth policies.** Prove total copies when growing capacity by 1 slot at a time across `m` appends starting from capacity 1 is `\Theta(m^2)`. When replaced by doubling, how are total copies bounded?

**Exercise 3 — Potential.** With an array at `n=C=8` right before expanding, use `\Phi(n,C)=\max(0,2n-C)` to compute actual cost, before/after potential, and amortized cost of the 9th append.

**Exercise 4 — Binary counter.** For `0111 → 1000`, how many bits change? Use the count of 1 bits as potential to compute amortized cost.

**Exercise 5 — MULTIPOP.** An empty stack executes 5 `PUSH`es followed by one `MULTIPOP(5)`. What is the actual cost of the last call? What is the total cost of the six calls and the amortized upper bound under the potential method?

**Exercise 6 — Counterexample.** Explain why shrinking an array at the half-full threshold can make `remove, append, remove, append, \ldots` repeat `\Theta(k)` copies. State what must change before asserting constant amortized time for both append and remove.

**Suggested answers:**

1. Cost sequence `1,2,3,1,5`; total `12`, actual average `12/5 = 2.4` units for that specific sequence. The `O(1)` amortized bound still holds because the proof covers all `m`.
2. Total copies `0+1+\cdots+(m-1)=m(m-1)/2=\Theta(m^2)`; doubling bounds total copies by `<2m`.
3. Actual cost `9`; `\Phi_{\text{before}}=8`, `\Phi_{\text{after}}=2`; amortized cost `9+2-8=3`.
4. Four bits change; count of 1 bits drops from 3 to 1; amortized cost `4+(1-3)=2`.
5. `MULTIPOP(5)` actually removes 5 elements, cost 5. Total `5+5=10`; budget at most `2` per `PUSH` and `0` per `MULTIPOP`, giving an upper bound of 10 units for these six calls under this potential (also `≤2m=12`).
6. When size is around `k+1` and capacity `2k`, removing drops size to `k` and shrinks capacity to `k`; immediate append forces expanding back to `2k`. Repeating causes consecutive large copies. A lower shrink threshold than expansion threshold must be set and **re-proven** for the append/remove operation set.

## Key Takeaways

**Amortized cost** allocates the cost of an **entire sequence of operations** to give an upper bound for every valid sequence, not a guarantee that individual calls are always cheap and not a probabilistic average. Aggregate, accounting, and potential methods must all yield an inequality on **total actual cost**. Doubling dynamic arrays, binary counters, and stacks with `MULTIPOP` illustrate the same principle: expensive work is limited in frequency or "paid for" by earlier work. Whenever operation rules or initial states change, the proof must be re-examined.
