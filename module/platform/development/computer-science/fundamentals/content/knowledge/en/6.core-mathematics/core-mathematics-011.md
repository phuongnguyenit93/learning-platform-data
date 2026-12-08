# Modular Arithmetic and Applications in Circular Indexing, Hashing, and Divisibility Checks

An eight-slot buffer needs to wrap back to slot 0 after writing to slot 7. An 11-bucket hash table needs to map key hashes to bucket indices. A program receiving a number string thousands of digits long needs to check divisibility by 7 without fitting the whole number into a 64-bit integer. All three problems can use **modulo**, the remainder operation.

Within the *Core Mathematics* chapter of computer science foundations, modular arithmetic bridges Euclidean division, logical reasoning, and the design of algorithms, data structures, storage systems, and data transmission. To use it properly, we must understand not only formulas, but also **remainder conventions for negative numbers**, **what information is discarded when many integers share a remainder**, and **conditions under which congruence transformations stay valid**.

## 1. Defining Modulo via Euclidean Division

For any integer `a` and positive integer `m`, there exist unique integers `q` and `r` such that:

\[
a=qm+r,\qquad 0\le r<m.
\]

The number `r` is the **Euclidean remainder** of `a` divided by `m`, written `a\bmod m`. The number `m` is called the **modulus**.

Example:

\[
23=4\cdot5+3\quad\Longrightarrow\quad23\bmod5=3.
\]

The integer 23 lies in the same remainder class modulo 5 as 3, 8, 13, or 18.

### Remainder When the Dividend Is Negative

Because the Euclidean remainder must lie in `[0,m)` when `m>0`:

\[
-7=(-2)\cdot5+3
\quad\Longrightarrow\quad(-7)\bmod5=3.
\]

If we instead used quotient `-1` by truncating `-7/5=-1.4` toward 0, we would get remainder `-2`. That is a **different remainder convention**, not the Euclidean remainder used here.

| `a` | `m` | Decomposition `qm+r` | `a\bmod m` |
| ---: | ---: | --- | ---: |
| 23 | 5 | `23=4\cdot5+3` | 3 |
| 25 | 5 | `25=5\cdot5+0` | 0 |
| 4 | 7 | `4=0\cdot7+4` | 4 |
| −7 | 5 | `-7=(-2)\cdot5+3` | 3 |
| −1 | 8 | `-1=(-1)\cdot8+7` | 7 |
| 202 | 1 | `202=202\cdot1+0` | 0 |

**Scope limit:** modulo in this lesson is defined for `m>0`. Division by 0 is undefined; languages may have varying conventions for negative moduli, so negative moduli are not used in these examples.

### Does the `%` Operator Match Mathematical Modulo?

In Python, for positive `m`, `a % m` returns the Euclidean remainder:

```python
print(23 % 5)    # 3
print(-7 % 5)    # 3
print(-1 % 8)    # 7
```

In Java, JavaScript, C, and modern C++, integer `%` uses division **truncated toward 0**, so `-7 % 5` gives `-2`. This matters especially when hash codes or index steps can be negative.

To normalize a remainder in a language with negative remainders, for `m>0` do:

```text
r = a % m
if r < 0:
    r = r + m
// Now 0 <= r < m
```

The expression `((a % m) + m) % m` is also common, though in fixed-width integer types the intermediate addition can **overflow** if `m` is near the type's maximum. Java provides `Math.floorMod(a, m)` for supported integer types. Check the actual semantics of your language and integer type before implementing.

## 2. Congruence: Many Integers Belonging to the Same Class

We say `a` and `b` are **congruent modulo `m`** if their difference is divisible by `m`:

\[
\boxed{a\equiv b\pmod m
\iff m\mid(a-b)}.
\]

Equivalently, they leave the same remainder upon division by `m`.

Examples:

\[
17\equiv2\pmod5,\qquad
-3\equiv2\pmod5,\qquad
102\equiv2\pmod5.
\]

Modulo 5, there are only five residue classes, represented by `0,1,2,3,4`. Each class holds **infinitely many integers**. Congruence is reflexive, symmetric, and transitive, making it an **equivalence relation**.

This explains why modulo is useful for mapping infinitely many inputs into finitely many slots. It also shows that **the remainder alone cannot recover the original value**: knowing `a\bmod5=2` cannot distinguish 2, 7, 12, 17, or −3.

### Operations That Preserve Congruence

If `a\equiv b\pmod m` and `c\equiv d\pmod m`, then:

\[
\begin{aligned}
a+c&\equiv b+d\pmod m,\\
a-c&\equiv b-d\pmod m,\\
ac&\equiv bd\pmod m.
\end{aligned}
\]

For integers `k\ge0`, we also have `a^k\equiv b^k\pmod m`. Therefore:

\[
(a+b)\bmod m
=((a\bmod m)+(b\bmod m))\bmod m,
\]

\[
(ab)\bmod m
=((a\bmod m)(b\bmod m))\bmod m.
\]

For example, `12345\bmod7=4` and `98765\bmod7=2`, so:

\[
(12345+98765)\bmod7=(4+2)\bmod7=6.
\]

When processing huge numbers, we can **keep intermediate remainders** instead of storing the entire number.

### You Cannot Divide Both Sides Arbitrarily

Consider:

\[
2x\equiv2\pmod6.
\]

Both `x=1` and `x=4` are solutions because `2\cdot1=2` and `2\cdot4=8\equiv2\pmod6`. Dividing both sides by 2 and concluding `x\equiv1\pmod6` loses the solution `x=4`.

Canceling a factor `c` in `ca\equiv cb\pmod m` preserves the modulus `m` only when `\gcd(c,m)=1`. Then `c` has a **multiplicative inverse modulo `m`**.

For example, `3\cdot5=15\equiv1\pmod7`, so the inverse of 3 modulo 7 is 5. We solve:

\[
3x\equiv6\pmod7
\Longrightarrow
x\equiv5\cdot6\equiv2\pmod7.
\]

## 3. Clocks and Cycles: Intuition for Wrap-Around

With a ring of `N>0` positions numbered `0` through `N-1`, after stepping `k` units from position `i`:

\[
\boxed{j=(i+k)\bmod N}.
\]

On a 12-position clock numbered `0,\ldots,11`, starting at 10 and advancing 5 hours reaches `(10+5)\bmod12=3`.

If a clock face displays **1 through 12**, the formula adjusts to:

\[
h_{\text{new}}=1+((h-1+k)\bmod12).
\]

For example, advancing 1 hour from 12 gives `1+((12-1+1)\bmod12)=1`.

For days of the week, taking `0` as Monday and `6` as Sunday, `k` days later gives index `(day+k)\bmod7`. This models **cyclic step counting**; real calendar calculations must also account for time zones, calendars, and days that do not last exactly 24 local hours.

| Position `i` on a 5-slot ring | Step `k` | Result `(i+k)\bmod5` |
| ---: | ---: | ---: |
| 0 | 1 | 1 |
| 3 | 1 | 4 |
| 4 | 1 | 0 |
| 0 | −1 | 4 |
| 2 | 12 | 4 |

Absolute sequence numbers 7, 15, and 23 all map to slot 7 when `N=8`. Thus modulo **keeps the position on the ring while discarding the lap count**. This matters when designing ring buffers and handling wrapping packet sequence numbers.

## 4. Circular Indexing in Arrays and Buffers

For an array `A` of `N>0` elements, valid indices are `0,\ldots,N-1`. To advance to the next slot and wrap back to the start:

\[
i_{\text{next}}=(i+1)\bmod N.
\]

Stepping backward one slot: `(i-1)\bmod N`. From index 0 on a 5-element array, the **Euclidean remainder** is 4; in a language returning `-1 % 5 = -1`, normalization is required before indexing.

### Ring Queue

A FIFO (first-in, first-out) queue can be implemented over a fixed-capacity array `data` of size `N`, tracking:

- `head`: index of the front element;
- `size`: count of currently stored elements, from 0 to `N`;
- `tail=(head+size)\bmod N`: slot where the next element will be written if space remains.

Invariants:

\[
N>0,\quad 0\le head<N,\quad0\le size\le N.
\]

On push, write at `tail` and increment `size`. On pop, read at `head`, advance `head` modulo `N`, and decrement `size`. No shifting of remaining elements toward the front is needed.

### Python Implementation

```python
class RingQueue:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.data = [None] * capacity
        self.head = 0
        self.size = 0

    def push(self, value):
        if self.size == len(self.data):
            raise OverflowError("Queue is full")
        tail = (self.head + self.size) % len(self.data)
        self.data[tail] = value
        self.size += 1

    def pop(self):
        if self.size == 0:
            raise IndexError("Queue is empty")
        value = self.data[self.head]
        self.data[self.head] = None
        self.head = (self.head + 1) % len(self.data)
        self.size -= 1
        return value


q = RingQueue(3)
q.push("A")
q.push("B")
q.push("C")
print(q.pop())                    # A
q.push("D")                       # D reuses the freed slot
print(q.pop(), q.pop(), q.pop())  # B C D
```

The `data` array has `N` slots, using `O(N)` memory. `push` and `pop` take `O(1)` time under random-access array indexing and fixed-width integer arithmetic.

### Why Do We Need `size` or a Full Flag?

If only `head` and `tail` are stored with simple wrap-around, **empty** and **full** can both have `head=tail`. Initially `head=tail=0` when empty; after `N` pushes, the next write index wraps back to 0. One cannot distinguish empty from full using only those two indices without an extra convention.

Common designs include tracking `size` as above, storing a `full` flag, keeping monotonic absolute counters, or sacrificing one empty slot to separate the two states. Each trades off usable capacity and synchronization complexity.

**Full-buffer policy** must be stated explicitly: the queue above **raises an error**, whereas a log buffer keeping "only the latest `N` entries" may **overwrite the oldest entry**. Modulo computes the exact same slot index in both cases; it does not dictate the business policy.

```mermaid
flowchart TD
    A["Given head, size, capacity"] --> B{"size < capacity?"}
    B -- "Yes" --> C["tail = (head + size) mod capacity"]
    C --> D["Write data[tail], increment size"]
    B -- "No" --> E["Report full or apply overwrite policy"]
    D --> F["Data stays in FIFO order"]
```

### Ring Buffers in Real Systems

- **Audio/video:** sample streams arrive continuously and buffer temporarily for playback or processing consumers.
- **Event logs:** keep a bounded tail of recent records for incident debugging.
- **Networking:** buffer incoming and outbound packets within finite capacity.
- **Schedulers:** cycle through task slots via modular indexing.

Modulo only manages storage indices; it **does not handle concurrent access by itself**. Across multiple threads, updating `size` and `head` may require locks, atomic operations, or synchronization protocols. OS scheduling delays on one thread can also fill the buffer, requiring blocking, dropping, or backpressure policies.

## 5. Hashing: Mapping Keys into Finite Buckets

A **hash function** maps a key `k` to a hash code `h(k)`. For a table with `m>0` buckets, a common bucket-index formula is:

\[
\boxed{\operatorname{bucket}(k)=h(k)\bmod m}.
\]

If `h(k)` can be a negative integer, normalize the remainder to fit the `0` through `m-1` index contract.

### Example: Integer Keys and Five Buckets

For illustration, take `h(k)=k` and `m=5`:

| Key | `h(k)\bmod5` | Bucket |
| ---: | ---: | ---: |
| 12 | 2 | 2 |
| 17 | 2 | 2 |
| 23 | 3 | 3 |
| 31 | 1 | 1 |
| 42 | 2 | 2 |

Keys `12`, `17`, and `42` all map to remainder 2. This is a **hash collision**. Keys do not become equal merely because they hash to the same bucket.

By the **pigeonhole principle**, more than `m` distinct keys guarantee at least two keys share one of the `m` buckets. Even before exceeding `m` keys, collisions can **still** occur due to the hash function or skewed key distributions.

### Two Collision-Resolution Approaches

**Separate chaining.** Each bucket holds multiple entries via a list or another structure. On lookup, pick the bucket by modulo and compare the **actual key** against entries in that bucket.

**Open addressing.** Each bucket holds at most one entry. When a bucket is occupied, probe alternative slots by rule. For example, **linear probing**:

\[
\operatorname{probe}(k,j)=(h(k)+j)\bmod m,\qquad j=0,1,\ldots,m-1.
\]

With `h(k)=12,m=5`, the probe sequence is `2,3,4,0,1`. When no free slot remains, open addressing must handle a full table, typically by resizing and rehashing keys.

Hash-table insertion/lookup can run in `O(1)` **average or expected** time when the hash distributes well and load factor is controlled. Worst-case operations can cost `O(n)` under severe collisions or long probe chains.

### Load Factor and Choosing Bucket Count

The load factor is usually written:

\[
\alpha=\frac{n}{m},
\]

where `n` is entry count and `m` is bucket count. As `n` rises with fixed `m`, collision-handling cost increases. Hash-table libraries resize the bucket array and **rehash** keys.

There is no universal rule that "bucket count must always be prime". Prime moduli help certain hash functions and probing schemes; power-of-two sizes can also work well when hash bits are properly mixed. Practical uniformity depends on keys, hash function, bucket-selection rule, and workload.

**Distinction:** lookup hash tables are not cryptographic security mechanisms. `h(k)\bmod m` does not guarantee uniqueness, hide keys, provide digital signatures, or replace cryptographic hash functions.

## 6. Partitioning Data into Shards

In storage or event-streaming systems, data can be routed into `p` partitions via:

\[
\operatorname{partition}(k)=h(k)\bmod p.
\]

Example `h(k)=25`:

\[
25\bmod4=1,\qquad25\bmod5=0.
\]

When partition count changes from 4 to 5, this key moves from partition 1 to partition 0. **Many other keys will move partitions too**, forcing data rebalancing or migration.

Systems that add or remove nodes dynamically often route via logical partitions, lookup tables, or **consistent hashing** instead of taking modulo directly over physical node counts. Modulo is a handy mathematical primitive, yet by itself it does not solve load balance, consistency, packet ordering, or duplicate processing.

In an event stream, requests sharing the same key generally land in the same partition if hash function and partition count stay fixed. This aids per-key processing, though ordering guarantees still depend on the protocol and streaming platform.

## 7. Divisibility Checks via Zero Remainder

An integer `a` is **divisible by** a positive integer `d` if there exists an integer `q` such that `a=qd`. By the definition of Euclidean division:

\[
\boxed{d\mid a\iff a\bmod d=0}.
\]

Examples:

- `42\bmod7=0`: 42 is divisible by 7;
- `43\bmod7=1`: 43 is not divisible by 7;
- `(-42)\bmod7=0`: −42 is still divisible by 7.

We commonly write `a % d == 0` to test parity, trigger an action every `d` iterations, or filter factors when testing primality.

```python
def divisible(a: int, d: int) -> bool:
    if d <= 0:
        raise ValueError("d must be a positive integer")
    return a % d == 0


print(divisible(42, 7))   # True
print(divisible(-42, 7))  # True
print(divisible(43, 7))   # False
```

Note that `a\bmod d=0` expresses **divisibility**. It holds for negative `a` regardless of how a language defines negative remainders, provided division is defined and `d\ne0`.

## 8. Explaining Base-10 Divisibility Rules

For a non-negative integer with decimal digits `d_t\cdots d_1d_0` from right to left:

\[
N=d_0+10d_1+10^2d_2+\cdots+10^td_t.
\]

Modulo `m`, we can replace `10,10^2,\ldots` by their respective remainders. This is the mathematical reason behind classic **divisibility tests**.

### Divisibility by 2 and 5

Because `10\equiv0\pmod2` and `10\equiv0\pmod5`, every term with `10^i` for `i\ge1` is divisible by 2 or 5. Only the **last digit** affects the remainder:

- Divisible by 2 when the last digit is in `0,2,4,6,8`.
- Divisible by 5 when the last digit is `0` or `5`.

### Divisibility by 3 and 9

Because `10\equiv1\pmod3` and `10\equiv1\pmod9`, `10^i\equiv1` for both moduli:

\[
N\equiv d_0+d_1+\cdots+d_t\pmod3
\]

and similarly modulo 9. Therefore, **a number is divisible by 3 or 9 iff the sum of its digits is divisible by 3 or 9**.

For example, `5724` has digit sum `5+7+2+4=18`. Since 18 is divisible by 3 and 9, 5724 is divisible by both 3 and 9.

### Divisibility by 4 and 8

Because `100\equiv0\pmod4`, only the **last two digits** determine divisibility by 4.

Similarly, `1000\equiv0\pmod8`, so only the **last three digits** matter for divisibility by 8.

For example, `5724` ends in `24`, divisible by 4. Its last three digits are `724`; since `724=8\cdot90+4`, it is not divisible by 8.

### Divisibility by 11

Because `10\equiv-1\pmod{11}`, powers of 10 alternate `1,-1,1,-1,\ldots`. Hence:

\[
N\equiv d_0-d_1+d_2-d_3+\cdots\pmod{11}.
\]

For example, `121` has alternating sum `1-2+1=0`, so it is divisible by 11.

| Divisor | Decimal digit test | Modular basis |
| ---: | --- | --- |
| 2 | Last digit is even | `10\equiv0\pmod2` |
| 3 | Sum of digits divisible by 3 | `10\equiv1\pmod3` |
| 4 | Last two digits divisible by 4 | `100\equiv0\pmod4` |
| 5 | Last digit is 0 or 5 | `10\equiv0\pmod5` |
| 8 | Last three digits divisible by 8 | `1000\equiv0\pmod8` |
| 9 | Sum of digits divisible by 9 | `10\equiv1\pmod9` |
| 11 | Alternating sum of digits divisible by 11 | `10\equiv-1\pmod{11}` |

These rules depend on **base 10**. In binary or another base, inspect powers of the **new base** under the target modulus.

## 9. Checking Very Long Numbers by Updating the Remainder

Suppose a non-negative integer has 100,000 decimal digits. You do not need to convert the entire string into a 64-bit integer (which wouldn't fit) just to test divisibility by `d`.

If the prefix read so far has remainder `r` modulo `d`, appending digit `c` on the right turns prefix value `P` into `10P+c`. Since `P\equiv r\pmod d`:

\[
10P+c\equiv10r+c\pmod d.
\]

Thus we simply update:

\[
\boxed{r_{\text{new}}=(10r+c)\bmod d}.
\]

### Example: Reading Digits of 5724 Modulo 9

| New digit | Prefix read | Remainder update | Remainder |
| ---: | --- | --- | ---: |
| 5 | 5 | `(10\cdot0+5)\bmod9` | 5 |
| 7 | 57 | `(10\cdot5+7)\bmod9` | 3 |
| 2 | 572 | `(10\cdot3+2)\bmod9` | 5 |
| 4 | 5724 | `(10\cdot5+4)\bmod9` | 0 |

Ending at 0 confirms 5724 is divisible by 9, without storing the full integer 5724 if the input arrives as a string.

### Python Implementation

```python
def divisible_decimal(number: str, divisor: int) -> bool:
    """number contains digits 0-9, unsigned; divisor must be positive."""
    if divisor <= 0:
        raise ValueError("divisor must be positive")
    if not number or any(ch not in "0123456789" for ch in number):
        raise ValueError("number must be a non-empty string of digits")

    r = 0
    for ch in number:
        digit = ord(ch) - ord("0")
        r = (10 * r + digit) % divisor
    return r == 0


print(divisible_decimal("5724", 9))       # True
print(divisible_decimal("5724", 8))       # False
print(divisible_decimal("000121", 11))    # True
```

The function accepts leading zeros and rejects minus signs, whitespace, plus signs, or separators; extending supported formats belongs to the **input-handling contract**.

### Invariant Proof

Let `P_k` be the value of the first `k` digits, with `P_0=0`. The invariant after `k` digits is:

\[
0\le r_k<d,\qquad r_k\equiv P_k\pmod d.
\]

Initially `r_0=0`, so the invariant holds. Appending digit `c` gives `P_{k+1}=10P_k+c`; updating `r_{k+1}=(10r_k+c)\bmod d` preserves congruence and keeps the remainder in `[0,d)`. After all digits, `r=0` **if and only if** the whole number is divisible by `d`.

For `L` digits and fixed `d` fitting in a machine word, this takes `O(L)` updates and `O(1)` auxiliary state variables. In fixed-width integer types, `10r+c` can overflow if `d` is huge; choose a wider type or overflow-safe modular arithmetic. Python uses arbitrary-precision integers, though for huge `d` operation time also scales with the bit length of `d`.

## 10. Check Digits and Error-Detection Limits

Modulo is also used in **check digits**. A simple example: transmit digits `d_1,\ldots,d_k` along with a digit `c\in\{0,\ldots,9\}` such that:

\[
(d_1+\cdots+d_k+c)\bmod10=0.
\]

For `5724`, the digit sum is 18, so `c=2` brings the sum to 20. The receiver adds all digits of `57242`, checks remainder 0, and accepts per the rule.

Yet swapping two adjacent digits leaves the sum unchanged. For example, `75242` still sums to 20, so this rule **fails to detect** that transposition. It can also miss multiple errors that cancel out.

Real standards use **positional weights**, polynomial arithmetic modulo, or CRC to detect targeted error classes. A simple checksum does not catch every corruption and **is not tamper-proof authentication**. Distinguish accidental error detection from security integrity.

## 11. Connection to Euclid's Algorithm and Greatest Common Divisor

Division with remainder underlies Euclid's algorithm for the **greatest common divisor (GCD)**:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

for `a,b>0` in this form. Example:

\[
\begin{aligned}
48&=2\cdot18+12,\\
18&=1\cdot12+6,\\
12&=2\cdot6+0.
\end{aligned}
\]

The last non-zero remainder is 6, so `\gcd(48,18)=6`.

```python
def gcd_euclid(a: int, b: int) -> int:
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a


print(gcd_euclid(48, 18))   # 6
print(gcd_euclid(-48, 18))  # 6
```

GCD explains when **modular inverses** exist: an integer `c` has a multiplicative inverse modulo `m>1` if and only if `\gcd(c,m)=1`. This underpins modular congruences and cryptographic algorithms beyond the three core applications in this lesson.

## 12. Common Mistakes When Using Modulo

| Common mistake | Why is it wrong? | How to check |
| --- | --- | --- |
| Taking `a % m` with `m=0` | Division by 0 is undefined | Validate `m>0` before computing |
| Using `-1 % 8` directly as an index in negative-remainder languages | Can yield −1 instead of 7 | Normalize to Euclidean remainder |
| Confusing ring index with absolute event sequence number | Multiple laps reuse the same slot | Store generation, absolute counter, or timestamp |
| Using only `head=tail` to detect empty | Full and empty can share the same index | Track `size`, a flag, or leave one sentinel slot |
| Assuming `hash % m` is unique | Hash collisions are unavoidable | Store true keys and resolve collisions |
| Changing bucket count without redistributing keys | Modulo outcomes shift | Rehash/migrate when bucket count changes |
| Dividing both sides of an arbitrary congruence | Coefficient may lack an inverse | Check `\gcd(c,m)=1` before canceling |
| Treating digit-sum checks as secure signatures | Many edits produce the same remainder | Use proper checksums or cryptographic authentication |
| Ignoring overflow in `10r+c` | Intermediate value can exceed integer width | Use wider types or safe modular arithmetic |
| Equating remainder equivalence with data identity | Customer IDs sharing a remainder are not the same customer | Distinguish bucket mapping from true identity |

### Self-Check Identities

For `a,k\in\mathbb{Z}` and `m>0`:

\[
0\le a\bmod m<m,
\]

\[
(a+km)\bmod m=a\bmod m,
\]

\[
((a\bmod m)+b)\bmod m=(a+b)\bmod m.
\]

These properties can drive **property-based tests**. Still, keeping every index in `[0,m)` does not prove a ring queue preserves FIFO order or a hash table retrieves the right key: structural and business invariants must be tested separately.

## 13. Practice Exercises

Try solving each yourself, stating positive moduli and numbering conventions before checking hints.

**Exercise 1 — Negative Remainder.** Compute `(-14)\bmod5` by writing `a=qm+r` with `0\le r<5`.

**Exercise 2 — Congruence.** Verify `134\equiv8\pmod7` using divisibility of the difference.

**Exercise 3 — Circular Indexing.** A buffer has 8 slots numbered 0–7. Starting at slot 6, advance 19 positions then step back 5 positions. What is the final index?

**Exercise 4 — Ring Queue.** A queue has `capacity=4`, initially `head=0,size=0`. Execute `push(A),push(B),push(C),pop(),push(D),push(E)`. Find `head,size`, the index where `E` is written, and the FIFO element order.

**Exercise 5 — Hash Collisions.** With `h(k)=k` and `m=7`, find buckets for 15, 22, 29, 30. Which keys collide?

**Exercise 6 — Divisibility.** Check whether 5724 is divisible by 2, 3, 4, 5, 8, 9, and 11. Explain via digit rules.

**Exercise 7 — Factor Cancellation.** Solve `2x\equiv2\pmod6` over `x\in\{0,1,2,3,4,5\}`; explain why you cannot divide both sides by 2 naively.

**Exercise 8 — Long Number String.** Is `"123456789123456789"` divisible by 9? When appending digit `c`, write the remainder update formula without constructing the full integer.

**Exercise 9 — Check Digit.** Using `(\sum d_i+c)\bmod10=0`, find `c` for `8642`. Does swapping 8 and 6 get detected?

**Exercise 10 — Changing Partition Count.** Compute `25\bmod4` and `25\bmod5`. What is the consequence for key placement in a partitioned system?

### Answers and Reasoning

**Exercise 1.** `-14=(-3)\cdot5+1`, so the Euclidean remainder is **1**.

**Exercise 2.** `134-8=126=18\cdot7`, so the statement is **true**.

**Exercise 3.** `(6+19)\bmod8=1`, then `(1-5)\bmod8=(-4)\bmod8=4`. Final index is **4**.

**Exercise 4.** After A, B, C: slots 0, 1, 2 hold data. `pop()` removes A so `head=1,size=2`. D writes to slot 3; E writes to `(1+3)\bmod4=0`. Result `head=1,size=4`, FIFO order **B,C,D,E**.

**Exercise 5.** Buckets are **1,1,1,2** respectively; keys 15, 22, 29 collide in bucket 1.

**Exercise 6.** 5724 is divisible by **2, 3, 4, 9**. It is not divisible by 5 (last digit 4), 8 (724 mod 8 = 4), or 11 (alternating sum `4-2+7-5=4`).

**Exercise 7.** `x=1` and `x=4` are both solutions modulo 6. Because `\gcd(2,6)=2`, 2 has no inverse modulo 6; canceling 2 while keeping modulus 6 is invalid.

**Exercise 8.** Each `123456789` block sums to 45, so the whole string sums to 90 and **is divisible by 9**. After digit `c`, update `r\leftarrow(10r+c)\bmod9`.

**Exercise 9.** Digit sum `8+6+4+2=20`, so `c=0`. Swapping 8 and 6 leaves the sum unchanged, so this scheme **fails to detect** the swap.

**Exercise 10.** `25\bmod4=1` while `25\bmod5=0`. Changing the modulus can relocate keys across partitions, so systems need migration or routing strategies.

## 14. Self-Check Before Putting Modulo into Software

1. **What is the cycle length or bucket count?** Is the modulus guaranteed positive?
2. **Can negative numbers occur?** Which remainder convention does the language's `%` operator use?
3. **Is indexing 0-based or 1-based?** Do indices need shifting before/after modulo?
4. **Which information is kept?** Only ring position, or also lap count, timestamp, and absolute order?
5. **Can multiple values share a remainder?** For hashing, where is collision resolution implemented?
6. **Can ring size or partition count change?** How will existing data and keys be re-routed?
7. **Is divisibility sufficient, or is the full value needed?** If only remainders matter, can it stream digit by digit or chunk by chunk?
8. **Are there concurrent accesses or fixed-width integer bounds?** Modulo does not solve concurrency or integer overflow on its own.
9. **Have edge cases been tested?** Modulus 1, modulus 0, negatives, full/empty buffers, colliding keys, very large numbers.

**Modular arithmetic** groups integers into residue classes sharing the same remainder. From that idea, an array index wraps to the start, a hash function maps keys to buckets, a partitioner routes records, and a divisibility checker streams arbitrarily long number strings. Using it safely means knowing **what the remainder represents**, **what information has been discarded**, and **what extra guarantees** the data structure or system must enforce on its own.
