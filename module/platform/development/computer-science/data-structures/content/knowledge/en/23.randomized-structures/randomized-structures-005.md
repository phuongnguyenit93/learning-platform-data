# Worst-Case Limits of Expected Guarantees

Randomized data structures use random choices to achieve good performance **in expectation**. For instance, a treap typically has `O(log n)` expected height, a skip list typically searches in `O(log n)`, and a hash table with a suitable randomized hash function typically has expected operations near `O(1)`. These results are useful, yet they do not assert that every single run is fast.

An unlucky sequence of coin flips can produce a treap skewed into a straight line; many keys can land in the same bucket; randomized quicksort can repeatedly pick pivots at the beginning or end of the array. Execution time can then reach `O(n)` or `O(n²)`, even while the expectation remains good.

This lesson belongs to the **Randomized Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **worst-case limits of expected guarantees**, covering probability models, distinguishing expectation from high-probability and worst-case guarantees, examples from hash tables/treaps/skip lists/quicksort, adversary models, randomness quality, and designing fallback mechanisms.

After this lesson, you can:

- State an expected time guarantee precisely in terms of the input and random variables.
- Distinguish expectation over random choices from averaging over an input distribution.
- Explain why expected `O(f(n))` does not mean every run takes `O(f(n))` time.
- Distinguish expected, high-probability, and worst-case guarantees.
- Identify bad cases for hash tables, treaps, skip lists, and randomized quicksort.
- Analyze the roles of adversaries, seeds, independence, and hash functions.
- Distinguish expected analysis from amortized analysis.
- Choose fallbacks or deterministic structures when worst-case bounds are required.

## 1. What does an expected guarantee actually say?

A randomized algorithm can take a fixed input `x` and still have many execution paths, depending on the random bits generated. Let:

- `x`: the input, of size `n`.
- `R`: the algorithm's random choices.
- `T(x,R)`: the running time on input `x` with random outcome `R`.

An expected time guarantee typically takes the form:

```text
For every input x of size n:

E_R[T(x, R)] <= c * f(n)

The expectation is taken solely over the random choices R.
```

If the bound holds for every input with a single suitable constant, this is commonly called **worst-case expected time**: an adversary may pick any input, while the time is averaged over the algorithm's randomness.

This differs from averaging over the input as well:

```text
E_X,R[T(X, R)]

Where X is also a random input drawn from an
assumed prior distribution.
```

A strong average-case result over random data may look good yet offer no protection against inputs deliberately chosen by a user or adversary.

### 1.1. Expectation is not a per-run bound

Suppose an operation takes time:

- `1` unit with probability `1 - 1/n`.
- `n²` units with probability `1/n`.

The expectation is:

`E[T] = (1 - 1/n) * 1 + (1/n) * n² = Θ(n)`.

Most runs cost only one unit, yet there remains a small chance of a run costing `n²`. Expectation does not eliminate rare events with huge costs.

Another example: if time is `O(log n)` with probability `1 - 1/n` and `O(n)` with probability `1/n`, the expectation is still `O(log n + 1)`, but an individual run can still take `O(n)`.

Key takeaway:

- **Expected bound:** a bound on the average over random choices.
- **Worst-case per execution:** a bound over every possible random outcome.

These two statements are not equivalent.

### 1.2. Three levels of guarantees

| Guarantee type | Statement | Meaning |
| --- | --- | --- |
| Expected | `E[T] = O(f(n))` | Average time over randomness is bounded |
| High probability | `P(T > c f(n)) <= 1/n^k` | Exceeding the bound occurs only with tiny probability |
| Worst-case | `T <= c f(n)` for all random outcomes | No execution exceeds the bound |

High probability is stronger than a mere expected guarantee in controlling the distribution tail, yet still permits some runs to exceed the bound. Worst-case is the strongest commitment.

### 1.3. Expectation does not automatically imply high probability

Markov's inequality for a non-negative random variable:

`P(T >= a) <= E[T] / a`.

If `E[T] <= c f(n)`, we deduce:

`P(T >= n^k * c f(n)) <= 1/n^k`.

However, this bound allows time to exceed the expectation by a factor of `n^k`. It does not prove that `T <= O(f(n))` with probability `1 - 1/n^k`.

To obtain a high-probability bound at the same scale `f(n)`, stronger tools such as Chernoff bounds, Azuma's inequality, or an appropriate tail-bound argument are typically needed. Those tools require assumptions about independence, bounded variables, or dependency structure; they cannot be applied arbitrarily.

## 2. Hash tables: short expectation, yet collisions can still pile up

A hash table maps keys into buckets using a hash function `h(key)`. With chaining, each bucket holds a list or structure containing keys with the same hash value.

Let:

- `n`: number of keys.
- `m`: number of buckets.
- `α = n/m`: the load factor.

If the hash function distributes keys well and `α` is kept constant, the expected number of elements in a bucket is `O(1)`. Search/insert/delete therefore typically take `O(1)` expected time.

### 2.1. Assumptions behind the expected bound

A simple analysis may assume **simple uniform hashing**: each key is distributed uniformly into one of the `m` buckets, independently of other keys.

For a fixed query key, the number of other keys landing in the same bucket has expectation approximately:

`(n-1)/m = O(α)`.

If `α = O(1)`, the expected number of elements examined is constant.

In practice, we rarely have a naturally ideal hash function. Analysis can rely on a **universal hashing** family, where for any two fixed distinct keys:

`P(h(x) = h(y)) <= 1/m`.

Probability is taken over the random choice of hash function from that family. The conditions "fixed keys" and "hash function chosen independently of the key set" are crucial.

### 2.2. Worst case

If all keys fall into the same bucket:

```text
Bucket 0: [k1] -> [k2] -> [k3] -> ... -> [kn]
Bucket 1: []
Bucket 2: []
...
```

Then:

- Searching for the key at the end of the chain: `O(n)`.
- Deleting a key requires searching the chain: `O(n)`.
- Insertion can still be `O(1)` if prepending to the list, yet queries still degrade.

Thus the worst-case bound of chaining is `O(n)` per operation, not `O(1)`.

### 2.3. Load factor and resizing

Resizing when `α` exceeds a threshold helps keep expected bucket length low. However:

- Resizing does not automatically eliminate collisions if many keys share the same hash.
- A single bucket can still hold `n` keys.
- Rehashing the entire table can take `O(n)` during a single resize.
- Update bounds often must combine expected analysis and amortized analysis.

Do not interpret "average `O(1)` hash operations" as "every request finishes in constant time."

### 2.4. Open addressing

With open addressing, all keys reside directly in the bucket array. When the initial slot is occupied, the algorithm probes other slots according to a rule such as linear probing, quadratic probing, or double hashing.

Performance depends heavily on load factor. As the table nears full, the expected number of probes grows rapidly; under uniform hashing, unsuccessful probes scale as `1/(1-α)`. As `α` approaches `1`, this constant becomes very large.

In the worst case, a long contiguous run of occupied slots forces an operation to probe `O(n)` positions. Linear probing also suffers from *primary clustering*: runs of consecutive occupied slots tend to grow even longer.

## 3. Treap: expected height is not guaranteed height

A treap combines two orders:

- Keys obey the Binary Search Tree property.
- Random priorities obey the heap property (min-heap or max-heap, by convention).

If priorities are independent, continuously distributed, and independent of keys, the priority order yields a shape equivalent to a BST inserted in random order for a fixed set of keys.

Under those assumptions:

- Expected height: `O(log n)`.
- Expected search/insert/delete: `O(log n)`.

### 3.1. A bad configuration

Suppose the keys are sorted ascending:

`1 < 2 < 3 < 4 < 5`.

If priorities also increase with keys and the treap uses a min-heap, the root is key `1`, right child is `2`, then `3`, `4`, `5`:

```text
1
 \
  2
   \
    3
     \
      4
       \
        5
```

This is a straight line:

- Height: `Θ(n)`.
- Searching for a key at the end: `Θ(n)`.
- Insert/delete may traverse `Θ(n)` nodes.

If priorities are independent continuous random values, a specific ascending order among `n` priorities has probability `1/n!`. This event is extremely rare, yet not impossible. The expected bound does not rule out that configuration.

### 3.2. Conditions for the expectation to hold

Standard treap analysis assumes:

- The key set is fixed independently of priorities.
- Priorities are sampled independently at random.
- The priority distribution is unbiased with respect to key order.
- When priorities tie, there is a consistent tie-breaking rule.

If priorities are generated from a pseudorandom number generator with a fixed seed, a specific run has a deterministic structure. The expected result is understood over an appropriate distribution of random seeds, not as a promise for every single seed.

If an adversary knows the priorities or can choose keys after observing the tree shape, the assumption "key set is independent of priorities" may no longer hold. You cannot directly apply the fixed-key-set analysis then.

## 4. Skip list: expected short search path, can still be linear

A skip list is a multi-level linked list. A node appears at a higher level if it is "promoted" via a random trial. Upper levels skip over many nodes, enabling fast localization.

With a fixed promotion probability `p` (commonly `p=1/2` or `p=1/4`) and independent choices:

- Expected number of levels is `O(log n)`.
- Expected search steps are `O(log n)`.
- Expected insert/delete are `O(log n)`.
- Expected memory is `O(n)` linked nodes across levels.

### 4.1. Bad case

If no node is promoted to higher levels, the skip list reduces to a single linked list at the bottom level:

```text
Head -> 1 -> 2 -> 3 -> 4 -> 5 -> ... -> n
```

Finding the last element requires traversing `Θ(n)` nodes. This situation has low probability when promotion decisions are independent, yet it can still happen.

A node promoted unusually high across many levels can also increase structural height. High-probability bounds typically control height and search paths, yet the worst-case bound for a single execution remains linear.

### 4.2. Role of independence

If node promotion decisions are not independent, or the random generator has unsuitable cycles/correlations, the geometric level-count analysis may no longer hold. A poor random source can systematically produce a structure that is too short or too tall.

## 5. Randomized quicksort: good expectation but can still split unevenly

Randomized quicksort selects a pivot randomly and partitions the sequence into elements smaller than and larger than the pivot.

With distinct keys and a pivot chosen independently at random in each call:

- Expected number of comparisons is `O(n log n)`.
- An exact formula for expected comparisons is `2(n+1)H_n - 4n`, where `H_n` is the harmonic number.
- Worst-case remains `O(n²)`.

### 5.1. Bad pivot sequence

If every pivot happens to be the smallest or largest element of the current subarray, the two branches have sizes `0` and `n-1`:

```text
n
|\
0 n-1
  |\
  0 n-2
    |\
    0 n-3
      ...
```

Total comparisons are near:

`(n-1) + (n-2) + ... + 1 = n(n-1)/2 = Θ(n²)`.

Randomization makes bad pivot sequences unlikely for a fixed input, but does not turn the worst-case bound into `O(n log n)`.

### 5.2. Data with duplicate keys

Two-way partitioning can degrade when many keys equal the pivot. Using a three-way partition (less than, equal to, greater than) groups equal values into one region and avoids reprocessing them across recursive levels.

This is an important algorithmic improvement, though it does not eliminate all worst-case scenarios of randomized quicksort.

## 6. Adversary models affect guarantees

A randomized guarantee must specify who chooses the input and what they know about the random choices.

### 6.1. Oblivious adversary

The adversary chooses the entire input or operation sequence **before** the algorithm generates randomness. The adversary cannot modify the input based on the seed or observed random choices.

Many classical expected bounds are proved per fixed input under this model.

### 6.2. Adaptive adversary

The adversary selects the next operation based on outcomes observed from previous operations. This can introduce correlations between the current state and the random history.

Not every randomized algorithm loses its guarantee against an adaptive adversary. Some algorithms can prove bounds conditioned on the entire prior history. However, do not assume a bound proved for fixed inputs automatically holds for arbitrary adaptive operation sequences.

### 6.3. Adversary knowing random state

If an adversary can see the seed, priorities, or hash function in use, they can craft inputs to exploit that structure:

- Knowing the hash function: find many keys landing in the same bucket.
- Knowing treap priorities: choose keys to induce an unfavorable order.
- Observing skip list structure: target regions lacking upper levels.

This is a stronger model. A design relying solely on expectation with a secret seed may no longer provide protection.

### 6.4. Hash flooding example

If a service uses a public hash function, an adversary can prepare many colliding keys. When keys pile into the same bucket, hash table operations can degrade from near `O(1)` to `O(n)`.

A keyed hash function (with a secret key) makes precomputing collisions harder, yet this protection relies on cryptographic assumptions and keeping the seed secret. It does not turn a hash table into a structure with mathematical `O(1)` worst-case for every key set.

## 7. Randomness source, seed, and reproducibility

Probabilistic analysis assumes random bits have appropriate distributions and independence. Practical implementations typically use a PRNG (*Pseudo-Random Number Generator*), producing a pseudorandom sequence from a seed.

### 7.1. Fixed seed

A fixed seed is very useful to:

- Reproduce bugs.
- Write tests with stable outcomes.
- Compare two implementations on the same sequence of random choices.

However, with a fixed seed, the resulting structure is deterministic. You cannot claim that single run itself has an expected guarantee; the expected bound is a statement over the distribution of seeds/random bits assumed in the analysis.

### 7.2. Public seed and secret seed

- A public seed aids reproducibility, yet an adversary knowing the seed can simulate random choices.
- A secret seed can prevent an adversary from precomputing certain inputs that exploit hashes/priorities.
- A secret seed is no substitute for worst-case analysis and must be managed securely.

### 7.3. Independence and bias

An inadequate PRNG, modulo bias when mapping random numbers into a range, or reusing the same random number across multiple nodes can break independence/uniformity assumptions.

For example, choosing a random index via `random_value % n` introduces modulo bias when the range of `random_value` is not divisible by `n`. Using an API that draws integers in a range with rejection sampling is generally safer.

For treap priorities, if priorities come from a finite domain, priority collisions can happen. You need tie-breaking via a unique ID or sufficiently wide random keys; when analyzing, state the tie-handling rule explicitly.

## 8. Expectation and amortized analysis are two different concepts

The two techniques are often mentioned together yet answer different questions:

- **Expected analysis:** averages over random choices.
- **Amortized analysis:** spreads the total cost of a sequence of operations over each operation; requires no randomness.

Dynamic array example:

- A single append may cost `O(n)` when allocating a new array and copying elements.
- With an exponential capacity growth strategy, the total cost of `n` appends is `O(n)`.
- The amortized cost per append is `O(1)`, even though an individual append still has `O(n)` worst-case.

Hash tables with resizing also typically combine both:

- Collisions are analyzed in expectation over the hash function.
- Resize cost is analyzed amortized over a sequence of operations.

Therefore, the statement "hash insert is expected amortized `O(1)`" carries two layers of assumptions. It is not a worst-case `O(1)` commitment for every single insertion.

## 9. How to mitigate bad-case risks

If worst-case performance matters for SLAs, public services, or resource limits, design additional safeguards.

### 9.1. Use deterministic fallbacks

- Hash table: if a bucket grows too long, convert the bucket to a balanced search tree or a structure with `O(log n)` worst-case lookup.
- Quicksort: use introsort; if partition recursion depth exceeds a threshold, switch to heapsort to maintain `O(n log n)` worst-case.
- Treap/skip list: monitor height or search path length; when exceeding a threshold, rebuild into a deterministic balanced tree or a structure with clear bounds.

Fallbacks must be analyzed together with conversion costs. If rebuilds happen too frequently, the overhead can become a new problem.

### 9.2. Control inputs and load factor

- Keep hash table load factor within measured thresholds.
- Limit request size, key counts, and key sizes.
- Rate-limit clients generating excessive collisions or expensive operations.
- Monitor abnormally long buckets, tree heights, and p95/p99 latency.
- Rehash with a new seed when signs of attack appear, if the security model allows.

### 9.3. Choose a structure with explicit worst-case bounds

If a contract requires bounded time on every input:

- Use an AVL tree or Red-Black tree for `O(log n)` worst-case search/insert/delete.
- Use heapsort or introsort with fallback for `O(n log n)` worst-case sorting.
- Use specialized structures with proven worst-case bounds instead of relying solely on random distributions.

In return, deterministic structures may have larger constant factors, more complex code, or lower average throughput. Decisions should be based on how critical tail latency and resource limits are.

## 10. Comparison table of guarantees

| Structure/algorithm | Typical guarantee | Single-run bad case |
| --- | --- | --- |
| Hash table with chaining and proper randomized hashing | Expected `O(1+α)` operations | `O(n)` if many keys hit one bucket |
| Open addressing with uniform hashing and low load factor | Small expected probe count | `O(n)` when probing a long run |
| Treap with independent random priorities | Expected `O(log n)` height and operations | `O(n)` if tree becomes a line |
| Skip list with independent promotion | Expected `O(log n)` search/insert/delete | `O(n)` if structure has only bottom level |
| Randomized quicksort | Expected `O(n log n)` comparisons | `O(n²)` if pivots are continually extrema |
| Deterministic balanced BST | Worst-case `O(log n)` search/insert/delete | Still `O(log n)` by balance invariant |

The "typical guarantee" column depends on the stated probabilistic assumptions. Do not separate a bound from assumptions about inputs, seeds, distributions, and adversary models.

## 11. Checklist when reading an expected performance claim

Before adopting a randomized structure in a system, ask:

1. Which random variable is the expectation taken over: pivot, hash function, priority, seed, or also the input?
2. Does the bound hold for every fixed input or only on average under a data distribution?
3. Are the random choices independent and distributed as assumed in the proof?
4. Can an adversary know the seed or observe internal state?
5. Is the guarantee expected, high-probability, or worst-case?
6. How fast does the probability of a bad event decay with `n`?
7. What is the maximum cost of a single execution?
8. Is there a fallback or resource limit when a bad event occurs?
9. Have tail latencies and adversarial inputs been benchmarked?
10. Do we need expected amortized or per-operation worst-case?

## 12. Common pitfalls

| Misconception | Why is it wrong? | How to avoid |
| --- | --- | --- |
| Reading `expected O(log n)` as every run is `O(log n)` | Expectation does not bound every individual random outcome | State expected and worst-case separately |
| Averaging over random data and applying to adversarial input | Input distribution may differ from assumptions | Analyze for every fixed input or state the input model explicitly |
| Ignoring tail probabilities | A rare event can still cause huge latency | Find tail bounds and measure p95/p99 |
| Assuming Markov gives high probability at the same expected bound | Markov only gives a weak bound scaled by a factor | Use concentration bounds when assumptions hold |
| Believing hash tables are always `O(1)` | Collisions can pile into a single bucket | Maintain load factor, protect hash, and add fallback |
| Believing treaps are always balanced | Priorities can form an unfavorable order | Understand independence assumptions and monitor height |
| Believing skip lists cannot become long lists | All promotion trials can fail | Use tail analysis and bounds/fallbacks |
| Treating randomized quicksort as `O(n log n)` worst-case | Extreme pivot sequences can still happen | Use introsort if worst-case bounds are needed |
| Using a fixed seed while claiming every run is random | A fixed seed produces one deterministic execution path | Distinguish test reproducibility from deployment probabilities |
| Thinking keyed hash guarantees `O(1)` worst-case | Secrecy hinders prediction, does not mathematically eliminate collisions | Combine keyed hash with limits and fallbacks |
| Confusing expected with amortized | One averages over randomness, the other over an operation sequence | Document both layers of analysis |

## 13. Applied exercises

**Exercise 1 — Definition.** Using running time `T(x,R)`, write the worst-case expected `O(f(n))` statement for every fixed input `x`.

**Exercise 2 — Expectation.** An operation costs `1` with probability `1-1/n` and `n²` with probability `1/n`. Compute the expectation and explain why a run costing `n²` can still occur.

**Exercise 3 — Distinguishing guarantees.** State the differences between expected `O(log n)`, high-probability `O(log n)`, and worst-case `O(log n)`.

**Exercise 4 — Hash table.** With chaining, what happens if all `n` keys map to the same bucket? Why does the expected `O(1)` bound not contradict this case?

**Exercise 5 — Treap.** Why can priorities increasing in key order create a treap of height `Θ(n)`? What assumptions does the expected `O(log n)` bound rely on?

**Exercise 6 — Skip list.** Describe the state of a skip list that has only the bottom level and the cost of finding the last element.

**Exercise 7 — Quicksort.** If the pivot is always the smallest element, write the total number of comparisons in terms of `n` and deduce the complexity.

**Exercise 8 — Adversary.** Distinguish an oblivious adversary from an adaptive adversary. Why can a public seed make a hash table easier to attack?

**Exercise 9 — Markov.** If `E[T] <= 10n`, what bound does Markov's inequality give for `P(T >= 100n)`? Does this bound prove `T=O(n)` for every run?

**Exercise 10 — Expectation vs. amortized.** Why can appending to a dynamic array have `O(n)` worst-case yet `O(1)` amortized without randomness?

**Exercise 11 — Fallback.** Propose a way to preserve `O(n log n)` worst-case for a randomized quicksort implementation.

**Exercise 12 — Choosing a structure.** A public service needs bounded latency against arbitrary user-chosen inputs. What would you weigh before choosing a hash table or treap?

<details>
<summary>Suggested answers</summary>

1. `max_x E_R[T(x,R)] <= c*f(n)` over all inputs of size `n` (or equivalently: for all `x`, `E_R[T(x,R)] <= c*f(n)`).
2. `E[T]=(1-1/n)*1+(1/n)*n²=Θ(n)`. The event costing `n²` still has probability `1/n`, so expectation does not eliminate it.
3. Expected bounds the average; high-probability bounds the probability of exceeding a threshold; worst-case bounds every random outcome.
4. The bucket becomes a list of length `n`, so search/delete can be `O(n)`. Expectation is taken over a random hash function under distributional assumptions; it does not assert every hash function is good.
5. Priorities increasing with keys make the smallest key the root, chaining nodes along one branch. The expected bound requires a fixed key set independent of independent, unbiased random priorities.
6. Every node only has links at the lowest level, forming a linked list; finding the last element requires `Θ(n)` steps.
7. `(n-1)+(n-2)+...+1=n(n-1)/2=Θ(n²)`.
8. An oblivious adversary chooses the entire input before knowing the randomness; an adaptive adversary chooses the next operation based on history. A public seed lets an attacker prepare colliding keys for a known hash function.
9. `P(T>=100n) <= E[T]/(100n) <= 10n/(100n)=0.1`. This is not a guarantee that every run is linear; it still permits a 10% probability of exceeding the threshold.
10. A single resize can copy `n` elements, yet exponential capacity growth makes total copies across `n` appends `O(n)`. Dividing total cost by operation count yields amortized `O(1)`.
11. Track partition depth; if it exceeds a threshold proportional to `log n`, switch the remaining segment to heapsort. This is the idea behind introsort and preserves `O(n log n)` worst-case.
12. Identify the adversary model, tail latency, and worst-case SLA; use a keyed hash with a fallback bucket tree or balanced BST; maintain load factor, bound inputs, monitor bucket/height; consider deterministic structures if per-operation bounds are required.

</details>

## 14. Key takeaways

**An expected guarantee is a probabilistic statement, not a promise for every run.** Distinguish expectation over an algorithm's randomness from averaging over an input distribution; distinguish expected from high-probability and worst-case; and explicitly state assumptions on independence, seeds, and adversary models.

Hash tables can hit long buckets, treaps can become straight lines, skip lists can reduce to only the bottom level, and randomized quicksort can split unevenly down to `Θ(n²)`. These cases do not invalidate expected bounds, yet they demonstrate their limits. If tail latency or resisting adversarial inputs is a hard requirement, use appropriate tail bounds, constrain inputs, monitor structure health, add deterministic fallbacks, or pick a structure with a proven worst-case. Always state clearly whether a guarantee is expected, expected amortized, high-probability, or worst-case.
