# Tracking Majority Candidates and Frequent Elements

In **online algorithms and data streams**, records arrive one by one. We want to detect labels, IDs, or events that occur frequently without holding the entire stream in memory. Two closely related yet **distinct** questions are:

1. Is there a **strict majority** element — appearing **more than half** of the total number of records?
2. Which elements are **frequent items / heavy hitters** — appearing **more than \(n/k\)** times, for an integer parameter \(k\ge2\)?

For the first question, the **Boyer–Moore Majority Vote** algorithm maintains **one candidate and one count**, using O(1) auxiliary memory and O(n) time. For the second question, the **Misra–Gries** algorithm maintains at most **k−1 candidates with counts**, using O(k) auxiliary memory and guaranteeing **never to miss any element whose true frequency exceeds n/k**.

There is a decisive distinction:

> **Finding candidates is not the same as proving those candidates truly exceed the threshold.**

Boyer–Moore or Misra–Gries may leave behind **false-positive candidates**. To obtain **exact frequencies and guaranteed true results**, one generally needs a **second pass over the source** or the ability to revisit the data. If the source can be traversed only once and cannot be replayed, we can report **candidates and error guarantees**, yet must never arbitrarily assert "these are definitely all the heavy hitters with exact frequencies."

This lesson constructs both algorithms, proves them via **cancelling groups of distinct elements**, explains limitations when data cannot be replayed, compares them with exact counting using a hash map, and provides a **standalone Java 17+ program** with exhaustive tests across thousands of small streams alongside random tests.

## 1. Stream Model and Frequency Counting

Given a finite stream of n records:

\[
a_1,a_2,\ldots,a_n.
\]

Each record carries a **key**. In the examples we use integers, though the algorithms apply to strings, IDs, and objects with stable equality semantics.

The **true** frequency of a key x is:

\[
\boxed{f(x)=|\{i\in\{1,\ldots,n\}:a_i=x\}|.}
\]

Distinguish:

- **Stream length n:** total number of records, **including repeated records**.
- **Distinct keys d:** number of distinct values x.
- **Frequency f(x):** number of records with key x.
- **Frequency threshold:** such as n/2 or n/k, usually with a **strict greater-than** sign.
- **Candidate:** a key flagged by the summary algorithm, possibly needing verification.
- **Verified result:** a key proven to satisfy the condition via exact counting.

Example:

~~~text
stream = [A, B, A, C, A, B, A]
n = 7

f(A) = 4
f(B) = 2
f(C) = 1
~~~

A is the majority element because \(4>7/2=3.5\). Under threshold \(n/3\), A is also a frequent item because \(4>7/3\); B does not qualify because \(2\not>7/3\).

### Do Not Equate Labels with Positions

A record can appear multiple times with the same key. For example:

~~~text
(index=0, key=A), (index=1, key=A)
~~~

counts as **two occurrences** of key A. Never use a `Set` of keys to compute n, as that drops multiplicity information.

### Required Outputs Can Vary

A problem may ask to:

- Determine only **whether a majority exists**.
- Return the majority **key**.
- Return all keys with \(f(x)>n/k\).
- Return keys **along with exact frequencies**.
- Return **approximate frequencies** when the stream cannot be re-read.

These requirements demand different memory strategies, pass counts, and verification conditions.

## 2. Exact Counting with a Map: A Simple Baseline

If enough memory is available, we can store the frequency of **every distinct key**:

~~~text
frequency = empty hash map

for each key x in stream:
    frequency[x]++

return keys where frequency[x] > n/k
~~~

With a `HashMap` having O(1) expected hash lookup/update:

- Expected time: O(n).
- Memory: O(d), where d is the number of distinct keys.
- Can return **exact results after just one pass**.

So why do we need Boyer–Moore and Misra–Gries?

When a stream has millions or billions of distinct keys, O(d) memory can be too large. **Stream summary algorithms** trade away some frequency information for **memory independent of d**:

- Boyer–Moore uses **O(1)**.
- Misra–Gries uses **O(k)**.

In return, the compact state typically **does not retain enough true frequency info** to decide accurately in all cases without re-reading the data.

## 3. Definition of a Majority Element

A key M is a **strict majority** if:

\[
\boxed{f(M)>n/2.}
\]

Equivalently in integer counts:

\[
\boxed{f(M)>\lfloor n/2\rfloor.}
\]

Because the frequencies of all keys sum to n, **two distinct keys cannot both appear more than n/2 times**. If two distinct keys M and N both exceeded n/2, their combined frequency would exceed n, a contradiction.

Thus the answer has at most **one** element.

### Examples to Distinguish

~~~text
[2, 2, 1, 1, 1, 2, 2]
n=7, f(2)=4, f(1)=3
2 is majority (4 > 3.5)

[1, 2, 3, 1, 2, 3]
n=6, each key appears 2 times
no majority (2 is not > 3)

[1, 1, 2, 2]
n=4, f(1)=f(2)=2
no majority because 2 is not > 2

[]
n=0
no majority
~~~

In particular, **exactly n/2 is not enough**. If a problem asks for **at least n/2** instead of **more than n/2**, that is a different condition and two labels could tie at the threshold.

## 4. Boyer–Moore: Just One Candidate and One Counter

The core idea of Boyer–Moore is **cancelling pairs of records with different keys**. If a key M truly appears more than half the time, removing pairs of differing keys cannot eliminate M before all remaining keys are exhausted.

The algorithm maintains:

- `candidate`: current candidate key or "none."
- `balance`: **nonnegative** residual count.
- `seen`: total records read, for later statistics or threshold checking.

Rule upon receiving element x:

~~~text
if balance == 0:
    candidate = x
    balance = 1
else if x == candidate:
    balance += 1
else:
    balance -= 1
    if balance == 0:
        candidate = none
~~~

After reading everything, `candidate` is a **candidate** if `balance>0`, not a certificate that \(f(candidate)>n/2\).

### Hand-Trace Table

Stream:

~~~text
[2, 2, 1, 1, 1, 2, 2]
~~~

| Step | Value x | Candidate after step | Balance | Explanation |
|---:|---:|---:|---:|---|
| 1 | 2 | 2 | 1 | No candidate, take 2 |
| 2 | 2 | 2 | 2 | Matches candidate, increment |
| 3 | 1 | 2 | 1 | Differs from candidate, cancel a pair |
| 4 | 1 | empty | 0 | Cancel remaining pair |
| 5 | 1 | 1 | 1 | Start new candidate |
| 6 | 2 | empty | 0 | Cancel a pair |
| 7 | 2 | 2 | 1 | Take 2 as final candidate |

Ends with `candidate=2`, `balance=1`.

True count in **second pass**:

\[
f(2)=4>7/2.
\]

So return the verified result **2**.

### Balance Is Not True Frequency

In the example above, final `balance` is **1** yet f(2)=**4**. `balance` counts only the surplus remaining after cancelling differing pairs, not how many times 2 appeared in the stream.

Printing "candidate 2 appeared 1 time" using `balance` gives **wrong** frequency information.

## 5. Proof That Boyer–Moore Never Misses a True Majority

Suppose M is a key with:

\[
f(M)>n/2.
\]

Each time `balance` decreases upon seeing a key differing from the candidate, we can view it as **deleting a pair of two records with different keys** from an abstract model of the stream.

When removing a pair of two different keys:

- If the pair contains M, it loses only **one** occurrence of M and **one** non-M record.
- If the pair does not contain M, non-M records drop by two while M does not drop.

Initially:

\[
f(M)>n-f(M).
\]

The count of M exceeds the total count of all non-M records. Through each differing-pair cancellation, the advantage of M **never reverses** in the sense of letting M become less than or equal to all other keys combined.

Hence after all pair cancellations, if any elements remain, key M **must still appear** in the remainder. Because the algorithm retains only one key type in the remainder represented by `candidate` and `balance`, if M is a true majority, the final candidate must be **M**.

**Important consequence:**

\[
\boxed{\text{True majority exists}\ \Longrightarrow\
\text{Boyer–Moore returns that exact key as candidate}.}
\]

The converse **does not hold**: Boyer–Moore can leave a candidate even when no key is a majority.

### False-Positive Candidate Counterexample

~~~text
stream = [1, 2, 3]
~~~

Trace:

- 1 → candidate=1, balance=1.
- 2 → balance=0, pair cancelled.
- 3 → candidate=3, balance=1.

Final candidate is 3, yet:

\[
f(3)=1,\qquad n/2=1.5.
\]

Thus **3 is not a majority**. A verification count is mandatory unless the problem guarantees a majority always exists.

## 6. Boyer–Moore and the Second Pass

To solve "does anyone hold a majority?" exactly when **existence is not guaranteed**, use two phases:

**Phase 1 — find candidate.**

~~~text
candidate = boyerMoore(firstPass)
~~~

**Phase 2 — count candidate's true occurrences.**

~~~text
occurrences = 0
for each x in stream:
    if x == candidate:
        occurrences++

if occurrences > floor(n/2):
    return candidate
else:
    return none
~~~

If phase 1 produces no candidate, no true majority can exist by the proof above; no second pass is needed.

### Complexity

- Each pass reads in O(n).
- Total across two passes is O(n).
- Auxiliary memory is O(1), excluding the source dataset.

When the input is an **in-memory array**, running two passes is trivial.

When the input is a **one-way network stream that cannot be replayed**, data must be stored or re-queried elsewhere to verify exact frequencies. Never say "two passes in O(1) memory" while omitting the assumption that **the stream is replayable**.

### When the Problem Guarantees a Majority Exists

Some coding problems **give a prior guarantee** that a key exists with f>n/2. In that case, you can return the candidate immediately after phase 1, because "true majority ⇒ right candidate" has been proved.

If the problem gives no guarantee, **do not assume it**.

## 7. From Majority to Frequent Items n/k

To find multiple frequent items, choose an **integer parameter k≥2** and target the set:

\[
\boxed{H_k=\{x:f(x)>n/k\}.}
\]

Properties:

- For k=2, \(H_2\) contains at most one **strict majority**.
- For k=3, each key must appear more than **one third** of the stream.
- For k=4, each key must appear more than **one quarter** of the stream.
- If k>n, the threshold n/k is less than 1, so **every key appearing at least once** qualifies.

### Why Are There at Most k−1 Heavy Keys?

If k distinct keys all satisfied:

\[
f(x)>n/k,
\]

then the total occurrences of those k keys would exceed:

\[
k\cdot(n/k)=n,
\]

contradicting a stream of only n records.

Therefore:

\[
\boxed{|H_k|\le k-1.}
\]

This is the natural reason to solve the problem using **k−1 candidate counters** instead of tracking every distinct key.

### Strict Threshold

In integer counts:

\[
\boxed{f(x)>n/k\iff f(x)>\lfloor n/k\rfloor.}
\]

Example n=9, k=3:

- f=3: does **not** qualify, since 3 is not greater than 9/3.
- f=4: **does** qualify.

Keep the `>` sign strict; never quietly turn it into `>=`.

## 8. Misra–Gries: At Most k−1 Candidates

**Misra–Gries** is a deterministic streaming algorithm maintaining a table of at most **k−1 keys**, each paired with a positive counter.

For each record x:

1. **x is in the table:** increment x's counter.
2. **x is absent and a slot is free:** insert x with counter 1.
3. **x is absent and the table already has k−1 keys:** decrement **all k−1 counters by 1**; the arriving x is **not inserted**, and remove any counter dropping to 0.

Pseudocode:

~~~text
MisraGries(stream, k):
    require k >= 2
    counters = empty map with at most k-1 keys

    for each x in stream:
        if counters contains x:
            counters[x]++
        else if counters.size < k-1:
            counters[x] = 1
        else:
            for each key y in counters:
                counters[y]--
                if counters[y] == 0:
                    remove y

    return counters.keys
~~~

**The output is a set of candidates**, not verified heavy hitters. Counter values can be **smaller than true frequencies** because they were decremented during group cancellations.

### Three Operations with Distinct Meanings

- **Increment:** record one occurrence of a tracked key.
- **Insert:** begin tracking a new key because space remains.
- **Batch decrement:** when unable to track a new key within ≤k−1 keys, cancel a group of **k distinct keys**: the newly arrived x plus one representative record of each currently held key.

Crucially, in the batch decrement branch, **do not insert x with count 1**. Simultaneously decrementing and inserting x without a separately proved design breaks both the k-key cancellation invariant and the memory bound.

## 9. Hand-Tracing Misra–Gries with k=3

When k=3, the table holds **at most 2 keys**. Consider the stream:

~~~text
[A, B, A, C, A, B, D]
~~~

Steps:

| Step | x | Table after step | Explanation |
|---:|---|---|---|
| 1 | A | {A:1} | Insert A |
| 2 | B | {A:1,B:1} | Insert B |
| 3 | A | {A:2,B:1} | Increment A |
| 4 | C | {A:1} | Table full, C new: decrement A and B, remove B |
| 5 | A | {A:2} | Increment A |
| 6 | B | {A:2,B:1} | Space available, insert B |
| 7 | D | {A:1} | Table full, D new: decrement both, remove B |

True frequencies:

\[
f(A)=3,\quad f(B)=2,\quad f(C)=1,\quad f(D)=1,\quad n=7.
\]

Threshold n/3≈2.333. **Only A** is a heavy hitter, and A remains in the final candidate table.

A's final counter is 1 even though its true frequency is 3: group cancellations reduced the counter.

**Never use `counters[A]=1` to report `f(A)=1`.** True frequencies require verification via a second pass.

## 10. Example k=4 with Two Heavy Hitters

Consider a 20-element stream:

~~~text
1,1,1,1,1,1,1,
2,2,2,2,2,2,
3,3,3,3,
4,5,6
~~~

Frequencies:

\[
f(1)=7,\quad f(2)=6,\quad f(3)=4,\quad f(4)=f(5)=f(6)=1.
\]

With k=4, threshold:

\[
n/k=20/4=5.
\]

Hence the exact answer set is:

\[
\boxed{H_4=\{1,2\}}.
\]

After one Misra–Gries pass keeping at most 3 keys, this example gives the final table (sorted ascending for readability):

~~~text
{1=4, 2=3, 3=1}
~~~

Counts **4, 3, 1** are **residual counts after group cancellations**. During execution there were **3 cancellations of four distinct keys**.

Check:

\[
20=(4+3+1)+4\cdot3=8+12.
\]

The second pass only needs to recount candidates {1,2,3}:

~~~text
1 -> 7  (>5, keep)
2 -> 6  (>5, keep)
3 -> 4  (not >5, discard)
~~~

Exact result:

~~~text
{1=7, 2=6}
~~~

### Why Is This Example Important?

It simultaneously illustrates:

- Both true heavy hitters 1 and 2 are among the **candidates**.
- Candidate 3 can appear even though it **does not meet the threshold**.
- MG counters do not equal true frequencies.
- **Verification** is needed to remove false positives and obtain exact frequencies.

## 11. The "Cancelling k Distinct Keys" Invariant

This is the invariant behind the Misra–Gries proof.

Whenever we meet an absent key x while the table already holds k−1 keys:

- The k−1 keys in the table are **distinct**.
- x differs from all keys in the table (since x is absent).
- Hence decrementing k−1 counters and dropping x amounts to **removing exactly k records with pairwise distinct keys**.

Let D be the number of times batch decrement occurs.

If after processing n records, the sum of remaining counters is:

\[
R=\sum_{\text{keys in table}}counter(x),
\]

then the record-conservation invariant is:

\[
\boxed{n=R+kD.}
\]

Reason:

- On increment/insert: n increases by 1, R increases by 1, D stays unchanged.
- On decrement: n increases by 1 (receiving the new record), R decreases by k−1, D increases by 1; the right-hand side changes by \(-(k-1)+k=+1\).
- Initially n=R=D=0.

Consequently:

\[
\boxed{D\le\lfloor n/k\rfloor.}
\]

This is the number of **group cancellation rounds**, not the number of keys deleted from the table; a single decrement round may remove anywhere from 0 to k−1 keys depending on their counts.

## 12. Proof of Never Missing Elements with f(x)>n/k

Consider a key x with true frequency f(x).

In each cancellation of a group of k distinct keys, **at most one** record with key x can be eliminated, because all keys in the group are distinct.

If the entire algorithm cancels D groups, at most D records of x are cancelled.

Thus the number of remaining records of x in the "residual" after cancellations is at least:

\[
f(x)-D.
\]

If x is absent from the final table, all occurrences of x were cancelled, so:

\[
f(x)\le D\le\lfloor n/k\rfloor.
\]

By contrapositive: if \(f(x)>n/k\), then f(x)>D, so x cannot be absent from the final table.

Hence:

\[
\boxed{f(x)>n/k\Longrightarrow x\in\text{candidates}.}
\]

This is a **no-false-negatives guarantee** for the **strict** threshold. It **does not guarantee no false positives**.

### Consequence for How Many Elements Must Be Rechecked

Because the table holds at most k−1 keys:

- True frequency needs checking for **at most k−1 candidates**.
- If the stream can be re-read, a second pass counts only those keys.
- After the second pass, filter strictly by \(f(x)>n/k\).

Memory thus remains **O(k)**, even when the stream's distinct key count d is huge.

## 13. Misra–Gries Counter Error

Define:

\[
\hat f(x)=
\begin{cases}
counter(x),&\text{if x remains in table},\\
0,&\text{if absent}.
\end{cases}
\]

The value \(\hat f(x)\) is a **lower bound** on true frequency, because decrements only remove occurrences in the group-cancellation model; they never invent extra occurrences of x.

Each cancelled group contains at most one occurrence of x, so:

\[
\boxed{\hat f(x)\le f(x)\le\hat f(x)+D.}
\]

And since \(D\le\lfloor n/k\rfloor\):

\[
\boxed{0\le f(x)-\hat f(x)\le D\le\lfloor n/k\rfloor.}
\]

This is a **deterministic error guarantee** of Misra–Gries.

### How to Read It Correctly

If MG returns:

~~~text
x -> 4
D = 3
~~~

then:

\[
4\le f(x)\le7.
\]

One cannot conclude f(x)=4 or f(x)=7; we know only that the frequency lies within the guaranteed interval.

If x is **not in the table**, \(\hat f(x)=0\), so:

\[
f(x)\le D\le n/k.
\]

Thus x is definitely **not** a heavy hitter for threshold >n/k.

### Two Safe Inferences

- If \(\hat f(x)>n/k\), then \(f(x)\ge\hat f(x)>n/k\): x can **be certified immediately** as a heavy hitter without re-reading.
- If x is not a candidate, it definitely **fails the threshold**.
- If x is a candidate yet \(\hat f(x)\le n/k\), the counter alone is inconclusive; recount or label it an "unverified candidate."

This is how to use Misra–Gries responsibly on a strictly single-pass stream.

## 14. The Case Equal to Exactly n/k

The problem definition is:

\[
f(x)>n/k,
\]

not \(f(x)\ge n/k\).

Example:

~~~text
stream = [1,1,1,2,2,2,3,4,5]
n = 9
k = 3
~~~

We have f(1)=f(2)=3, equal to n/k=3, so **no** key satisfies \(f(x)>3\).

In this example MG can cancel groups completely and return an empty table; even if an implementation with another order leaves candidates, the final verification pass must still **exclude keys with f=3**.

### Why Does the Proof Require >?

By the invariant, x can lose **D≤n/k** records. If f(x) only **equals** n/k, in the worst case all occurrences can be cancelled; there is no guarantee x stays as a candidate.

Hence replacing `>` with `>=` while keeping k−1 counters can **break completeness** for keys sitting right on the threshold.

If the requirement is "at least t times," re-analyze from **integer threshold t** and the needed number of candidates/counters, rather than borrowing a strict-`>` statement unchanged.

## 15. When k=2, How Does Misra–Gries Relate to Boyer–Moore?

Setting k=2, Misra–Gries maintains at most **one counter**.

- Seeing the currently tracked key: increment.
- No key held: insert with count 1.
- Seeing a different key while full: decrement the held counter by 1; discard the new key.

That is precisely the candidate-and-balance mechanism of **Boyer–Moore**.

With matching conventions for clearing the candidate when count reaches 0:

\[
\boxed{\text{Misra–Gries with }k=2
\text{ shares the pair-cancellation principle of Boyer–Moore}.}
\]

Yet both still produce only **candidates**. A single-key table at stream end does not by itself prove that element appeared more than n/2 times.

## 16. Online Nature: Updates, Memory, and Time

### Boyer–Moore

Each record updates one candidate and one balance variable:

\[
\boxed{O(1)\text{ time per record},\quad O(1)\text{ auxiliary memory}.}
\]

Full stream of n records:

\[
\boxed{O(n)\text{ time}.}
\]

### Basic Misra–Gries

With a table of at most k−1 keys:

- Key match: one lookup and counter increment.
- Room available: insert key.
- Full and new key: must iterate over all at most k−1 counters to decrement.

If using `HashMap` or `LinkedHashMap` with O(1) expected lookup, and implementing **batch decrement by iterating all keys**, a safe worst-case time bound is:

\[
\boxed{O(nk)\text{ worst case}.}
\]

Memory:

\[
\boxed{O(k).}
\]

Data structures and implementations exist that optimize batch decrement, yet **never call the Java version iterating over all counters O(n) for arbitrary k**. When k is a small fixed constant, O(nk)=O(n).

### Verifying Candidates

After the summary phase, there are at most k−1 keys to check.

- Re-scan the stream using a `HashMap` counting **only those candidates**: O(n) expected.
- Sort output ascending by key for stable printing: plus O(k log k).
- Verification counting memory: O(k).

Total time of the simple version:

\[
\boxed{O(nk+n+k\log k)}
\]

under the O(1) expected hash-table operation model; for fixed k, this is O(n).

## 17. One-Pass and Two-Pass Options in Real Systems

### One Pass, Only Candidate List Needed

Misra–Gries suffices to produce a **candidate set that misses no heavy hitters**, along with lower-bound counters and cancellation count D.

If the goal is **preliminary monitoring**, we can:

- Display at most k−1 labels worth watching.
- Emit alerts framed as "likely heavy candidates."
- Report count intervals \([\hat f(x),\hat f(x)+D]\) instead of fake exact frequencies.
- Confirm candidates with \(\hat f(x)>n/k\) directly as a safe conclusion.

Never label all candidates as **certified heavy hitters**.

### Two Passes, Exact Results Needed

If data is an array, re-readable file, or replayable stream:

1. Pass one runs MG to produce at most k−1 candidates.
2. Pass two counts **true frequencies** of those candidates.
3. Compute n consistently in pass one or pass two.
4. Keep only keys with \(f(x)>\lfloor n/k\rfloor\).

Results are then completely exact.

### If the Stream Cannot Be Replayed

With a one-way stream and huge key domain, one cannot simultaneously use O(k) memory and know the **exact** frequency of keys that entered the candidate table only near the end of the stream. A key may have appeared many times before being tracked, and group cancellations discard exact counts.

Practical alternatives include:

- Enabling **replay** or writing data to a log.
- Using a full-key counting system costing O(d) memory/external storage.
- Accepting **estimates/summaries** with error guarantees.
- Using a different problem model/semantics with specialized data structures.

Never treat `n` or candidate counters as magic capable of recovering true frequencies of forgotten events.

## 18. Why Is Misra–Gries Not Top-k?

The name "heavy hitter" sometimes causes confusion with **finding the k most frequent keys** (*top-k frequent items*).

The two goals differ:

- **Threshold heavy hitters:** all keys with \(f(x)>n/k\).
- **Top-k:** the k highest-frequency keys, even if **no key** reaches n/k; also requires tie-breaking rules when keys share equal frequencies.

An MG table of **k−1 candidates** guarantees covering only keys with frequency >n/k. It **does not guarantee** those keys are the exact "top k−1" under every interpretation.

For example, if n=1000 and 200 keys each appear 5 times, with k=10:

\[
n/k=100.
\]

No key exceeds 100, so the heavy-hitter set is empty. Yet top-10 must still choose ten keys per a tie-breaking rule; Misra–Gries does not provide that result.

If a problem asks for the **k most frequent elements**, do not substitute MG's k−1 candidates without additional proof.

## 19. Comparison with Related Algorithms

| Algorithm | Objective | Aux memory | Need 2nd pass for exact? | Nature |
|---|---|---|---|---|
| HashMap counting all keys | Exact frequency for every key | O(d) | No | Exact |
| Boyer–Moore | Majority candidate >n/2 | O(1) | Yes if existence not guaranteed | Deterministic, pair cancellation |
| Misra–Gries | Candidates covering all >n/k | O(k) | Yes to filter / exact frequencies | Deterministic, k-key cancellation |
| Space-Saving | Track heavy keys with approx counts | O(k) | Depends on requirements | Typically replaces min-count key |
| Count–Min Sketch | Estimate frequencies via hash arrays | Per error/confidence params | No for estimates; exact needs more data | Randomized, one-sided error per design |
| Exact top-k via map + heap | k highest-frequency keys | O(d+k) | No if storing all keys | Exact, differs from >n/k |

### Space-Saving Is Not Identical to Misra–Gries

In basic **Space-Saving**, if the table is full and a new key arrives, the algorithm may **replace** the key with the smallest counter by the new key and increment according to its own rule. In **Misra–Gries**, when full, the new key is dropped and all existing counters **decrement together by one**.

Do not take Misra–Gries's \(n=R+kD\) invariant and attach it to Space-Saving without re-proving the update rule.

### Count–Min Sketch Does Not Enumerate Heavy Hitters by Itself

Count–Min Sketch primarily supports querying **a known key** to estimate its frequency. When the key domain is huge, having only the sketch without maintaining a candidate set **cannot automatically produce the full list of keys to query**.

A sketch can be paired with a candidate generator, but that is a separate design, not an automatic feature of the sketch.

## 20. Java 17+: Boyer–Moore and Misra–Gries with Verification Oracle

The complete program **StreamMajorityAndHeavyHittersDemo.java** below uses `int` keys and runs directly.

Components:

1. `MajorityVote.accept(int)` processes each record, updating candidate/balance.
2. `exactMajority(int[])` runs Boyer–Moore and recounts the candidate to return `OptionalInt`.
3. `MisraGries.accept(int)` maintains at most k−1 keys, batch-decrements when full, and tracks cancelled groups D.
4. `exactFrequent(int[],k)` runs MG and rescans the data to return **true frequencies** of precisely the keys with \(f>n/k\).
5. `checkOne` uses a **`HashMap` oracle** across all small test arrays, checking candidate coverage, exact filtered results, the invariant \(n=R+kD\), and the bound \(0\le f-\hat f\le D\).
6. `exhaustiveTinyStreams` enumerates all sequences of length 0..6 over a four-key alphabet, for k=2..5.
7. `randomStreams` runs 1,600 seeded pseudo-random cases, including negative keys and empty streams.
8. Prints examples illustrating **false-positive candidates**, **strict threshold**, and **differences between residual counters and true frequencies**.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalInt;
import java.util.Random;
import java.util.SortedMap;
import java.util.TreeMap;

public class StreamMajorityAndHeavyHittersDemo {

    // One candidate + one balance. Strict majority must survive.
    static final class MajorityVote {
        private Integer candidate = null;
        private long balance = 0L;
        private long seen = 0L;

        void accept(int value) {
            seen = Math.addExact(seen, 1L);

            if (balance == 0L) {
                candidate = value;
                balance = 1L;
            } else if (candidate.intValue() == value) {
                balance++;
            } else {
                balance--;
                if (balance == 0L) {
                    candidate = null;
                }
            }
        }

        OptionalInt candidate() {
            return candidate == null
                ? OptionalInt.empty()
                : OptionalInt.of(candidate);
        }

        long balance() {
            return balance;
        }

        long seen() {
            return seen;
        }
    }

    // First pass finds a candidate; second pass checks exact count.
    static OptionalInt exactMajority(int[] data) {
        Objects.requireNonNull(data, "data");

        MajorityVote vote = new MajorityVote();
        for (int value : data) {
            vote.accept(value);
        }

        OptionalInt candidate = vote.candidate();
        if (candidate.isEmpty()) {
            return OptionalInt.empty();
        }

        int key = candidate.getAsInt();
        long occurrences = 0L;
        for (int value : data) {
            if (value == key) {
                occurrences++;
            }
        }

        return occurrences > (long) data.length / 2
            ? OptionalInt.of(key)
            : OptionalInt.empty();
    }

    // k-1 counters for frequencies strictly greater than n/k.
    static final class MisraGries {
        private final int k;
        private final LinkedHashMap<Integer, Long> counters =
            new LinkedHashMap<>();
        private long seen = 0L;
        private long cancelledGroups = 0L;

        MisraGries(int k) {
            if (k < 2) {
                throw new IllegalArgumentException("k must be >= 2");
            }
            this.k = k;
        }

        void accept(int value) {
            seen = Math.addExact(seen, 1L);

            Long old = counters.get(value);
            if (old != null) {
                counters.put(value, old + 1L);
                return;
            }

            if (counters.size() < k - 1) {
                counters.put(value, 1L);
                return;
            }

            // There are k-1 distinct tracked keys, all != value.
            // Delete one occurrence of each plus incoming value.
            Iterator<Map.Entry<Integer, Long>> it =
                counters.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<Integer, Long> entry = it.next();
                long after = entry.getValue() - 1L;
                if (after == 0L) {
                    it.remove();
                } else {
                    entry.setValue(after);
                }
            }
            cancelledGroups = Math.addExact(cancelledGroups, 1L);
        }

        SortedMap<Integer, Long> snapshot() {
            return new TreeMap<>(counters);
        }

        long seen() {
            return seen;
        }

        long cancelledGroups() {
            return cancelledGroups;
        }

        int k() {
            return k;
        }
    }

    // Exact second pass only counts the at-most-(k-1) candidates.
    static SortedMap<Integer, Long> exactFrequent(
        int[] data, int k
    ) {
        Objects.requireNonNull(data, "data");
        MisraGries summary = new MisraGries(k);

        for (int value : data) {
            summary.accept(value);
        }

        Map<Integer, Long> counts = new HashMap<>();
        for (int key : summary.snapshot().keySet()) {
            counts.put(key, 0L);
        }

        for (int value : data) {
            Long old = counts.get(value);
            if (old != null) {
                counts.put(value, old + 1L);
            }
        }

        SortedMap<Integer, Long> result = new TreeMap<>();
        long floorThreshold = (long) data.length / k;
        for (Map.Entry<Integer, Long> entry : counts.entrySet()) {
            if (entry.getValue() > floorThreshold) {
                result.put(entry.getKey(), entry.getValue());
            }
        }
        return result;
    }

    // Oracle for tests: count EVERY distinct key, O(d) memory.
    static Map<Integer, Long> fullFrequency(int[] data) {
        Map<Integer, Long> frequency = new HashMap<>();
        for (int value : data) {
            frequency.merge(value, 1L, Long::sum);
        }
        return frequency;
    }

    static SortedMap<Integer, Long> oracleFrequent(
        int[] data, int k
    ) {
        SortedMap<Integer, Long> correct = new TreeMap<>();
        long floorThreshold = (long) data.length / k;

        for (Map.Entry<Integer, Long> entry :
                fullFrequency(data).entrySet()) {
            if (entry.getValue() > floorThreshold) {
                correct.put(entry.getKey(), entry.getValue());
            }
        }
        return correct;
    }

    static void require(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
    }

    // Checks algorithm result AND its mathematical invariants.
    static void checkOne(int[] data, int k) {
        MisraGries summary = new MisraGries(k);
        MajorityVote vote = new MajorityVote();

        for (int value : data) {
            summary.accept(value);
            vote.accept(value);
        }

        SortedMap<Integer, Long> tracked = summary.snapshot();
        Map<Integer, Long> actual = fullFrequency(data);

        require(summary.seen() == data.length,
            "wrong processed count");
        require(vote.seen() == data.length,
            "wrong majority processed count");
        require(tracked.size() <= k - 1,
            "too many Misra-Gries counters");

        long sumResidual = 0L;
        for (long count : tracked.values()) {
            require(count > 0L, "nonpositive counter");
            sumResidual += count;
        }

        require(
            sumResidual + (long) k * summary.cancelledGroups()
                == data.length,
            "n = residual + k * cancelledGroups failed"
        );

        // No false negatives above n/k and bounded error.
        for (Map.Entry<Integer, Long> entry : actual.entrySet()) {
            int key = entry.getKey();
            long trueCount = entry.getValue();
            long estimated = tracked.getOrDefault(key, 0L);

            require(0L <= estimated && estimated <= trueCount,
                "residual counter exceeds true frequency");
            require(trueCount - estimated
                    <= summary.cancelledGroups(),
                "Misra-Gries error bound violated");

            if (trueCount > (long) data.length / k) {
                require(tracked.containsKey(key),
                    "heavy hitter missing from candidate set");
            }
        }

        require(
            exactFrequent(data, k).equals(
                oracleFrequent(data, k)
            ),
            "verified heavy hitters differ from exact counts"
        );

        // Majority Vote candidate need not be a true majority.
        Long majorityCount = vote.candidate().isPresent()
            ? actual.getOrDefault(
                vote.candidate().getAsInt(), 0L
            )
            : 0L;

        OptionalInt expectedMajority = OptionalInt.empty();
        for (Map.Entry<Integer, Long> entry : actual.entrySet()) {
            if (entry.getValue() > (long) data.length / 2) {
                expectedMajority =
                    OptionalInt.of(entry.getKey());
                break;
            }
        }

        OptionalInt verifiedMajority = exactMajority(data);
        require(
            verifiedMajority.equals(expectedMajority),
            "Boyer-Moore majority verification failed"
        );
        if (expectedMajority.isPresent()) {
            require(vote.candidate().isPresent()
                    && vote.candidate().getAsInt()
                        == expectedMajority.getAsInt(),
                "majority not preserved as candidate");
        }
        if (vote.candidate().isPresent()) {
            require(majorityCount >= 1L,
                "candidate never appeared in input");
        }
    }

    static void exhaustiveTinyStreams() {
        long streams = 0L;
        long summaries = 0L;

        // Every sequence of length 0..6 over keys {0,1,2,3}.
        for (int n = 0; n <= 6; n++) {
            int possibilities = 1;
            for (int i = 0; i < n; i++) {
                possibilities *= 4;
            }

            for (int encoded = 0; encoded < possibilities;
                    encoded++) {
                int[] data = new int[n];
                int state = encoded;
                for (int i = 0; i < n; i++) {
                    data[i] = state % 4;
                    state /= 4;
                }

                for (int k = 2; k <= 5; k++) {
                    checkOne(data, k);
                    summaries++;
                }
                streams++;
            }
        }

        System.out.println(
            "Exhaustive small streams: PASS ("
            + streams + " streams, "
            + summaries + " k-parameter checks)"
        );
    }

    static void randomStreams() {
        Random random = new Random(489L);
        int cases = 1600;

        for (int test = 0; test < cases; test++) {
            int n = random.nextInt(80);
            int[] data = new int[n];

            for (int i = 0; i < n; i++) {
                data[i] = random.nextInt(12) - 6;
            }
            int k = 2 + random.nextInt(9);
            checkOne(data, k);
        }

        System.out.println(
            "Random stream invariants: PASS ("
            + cases + " cases)"
        );
    }

    public static void main(String[] args) {
        int[] majority = {2, 2, 1, 1, 1, 2, 2};
        MajorityVote vote = new MajorityVote();
        for (int value : majority) {
            vote.accept(value);
        }

        System.out.println(
            "Majority candidate: " + vote.candidate()
        );
        System.out.println(
            "Majority candidate balance: " + vote.balance()
        );
        System.out.println(
            "Verified majority: " + exactMajority(majority)
        );

        int[] noMajority = {1, 2, 3, 1, 2, 3};
        System.out.println(
            "No-majority stream: " + exactMajority(noMajority)
        );

        int[] heavy = {
            1, 1, 1, 1, 1, 1, 1,
            2, 2, 2, 2, 2, 2,
            3, 3, 3, 3,
            4, 5, 6
        };
        MisraGries top = new MisraGries(4);
        for (int value : heavy) {
            top.accept(value);
        }

        System.out.println(
            "k=4 stream length: " + heavy.length
        );
        System.out.println(
            "MG residual counters: " + top.snapshot()
        );
        System.out.println(
            "Cancelled groups: " + top.cancelledGroups()
        );
        System.out.println(
            "Verified >n/4: " + exactFrequent(heavy, 4)
        );

        int[] falsePositive = {
            9, 9, 9, 2, 3, 4, 5, 6, 7, 8, 9
        };
        MisraGries summary = new MisraGries(4);
        for (int value : falsePositive) {
            summary.accept(value);
        }
        System.out.println(
            "Candidates before verification: "
            + summary.snapshot()
        );
        System.out.println(
            "Candidates after verification: "
            + exactFrequent(falsePositive, 4)
        );

        int[] atThreshold = {
            1, 1, 1, 2, 2, 2, 3, 4, 5
        };
        System.out.println(
            "Exactly n/k does not qualify: "
            + exactFrequent(atThreshold, 3)
        );
        System.out.println(
            "Empty stream frequent keys: "
            + exactFrequent(new int[0], 3)
        );

        exhaustiveTinyStreams();
        randomStreams();
    }
}
~~~

Save the file as **StreamMajorityAndHeavyHittersDemo.java**, using JDK 17 or newer:

~~~bash
javac -encoding UTF-8 StreamMajorityAndHeavyHittersDemo.java
java StreamMajorityAndHeavyHittersDemo
~~~

**Exact expected stdout:**

~~~text
Majority candidate: OptionalInt[2]
Majority candidate balance: 1
Verified majority: OptionalInt[2]
No-majority stream: OptionalInt.empty
k=4 stream length: 20
MG residual counters: {1=4, 2=3, 3=1}
Cancelled groups: 3
Verified >n/4: {1=7, 2=6}
Candidates before verification: {8=1, 9=2}
Candidates after verification: {9=4}
Exactly n/k does not qualify: {}
Empty stream frequent keys: {}
Exhaustive small streams: PASS (5461 streams, 21844 k-parameter checks)
Random stream invariants: PASS (1600 cases)
~~~

### Meaning of Each Output Group

- **Majority:** key 2 appears 4 times out of 7 records, exceeding 1/2, even though final balance is only 1.
- **No-majority:** balanced sequence of multiple keys has no majority element. `OptionalInt.empty` represents "none," avoiding special sentinel numbers like -1 because **-1 can be a valid data key**.
- **Heavy k=4:** n=20, needs f>5. Key 1 has f=7, key 2 has f=6; key 3 has only f=4 so it is discarded after verification.
- **Candidate false positive:** table before verification contains both 8 (residual count 1) and 9 (residual count 2); true frequency of 8 is 1 out of 11, not exceeding 11/4. Second pass keeps only 9 (f=4).
- **Exactly threshold:** n=9, k=3, keys with f=3 do **not** exceed threshold 3, so output is empty.
- **Empty stream:** no keys appeared, even though the mathematical threshold is 0.
- **Exhaustive:** all sequences of length 0..6 over a four-value alphabet tested with k=2..5, totaling 5,461 streams and 21,844 parameter checks.
- **Random:** 1,600 streams from `Random(489L)`, length 0..79, keys in [-6,5], k from 2 to 10, cross-checked independently against full true frequencies.

## 21. Which Invariants Should Be Tested?

Streaming problems often lack a single obvious numeric answer, so tests should check both **definitions and invariants**.

### For Boyer–Moore

- If a key has f>n/2, that key **must become the final candidate**.
- After the verification pass, the result must **match the true frequency count result**.
- If no key holds a majority, the verified method must return "none" even if `candidate` is non-empty.
- `balance` is always nonnegative; when it hits 0, the current candidate may be cleared.

### For Misra–Gries

- The table never holds more than k−1 keys.
- All retained counters are **positive**.
- \(\boxed{n=\sum counter+kD}\).
- For every key x present in the input:
  \[
  \boxed{0\le f(x)-\hat f(x)\le D}.
  \]
- Every x with f>n/k must **appear in the candidate set**.
- The list after the verification pass must equal the exact set returned by full `HashMap` counting, in both keys and frequencies.

### Exhaustive vs. Random Testing

With n≤6 and a four-key alphabet, the number of possible streams is:

\[
\sum_{n=0}^{6}4^n
=\frac{4^7-1}{4-1}
=\frac{16384-1}{3}
=\boxed{5461}.
\]

Testing each stream with k=2,3,4,5 produces:

\[
5461\cdot4=\boxed{21844}
\]

Misra–Gries parameter cases. This is **exhaustive verification over the entire defined small space**, not just a few "random-looking" samples.

Random tests add varied stream lengths and negative/diverse keys to catch implementation bugs without enumerating large sequences. Yet **the general proof of correctness** still comes from pair/group cancellation and proved invariants.

### Why Not Compare MG Counters Against True Frequencies?

Requiring:

~~~text
counter[key] == fullFrequency[key]
~~~

for every candidate key would make **correct implementations fail tests**, because MG deliberately decrements counters.

What should be checked is:

~~~text
0 <= fullFrequency[key] - counter[key] <= cancelledGroups
~~~

and comparing the **verified result** against an exact oracle after the second pass.

## 22. Edge Cases and Common Mistakes

| Case | Boyer–Moore | Misra–Gries |
|---|---|---|
| n=0 | No candidate/majority | Empty table |
| n=1 | Sole element is majority | For k≥2, sole element >1/k |
| All elements identical | Correct candidate, balance=n | One counter n, D=0 |
| All elements distinct | May leave false candidate | May leave false candidates |
| Frequency exactly n/2 | Not a majority | Even k=2 does not satisfy >n/2 |
| Frequency exactly n/k | Cannot infer heaviness | Not guaranteed to stay in table |
| k=2 | Majority problem | Equivalent to one BM counter |
| k>n | k irrelevant | Every appearing key is heavy |
| Data with negative keys | Supported if `int` equality is right | Supported if `Map` allows them |
| Cannot replay | Candidate only, cannot always verify | Candidates and error bounds, not exact |
| Top-k requested | Does not solve directly | Does not replace exact top-k |
| Huge frequencies | Use `long` instead of `int` for counts | Use `long` for seen/counters/D |

### List of Mistakes to Avoid

1. **Confusing "picked a candidate" with "proved majority."**
2. **Using Boyer–Moore's `balance` as true frequency.**
3. **Forgetting the second pass when the problem does not guarantee a majority exists.**
4. **Using `>=n/2` instead of \(>n/2\)**, wrongly accepting an exact half.
5. **Using sentinel -1 to mean absent**, when -1 may be a valid key.
6. **Initializing `balance` to 1 before reading any element**, creating a phantom candidate.
7. **Decrementing `balance` when there is no candidate**, breaking `balance≥0`.
8. **Not clearing `candidate` when `balance` hits 0 while still treating the old candidate as valid**, causing API confusion.
9. **Confusing k-counter Misra–Gries with the standard (k−1)-counter form for threshold >n/k**.
10. **Inserting a new key before decrementing when MG is full**, exceeding k−1 counters or breaking group cancellation.
11. **Decrementing only one counter instead of all k−1 counters**, breaking the k-distinct-key cancellation invariant.
12. **Forgetting to discard the new record in the batch-decrement branch**, miscounting n and D.
13. **Not removing counters that reach 0**, leaving slots occupied by inactive candidates.
14. **Calling `Map.remove` directly inside a for-each loop instead of `Iterator.remove`**, risking `ConcurrentModificationException`.
15. **Thinking MG counters are true occurrence counts**, when they are only lower bounds.
16. **Filtering candidates by counter without distinguishing certification conditions**, risking dropping heavy hitters with small counters yet large f.
17. **Believing every MG candidate exceeds n/k**, accepting false positives.
18. **Assuming the k−1 candidates are the k−1 most popular keys**, wrong for top-k.
19. **Computing n as the number of distinct keys**, distorting the n/k threshold.
20. **Using integer division n/k while switching `>` to `>=`**, failing boundary equality cases.
21. **Not validating k≥2**, allowing invalid thresholds/capacities.
22. **Making k huge without budgeting O(k)**, even if the method is pass-efficient.
23. **Advertising the full-counter-scan version as O(n) independent of k**, when the simple bound is O(nk).
24. **Treating `HashMap` as "always O(1) worst-case,"** ignoring expected/implementation assumptions.
25. **Using keys whose `equals/hashCode` mutate over time**, breaking `Map` lookups.
26. **Using objects as keys without consistent equality**, splitting or merging frequencies wrongly.
27. **Claiming a single-read-only stream can be scanned twice without storage/replay**, violating data assumptions.
28. **Merging states from stream chunks by adding matching-key counters without a proved reduction step**, potentially exceeding k−1 counters and losing guarantees.
29. **Using plain Misra–Gries on sliding windows with expirations**, when the described algorithm only handles insertions and maintains no deletions.
30. **Omitting negative records / out-of-small-range IDs**, letting sentinel bugs escape tests.
31. **Using `int` for counts when total records may exceed 2³¹−1**, risking overflow.
32. **Forgetting \(\hat f(x)\le f(x)\)**; a counter exceeding true frequency indicates an implementation bug.
33. **Forgetting the upper bound \(f(x)\le\hat f(x)+D\)**, missing an important QA check.
34. **Treating equality between true frequency and residual counter as required**, failing a correct algorithm.
35. **Using MG for weighted event heavy hitters without revising the proof**, as the default decrement cancels unit weight per record.
36. **Changing `>n/k` to top-k or `≥t` without updating the algorithm/check condition**, causing semantic bugs.
37. **Not verifying whether the stream is finite and finished**, leaving no final n for exact thresholding.
38. **Treating MG integer counters as having "probabilistic error,"** when standard residual counter invariants are deterministic bounds.
39. **Checking only that counters do not exceed k−1**, insufficient to verify uniformity/error/coverage.
40. **Not testing enough cases with false-positive candidates**, letting missing verification go unnoticed.

## 23. Self-Practice Q&A

**Exercise 1.** What is the definition of a strict majority element?

*Answer:* A key M with \(f(M)>n/2\).

**Exercise 2.** Can two keys simultaneously hold a strict majority?

*Answer:* No, because their combined frequency would exceed n.

**Exercise 3.** How many candidates and counters does Boyer–Moore store?

*Answer:* **One candidate and one balance count**, O(1) memory.

**Exercise 4.** Why can Boyer–Moore still return a false candidate?

*Answer:* Pair cancellation guarantees only that a true majority **survives**, not that any arbitrary remainder is a true majority.

**Exercise 5.** When can Boyer–Moore's verification pass be skipped?

*Answer:* When the problem **guarantees** a strict majority exists and only asks for that key.

**Exercise 6.** For [2,2,1,1,1,2,2], what is the majority answer?

*Answer:* **2**, frequency 4 out of n=7.

**Exercise 7.** What is the final balance on that sequence?

*Answer:* **1**, distinct from true frequency 4.

**Exercise 8.** With n=9, k=3, is a key appearing 3 times a heavy hitter?

*Answer:* No, because **3 is not greater than 9/3**.

**Exercise 9.** At most how many keys can have f>n/k?

*Answer:* **k−1 keys**, by total-frequency conservation.

**Exercise 10.** How many counters does Misra–Gries use?

*Answer:* At most **k−1 positive counters**.

**Exercise 11.** When the MG table is full and a new key arrives, what does it do?

*Answer:* Decrements all k−1 counters by one, removes zeroed counters, and drops the new record.

**Exercise 12.** How many distinct keys are cancelled in one batch decrement?

*Answer:* **k keys**: the new key plus the k−1 tracked keys.

**Exercise 13.** Given n elements, D group cancellations, and R total final counters, what is the exact equation?

*Answer:* \(\boxed{n=R+kD}\).

**Exercise 14.** What bounds D?

*Answer:* \(D\le\lfloor n/k\rfloor\).

**Exercise 15.** What is the error bound on an MG counter?

*Answer:* \(0\le f(x)-\hat f(x)\le D\).

**Exercise 16.** Why cannot a true heavy hitter be completely eliminated?

*Answer:* Each cancelled group has at most one record of it; f>n/k≥D, so at least one record remains.

**Exercise 17.** Can a key absent from the MG table have f>n/k?

*Answer:* **No**, by the no-false-negatives guarantee.

**Exercise 18.** Is a key remaining in the MG table guaranteed to have f>n/k?

*Answer:* **No**; it may be a false-positive candidate.

**Exercise 19.** If a key's MG counter already exceeds n/k, what can be concluded?

*Answer:* That key is definitely a heavy hitter, since f≥counter.

**Exercise 20.** With n=20, k=4 and frequencies [7,6,4,1,1,1], which keys qualify?

*Answer:* The keys with frequencies **7 and 6**, since the threshold is >5.

**Exercise 21.** What counters are in the final MG table for the n=20 example?

*Answer:* **{1=4,2=3,3=1}**, with D=3.

**Exercise 22.** Why must MG counters not be reported as exact frequencies?

*Answer:* Batch decrements cancelled real occurrences; counters are only **lower bounds**.

**Exercise 23.** What is Boyer–Moore's complexity?

*Answer:* O(n) time, O(1) auxiliary memory.

**Exercise 24.** What is the complexity of the Misra–Gries version scanning all counters on decrement?

*Answer:* O(nk) worst-case time, O(k) auxiliary memory.

**Exercise 25.** When the source can be re-read, how do you obtain exact heavy hitters?

*Answer:* Run a second pass counting frequencies of the at most k−1 candidates, keeping only keys with f>n/k.

**Exercise 26.** Does Misra–Gries directly solve exact top-k?

*Answer:* No; **threshold >n/k** and **rank-based top-k** are two different requirements.

**Exercise 27.** With k=2, which algorithm does Misra–Gries relate to?

*Answer:* The same pair-cancellation mechanism as **Boyer–Moore**.

**Exercise 28.** When a stream cannot be replayed, can you guarantee exact candidate frequencies using only residual counters?

*Answer:* No; you must have an additional counting source or accept error bounds.

**Exercise 29.** With negative key -1, how should "no majority" be represented?

*Answer:* Use an optional result type like `OptionalInt.empty()`, never -1 as a sentinel.

**Exercise 30.** Why verify not just the answer list but also the invariant n=R+kD?

*Answer:* The invariant catches bugs in group deletion or lost records that some sample outputs might not reveal.

**Exercise 31.** Why when k>n does every appearing key satisfy f>n/k?

*Answer:* Because n/k<1, while an appearing key has frequency at least 1.

**Exercise 32.** If a sliding window must be handled, can MG's `accept` method be reused unchanged to evict expired data?

*Answer:* No; `accept` supports only **insertions**, with no matching deletion proved for sliding windows.

**Exercise 33.** If candidates are weighted by transaction value, what must be noted?

*Answer:* **Weighted** frequency must be defined and a suitable variant/algorithm used, not unit-weight record cancellation proofs.

**Exercise 34.** Should an API returning only candidates without a "verified" pass call its output exact?

*Answer:* No. API names and docs must distinguish **candidate**, **lower-bound residual**, and **verified frequent items**.

**Summary:** Boyer–Moore and Misra–Gries are two **small-memory stream summary** techniques based on cancelling groups of distinct elements. Boyer–Moore keeps **one candidate and a balance**, ensuring a true majority \(f>n/2\) is never missed, in O(n) time / O(1) memory. Misra–Gries keeps **at most k−1 counters**, ensuring all keys with \(f>n/k\) appear in the candidate set, using O(k) memory and O(nk) worst-case time in the simple update version. With D batch decrements, \(n=\sum counter+kD\) and \(\hat f(x)\le f(x)\le\hat f(x)+D\): counters are **lower bounds**, not exact frequencies. If the source can be re-scanned, a second pass counting candidates and filtering by the strict threshold yields **exact** results. When streams cannot be replayed, limitations must be stated and only appropriate **candidates/error bounds** reported. Java 17 illustrates the online algorithms, verification pass, false-positive handling, edge cases, and an exhaustive oracle checking thousands of small sequences to make correctness transparent.
