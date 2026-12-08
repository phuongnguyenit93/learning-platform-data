# Integer Overflow, Infinity Sentinels, and Modular Arithmetic

**Integer overflow**, **infinity sentinels**, and **modular arithmetic** are three silent sources of bugs that frequently break algorithms even when the idea and time complexity are right. One addition in Dijkstra can turn an unreachable distance into a negative number; a product of two `int`s can overflow before being assigned to a `long`; or `(a*b)%m` can overflow `long` before `%` executes. Such bugs are hard to catch if tests only use small numbers and connected graphs.

This lesson belongs to **Implementation and Testing**, guiding you to design **value-domain contracts** and verify them in Java 17 or higher. We examine the difference between mathematical integers and machine integers, `int`/`long` limits, `Math.addExact`/`multiplyExact`/`toIntExact`, when to use `BigInteger` for large exact results, choosing `INF` in graphs/DP, remainder vs. negative numbers, modulo normalization, overflow-free modular addition/multiplication/exponentiation, and existence conditions for modular inverses.

The standalone Java 17+ program **`IntegerInfinityModuloDemo.java`** at the end tests those hazards in practice, including a checked-`INF` Dijkstra and large modular operations near `Long.MAX_VALUE`. Randomized tests compare against **`BigInteger`** and **exact-integer Bellman–Ford** to avoid reusing the same algorithm as its own oracle.

## 1. Mathematical Integers vs. Fixed-Width Types

In mathematics, for any two integers a and b, `a+b` and `a*b` yield an integer of arbitrary length. In Java, common primitive types have a finite bit width:

| Type | Bits | Value Range |
| --- | ---: | --- |
| `byte` | 8 | −128 to 127 |
| `short` | 16 | −32,768 to 32,767 |
| `char` | 16 | 0 to 65,535 (a UTF-16 code unit, not always a complete Unicode character) |
| `int` | 32 | −2,147,483,648 to 2,147,483,647 |
| `long` | 64 | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

`int` and `long` are **signed integers** in two's-complement representation. When **primitive addition, subtraction, or multiplication** produces a mathematical result outside the type's range, Java keeps the low bits (equivalent to arithmetic modulo `2^32` or `2^64`) and reinterprets them as a signed value. No exception is automatically thrown when `int`/`long` wraps.

Example:

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;  // -2147483648
```

And:

```java
long max = Long.MAX_VALUE;
long wrapped = max + 1; // -9223372036854775808
```

The sudden negative value is not a bug in the Java runtime: it is **the semantics of primitive addition**. The bug happens when **our algorithm expects unbounded mathematical addition**.

### 1.1. Underflow Is Just as Dangerous

Below `Integer.MIN_VALUE` or `Long.MIN_VALUE`, subtraction or negation can also wrap. For example:

```java
int min = Integer.MIN_VALUE;
int wrong = min - 1;  // Integer.MAX_VALUE
```

Negating the minimum negative value is a special trap:

```java
long min = Long.MIN_VALUE;
long result = -min;       // still Long.MIN_VALUE (overflow)
```

Because the negative range contains one more value than the positive range, no positive `long` can represent `-Long.MIN_VALUE`. That also explains why:

```java
Math.abs(Long.MIN_VALUE) == Long.MIN_VALUE
```

is `true`. **Do not assume `Math.abs(x)` guarantees a nonnegative result** if x can be the MIN value.

### 1.2. Why Do Small-Number Tests Miss These Bugs?

With small numbers:

```text
a=100, b=200, a+b=300
a*b=20000
```

both `int` and `long` hold everything. The algorithm looks right. Yet when input contains:

```text
a=2,000,000,000
b=2,000,000,000
```

`int` addition already exceeds `Integer.MAX_VALUE`, and the product exceeds `int` by far. Test suites should include **boundary-adjacent values**, MIN/MAX values, zero, negatives, repeated additions, unreachable cases, and modular operations on very large numbers.

## 2. The "Assigning to `long` Makes It Safe" Fallacy — Evaluation Order

Java determines arithmetic precision from **the types of the operands when the expression is evaluated**, not from the target variable's type.

Example:

```java
int a = 50_000;
int b = 50_000;

long wrong = a * b;
```

`a*b` is evaluated in **`int`**, overflows to:

```text
-1794967296
```

and is only then widened (*widening conversion*) to `long`, leaving `wrong` holding a `long` value that is **already incorrect**.

Correct way:

```java
long correct = (long) a * b;  // 2500000000
```

Cast **at least one operand to `long` before multiplying**. Another way:

```java
long correct = 1L * a * b;
```

The same applies to addition:

```java
int x = 2_000_000_000;
int y = 2_000_000_000;

long bad = x + y;          // int overflows first
long good = (long)x + y;   // long holds 4000000000
```

### 2.1. `long` Cannot Hold Every Product Either

Two large `long` values have a product far exceeding 64 bits. When exactness is required:

```java
BigInteger product = BigInteger.valueOf(a)
    .multiply(BigInteger.valueOf(b));
```

If the goal is **computing modulo m**, use a modular multiplication algorithm that avoids forming the full product, or use `BigInteger` and `.mod(...)`.

### 2.2. Widening vs. Narrowing Casts

```java
long wide = Integer.MAX_VALUE;   // lossless
int narrow = (int) 3_000_000_000L; // truncates high bits
```

Casting `long` to `int` performs no range check. If the result must fit in `int`:

```java
int safe = Math.toIntExact(wideValue);
```

`Math.toIntExact` throws `ArithmeticException` when the `long` falls outside the `int` range.

**Do not confuse:** `Long.parseLong` throws when a string falls outside `long`, but once you hold `long` values, subsequent additions and multiplications can still overflow.

## 3. Detecting Overflow Instead of Silently Wrapping

Java provides exact arithmetic methods:

```java
Math.addExact(a,b)
Math.subtractExact(a,b)
Math.multiplyExact(a,b)
Math.negateExact(a)
Math.incrementExact(a)
Math.decrementExact(a)
Math.toIntExact(value)
```

Example:

```java
try {
    long x = Math.addExact(Long.MAX_VALUE, 1);
} catch (ArithmeticException ex) {
    // Handle value exceeding long range.
}
```

The same applies to `Math.multiplyExact`:

```java
long product = Math.multiplyExact(a, b);
```

If the result cannot be represented in the chosen type, the program throws `ArithmeticException` instead of silently wrapping.

### 3.1. When to Use `Exact`?

**Use it** when:

- Values represent money, total length, total counts, or answers requiring strict exactness.
- Inputs can approach type limits.
- Overflow must be surfaced to the caller instead of turning into a "valid answer."
- You want to ensure graph/DP algorithms never misinterpret wrapped negative numbers as optimal paths.

**You may omit it** when an operation is intentionally designed over two's-complement wraparound arithmetic (for instance, certain 64-bit hash mixers). Still, document wraparound as **mathematically intentional**, and never reuse such arithmetic for variables representing real frequencies or distances.

### 3.2. Guarding Nonnegative Addition Before Adding

If `0<=a`, `0<=b`, and the upper bound is `LIMIT`, verify:

```text
a + b < LIMIT
```

**without adding first**, by checking:

```text
b < LIMIT - a
```

assuming `0<=a<LIMIT`. This is especially useful when `LIMIT` is a **reserved sentinel** such as `INF`.

If the requirement is `a+b<=LIMIT` rather than `<`, change the condition to `b<=LIMIT-a`. **The equality sign matters**: if `LIMIT` also signifies "no answer," an exact value equal to `LIMIT` must never be assigned to a finite result.

### 3.3. Multi-Operand Sums Still Need Step-by-Step Checks

Adding three numbers:

```java
long result = Math.addExact(
    Math.addExact(a, b), c);
```

If the final sum fits in `long` but an intermediate sum in evaluation order **does not**, `addExact` still throws. For instance, the mathematical sum of `Long.MAX_VALUE + 1 - 1` is `Long.MAX_VALUE`, yet the sum of the first two exceeds `long`. If a problem allows intermediate values to exceed the range even when the final result fits, use `BigInteger` or reorder evaluation with a proof of validity.

## 4. When to Switch to `BigInteger`?

`java.math.BigInteger` is an arbitrary-precision integer type (practically bounded by memory and CPU time). It is suitable for:

- Very large combinatorics (`n choose k`, factorials).
- Counting ways exceeding `Long.MAX_VALUE`.
- Exact multi-digit multiplication.
- Independent oracles for testing optimized `long` operations.
- Results that cannot be represented alongside a `long` sentinel.

Example:

```java
BigInteger a = BigInteger.valueOf(Long.MAX_VALUE);
BigInteger b = a.add(BigInteger.ONE);
System.out.println(b);
// 9223372036854775808
```

`BigInteger` does not support `+` or `*`:

```java
BigInteger sum = a.add(b);
BigInteger product = a.multiply(b);
```

When converting back to `long`:

```java
long checked = bigValue.longValueExact();
```

`longValueExact()` throws if unrepresentable; `longValue()` keeps only the low bits and **can return a truncated value**.

### 4.1. Example of Combinatorics Exceeding `long`

```text
C(67,33)=14226520737620288370
```

This value exceeds:

```text
Long.MAX_VALUE=9223372036854775807
```

so `long` cannot produce the exact answer. Stepwise multiply-and-divide with `BigInteger` computes it accurately:

```java
result = result.multiply(BigInteger.valueOf(n-k+i))
               .divide(BigInteger.valueOf(i));
```

after reducing k to `min(k,n-k)` in the standard binomial formula. Each intermediate quotient is an exact integer by construction.

### 4.2. `BigInteger` Is Not Always Necessary

`BigInteger` allocates objects and uses more CPU/memory than primitive operations in many workloads. If a problem guarantees sums fit in `long`, `long` with `Math.*Exact` is sufficient and faster. If only a result modulo m is needed, full big integers may be unnecessary; modular arithmetic can prevent overflow directly.

**Sound numeric design chooses types from the problem's upper bound**, neither reaching blindly for `BigInteger` nor picking `int` just because sample inputs are small.

## 5. `INF` Values in Graph and Dynamic Programming Algorithms

Shortest-path algorithms, min-cost DP, uninitialized distances, or optimization problems often require a value denoting:

```text
"not yet reachable"
"no solution found"
"no finite distance"
```

Mathematically this is `+∞`. In `long`, **there is no true integer infinity**. Programmers typically pick a **sentinel**:

```java
static final long INF = Long.MAX_VALUE / 4;
```

This value equals:

```text
2305843009213693951
```

and is reserved exclusively for **unreachable** states.

### 5.1. Why Not Use `Long.MAX_VALUE` Directly and Add?

Suppose:

```java
long dist = Long.MAX_VALUE; // unreachable
long candidate = dist + 10;
```

The `long` addition overflows; `candidate` turns negative, tricking the algorithm into treating it as a very short path.

Even with `INF=Long.MAX_VALUE/4`, adding small weights might not overflow, yet **you must never rely on adding to `INF`**:

```java
long candidate = INF + weight; // semantically wrong, even without overflow
```

Because `INF` is a **state marker**, not an actual distance. If `dist[u]==INF`, do not relax from `u` as if it had a path of length `INF`.

### 5.2. `INF=MAX/4` Is Not Overflow Magic

Picking a sentinel smaller than MAX leaves headroom for expected additions, **only when a bound on the sum is proved**. With huge weights or long paths, repeated additions can still cross into the finite/reserved threshold.

Safe contract in our demo:

```text
0 <= finite distance < INF
0 <= edge weight < INF
INF reserved only for unreachable.
```

To add finite distance d and weight w:

```java
if (w >= INF-d) {
    throw new ArithmeticException(
        "finite path reaches reserved INF range");
}
long candidate = d+w;
```

Thus it **never** returns `INF` for a finite path within the contract domain. If a path reaches or exceeds `INF`, the demo **fails fast** instead of silently treating it as unreachable. The program can reject a graph even when **the optimal path is small if a huge candidate path is inspected**; that is a transparent design limitation of the demo, not a mandatory mathematical property of Dijkstra.

### 5.3. Should You Saturate at `INF` (Saturating Addition)?

Some code writes:

```java
candidate = Math.min(INF, dist[u] + weight);
```

This is **unsafe** if `dist[u]+weight` overflows negative before `min`. One could check beforehand:

```text
if weight >= INF-dist:
    candidate = INF
else:
    candidate = dist+weight
```

but such saturation **erases the distinction** between "a very long finite path exists" and "no path exists." It is valid only if **the problem and output accept clamping**, or if every relevant path is proved to stay below `INF`.

This lesson favors **throwing** when a finite value leaves the representable contract range, avoiding returning a plausible-looking wrong answer.

### 5.4. Distinguishing Distance 0, `INF`, and Abnormally Large Distances

For source vertex s:

```text
distance[s]=0.
```

Another vertex reachable via zero-weight edges can also have distance 0; **zero does not mean unreachable**.

If unreachable:

```text
distance[v]=INF.
```

If finite paths approach `INF`, decide whether the contract allows or rejects them. Do not use negative values to represent unreachable in a nonnegative-distance algorithm if they can collide with overflow bugs or negative-weight variants.

### 5.5. Distinguishing Min vs. Max Sentinels in DP

In **min** problems with invalid states, `+INF` is typically used with `min`. In **max** problems, `-INF` is used for unreachable states with `max`. Never blindly add transition costs to sentinel values in either case.

If a problem allows real negative answers, `-1` may be a valid output; using `-1` for "unreachable" requires proving `-1` cannot appear in the answer domain. Pairing `boolean[] reachable` with `long[] value`, or using `OptionalLong`/`BigInteger`, can be clearer over wide value ranges.

## 6. Dijkstra with Safe Integers

Dijkstra applies when **all edges have nonnegative weights**. The demonstration implementation uses:

```java
long[] dist;
Arrays.fill(dist, INF);
dist[source]=0;
```

Whenever inspecting edge `(u,v,w)` from a vertex with a finite distance:

```text
candidate = addFiniteDistance(dist[u],w)

if candidate < dist[v]:
    dist[v] = candidate.
```

### 6.1. Priority Queue Comparators Must Not Subtract

A comparator prone to overflow:

```java
(a,b) -> (int)(a.distance - b.distance)
```

Because the difference of two `long`s can exceed `int` or `long`, the comparator can violate total ordering and corrupt `PriorityQueue`.

Correct way:

```java
Comparator.comparingLong(State::distance)
```

or:

```java
Long.compare(a.distance, b.distance)
```

Comparator safety is **independent** of overflow checks on weight addition.

### 6.2. Unreachable Vertices and Stale Entries

When the priority queue pops a stale entry for vertex v, skip it with:

```java
if (top.distance != dist[top.vertex]) continue;
```

This is the standard lazy priority-queue pattern for Dijkstra. It does not directly concern overflow, but is necessary for correctness and performance.

In the demo, only vertices with **finite** distances are pushed into the queue. Unreachable vertices receive no queue entries, and `dist[v]` stays `INF`.

### 6.3. Six-Vertex Example

Directed graph:

```text
0 -> 1 (6)
0 -> 2 (2)
2 -> 1 (1)
1 -> 3 (3)
2 -> 3 (12)
3 -> 4 (1)

Vertex 5 has no path from 0.
```

Result:

```text
dist[0]=0
dist[1]=3  (0->2->1)
dist[2]=2
dist[3]=6  (0->2->1->3)
dist[4]=7  (0->2->1->3->4)
dist[5]=INF (unreachable).
```

Program prints:

```text
[0, 3, 2, 6, 7, INF]
```

Do not print the raw number `2305843009213693951` for vertex 5, because it is a **state label**, not a path length.

### 6.4. A Large `long` Does Not Make Dijkstra Work on Negative Edges

Even if every addition uses exact `BigInteger`, Dijkstra remains incorrect in general on graphs with negative edge weights. When negative edges may occur, choose Bellman–Ford or an algorithm suited to the input contract. **Arithmetic safeguards never replace an algorithm's mathematical preconditions.**

### 6.5. Candidate-Path Restriction

In the demo, `addFiniteDistance` is called **before comparing against `dist[v]`**. If a candidate path sum reaches `INF`, the program throws **even if** vertex `v` already has a shorter path. This is a **fail-fast contract-preserving** design choice across every relaxation attempted.

If a problem requires continuing to find short paths in graphs containing huge alternative paths, use `BigInteger` or a separate `reachable` flag so large values compare losslessly. Never fix this by silently ignoring an edge without proving it cannot affect the answer.

## 7. Counting Ways and DP: Overflow Can Strike Before Input Limits

Many counting DP problems compute:

```text
dp[i] = dp[j] + dp[k] + ...
```

The number of ways can grow far faster than input size. Choosing `int` just because `n<=100` is insufficient: combinatorial counts can reach `2^n` or higher, exceeding even `long`.

There are three distinct answer contracts:

1. **Exact answer:** use `BigInteger` when the upper bound exceeds `long`.
2. **Answer modulo m:** store normalized residues and use overflow-safe modular arithmetic.
3. **Only need whether count exceeds threshold T:** saturate counts at T+1 if the problem only asks `count>T` and the recurrence permits clamping.

Never use a modular answer to answer "how many exact ways?" or to compare the magnitudes of two true counts. Distinct large counts can share the same remainder.

### 7.1. Counting Ways vs. Reachability Are Separate Questions

In min-cost problems, `INF` typically denotes **unreachable**. In counting problems, zero can denote **zero ways**. Under modulo m, a positive count divisible by m reduces to 0. Therefore `waysMod==0` **does not prove** zero ways exist; if reachability must be checked, track a separate reachability flag.

## 8. `%` in Java Is Remainder, Not Always Nonnegative Modulo

In mathematics, the canonical residue modulo positive m lies in:

```text
0,1,...,m-1.
```

Java's `%` is the **remainder** operator; its sign follows the dividend, so:

```java
-7 % 5 == -2
```

and:

```java
Math.floorMod(-7,5) == 3
```

because:

```text
-7 = (-2)*5 + 3
```

with floored quotient −2.

When bucket keys must lie in `[0,m)`, use:

```java
long normalized = Math.floorMod(value, modulus);
```

with `modulus>0`.

### 8.1. The Double-`%` Normalization Idiom

A common idiom:

```java
((x % m) + m) % m
```

for m>0. However, if `x%m` is nonnegative and m is close to `Long.MAX_VALUE`, adding m **can overflow**; hence this idiom is not universally safe for large `long`s.

Safer:

```java
Math.floorMod(x,m)
```

or if written manually for m>0:

```java
long r = x % m;
if (r < 0) r += m;
```

In the `r<0` branch, `r+m` lies in `[1, m-1]` and cannot overflow `long`. When r=0, it stays 0.

### 8.2. The `Long.MIN_VALUE` Case

Do not write:

```java
Math.abs(x) % m
```

to "get a positive modulo." For x=`Long.MIN_VALUE`, `Math.abs(x)` remains negative. `Math.floorMod` does not take an absolute value, so it handles the minimum `long` cleanly.

Example:

```text
Long.MIN_VALUE = -9223372036854775808
Long.MAX_VALUE =  9223372036854775807

floorMod(Long.MIN_VALUE, Long.MAX_VALUE)
    = 9223372036854775806.
```

### 8.3. Modulus m=1

Every integer is congruent to 0 modulo 1:

```text
x mod 1 = 0.
```

This is a boundary case that modular addition, multiplication, and exponentiation must support. For instance:

```text
a^0 mod 1 = 1 mod 1 = 0.
```

Note: **modular inverse** is normally defined for m>1; the demo rejects m<=1 to avoid treating the trivial ring like a general modulus.

### 8.4. Zero and Negative Moduli

The demo requires **m>0** for all modular arithmetic functions. Modulo 0 is mathematically undefined and `%0` in Java throws `ArithmeticException`. Negative moduli follow varying conventions across languages; to keep contracts straightforward to verify, enforce `modulus>0`.

## 9. Rules for Modular Addition, Subtraction, and Multiplication

Given m>0 and two normalized residues:

```text
0 <= a < m
0 <= b < m.
```

Mathematically:

```text
(a+b) mod m
(a-b) mod m
(a*b) mod m.
```

Never assume Java has unbounded exact integers.

### 9.1. Modular Addition Can Still Overflow

Incorrect for large m:

```java
long result = (a + b) % m;
```

Even though a,b<m, their sum can reach `2m-2`, overflowing `Long.MAX_VALUE` when m is large.

A method **without `BigInteger`**:

```java
long room = m - b;
return a >= room ? a - room : a + b;
```

For `0<=a,b<m`, `room=m-b` lies in `[1,m]`. If `a<room`, then `a+b<m`, so addition does not overflow. If `a>=room`, then:

```text
a+b-m = a-(m-b)
```

which lies in `[0,m-1]` and is computed by safe subtraction.

Example with:

```text
m = Long.MAX_VALUE
a = m-2
b = m-3
```

mathematically:

```text
a+b = 2m-5
(a+b) mod m = m-5 = 9223372036854775802.
```

The `addMod` method in Java returns this value **without ever forming 2m-5 in `long`**.

### 9.2. Modular Subtraction

For normalized a,b:

```text
(a-b) mod m
```

can be computed safely:

```java
long subtractMod(long a, long b, long m) {
    if (a >= b) return a - b;
    return m - (b - a);
}
```

with `0<=a,b<m` and m>0. No `%` is needed since the result already lies in `[0,m)`.

Avoid writing `a-b+m` without overflow analysis: even though `a-b` is safe for values in `[0,m)`, adding m afterward can easily be reordered wrongly or extended to unnormalized inputs. Keep the contract strict and test values near m.

### 9.3. Modular Multiplication — Multiplying Before `%` Can Overflow

Incorrect for large `long`s:

```java
long product = (a*b) % m;
```

Mathematically, multiplying two 63-bit numbers can need up to 126 bits, while Java `long` has only 64 bits. `%m` runs **after the product has already wrapped**, yielding a wrong remainder.

Two safe approaches:

**Approach A — `BigInteger`:**

```java
long r = BigInteger.valueOf(a)
    .multiply(BigInteger.valueOf(b))
    .mod(BigInteger.valueOf(m))
    .longValueExact();
```

m>0. Easy to audit and suitable when performance permits.

**Approach B — Binary multiplication via safe modular addition:**

```text
result=0
while b>0:
    if b odd:
        result=(result+a) mod m safely
    b = floor(b/2)
    if b>0:
        a=(a+a) mod m safely
return result
```

For normalized a,b and m>0, the loop runs for the bit-length of b, at most 63 iterations when m<=Long.MAX_VALUE. Time complexity is O(log b) modular additions; the raw product `a*b` is never formed. The demo uses Approach B and verifies it against `BigInteger` across 2,500 random inputs.

### 9.4. Invariant of Binary Multiplication

Initially:

```text
result=0, factor=a, remaining=b.
```

At every iteration:

```text
result + factor*remaining ≡ a_original*b_original (mod m).
```

When `remaining` is odd, add one `factor` into `result`, then halve `remaining`. When `remaining` is even, double `factor` and halve `remaining`. Using `addMod` for additions and doublings keeps all values in `[0,m)`.

Because `remaining` halves each step, the algorithm terminates in O(log b) iterations. When `remaining=0`, the invariant gives:

```text
result ≡ a_original*b_original (mod m)
```

and since `result` is normalized, it is the desired remainder.

### 9.5. Does `Long.remainderUnsigned` Replace Modular Multiplication?

`Long.remainderUnsigned` treats `long` values as unsigned in division/remainder, yet it **cannot recover the lost upper bits of a 128-bit product** discarded by 64-bit multiplication. If `a*b` already overflowed in `long`, switching `%m` to `Long.remainderUnsigned` will not make it exact modular multiplication.

## 10. Modular Exponentiation via Binary Exponentiation

To compute:

```text
base^exponent mod m
```

with `exponent>=0`, `m>0`, without first forming `base^exponent`, use exponentiation by squaring:

```text
result = 1 mod m
factor = floorMod(base,m)

while exponent>0:
    if exponent odd:
        result = multiplyMod(result,factor,m)
    exponent = floor(exponent/2)
    if exponent>0:
        factor = multiplyMod(factor,factor,m)
return result
```

Invariant:

```text
result * factor^remaining
    ≡ base_original^exponent_original (mod m).
```

The loop runs O(log exponent) steps. Since binary `multiplyMod` takes O(log m) steps in general, the demo's cost is:

```text
O(log exponent * log m)
```

modular additions. Faster modular multiplication or optimized `BigInteger` changes the practical cost, yet overflow control remains mandatory.

### 10.1. Edge Cases

```text
exponent=0:
    base^0 mod m = 1 mod m.

m=1:
    every modular result = 0.

negative base:
    first normalize with floorMod(base,m).
```

Demo example:

```text
powMod(-2,63,1000000007)=708828003
```

Negative inputs do not produce a negative final remainder because the base is normalized first.

### 10.2. Why Not Use `Math.pow`?

`Math.pow` returns `double` and loses integer precision for large values; casting to `long` and applying `%m` afterward cannot restore rounded digits. Moreover, `double` can overflow to Infinity. For integer modular exponentiation, use modular exponentiation or `BigInteger.modPow` instead of `Math.pow`.

## 11. Modular Inverse and Division

To solve:

```text
a*x ≡ 1 (mod m)
```

we find the **modular inverse** of a, denoted `a^(-1) mod m`. For m>1, the inverse exists **if and only if**:

```text
gcd(a,m)=1.
```

Example:

```text
3*4 =12 ≡1 mod 11
inverse(3,11)=4.
```

However:

```text
gcd(6,9)=3
```

so `6` **has no modular inverse modulo 9**. Ordinary division `a/b` followed by `%m` is not equivalent to multiplying by the inverse in modular arithmetic.

### 11.1. Methods for Finding the Inverse

Common methods:

- **Extended Euclidean algorithm**: finds x,y such that `a*x+m*y=gcd(a,m)`; when gcd=1, x is the modular inverse modulo m.
- **Fermat's little theorem**: if m=p is **prime** and a is not divisible by p, compute `a^(p-2) mod p`.
- **`BigInteger.modInverse`**: library implementation for large integers that avoids coefficient overflow in a hand-rolled `long` Euclid.

The demo uses:

```java
BigInteger.valueOf(a)
    .modInverse(BigInteger.valueOf(m))
```

after normalizing and verifying gcd=1. Primality of m is not required because the general condition is **coprimality**. If gcd≠1, the code throws `ArithmeticException`.

### 11.2. Modulo Is Not Real-Field Division

We have:

```text
a/b (mod m)
```

valid only when interpreted as:

```text
a * inverse(b,m) mod m
```

provided the inverse exists. When m is composite, many values b have no inverse. If b divides m (or shares a factor >1), no inverse exists. Problems assuming prime m require confirming **m is genuinely prime** and b≢0 (mod m).

### 11.3. Can Both Sides Be Divided by gcd?

For a linear congruence:

```text
b*x ≡ a (mod m)
```

if `d=gcd(b,m)`, solutions exist when `d` divides `a`. One can reduce the equation by d and solve modulo `m/d`, which is not the same as saying "b has an inverse modulo m." Solving a linear congruence is a different task from direct modular division; state the required semantics clearly before coding.

## 12. Intermediate Overflow in Optimization Algorithms

### 12.1. Path Addition in Graphs

When computing:

```text
candidate = dist[u] + edgeWeight
```

check:

- Is `dist[u]` equal to `INF`?
- Is `edgeWeight` nonnegative when using Dijkstra?
- Does the mathematical sum stay in the finite range?
- Can the addition overflow the numeric type?
- Does the comparator remain valid for large distances?

A flaw in any of these can fabricate fake shortest paths.

### 12.2. Prefix Sums and Sliding Windows

```java
long prefix[i] = prefix[i-1] + a[i];
```

If `a[i]` mixes negative and positive values, the final total might be small while intermediate prefix sums exceed `long`. Use `BigInteger` if input bounds are not guaranteed. If only a modulo m answer is needed, update prefix sums with safe modular addition.

### 12.3. Midpoint Calculation in Binary Search

Unsafe where sums can overflow:

```java
int mid = (lo + hi) / 2;
```

If `lo,hi>=0` and their sum exceeds `Integer.MAX_VALUE`, midpoint turns negative. Standard form for `0<=lo<=hi`:

```java
int mid = lo + (hi - lo) / 2;
```

since `hi-lo` is nonnegative and <=Integer.MAX_VALUE under that contract. If `lo` can be hugely negative and `hi` hugely positive, even `hi-lo` can overflow; in that case choose a midpoint formula proved for that domain or a wider type.

In modern Java, a careful idiom for nonnegative indices is:

```java
int mid = (lo + hi) >>> 1;
```

used in some libraries for unsigned overflow-safe averaging, though it **must not be blindly applied to ranges with negative indices** without analysis. Pick the simplest form matching the index contract.

### 12.4. Subtraction-Based Comparators

Do not write:

```java
(a,b) -> a-b
```

to compare `int` values near domain extremes. `a-b` can overflow, producing an inconsistent comparator. Use:

```java
Integer.compare(a,b)
Long.compare(a,b)
```

or `Comparator.comparingInt`/`comparingLong`.

### 12.5. Intentional Overflow in Hashing vs. Total Cost Sums

Many 64-bit hashes/mixers intentionally allow multiplication and addition to wrap. That is **valid in hash design** when bit-level behavior is proved or tested. Never reuse "hash-style wraparound `long` arithmetic" for money, distances, or frequencies; their semantic contracts differ.

## 13. Infinity with Floating-Point `double` and `float`

Java has IEEE-754 special values:

```java
Double.POSITIVE_INFINITY
Double.NEGATIVE_INFINITY
Double.NaN
```

Unlike `long INF`, which is a **programmer-chosen sentinel**, `Double.POSITIVE_INFINITY` is a floating-point value with a dedicated representation.

```java
double x = 1.0 / 0.0; // +Infinity
double y = 0.0 / 0.0; // NaN
```

Check them with:

```java
Double.isInfinite(x)
Double.isNaN(y)
Double.isFinite(value)
```

### 13.1. `NaN` Breaks Intuitive Comparisons

For `NaN`, ordinary `<`, `>`, `==` comparisons do not behave like real numbers: `NaN==NaN` is false. If an optimization algorithm uses `double`, define how `NaN` is handled instead of silently feeding `NaN` into comparators.

### 13.2. `double` Does Not Replace Exact 64-Bit Integers

`double` has only 53 bits of binary integer precision (including the implicit bit) and cannot represent **every** 64-bit integer. Using `double` to "avoid `long` overflow" can round two distinct integer distances to the same value. When exact counting or scoring is required, use `long` with bounded contracts or `BigInteger`.

### 13.3. When to Use IEEE Infinity?

In some floating-point algorithms, `Double.POSITIVE_INFINITY` is a convenient initial min-distance, provided you control `NaN`, rounding inaccuracy, overflow to Infinity, and weight assumptions. You cannot transfer `long==INF` rules unchanged to `double`, nor use `==` for accumulated floating-point results needing tolerance.

## 14. Determining Numeric Bounds Before Implementation

A domain-analysis checklist:

1. **Input bounds:** how large or small can each value be?
2. **Accumulation count:** how many terms at most can a sum hold?
3. **Products:** how large can two factors be? Are 128-bit intermediates needed?
4. **Extremes:** can `MIN_VALUE`/`MAX_VALUE` or negative numbers appear?
5. **Special states:** is `INF` reserved for "unreachable" or could it be a real value?
6. **Answer type:** exact, modulo m, or threshold comparison?
7. **Comparator:** does it use subtraction that can overflow?
8. **Oracle:** is there an independent check (`BigInteger`, brute force, Bellman–Ford) for small cases?
9. **Narrowing casts:** can casting `long->int` lose data?
10. **Error responsibility:** if input violates the contract, throw, return a distinct status, or use `BigInteger`?

If a finite bound cannot be proved, use `BigInteger` for exact arithmetic or document the optimized version's data limits explicitly. **Do not guess number sizes from a few sample tests.**

## 15. Safe Modular Arithmetic Rules in Java

For `m>0` and normalized residues `0<=a,b<m`:

| Operation | Safe Implementation | Constraint |
| --- | --- | --- |
| Normalize signed integer | `Math.floorMod(x,m)` | `m` must be positive |
| Modular addition | Compare `a` vs. `m-b`, then add or subtract | `a,b` already normalized |
| Modular subtraction | `a>=b ? a-b : m-(b-a)` | `a,b` already normalized |
| Modular multiplication | Binary multiply via `addMod`, or `BigInteger` | Never form `a*b` in `long` |
| Modular exponentiation | Binary exponentiation + `multiplyMod` | Nonnegative exp, positive m |
| Modular inverse | Extended Euclid or `BigInteger.modInverse()` | Exists iff `gcd(a,m)=1`, `m>1` |
| Modular division | Multiply by inverse | Inverse must exist |

Avoid calling `Math.floorMod` repeatedly on already-normalized values in performance-critical loops, yet **never sacrifice correctness** prior to benchmarking and proving bounds.

### 15.1. Preserving Correctness Near `Long.MAX_VALUE`

With:

```text
m = 9223372036854775807
a = m-2
b = m-3
```

the mathematical product of a and b far exceeds `long`. However:

```text
a ≡ -2 (mod m)
b ≡ -3 (mod m)

a*b ≡ 6 (mod m).
```

The demo's `multiplyMod` returns 6 using binary modular addition without ever forming the product.

Sum:

```text
a+b ≡ -5 (mod m) = m-5
                  = 9223372036854775802.
```

The demo's `addMod` returns the exact result without overflow.

## 16. Complexity Analysis of the Approaches

Assuming a machine model where `long` addition/comparison is O(1), `m>0`, and `b` is normalized:

| Task | Step Complexity | Auxiliary Space |
| --- | --- | --- |
| `normalize` with `Math.floorMod` | O(1) | O(1) |
| `addMod` | O(1) | O(1) |
| `multiplyMod` | O(log b) iterations | O(1) |
| `powerMod` | O(log exponent × log m) modular adds | O(1) |
| `inverseMod` via `BigInteger` | Depends on bit length and library Euclid algorithm | `BigInteger` temporaries |
| `choose(n,k)` `BigInteger` | O(k) big-integer multiply/divide steps | Grows with answer bit-length |
| Dijkstra with binary heap | O((V+E) log V) or typically written O((V+E) log V) with lazy-duplicate heap (log adjusted by entry count) | O(V+E) |
| Bellman–Ford oracle | O(VE) | O(V) beyond graph |

**Dijkstra detail:** With a priority queue lacking decrease-key, queue size can reach O(E), so a careful bound in general graphs is `O((V+E) log(V+E))`. On simple graphs E<=V², giving log E=O(log V), commonly simplified to `O((V+E) log V)`. On multigraphs with arbitrarily many parallel edges relative to V, do not equate log E with log V. The demo uses lazy insertion and skips stale entries.

**`BigInteger` detail:** When bit lengths are unbounded, `BigInteger` multiplications and divisions are no longer O(1); cost depends on digit count and internal algorithms. Because this lesson addresses overflow and memory limits, distinguish **64-bit word-RAM bounds** from bit-complexity models.

### 16.1. When to Optimize Modular Multiplication Beyond Repeated Doubling?

If millions of modular multiplications with large m are needed, O(log m) additions per multiplication can become CPU-heavy. Options to explore include:

- `BigInteger` already tuned for large numbers;
- Montgomery multiplication when the modulus fits;
- Barrett reduction;
- Techniques using unsigned high-bit multiplication or hardware intrinsics, with careful proofs.

Never copy a 128-bit/64-bit multiplication trick from another language into Java assuming a `long` cast suffices. Prioritize **correctness first** and optimize only after benchmarking.

## 17. Standalone Java 17+ Example

The file **`IntegerInfinityModuloDemo.java`** contains:

- `normalize`: maps signed integers to nonnegative residues via `Math.floorMod`.
- `addMod`: adds two residues by comparison, **never producing a value above m−1 in `long`**.
- `multiplyMod`: bitwise multiplication via safe modular addition.
- `powerMod`: binary exponentiation for nonnegative exponents.
- `inverseMod`: uses `BigInteger.modInverse`, only when gcd=1.
- `choose`: computes exact combinations with `BigInteger`.
- `INF` and `addFiniteDistance`: enforces the invariant that all finite distances are `<INF`.
- `dijkstra`: weighted directed graph, nonnegative weights only, non-subtracting comparator.
- `exactDistances`: Bellman–Ford oracle using `BigInteger` on small graphs.
- `randomOracles`: 2,500 large modular add/multiply checks, 700 modular powers, 400 modular inverses, and 350 graphs testing Dijkstra.
- `expectFailure`: confirms invalid inputs and overflows trigger the expected exception types.

In `randomOracles`, modular operations are compared against `BigInteger` **independently** of the optimized algorithm. Random graphs have small nonnegative weights and at most 9 vertices; the Bellman–Ford oracle is exact within that domain and avoids using Dijkstra to check itself.

**No wall-clock performance benchmarks are run**, no cryptographic RNG is used, and no external files or libraries beyond the Java standard library are required.

### 17.1. Full Source Code

```java
import java.math.BigInteger;
import java.util.*;

public class IntegerInfinityModuloDemo {
    static final long INF = Long.MAX_VALUE / 4;

    record Edge(int to, long weight) {}
    record State(int vertex, long distance) {}

    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static void expectFailure(
            Class<? extends Throwable> kind, Runnable action) {
        try {
            action.run();
        } catch (Throwable ex) {
            if (kind.isInstance(ex)) return;
            throw new AssertionError("Wrong error type: " + ex);
        }
        throw new AssertionError(
                "Expected failure: " + kind.getSimpleName());
    }

    static long normalize(long x, long modulus) {
        if (modulus <= 0)
            throw new IllegalArgumentException("modulus must be positive");
        return Math.floorMod(x, modulus);
    }

    // Input contract: 0 <= a,b < modulus; modulus > 0.
    static long addMod(long a, long b, long modulus) {
        if (modulus <= 0 || a < 0 || b < 0
                || a >= modulus || b >= modulus) {
            throw new IllegalArgumentException(
                    "addMod requires normalized residues");
        }
        long room = modulus - b; // safe: 1 <= room <= modulus
        return a >= room ? a - room : a + b;
    }

    // Binary (Russian-peasant) multiplication; never forms a*b.
    static long multiplyMod(long a, long b, long modulus) {
        if (modulus <= 0 || a < 0 || b < 0
                || a >= modulus || b >= modulus) {
            throw new IllegalArgumentException(
                    "multiplyMod requires normalized residues");
        }
        long result = 0;
        while (b != 0) {
            if ((b & 1L) != 0) {
                result = addMod(result, a, modulus);
            }
            b >>>= 1;
            if (b != 0) a = addMod(a, a, modulus);
        }
        return result;
    }

    static long powerMod(long base, long exponent, long modulus) {
        if (exponent < 0 || modulus <= 0) {
            throw new IllegalArgumentException(
                    "exponent must be nonnegative, modulus positive");
        }
        long factor = normalize(base, modulus);
        long result = 1 % modulus;
        while (exponent != 0) {
            if ((exponent & 1L) != 0) {
                result = multiplyMod(result, factor, modulus);
            }
            exponent >>>= 1;
            if (exponent != 0) {
                factor = multiplyMod(factor, factor, modulus);
            }
        }
        return result;
    }

    static long inverseMod(long value, long modulus) {
        if (modulus <= 1)
            throw new IllegalArgumentException(
                    "inverse requires modulus > 1");
        BigInteger m = BigInteger.valueOf(modulus);
        BigInteger x = BigInteger.valueOf(normalize(value, modulus));
        if (!x.gcd(m).equals(BigInteger.ONE)) {
            throw new ArithmeticException("modular inverse does not exist");
        }
        return x.modInverse(m).longValueExact();
    }

    static BigInteger choose(int n, int k) {
        if (n < 0 || k < 0 || k > n)
            throw new IllegalArgumentException("invalid n,k");
        k = Math.min(k, n-k);
        BigInteger result = BigInteger.ONE;
        for (int i = 1; i <= k; i++) {
            result = result.multiply(BigInteger.valueOf(n-k+i))
                           .divide(BigInteger.valueOf(i));
        }
        return result;
    }

    // INF is reserved for UNREACHABLE, never a valid finite distance.
    static long addFiniteDistance(long distance, long weight) {
        if (distance < 0 || distance >= INF
                || weight < 0 || weight >= INF) {
            throw new IllegalArgumentException(
                    "require 0<=distance,weight<INF");
        }
        if (weight >= INF-distance) {
            throw new ArithmeticException(
                    "finite path reaches reserved INF range");
        }
        return distance + weight;
    }

    static long[] dijkstra(List<List<Edge>> graph, int source) {
        Objects.requireNonNull(graph);
        int n = graph.size();
        if (n == 0 || source < 0 || source >= n)
            throw new IllegalArgumentException("invalid source/graph");
        for (int v = 0; v < n; v++) {
            for (Edge e : graph.get(v)) {
                if (e.to < 0 || e.to >= n
                        || e.weight < 0 || e.weight >= INF) {
                    throw new IllegalArgumentException(
                            "bad destination or nonnegative weight");
                }
            }
        }
        long[] distance = new long[n];
        Arrays.fill(distance, INF);
        distance[source] = 0;
        PriorityQueue<State> pq = new PriorityQueue<>(
                Comparator.comparingLong(State::distance));
        pq.add(new State(source, 0));
        while (!pq.isEmpty()) {
            State top = pq.poll();
            if (top.distance != distance[top.vertex]) continue;
            for (Edge e : graph.get(top.vertex)) {
                long candidate =
                        addFiniteDistance(top.distance, e.weight);
                if (candidate < distance[e.to]) {
                    distance[e.to] = candidate;
                    pq.add(new State(e.to, candidate));
                }
            }
        }
        return distance;
    }

    static List<List<Edge>> newGraph(int n) {
        List<List<Edge>> g = new ArrayList<>();
        for (int i = 0; i < n; i++) g.add(new ArrayList<>());
        return g;
    }

    static void addEdge(
            List<List<Edge>> graph, int from, int to, long weight) {
        graph.get(from).add(new Edge(to, weight));
    }

    // Independent exact-integer Bellman-Ford oracle for small graphs.
    static BigInteger[] exactDistances(
            List<List<Edge>> g, int source) {
        int n = g.size();
        BigInteger[] d = new BigInteger[n];
        d[source] = BigInteger.ZERO;
        for (int pass = 0; pass < n-1; pass++) {
            boolean changed = false;
            for (int v = 0; v < n; v++) {
                if (d[v] == null) continue;
                for (Edge e : g.get(v)) {
                    BigInteger candidate = d[v].add(
                            BigInteger.valueOf(e.weight));
                    if (d[e.to] == null
                            || candidate.compareTo(d[e.to]) < 0) {
                        d[e.to] = candidate;
                        changed = true;
                    }
                }
            }
            if (!changed) break;
        }
        return d;
    }

    static String distancesToString(long[] distances) {
        List<String> values = new ArrayList<>();
        for (long d : distances) {
            values.add(d == INF ? "INF" : Long.toString(d));
        }
        return values.toString();
    }

    static void example() {
        int max = Integer.MAX_VALUE;
        long longMax = Long.MAX_VALUE;
        int squareInput = 50_000;
        long badPromotion = squareInput * squareInput;
        long goodPromotion = (long) squareInput * squareInput;
        System.out.println("int wrap: " + (max + 1)
                + ", long wrap: " + (longMax + 1));
        System.out.println("Promotion: wrong=" + badPromotion
                + ", correct=" + goodPromotion);
        expectFailure(ArithmeticException.class,
                () -> Math.addExact(Integer.MAX_VALUE, 1));
        expectFailure(ArithmeticException.class,
                () -> Math.multiplyExact(Long.MAX_VALUE, 2L));
        expectFailure(ArithmeticException.class,
                () -> Math.negateExact(Long.MIN_VALUE));
        expectFailure(ArithmeticException.class,
                () -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
        System.out.println("Exact arithmetic guards: PASS");

        check((-7L % 5L) == -2L && normalize(-7, 5) == 3,
                "bad modulo normalization");
        System.out.println("Negative modulo: -7%5=" + (-7L % 5L)
                + ", floorMod(-7,5)=" + normalize(-7, 5));
        check(normalize(Long.MIN_VALUE, Long.MAX_VALUE)
                == Long.MAX_VALUE-1, "min long modulo");
        System.out.println("Long.MIN_VALUE mod Long.MAX_VALUE="
                + normalize(Long.MIN_VALUE, Long.MAX_VALUE));

        long modulus = Long.MAX_VALUE;
        check(addMod(modulus-2, modulus-3, modulus)
                == modulus-5, "large modular addition");
        check(multiplyMod(modulus-2, modulus-3, modulus)
                == 6, "large modular multiplication");
        System.out.println("Large mod: add=" + addMod(
                modulus-2, modulus-3, modulus)
                + ", multiply="
                + multiplyMod(modulus-2, modulus-3, modulus));
        System.out.println("powMod(-2,63,1000000007)="
                + powerMod(-2, 63, 1_000_000_007L));
        System.out.println("inverse(3,11)=" + inverseMod(3, 11)
                + ", C(67,33)=" + choose(67, 33));
        expectFailure(ArithmeticException.class,
                () -> inverseMod(6, 9));
        expectFailure(IllegalArgumentException.class,
                () -> normalize(1, 0));
        System.out.println("Inverse existence and invalid modulus: PASS");

        List<List<Edge>> g = newGraph(6);
        addEdge(g, 0, 1, 6);
        addEdge(g, 0, 2, 2);
        addEdge(g, 2, 1, 1);
        addEdge(g, 1, 3, 3);
        addEdge(g, 2, 3, 12);
        addEdge(g, 3, 4, 1);
        long[] distances = dijkstra(g, 0);
        check(Arrays.equals(distances,
                new long[] {0, 3, 2, 6, 7, INF}), "Dijkstra sample");
        System.out.println("Dijkstra from 0: "
                + distancesToString(distances));
        expectFailure(ArithmeticException.class,
                () -> addFiniteDistance(INF-1, 1));
        expectFailure(IllegalArgumentException.class,
                () -> addFiniteDistance(INF, 0));
        System.out.println("Reserved INF range guard: PASS");
    }

    static void randomOracles() {
        SplittableRandom rng = new SplittableRandom(5372026L);
        for (int trial = 0; trial < 2500; trial++) {
            long m = rng.nextLong(1, Long.MAX_VALUE);
            long rawA = rng.nextLong(), rawB = rng.nextLong();
            long a = normalize(rawA, m), b = normalize(rawB, m);
            BigInteger mod = BigInteger.valueOf(m);
            long expectedAdd = BigInteger.valueOf(a)
                    .add(BigInteger.valueOf(b)).mod(mod)
                    .longValueExact();
            long expectedMul = BigInteger.valueOf(a)
                    .multiply(BigInteger.valueOf(b)).mod(mod)
                    .longValueExact();
            check(addMod(a, b, m) == expectedAdd,
                    "addMod differs from BigInteger");
            check(multiplyMod(a, b, m) == expectedMul,
                    "multiplyMod differs from BigInteger");
            if (trial < 700) {
                long exponent = rng.nextLong(0, 1000);
                long expectedPow = BigInteger.valueOf(a)
                        .modPow(BigInteger.valueOf(exponent), mod)
                        .longValueExact();
                check(powerMod(rawA, exponent, m) == expectedPow,
                        "powerMod differs from BigInteger");
            }
        }
        for (int trial = 0; trial < 400; trial++) {
            long m = rng.nextLong(2, 1_000_000L);
            long x = rng.nextLong();
            BigInteger mm = BigInteger.valueOf(m);
            BigInteger xx = BigInteger.valueOf(
                    normalize(x, m));
            if (xx.gcd(mm).equals(BigInteger.ONE)) {
                long inverse = inverseMod(x, m);
                check(multiplyMod(normalize(x, m),
                        inverse, m) == 1, "wrong modular inverse");
            } else {
                final long value = x, modulus = m;
                expectFailure(ArithmeticException.class,
                        () -> inverseMod(value, modulus));
            }
        }
        for (int trial = 0; trial < 350; trial++) {
            int n = rng.nextInt(1, 10);
            List<List<Edge>> g = newGraph(n);
            for (int u = 0; u < n; u++) {
                for (int v = 0; v < n; v++) {
                    if (u != v && rng.nextInt(4) == 0) {
                        addEdge(g, u, v, rng.nextLong(0, 101));
                    }
                }
            }
            int source = rng.nextInt(n);
            long[] actual = dijkstra(g, source);
            BigInteger[] oracle = exactDistances(g, source);
            for (int v = 0; v < n; v++) {
                check(actual[v] == (oracle[v] == null ? INF
                        : oracle[v].longValueExact()),
                        "Dijkstra mismatch with BigInteger oracle");
            }
        }
        System.out.println(
                "Random oracle QA: PASS (2500 mod-add/multiply, "
                + "700 mod-powers, 400 inverse cases, 350 graphs)");
    }

    public static void main(String[] args) {
        example();
        randomOracles();
    }
}
```

### 17.2. Compile and Run

With JDK 17+:

```bash
javac IntegerInfinityModuloDemo.java
java IntegerInfinityModuloDemo
```

**Exact stdout of the program with the fixed seed:**

```text
int wrap: -2147483648, long wrap: -9223372036854775808
Promotion: wrong=-1794967296, correct=2500000000
Exact arithmetic guards: PASS
Negative modulo: -7%5=-2, floorMod(-7,5)=3
Long.MIN_VALUE mod Long.MAX_VALUE=9223372036854775806
Large mod: add=9223372036854775802, multiply=6
powMod(-2,63,1000000007)=708828003
inverse(3,11)=4, C(67,33)=14226520737620288370
Inverse existence and invalid modulus: PASS
Dijkstra from 0: [0, 3, 2, 6, 7, INF]
Reserved INF range guard: PASS
Random oracle QA: PASS (2500 mod-add/multiply, 700 mod-powers, 400 inverse cases, 350 graphs)
```

### 17.3. Line-by-Line Result Analysis

**`int wrap` and `long wrap`:** Adding 1 to the maximum positive value of each type wraps to the minimum negative value. This shows Java does not automatically throw on primitive `+`.

**`Promotion`:** `50_000*50_000` in `int` overflows to −1,794,967,296 before assignment to `long`; casting one operand to `long` **before multiplication** returns 2,500,000,000.

**`Exact arithmetic guards`:** The program verifies four overflow/invalid narrowing cases cause `Math.addExact`, `Math.multiplyExact`, `Math.negateExact`, and `Math.toIntExact` to throw `ArithmeticException`.

**`Negative modulo`:** Java's `%` operator on −7 and 5 yields −2, whereas `floorMod` returns the normalized 3.

**`Long.MIN_VALUE mod Long.MAX_VALUE`:** Handles the minimum negative `long` without `Math.abs`, returning 9,223,372,036,854,775,806.

**`Large mod`:** Adding two residues near the maximum modulus without overflow and multiplying two residues near the modulus yields 6 per `(−2)×(−3)=6`.

**`powMod`:** Modular exponentiation of a negative base, exponent 63, and modulus 1,000,000,007 returns 708,828,003, computed via binary exponentiation and safe modular multiplication.

**`inverse` and `C(67,33)`:** The inverse of 3 modulo 11 is 4. The binomial value exceeding `long` is printed accurately using `BigInteger`.

**`Inverse existence`:** The inverse of 6 modulo 9 is rejected because gcd≠1. Modulus 0 is also rejected.

**`Dijkstra`:** Finite paths print numerically, while unreachable vertex 5 prints `INF`. Additions reaching or crossing the sentinel range are caught and thrown.

**`Random oracle QA`:** 2,500 pairs of modular `long` additions and multiplications are compared with `BigInteger`, 700 of which also test modular exponentiation; 400 inverse existence/non-existence cases are checked via gcd; 350 small weighted graphs compare Dijkstra against `BigInteger` Bellman–Ford. **This is correctness testing, not a probabilistic guarantee that every input in the domain is bug-free merely because random tests passed.** Invariants and conditions are stated separately.

## 18. Invariants and Correctness of Components

### 18.1. `addMod`

Preconditions:

```text
m>0, 0<=a,b<m.
```

If `a<m-b`, `a+b<m` and `a+b` does not overflow. If `a>=m-b`, the desired result is `a+b-m=a-(m-b)`, computed by subtracting two valid values without overflow and yielding a result in `[0,m)`. Both branches stay congruent to a+b.

### 18.2. `multiplyMod`

Each iteration preserves the congruence:

```text
result + a*remaining ≡ A*B (mod m).
```

When `remaining` is odd, add `a` to `result`; then halve `remaining` and double `a`. Additions use `addMod`, keeping values normalized. When `remaining` becomes 0, `result` is the modular product.

### 18.3. `powerMod`

Each iteration preserves:

```text
result * factor^remaining
    ≡ base_original^exponent_original (mod m).
```

When `remaining` is odd, multiply `result` by `factor`; then square `factor` and halve `remaining`. All multiplications use `multiplyMod`, avoiding huge raw integer powers. When `remaining=0`, `result` is the desired remainder.

### 18.4. `addFiniteDistance`

Preconditions: distance and weight are nonnegative and strictly less than `INF`. If `weight>=INF-distance`, the sum has no valid representation `<INF`, so an exception is thrown. Otherwise `distance+weight<INF`, and since `INF<MAX`, the sum fits in `long`. Thus **finite paths are never confused with the unreachable sentinel** on any successful return.

### 18.5. Dijkstra

All edges have nonnegative weights and every relaxation stays strictly `<INF` if the program returns normally. When popping the unvisited vertex with minimum label from the priority queue, nonnegativity guarantees its distance cannot be improved through any unvisited vertex with a larger label. Safe relaxations and a properly ordered comparator ensure finite results are exact shortest distances, while unreachable vertices keep `INF`.

An algorithm that is sound in mathematical integer arithmetic can still fail on a machine unless representations are guarded. Therefore a correctness proof here must include the **numeric contract**, not just abstract Dijkstra's theorem.

## 19. Common Mistakes

1. Using `int` for sums whose upper bound can exceed 2,147,483,647.
2. Thinking `int`/`long` overflow in Java automatically throws an exception.
3. Writing `long answer=intA*intB` and assuming it cannot overflow.
4. Casting the result after multiplication has already overflowed instead of casting operands beforehand.
5. Using `long` without considering that the product of two `long`s can still overflow.
6. Calling `Math.abs(Long.MIN_VALUE)` and assuming a nonnegative result.
7. Negating `Long.MIN_VALUE` with `-` without handling overflow.
8. Assuming `BigInteger.longValue()` always preserves the exact value.
9. Using `(int)largeLong` without required range checks.
10. Using `double`-returning `Math.pow` for exact large-integer powers.
11. Using `double` to represent all 64-bit integers accurately.
12. Treating `Double.POSITIVE_INFINITY` identically to a `long` sentinel.
13. Ignoring `NaN` in floating-point algorithms with comparators.
14. Using `Long.MAX_VALUE` as `INF` and adding edge weights directly.
15. Choosing `INF=Long.MAX_VALUE/4` and assuming every addition is safe.
16. Relaxing edges out of an unreachable state without checking.
17. Allowing finite results equal to `INF` while using `INF` to mean unreachable.
18. Using `Math.min(INF,dist+w)` when `dist+w` can overflow beforehand.
19. Clamping results to `INF` and assuming shortest-path answers remain exact.
20. Using `-1` for unreachable when `-1` can be a valid answer.
21. Running Dijkstra with negative weights assuming `long` is wide enough.
22. Using comparator `(int)(a.distance-b.distance)` for `long`s.
23. Using `a-b` comparator on `int`s that can overflow.
24. Forgetting to skip stale entries in lazy Dijkstra priority queues.
25. Confusing reserved `INF` with very large finite distances.
26. Failing to account for candidate paths exceeding `INF` even when the optimal path is small.
27. Not testing disconnected graphs or unreachable vertices.
28. Using Java's `%` operator and assuming negative dividends yield nonnegative remainders.
29. Writing `Math.abs(x)%m` to normalize modulo, failing on `MIN_VALUE`.
30. Writing `((x%m)+m)%m` without checking overflow when m is near `MAX`.
31. Leaving modulus 0 or negative unchecked against the contract.
32. Forgetting `x mod 1=0`.
33. Writing `(a+b)%m` with a,b near `long` MAX without handling overflow.
34. Writing `(a*b)%m` when `a*b` exceeds `long`.
35. Switching `%` to `remainderUnsigned` after `long` multiplication has already overflowed.
36. Calling modular addition on unnormalized a,b while skipping input validation.
37. Implementing binary multiplication without preserving the congruence invariant.
38. Using `Math.pow` to compute `a^b mod m`.
39. Forgetting `a^0 mod m=1 mod m`.
40. Skipping normalization of negative bases prior to modular exponentiation.
41. Assuming every nonzero number has a modular inverse modulo m.
42. Dividing two modular residues like ordinary integer division.
43. Using Fermat's `a^(m-2)` when m is not proved prime.
44. Requesting a modular inverse for `a` divisible by `m`.
45. Treating `waysMod==0` as proof that exact ways equal 0.
46. Treating a modular remainder as an exact count instead of a reduced value.
47. Computing combinatorics in `long` without checking bounds.
48. Catching `Math.addExact` exceptions and substituting a fake 0.
49. Using the modular multiplication function as its own oracle.
50. Omitting tests near MIN/MAX, `modulus=1`, and unreachable vertices.
51. Testing only small positive integers and missing signed overflows.
52. Mistaking passing random tests for a proof over the entire `long` domain.
53. Failing to separate out-of-contract input errors from algorithm bugs.
54. Optimizing with bit tricks without proving remainder preservation.
55. Rewriting an algebraically equivalent expression without checking **intermediate** overflow.
56. Omitting `BigInteger` bit-length costs from time/space analysis.
57. Keeping `INF` in a `long` array and printing the raw sentinel as a real distance.
58. Failing to document that modulus is positive and residues lie in `[0,m)`.
59. Using `Arrays.stream(int[]).sum()` unaware that it returns `int`.
60. Forgetting to test `Long.MIN_VALUE / -1` and distinguishing division overflow from division by 0.

## 20. Practice Exercises with Answers

**Q1.** Value range of `int` in Java?

**Answer:** `[-2^31,2^31-1]`, i.e., −2,147,483,648 to 2,147,483,647.

**Q2.** What does `Integer.MAX_VALUE + 1` yield with primitive `int` addition?

**Answer:** `Integer.MIN_VALUE`, i.e., −2,147,483,648.

**Q3.** What does `Long.MAX_VALUE+1` yield?

**Answer:** `Long.MIN_VALUE` upon wraparound.

**Q4.** `int a=50000,b=50000; long x=a*b;` result?

**Answer:** −1,794,967,296, because multiplication runs in `int` first.

**Q5.** Fix Q4 to get the exact product?

**Answer:** `long x=(long)a*b`, giving 2,500,000,000.

**Q6.** What does `Math.addExact(Integer.MAX_VALUE,1)` do?

**Answer:** Throws `ArithmeticException` instead of returning a wrapped `int`.

**Q7.** `Math.negateExact(Long.MIN_VALUE)`?

**Answer:** Throws `ArithmeticException`, because the negated value does not fit in `long`.

**Q8.** Is `Math.abs(Long.MIN_VALUE)` positive?

**Answer:** No; it remains `Long.MIN_VALUE` due to representation limits.

**Q9.** Why is `BigInteger.longValue()` not a checked exact conversion?

**Answer:** It keeps only the low 64 bits; use `longValueExact()` when losslessness is mandatory.

**Q10.** Does `C(67,33)` fit in a signed `long`?

**Answer:** No; 14,226,520,737,620,288,370 > `Long.MAX_VALUE`.

**Q11.** Why can using `INF=Long.MAX_VALUE` and adding weights fail?

**Answer:** Because `INF` is a sentinel; addition can wrap negative and corrupt relaxations.

**Q12.** In the demo, what is `INF`?

**Answer:** `Long.MAX_VALUE/4=2305843009213693951`.

**Q13.** Why does the demo reject a finite path equal to `INF`?

**Answer:** Because `INF` is reserved for unreachable; two states cannot share one value.

**Q14.** What does `addFiniteDistance(INF-1,1)` do?

**Answer:** Throws `ArithmeticException`, because the sum hits the reserved sentinel.

**Q15.** What is printed for an unreachable vertex in the Dijkstra example?

**Answer:** The label `INF`.

**Q16.** How long is the best path 0→2→1 in the example?

**Answer:** 2+1=3.

**Q17.** Does Dijkstra apply to negative-weight edges?

**Answer:** No in general; use an appropriate algorithm like Bellman–Ford.

**Q18.** Why are `a-b` comparators dangerous?

**Answer:** Subtraction can overflow and invert ordering; use `Integer.compare`/`Long.compare`.

**Q19.** What is `-7 % 5` in Java?

**Answer:** −2.

**Q20.** What is `Math.floorMod(-7,5)`?

**Answer:** 3.

**Q21.** What is `Math.floorMod(Long.MIN_VALUE, Long.MAX_VALUE)`?

**Answer:** `9223372036854775806`.

**Q22.** What is any x modulo 1?

**Answer:** 0.

**Q23.** Can `(a+b)%m` overflow if `0<=a,b<m`?

**Answer:** Yes, because a+b can approach 2m when m is large.

**Q24.** Given m=10, a=8, b=7, what does `addMod` return?

**Answer:** 5; `8+7=15`, remainder 5.

**Q25.** Given m=10, a=1, b=7, which branch of `addMod` executes?

**Answer:** `room=10-7=3`, `a=1<3`, so it returns `a+b=8`.

**Q26.** Given m=`Long.MAX_VALUE`, a=m−2, b=m−3, what is the modular sum?

**Answer:** `m−5=9223372036854775802`.

**Q27.** With the same a,b from Q26, what is the modular product?

**Answer:** `(-2)*(-3) mod m = 6`.

**Q28.** How many loop iterations does binary modular multiplication take in terms of b?

**Answer:** O(log b) iterations for b>0, using safe modular addition.

**Q29.** What is `powerMod(7,0,13)`?

**Answer:** `1 mod 13=1`.

**Q30.** What is `powerMod(7,0,1)`?

**Answer:** 0 because every integer modulo 1 is 0.

**Q31.** Why avoid `Math.pow` for large modular exponentiation?

**Answer:** `Math.pow` returns imprecise `double` and can reach Infinity; use integer modular exponentiation.

**Q32.** What is `inverse(3,11)`?

**Answer:** 4, since 3×4≡1 mod 11.

**Q33.** Does `inverse(6,9)` exist?

**Answer:** No, because gcd(6,9)=3.

**Q34.** Existence condition for a modular inverse of `a` modulo m>1?

**Answer:** `gcd(a,m)=1`.

**Q35.** Can you compute the inverse using `a^(m−2)` for m=9?

**Answer:** Fermat's formula does not apply in general because 9 is not prime.

**Q36.** When modular counting returns 0, is the true count necessarily 0?

**Answer:** No; the count can be a positive multiple of the modulus.

**Q37.** Why use a `BigInteger` oracle for modular multiplication?

**Answer:** To compute the exact product without repeating the binary-addition logic, catching intermediate/modulo bugs.

**Q38.** How many modular add/multiply pairs does the test suite compare?

**Answer:** 2,500 add-and-multiply pairs against the `BigInteger` oracle.

**Q39.** How many Dijkstra graphs are in the test suite?

**Answer:** 350 small random graphs compared against `BigInteger` Bellman–Ford.

**Q40.** Name three key guarantees when using `INF` in shortest paths.

**Answer:** Never relax from unreachable vertices; every finite distance is representable and **distinct** from `INF`; every distance addition is checked before exceeding the domain/sentinel.

**Q41.** Does `long s=(long)Integer.MAX_VALUE+Integer.MAX_VALUE` overflow?

**Answer:** No; 4,294,967,294 fits in `long`.

**Q42.** Is `long s=Integer.MAX_VALUE+Integer.MAX_VALUE` correct?

**Answer:** No; the two `int`s overflow first to −2 before assignment to `long`.

**Q43.** If an intermediate addition overflows while the final mathematical sum fits in `long`, can `Math.addExact` throw?

**Answer:** Yes; compute intermediates exactly with `BigInteger` or redesign evaluation order with a proof.

**Q44.** Can `Long.remainderUnsigned(a*b,m)` fix an already-overflowed `long` product?

**Answer:** No; the high bits of the mathematical product were already lost when `a*b` was computed.

**Q45.** What is the danger of `Math.abs(x)%m` when x=`Long.MIN_VALUE`?

**Answer:** `Math.abs` remains negative, failing to produce the expected normalized residue.

## 21. Testing and Production Readiness Checklist

- [ ] Is there a range table of `int`/`long` bounds for inputs and results?
- [ ] Do all potentially overflowing additions/multiplications use `Exact`, guards, or `BigInteger`?
- [ ] Are operands cast to wider types **before** expression evaluation?
- [ ] Is `.longValue()` avoided on `BigInteger` when exactness is required?
- [ ] Are `Integer.MIN_VALUE`, `Long.MIN_VALUE`, `MAX_VALUE`, and negative values tested?
- [ ] Is intentional bit-hash wraparound separated from mathematical-result overflow?
- [ ] When using `INF`, are state meaning and **finite `<INF`** bounds clearly defined?
- [ ] Is `dist[u]!=INF` checked before relaxing?
- [ ] Are path sums reaching/exceeding the sentinel detected before addition?
- [ ] Are disconnected graphs, zero-weight edges, parallel edges, and negative edges considered?
- [ ] Do comparators use `Long.compare` instead of subtraction?
- [ ] Is modulus always positive, and inverse restricted to m>1?
- [ ] Are negative numbers normalized using `Math.floorMod` or a proved formula?
- [ ] Are all residue inputs to `addMod`/`multiplyMod` within `[0,m)`?
- [ ] Are direct `(a+b)%m` or `(a*b)%m` avoided when values approach `long` MAX?
- [ ] Does `powMod` check negative exponents and handle exponent=0, modulus=1?
- [ ] For modular division, is gcd=1 checked or a linear congruence solver used?
- [ ] If Fermat's theorem is used, is m proved prime and a not divisible by m?
- [ ] Do tests cover MIN/MAX, mod 1, large moduli, negatives, and zero outcomes?
- [ ] Are **independent** `BigInteger` and brute-force/Bellman–Ford oracles used on small cases?
- [ ] Are modular answers kept distinct from exact counts or reachability?
- [ ] Are sentinel/numeric limits documented so callers know when exceptions are thrown?
- [ ] Are expected failure cases tested, not just happy paths?
- [ ] Are performance benchmarks separated from correctness tests?

## Conclusion

Three core principles of **Integer Overflow, Infinity Sentinels, and Modular Arithmetic**:

1. **Primitive types are not unbounded integers.** Java `int`/`long` additions and multiplications can wrap; assigning to `long` too late cannot rescue an already-overflowed `int` product. Choose data bounds, `Math.*Exact`, or `BigInteger` according to the problem contract.
2. **`INF` is a special state, not a large distance you can freely add to.** Dijkstra/DP must distinguish unreachable from all finite values, guard additions beforehand, use type-safe comparators, and reject out-of-contract values.
3. **Modular arithmetic must preserve normalization and avoid intermediate overflow.** Java `%` on negative values is not always nonnegative; `(a+b)%m` and `(a*b)%m` fail on large `long`s. Use `floorMod`, guarded modular addition, binary multiplication or `BigInteger`, fast exponentiation, and gcd checks for inverses.

These practices matter not only for one problem, but for **any algorithm dealing with large costs, quantities, distances, or counts**. Boundary testing with independent oracles is the practical safeguard that catches arithmetic bugs rarely visible in small sample data.
