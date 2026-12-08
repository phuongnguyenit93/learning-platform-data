# Smallest Prime Factor (SPF) Precomputation

**Smallest prime factor precomputation** (**SPF**) uses a single integer sieve to build an array `spf[x]` for every integer `x` in a fixed domain `1..N`. For `x≥2`, `spf[x]` is **the smallest prime number dividing `x`**. Once the table is built, we factorize any `x≤N` into primes by **repeatedly dividing `x` by `spf[x]`**, instead of testing candidates sequentially from `2` to `√x`. From the same factorization, we can quickly count divisors, list divisors, compute Euler's totient `φ`, the Möbius function `μ`, divisor sum `σ`, and the counts of distinct or total prime factors.

This is a foundational technique in **Number-Theoretic Algorithms** under **Computer Science Algorithms**, especially effective for **high query volumes** over a bounded integer range. For example, suppose a problem asks 100,000 queries of "factorize `n` into primes" or "how many divisors does `n` have?" for `n≤1,000,000`. Rather than running trial division nearly from scratch on every query, we pay once to **build the SPF index** and reuse it.

This lesson presents two ways to build the table: an **Eratosthenes-style sieve** in `O(N log log N)` and a **linear (Euler) sieve** in `O(N)`, along with a proof that each composite receives its true smallest prime factor. The practical section provides **standalone Java 17+** code covering factorization, primality checks, arithmetic functions, divisor generation, and `O(N)` recurrence-based precomputation of those functions for all `n≤N`. It also highlights memory limits, overflow risks, query bounds, `0/1`/negative edge cases, and independent verification via trial division.

**Learning goals:** implement SPF both ways; understand the `spf[n]` invariant; factorize `x` into prime powers and prove complexity; derive `φ, τ, σ, μ, ω`, and `Ω`; answer batch queries from the table; recognize when `O(N)` allocation is infeasible and a different model is needed.

## 1. SPF Definition and Conventions Not to Confuse

For an integer `n≥2`, define:

**`spf(n)=min{p | p is prime and p divides n}`.**

Examples:

| n | Prime factorization | spf[n] |
|---:|---|---:|
| 2 | 2 | 2 |
| 3 | 3 | 3 |
| 4 | 2² | 2 |
| 6 | 2·3 | 2 |
| 9 | 3² | 3 |
| 15 | 3·5 | 3 |
| 25 | 5² | 5 |
| 49 | 7² | 7 |
| 60 | 2²·3·5 | 2 |
| 84 | 2²·3·7 | 2 |
| 97 | 97 | 97 |

Crucial point: **SPF is a prime**, not the "smallest positive divisor" in general. Including `1` would make `1` the smallest divisor of every positive integer and render the concept useless. SPF must be chosen strictly from **prime numbers**.

If `n` is **prime**, its only prime factor is **`n` itself**, so:

**`n≥2 is prime ⇔ spf[n]=n`.**

If `n` is composite, `spf[n]<n` and of course `spf[n]` divides `n`.

### Cases `0` and `1`

- **`n=1`:** has no prime factors; `spf(1)` **is mathematically undefined**. In a program array, we can set `spf[1]=1` as a convenient **sentinel/convention**, without treating `1` as prime.
- **`n=0`:** every prime divides `0`, so the usual unique prime factorization **does not apply**. This lesson leaves `spf[0]=0` as unused and **rejects `factorize(0)`**. Never pass `0` into `x=x/spf[x]`, which risks division by zero or an infinite loop.
- **Negative `n`:** an API can factor out `-1` and factorize `|n|` if designed for it, yet the code here **only accepts `x≥1`**. In particular, `Math.abs(Integer.MIN_VALUE)` stays negative due to overflow, so negative support cannot simply call `Math.abs` naively.

Java arrays are **0-based**; we allocate indices `0..N`, where index `0` is not a valid factorization input. Every query API in this lesson requires **`1≤x≤N`** unless stated otherwise.

## 2. Why Preprocess?

Suppose we need to factorize `x` into primes. The simplest method is **trial division**:

1. For `d` from `2` while `d·d<=x`, check if `d` divides `x`.
2. If divisible, divide repeatedly to extract `d`'s exponent.
3. Any remaining `x>1` is prime.

For **a single** `x`, this works well and requires `O(√x)` trial divisions in the worst case when `x` is a prime near the limit. For many queries, work repeats heavily.

With `Q` queries `x≤N`:

- Basic trial division: up to **`O(Q√N)`** trial checks in the worst case.
- Building an SPF table via linear sieve: **`O(N)`** preprocessing time and `O(N)` space under the standard model.
- Each factorization query via the SPF table: **`O(log x)`** divisions for `x≥2`.

Total work is bounded by:

**`O(N + Σ_i log x_i)`**,

excluding output formatting or extra per-query work. Naturally, if `Q=1` and `N` is huge, allocating the entire table can be **slower and cost far more RAM than trial division**.

This is a classic trade-off:

**Build the index once → many fast queries; in return, you must know the bound `N` and hold an `O(N)` table in memory.**

## 3. Sample SPF Array on `1..20`

Convention `spf[1]=1`. For `2..20`:

~~~text
n:       1  2  3  4  5  6  7  8  9 10
spf[n]:  1  2  3  2  5  2  7  2  3  2

n:      11 12 13 14 15 16 17 18 19 20
spf[n]: 11  2 13  2  3  2 17  2 19  2
~~~

For `n=18`, `spf[18]=2`. Divide:

~~~text
18 / 2 = 9
spf[9] = 3
 9 / 3 = 3
spf[3] = 3
 3 / 3 = 1
~~~

We get `18=2·3·3=2·3²`. There is no need to search divisors from scratch. At every step `p=spf[x]`, `p` is **an actual prime**, and the remaining `x/p` stays inside `1..N`.

### Two Output Formats for Factors

- **Flat list with multiplicity:** `[2,3,3]` for `18`.
- **List of prime–exponent pairs:** `[(2,1),(3,2)]`, written `2·3²`.

The second format is cleaner for computing arithmetic functions: each **distinct prime** is visited once. `[(p,e)]` is also the canonical form of unique prime factorization:

**`n=∏_{i=1}^k p_i^{e_i}`**, with distinct `p_i` and `e_i≥1`.

## 4. Method 1: Eratosthenes-Style Sieve Recording First SPF

We can adapt the prime sieve to record **the smallest prime factor**:

- Initialize `spf[0..N]=0`, set `spf[1]=1`.
- Iterate `p` upward from `2` to `N`.
- If `spf[p]≠0`, `p` is already marked composite; skip it as a marking prime.
- If `spf[p]==0`, `p` is an unmarked prime:
  - Set `spf[p]=p`.
  - For multiples `j=p²,p²+p,p²+2p,...≤N`, if `spf[j]==0`, set `spf[j]=p`.
- At termination, every `x≥2` has its exact SPF.

Pseudocode:

~~~text
classicSPF(N):
    spf[0..N] = 0
    spf[1] = 1

    for p = 2 .. N:
        if spf[p] != 0:
            continue       // already marked composite

        spf[p] = p         // p is prime

        if p * p > N:
            continue

        for j = p*p; j <= N; j += p:
            if spf[j] == 0:
                spf[j] = p

    return spf
~~~

### Why Start Marking at `p²`?

If `j` is a multiple of `p` and `j<p²`, then `j=p·k` with `2≤k<p`. `k` itself has a prime factor `q≤k<p`, so `j` already has a prime factor smaller than `p`. In earlier iterations below `p`, `j` was already marked before reaching `p`.

Thus starting at **`p²`** misses no composite needing `SPF=p`.

### Why Is "Assign Only If `0`" Mandatory?

If `j` has multiple prime factors, e.g., `30` is divisible by `2,3,5`, we must **preserve the first assignment in ascending prime order**:

- `p=2` pass: `spf[30]=2`.
- `p=3` or `p=5` pass: **must not overwrite**.

Blindly assigning `spf[j]=p` on every visit could leave `5`, **no longer the smallest prime factor**.

### Proof of Correctness

For any composite `x`, let `p` be its smallest prime factor. Since `x` is composite, `x≥p²` (if `x=p·q`, then `q≥p`). Hence `x` appears in `p`'s multiple loop starting at `p²`. No prime `<p` divides `x`, so before `p`'s pass, `spf[x]` has not been assigned by any smaller prime. At `p`, `spf[x]` is set to `p`. Larger primes do not overwrite it. If `x` is prime, it cannot be marked as a multiple of any smaller prime, so `spf[x]=x`.

### Complexity

Total multiple visits across primes `p≤√N` are proportional to `Σ_{p prime≤√N} N/p`, giving the standard **`O(N log log N)`** bound, plus `O(N)` for scanning indices. The `spf` array takes **`O(N)`** space.

For simplicity and readability, this is a great choice. Watch out that `p*p` can **overflow `int`** before comparing with `N`. Safely use `p≤N/p` or `(long)p*p`, as in the Java code in Section 11.

## 5. Method 2: Linear Sieve (Euler / Linear Sieve)

The linear sieve builds the SPF table in **`O(N)`** time assuming `O(1)` array reads/writes. It maintains an auxiliary list `primes` of discovered primes.

Iterate `x` upward from `2` to `N`:

1. If `spf[x]==0`, `x` is unmarked ⇒ `x` is prime. Set `spf[x]=x` and append `x` to `primes`.
2. For each prime `p` in `primes` in increasing order:
   - If **`p>spf[x]`**, break.
   - If **`x·p>N`**, break.
   - Set **`spf[x·p]=p`**.
3. Continue to `x+1`.

Pseudocode:

~~~text
linearSPF(N):
    spf[0..N] = 0
    spf[1] = 1
    primes = []

    for x = 2 .. N:
        if spf[x] == 0:
            spf[x] = x
            primes.add(x)

        for p in primes increasing:
            if p > spf[x]:
                break
            if x > N / p:
                break

            spf[x * p] = p

    return spf, primes
~~~

### What Does the Condition `p≤spf[x]` Mean?

Consider composite `v=x·p` where `p` is prime. If `p≤spf[x]`, **`x` has no prime factor smaller than `p`**, so `p` is the smallest prime factor of `v`:

**`spf[x·p]=p`.**

If `p>spf[x]`, `v` still has a smaller prime factor `spf[x]`, so setting `SPF(v)=p` would be wrong. Stopping there also avoids generating redundant `(x,p)` pairs so that every composite is produced **exactly once**.

### Why Is Every Composite Marked Exactly Once?

For any composite `v`, let `p=spf[v]` and `x=v/p`. Since `p` is the smallest prime factor of `v`, `x` has no prime factor `<p`; hence **`p≤spf[x]`**. When processing `x`, `primes` already contains `p`, and the condition permits `spf[x·p]=p`, marking `v`.

Suppose another pair `v=y·q` were also generated with `q` prime and `q≤spf[y]`. Then `q` would have to be the **smallest prime factor** of `v` (since `y` contributes no prime `<q`), forcing `q=p` and `y=v/q=x`. Hence **no two distinct pairs** can generate the same `v`.

This explains **linearity**: every composite gets its SPF assigned once, every prime is discovered once, and inner loops break early. The proper accounting is **by useful composite assignments**, not by claiming "nested `for` loops are always `O(N²)`."

### Comparing the Two Sieves

| Criterion | Eratosthenes-style SPF | Linear sieve |
|---|---|---|
| Idea | Mark multiples of each prime, keep first assignment | Generate each composite via unique `(x,p)` pair |
| Key invariant | Smaller primes assign earlier | Pair only `p≤spf[x]` |
| Time | **`O(N log log N)`** | **`O(N)`** |
| SPF space | `O(N)` | `O(N)` |
| Prime list | Optional | Required for inner loop |
| Visits per composite | Potentially multiple across factors | Single useful assignment per composite |
| Ease of verification | Easy | Moderate; requires understanding `p` bound |
| Practice | Very competitive due to cache and tight loop | Great for large preprocessing and linear multiplicative functions |

**`O(N)` does not mean the linear sieve is always faster in every environment.** While HashMap/ArrayList lookup isn't the issue in primitive arrays, `ArrayList<Integer>` for `primes` adds Java boxing overhead. The sample prioritizes readability; for peak performance, use primitive `int[] primes` and a length counter.

## 6. Fast Factorization Using SPF

Once `spf` is built for `1..N`, to factorize `x` (`1≤x≤N`):

~~~text
factorize(x):
    if x == 1: return empty list

    factors = []
    while x > 1:
        p = spf[x]
        exponent = 0
        do:
            x = x / p
            exponent++
        while x > 1 and x % p == 0

        factors.add((p, exponent))

    return factors
~~~

**Do not** re-run the sieve on every query. Just read `spf[x]` for shrinking values of `x`.

Example `x=84`:

~~~text
x=84, spf=2 -> x=42, exponent(2)=1
x=42 divide by 2 again -> x=21, exponent(2)=2
x=21, spf=3 -> x=7, exponent(3)=1
x=7,  spf=7 -> x=1, exponent(7)=1

Result: 84 = 2^2 * 3 * 7
~~~

### Why Is the Step Count `O(log x)`?

Each division of `x` by a prime `p≥2` reduces `x` by **at least half**. Thus the total number of divisions is at most `⌊log₂x⌋` (for `x≥2`, up to constant details). Grouping identical primes and emitting pairs also scales with the division count or distinct prime count.

Therefore:

- **`factorize(x)` time: `O(log x)`** worst case.
- **Output space:** `O(k)` pairs `(p,e)`, where `k` is the number of distinct primes, `k≤log₂x`.
- No need to pre-store millions of individual factorization lists for `1..N`; the single `spf` array encodes enough information to reconstruct any of them on demand.

### Why Are `p` Emitted in Ascending Order?

`spf[x]` is always the smallest prime factor of the remaining `x`. After dividing out all powers of `p`, the new `x` is no longer divisible by `p` and has no prime factor `<p` from earlier steps. Thus emitted primes appear in **ascending order**, ideal for formatting `2^a·3^b·...` and generating divisors.

### Do Not Confuse "Divisions" with "Trial Divisions"

Trial division may **test many non-dividing `d`**; SPF jumps straight to the next prime factor. The `O(log x)` bound applies to **querying and dividing after preprocessing**, not to **building SPF from scratch**.

## 7. Arithmetic Functions Derived from Factorization

Write:

**`n=p₁^{a₁}·p₂^{a₂}·...·p_k^{a_k}`**, with distinct `p_i` and `a_i≥1`.

From these `k` pairs `(p,a)`, we can compute many quantities without enumerating all divisors.

### 7.1. Number of Positive Divisors `τ(n)`

Every positive divisor of `n` has the form `p₁^{b₁}...p_k^{b_k}` with `0≤b_i≤a_i`. Each `b_i` has `a_i+1` independent choices, so:

**`τ(n)=∏_{i=1}^k(a_i+1)`.**

Example `84=2²·3·7` ⇒ `τ(84)=3·2·2=12`.

For `n=1` (empty product), `τ(1)=1`: `1` has one positive divisor, `1`.

### 7.2. Sum of Positive Divisors `σ(n)`

Each prime power `p^a` contributes the geometric sum:

**`1+p+p²+...+p^a`**.

Combining independent primes:

**`σ(n)=∏_{i=1}^k(1+p_i+...+p_i^{a_i})`.**

Example `84`:

**`σ(84)=(1+2+4)(1+3)(1+7)=7·4·8=224`.**

If using `(p^{a+1}−1)/(p−1)`, watch out for overflow when computing the power. The Java code accumulates powers using **`long` + `Math.addExact/Math.multiplyExact`**.

### 7.3. Euler's Totient Function `φ(n)`

**`φ(n)`** counts integers `k` in `1..n` with `gcd(k,n)=1`. For `n≥1`:

**`φ(n)=n∏_{p|n}(1−1/p)`**,

where the product runs over **distinct primes** `p` dividing `n`.

Exact integer calculation:

~~~text
phi = n
for each DISTINCT prime factor p:
    phi = (phi / p) * (p - 1)
~~~

Never use floating-point `phi *= (1.0−1.0/p)` and cast, which risks rounding errors. Example `84` has `p=2,3,7`:

**`φ(84)=84·(1−1/2)(1−1/3)(1−1/7)=24`.**

For `n=1`, `φ(1)=1`, since only `k=1` satisfies `gcd(1,1)=1`.

### 7.4. Möbius Function `μ(n)`

Defined for `n≥1`:

- **`μ(1)=1`**.
- If `n` is divisible by the square of any prime, **`μ(n)=0`**.
- If `n` is a product of `k` **distinct** primes, **`μ(n)=(-1)^k`**.

Examples:

- `30=2·3·5` has `3` distinct primes, square-free ⇒ **`μ(30)=−1`**.
- `84=2²·3·7` contains `2²` ⇒ **`μ(84)=0`**.
- `97` is prime ⇒ **`μ(97)=−1`**.
- `μ(1)=1`.

The Möbius function is used in **Möbius inversion**, coprime-pair counting, and inclusion–exclusion over divisors, though never apply Möbius inversion blindly without understanding the target function's relation.

### 7.5. `ω(n)` and `Ω(n)` — Two Kinds of "Prime Factor Count"

An easily confused pair of symbols:

- **`ω(n)` (lowercase omega):** number of **distinct primes** dividing `n`.
- **`Ω(n)` (uppercase Omega):** number of prime factors **with multiplicity**, i.e., sum of exponents.

For `84=2²·3·7`:

**`ω(84)=3`**, **`Ω(84)=2+1+1=4`**.

For prime `97`, both equal `1`. For `1`, both equal `0`.

For `n>1`, if `ω(n)=Ω(n)` then `n` is **square-free** (no prime appears with exponent `≥2`); under that same condition, `μ(n)` is `±1`.

### 7.6. Computing All These Functions Using SPF

Run `factorize(n)` to get each pair `(p,e)` once. In the same loop:

- Multiply `τ` by `(e+1)`.
- Multiply `σ` by the geometric sum of `p` up to `e`.
- Update `φ` via `φ/p·(p−1)`.
- If `e≥2`, set `μ=0`; otherwise flip the sign of `μ`.
- Increment `ω` by `1` per pair.
- Add `e` to `Ω`.

When only a few queries are needed, **computing these functions on demand** saves RAM compared to allocating multiple extra arrays of length `N+1`.

## 8. Enumerating All Divisors from Prime Powers

When **the list of positive divisors** of `n` is required, start from `(p,e)` pairs and initialize:

**`divisors=[1]`.**

For each prime `p` with exponent `e`:

1. Record `oldSize=divisors.size()` before adding new divisors.
2. For `a` from `1..e`:
   - Compute `power=p^a`.
   - For each element in the **first `oldSize` positions**, append `divisors[j]·power`.
3. Move to the next prime.

**Only multiply divisors present before processing `p`**, never newly added ones within the same `p` pass, or a prime power will exceed its exponent and generate duplicates.

For `84=2²·3·7`:

~~~text
Start:           [1]
After p=2,e=2:   [1, 2, 4]
After p=3,e=1:   [1, 2, 4, 3, 6, 12]
After p=7,e=1:   [1, 2, 4, 3, 6, 12,
                    7, 14, 28, 21, 42, 84]

Sort ascending:
[1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84]
~~~

The list has exactly **`τ(n)`** elements, each divisor appearing once by unique factorization. Before sorting, generation work is proportional to the divisor count. If **ascending order** is required, sorting adds **`O(τ(n) log τ(n))`**.

**Do not call divisor enumeration `O(log n)`**: the output itself can contain many integers. SPF gives fast prime factorization, whereas emitting all divisors costs **`Ω(τ(n))`** time and output space.

### Divisor Questions That Do Not Require Enumeration

If asked only "how many divisors does `n` have?", compute `τ(n)` from exponents without building a list. If asked "sum of divisors?", compute `σ(n)` without a list. When asked for sum of prime divisors or sum of proper divisors, check definitions carefully; **`σ(n)−n`** is the sum of **proper positive divisors** (excluding `n` itself), not blindly valid for `n=0`.

## 9. Precomputing `φ, τ, μ, ω, Ω` for All `n` Using SPF

When `Q` queries ask arithmetic functions across arbitrary `x≤N`, we can use `spf` to build value tables in **`O(N)`** time. This is an **extra level of preprocessing**, trading memory for `O(1)` queries.

Let **`p=spf[n]`** and **`m=n/p`** for `n≥2`. Tables at `m<n` are already computed when iterating `n` upward.

### Case `p` Still Divides `m`: `m%p==0`

When `m%p==0`, `n` has one more factor of `p` than `m`, and `p` is **already present** in `m`.

- **`φ[n]=φ[m]·p`**.
- **`μ[n]=0`** (`n` contains `p²`).
- **`ω[n]=ω[m]`** (distinct prime count stays the same).
- **`Ω[n]=Ω[m]+1`**.

If `exp[n]` is **the exponent of `spf[n]` in `n`**, then:

**`exp[n]=exp[m]+1`.**

Divisor count:

**`τ[n]=τ[m]/(exp[m]+1)·(exp[m]+2)`.**

Reason: `m` had `(exp[m]+1)` exponent choices for `p`, whereas `n` has `(exp[m]+2)`. Divide out the old factor and multiply by the new one; dividing by `(exp[m]+1)` is **exact** before multiplying.

### Case `p` Does Not Divide `m`: `m%p!=0`

When `m%p!=0`, `p` is a **brand-new** prime relative to `m`:

- **`φ[n]=φ[m]·(p−1)`**.
- **`μ[n]=−μ[m]`**.
- **`ω[n]=ω[m]+1`**.
- **`Ω[n]=Ω[m]+1`**.
- **`exp[n]=1`**.
- **`τ[n]=2·τ[m]`**.

Base values:

~~~text
phi[1] = 1
tau[1] = 1
mu[1] = 1
omega[1] = 0
Omega[1] = 0
exp[1] = 0
~~~

### Pseudocode

~~~text
for n = 2 .. N:
    p = spf[n]
    m = n / p

    if m % p == 0:
        phi[n] = phi[m] * p
        mu[n] = 0
        omega[n] = omega[m]
        Omega[n] = Omega[m] + 1
        exp[n] = exp[m] + 1
        tau[n] = (tau[m] / (exp[m] + 1)) * (exp[m] + 2)
    else:
        phi[n] = phi[m] * (p - 1)
        mu[n] = -mu[m]
        omega[n] = omega[m] + 1
        Omega[n] = Omega[m] + 1
        exp[n] = 1
        tau[n] = 2 * tau[m]
~~~

Since each `n` inspects a single `p=spf[n]` and performs `O(1)` work using already-computed `m<n`, building all tables takes **`O(N)`**.

**Warning:** if query count is small, storing 5–6 extra arrays of size `N+1` is rarely worthwhile. Computing `φ/τ/μ/ω/Ω` from `factorize(n)` in `O(log n)` uses much less RAM.

## 10. Choosing Limit `N` and Budgeting Memory

Pick **`N` as the largest query value that will use SPF**. Never choose a smaller `N` and index `spf[x]` with `x>N`; Java will throw out-of-bounds errors, or custom logic will read garbage.

### Memory Examples

A Java `int[N+1]` array takes roughly:

**`4·(N+1)` bytes** for primitive data, excluding header/alignment overhead.

- `N=1,000,000`: about **4 MB** raw data.
- `N=10,000,000`: about **40 MB** raw data.
- `N=100,000,000`: about **400 MB** raw data.

Adding `phi,tau,mu,exp,omega,Omega`, prime lists, Java object overhead, and heap headroom multiplies memory usage several times. At `N=10` million, **multiple `int` arrays** can blow memory limits even if a single `spf` array fits.

### Time Budget

- Build SPF once.
- `Q` factorization queries: total time `O(Σ log x_i)`.
- `Q` `isPrime` queries with SPF: **`O(Q)`**.
- Building `phi/tau/μ` tables: another `O(N)`, then `O(1)` per query for those functions.
- Enumerating divisors per query: total also depends on **output size**.

Never claim "the whole program runs in `O(log n)`" when it still reads `N` inputs or builds a table of size `N`.

### When `N` Is Too Large or Unknown Upfront

- For **few queries**, trial division or sieving small primes up to `√maxQuery` is often more practical.
- If `maxQuery` is large but you only need **primes in a range `[L,R]`**, consider **segmented sieve** instead of an SPF array up to `R`.
- For **factoring very large 64-bit integers**, a full `2^63` SPF array cannot be allocated; use small-prime trial division, primality tests, and algorithms like **Pollard–Rho** with appropriate safeguards.
- If queries mix values inside and outside the precomputed bound, the API must define **a clear strategy**: either reject `x>N`, or delegate to another dedicated algorithm. Never access out-of-bounds indices.

SPF is the right tool for **a bounded, allocatable domain**, not an unbounded integer factoring oracle.

## 11. Complete Java 17+: Both Sieves and Arithmetic Queries

The program below can be saved and executed standalone. It provides:

1. `SpfIndex` building the table via **linear sieve `O(N)`** and storing `primes`.
2. `classicSpf` building the table via **Eratosthenes `O(N log log N)`** for cross-checking.
3. `factorize(x)` returning a `List` of `(prime, exponent)` pairs.
4. `isPrime(x)`, `smallestPrimeFactor(x)`.
5. `totient(x)`, `divisorCount(x)`, `divisorSum(x)`, `mobius(x)`, `distinctPrimeCount(x)`, `totalPrimeFactors(x)`.
6. `divisors(x)` returning positive divisors **sorted ascending**.
7. `ArithmeticTables` precomputing `φ, τ, μ, ω, Ω` via the Section 9 recurrences.

**Contract:**

- `limit≥1` and not `Integer.MAX_VALUE`, so `limit+1` never overflows `int`. Practical RAM limits are much smaller anyway.
- Query methods accept only `x∈[1,limit]`; anything else throws `IllegalArgumentException`.
- Sets `spf[1]=1` as a **sentinel**, without treating `1` as prime.
- `factorize(1)` returns an empty list, while printing `1` displays `"1"`.
- `divisors(1)=[1]`, `φ(1)=1`, `τ(1)=1`, `σ(1)=1`, `μ(1)=1`, `ω(1)=Ω(1)=0`.
- Uses `Math.addExact/Math.multiplyExact` for divisor sums and guarded multiplications; throws `ArithmeticException` on `long` overflow instead of silently wrapping.
- `record PrimePower` uses Java 17 syntax. Requires JDK 17 or later.

Save as **`SmallestPrimeFactorDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class SmallestPrimeFactorDemo {
    private record PrimePower(int prime, int exponent) {}

    private static final class SpfIndex {
        final int limit;
        final int[] spf;
        final List<Integer> primes = new ArrayList<>();

        SpfIndex(int limit) {
            if (limit < 1 || limit == Integer.MAX_VALUE) {
                throw new IllegalArgumentException(
                        "SPF limit must be in [1, Integer.MAX_VALUE)");
            }
            this.limit = limit;
            this.spf = new int[limit + 1];
            spf[1] = 1; // 1 is NOT prime.

            for (int x = 2; x <= limit; x++) {
                if (spf[x] == 0) {
                    spf[x] = x; // x is a new prime.
                    primes.add(x);
                }

                for (int p : primes) {
                    // Each composite x*p is marked exactly once.
                    // Check division BEFORE multiplication.
                    if (p > spf[x] || x > limit / p) {
                        break;
                    }
                    spf[x * p] = p;
                }
            }
        }

        private void requireNumber(int x) {
            if (x < 1 || x > limit) {
                throw new IllegalArgumentException(
                        "Number outside SPF domain [1, limit]");
            }
        }

        int smallestPrimeFactor(int x) {
            requireNumber(x);
            return spf[x];
        }

        boolean isPrime(int x) {
            requireNumber(x);
            return x >= 2 && spf[x] == x;
        }

        List<Integer> primesUpTo(int boundary) {
            requireNumber(boundary);
            List<Integer> result = new ArrayList<>();
            for (int p : primes) {
                if (p > boundary) {
                    break;
                }
                result.add(p);
            }
            return List.copyOf(result);
        }

        List<PrimePower> factorize(int x) {
            requireNumber(x);
            List<PrimePower> factors = new ArrayList<>();

            while (x > 1) {
                int p = spf[x];
                int exponent = 0;
                do {
                    x /= p;
                    exponent++;
                } while (x > 1 && x % p == 0);

                factors.add(new PrimePower(p, exponent));
            }
            return List.copyOf(factors);
        }

        int totient(int x) {
            requireNumber(x);
            int result = x;

            for (PrimePower f : factorize(x)) {
                int p = f.prime();
                result = (result / p) * (p - 1);
            }
            return result;
        }

        int divisorCount(int x) {
            int result = 1;
            for (PrimePower f : factorize(x)) {
                result = Math.multiplyExact(
                        result, f.exponent() + 1);
            }
            return result;
        }

        int distinctPrimeCount(int x) {
            return factorize(x).size();
        }

        int totalPrimeFactors(int x) {
            int result = 0;
            for (PrimePower f : factorize(x)) {
                result += f.exponent();
            }
            return result;
        }

        int mobius(int x) {
            int result = 1;
            for (PrimePower f : factorize(x)) {
                if (f.exponent() >= 2) {
                    return 0;
                }
                result = -result;
            }
            return result;
        }

        long divisorSum(int x) {
            long result = 1L;

            for (PrimePower f : factorize(x)) {
                long term = 1L;
                long power = 1L;
                for (int e = 0; e < f.exponent(); e++) {
                    power = Math.multiplyExact(
                            power, (long) f.prime());
                    term = Math.addExact(term, power);
                }
                result = Math.multiplyExact(result, term);
            }
            return result;
        }

        List<Integer> divisors(int x) {
            List<Integer> result = new ArrayList<>();
            result.add(1);

            for (PrimePower f : factorize(x)) {
                int oldSize = result.size();
                long power = 1L;

                for (int e = 1; e <= f.exponent(); e++) {
                    power = Math.multiplyExact(
                            power, (long) f.prime());
                    for (int i = 0; i < oldSize; i++) {
                        long value = Math.multiplyExact(
                                (long) result.get(i), power);
                        result.add(Math.toIntExact(value));
                    }
                }
            }
            Collections.sort(result);
            return List.copyOf(result);
        }
    }

    // Independent alternative: mark prime multiples from p*p.
    static int[] classicSpf(int limit) {
        if (limit < 1 || limit == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid limit");
        }

        int[] spf = new int[limit + 1];
        spf[1] = 1;

        for (int p = 2; p <= limit; p++) {
            if (spf[p] != 0) {
                continue;
            }

            spf[p] = p;
            if (p > limit / p) {
                continue; // Avoid p*p overflow.
            }

            for (long j = (long) p * p;
                    j <= limit; j += p) {
                int at = (int) j;
                if (spf[at] == 0) {
                    spf[at] = p;
                }
            }
        }
        return spf;
    }

    // Optional O(N) arithmetic-function tables after SPF.
    private static final class ArithmeticTables {
        final int[] phi;
        final int[] tau;
        final int[] mu;
        final int[] exponent;
        final int[] omega;
        final int[] bigOmega;

        ArithmeticTables(SpfIndex index) {
            int n = index.limit;
            phi = new int[n + 1];
            tau = new int[n + 1];
            mu = new int[n + 1];
            exponent = new int[n + 1];
            omega = new int[n + 1];
            bigOmega = new int[n + 1];

            phi[1] = 1;
            tau[1] = 1;
            mu[1] = 1;

            for (int x = 2; x <= n; x++) {
                int p = index.spf[x];
                int m = x / p;

                if (m % p == 0) {
                    // The same prime p already occurs in m.
                    phi[x] = Math.multiplyExact(phi[m], p);
                    exponent[x] = exponent[m] + 1;
                    tau[x] = Math.multiplyExact(
                            tau[m] / (exponent[m] + 1),
                            exponent[m] + 2);
                    mu[x] = 0;
                    omega[x] = omega[m];
                    bigOmega[x] = bigOmega[m] + 1;
                } else {
                    // p is a newly introduced distinct prime.
                    phi[x] = Math.multiplyExact(
                            phi[m], p - 1);
                    exponent[x] = 1;
                    tau[x] = Math.multiplyExact(tau[m], 2);
                    mu[x] = -mu[m];
                    omega[x] = omega[m] + 1;
                    bigOmega[x] = bigOmega[m] + 1;
                }
            }
        }
    }

    private static String formatFactors(
            List<PrimePower> factors) {
        if (factors.isEmpty()) {
            return "1";
        }

        StringBuilder result = new StringBuilder();
        for (PrimePower f : factors) {
            if (result.length() > 0) {
                result.append(" * ");
            }
            result.append(f.prime());
            if (f.exponent() > 1) {
                result.append("^").append(f.exponent());
            }
        }
        return result.toString();
    }

    private static void show(SpfIndex index, int n) {
        System.out.println(
                "n=" + n
                + ": factors=" + formatFactors(index.factorize(n))
                + ", phi=" + index.totient(n)
                + ", tau=" + index.divisorCount(n)
                + ", mu=" + index.mobius(n)
                + ", omega=" + index.distinctPrimeCount(n)
                + ", Omega=" + index.totalPrimeFactors(n)
                + ", sigma=" + index.divisorSum(n));
    }

    public static void main(String[] args) {
        SpfIndex index = new SpfIndex(100);
        int[] classic = classicSpf(100);

        System.out.println(
                "Linear sieve matches classic sieve: "
                + Arrays.equals(index.spf, classic));
        System.out.println(
                "Primes <= 30: " + index.primesUpTo(30));
        System.out.println(
                "SPF[1]=" + index.smallestPrimeFactor(1)
                + ", SPF[49]=" + index.smallestPrimeFactor(49)
                + ", SPF[84]=" + index.smallestPrimeFactor(84)
                + ", SPF[97]=" + index.smallestPrimeFactor(97));

        for (int n : new int[] {1, 30, 49, 60, 84, 97}) {
            show(index, n);
        }

        System.out.println(
                "Divisors(84): " + index.divisors(84));

        ArithmeticTables tables = new ArithmeticTables(index);
        System.out.println(
                "Tables n=84: phi=" + tables.phi[84]
                + ", tau=" + tables.tau[84]
                + ", mu=" + tables.mu[84]
                + ", omega=" + tables.omega[84]
                + ", Omega=" + tables.bigOmega[84]);

        System.out.println(
                "isPrime(1)=" + index.isPrime(1)
                + ", isPrime(97)=" + index.isPrime(97)
                + ", isPrime(100)=" + index.isPrime(100));
    }
}
~~~

Compile and run on **Java 17+**:

~~~bash
javac -encoding UTF-8 SmallestPrimeFactorDemo.java
java SmallestPrimeFactorDemo
~~~

**Exact program stdout:**

~~~text
Linear sieve matches classic sieve: true
Primes <= 30: [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
SPF[1]=1, SPF[49]=7, SPF[84]=2, SPF[97]=97
n=1: factors=1, phi=1, tau=1, mu=1, omega=0, Omega=0, sigma=1
n=30: factors=2 * 3 * 5, phi=8, tau=8, mu=-1, omega=3, Omega=3, sigma=72
n=49: factors=7^2, phi=42, tau=3, mu=0, omega=1, Omega=2, sigma=57
n=60: factors=2^2 * 3 * 5, phi=16, tau=12, mu=0, omega=3, Omega=4, sigma=168
n=84: factors=2^2 * 3 * 7, phi=24, tau=12, mu=0, omega=3, Omega=4, sigma=224
n=97: factors=97, phi=96, tau=2, mu=-1, omega=1, Omega=1, sigma=98
Divisors(84): [1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84]
Tables n=84: phi=24, tau=12, mu=0, omega=3, Omega=4
isPrime(1)=false, isPrime(97)=true, isPrime(100)=false
~~~

### Reading the Outputs

**Line 1:** two **independently** implemented sieves produce identical SPF arrays across `1..100`. This is a helpful cross-check, though a single `N=100` example does not substitute for randomized tests and mathematical proof.

**Primes ≤30:** pulled directly from the linear sieve's `primes` list. `1` is excluded since `1` is not prime.

**`SPF[49]=7`:** `49=7²`, so its smallest prime factor is `7`. **`SPF[97]=97`:** primes have SPF equal to themselves. **`SPF[84]=2`:** every even number `≥2` has smallest prime factor `2`.

**`n=1`:** formatted as `"1"` by display convention, even though the `PrimePower` list is **empty**. This ensures empty-product formulas for `τ, σ, μ` evaluate cleanly to `1`.

**`n=30`:** square-free product of three distinct primes, so `μ=−1, ω=Ω=3, φ=8, τ=8`, and divisor sum `σ=72`.

**`n=49`:** contains prime square `7²`, so `μ=0`; three divisors `[1,7,49]` yield `τ=3` and `σ=57`.

**`n=60`:** `60=2²·3·5`, with `12` divisors, `φ=16`, and `σ=168`. Lowercase `omega` is `3`, uppercase `Omega` is `4`.

**`n=84`:** `84=2²·3·7`; `φ=24, τ=12, σ=224, μ=0, ω=3, Ω=4`. Divisor list prints the 12 sorted divisors accurately.

**`n=97`:** prime, with exactly two divisors `[1,97]`, `φ(97)=96`, `μ(97)=−1`, `σ(97)=98`.

**`Tables n=84`:** recurrence-based precomputation matches values computed from `factorize(84)`. For frequent `φ/τ/μ` queries, tables answer in `O(1)`.

**`isPrime`:** enforces `n≥2`, returning `false` for `n=1`, `true` for `97`, and `false` for `100`.

## 12. Common Java Overflow and Memory Hazards

### Sieve Loop and `p·x` Multiplication

In the linear sieve, write:

~~~java
if (p > spf[x] || x > limit / p) {
    break;
}
spf[x * p] = p;
~~~

`x>limit/p` is evaluated **before** `x*p`, preventing overflow when the product exceeds `limit`. Never write:

~~~java
if (x * p > limit) {
    break;
}
~~~

when `x` and `p` are `int`, because the multiplication can overflow **before the comparison**. A negative wrapped product cannot index an array.

### Loop from `p²`

In the classic sieve, use:

~~~java
if (p > limit / p) {
    continue;
}
for (long j = (long) p * p; j <= limit; j += p) {
    // ...
}
~~~

Here `p²` is widened to `long` and computed only when `p²≤limit`. Similarly, replace `i*i<=N` on `int` `i` with `i<=N/i` to avoid multiplication overflow.

### Array Size `N+1`

When `limit=Integer.MAX_VALUE`, `limit+1` overflows `int` to a negative value. The code rejects this case, yet that **is not** a guarantee of memory safety: `new int[1_000_000_001]` can still exceed RAM/heap. Budget bytes and headroom properly; `OutOfMemoryError` must be addressed via **algorithm choice, segmentation, heap sizing, or smaller domains**, not caught in a `try/catch` to continue with missing data.

### Addition and Multiplication in Arithmetic Functions

- `φ(n)≤n` and `τ(n)≤n` for `n≥1`, so for `n≤Integer.MAX_VALUE−1`, final results fit in `int`. In the code, `Math.multiplyExact` guards intermediate products against accidental formula edits.
- `σ(n)` can **exceed `n`**, so it uses **`long`**; for ranges beyond `int`, `σ` itself can exceed `long`.
- If replacing geometric sums with `(p^{a+1}−1)/(p−1)`, intermediate powers can overflow even when the true quotient is smaller.
- Never use `Math.pow(double,double)` cast to `long` for exact large-integer math, as floating-point loses precision.
- Never use `Math.abs(Integer.MIN_VALUE)` to support negatives; convert to `long` or special-case it.

### Negative Inputs and `0`

To support negative numbers, define `n=(-1)·|n|`, factorize the positive magnitude `|n|`, and handle sign output separately. For `0`, no unique finite prime factorization exists. The API intentionally rejects both to avoid ambiguity.

## 13. Invariants and Quick Proofs

### Linear Sieve Invariant

After processing `x` in ascending order, every assigned `spf` entry holds a **prime dividing that number**, and every composite generated within the domain is assigned via **a unique valid pair `(i,p)`** with `p≤spf[i]`.

For composite `v` with `p=spf[v]` and `i=v/p`, we know `spf[i]≥p`. Upon reaching `i`, `primes` contains `p`, so `v` is generated. `p≤spf[i]` ensures `p` is no greater than `i`'s smallest prime factor, making `p=spf[i·p]`. Uniqueness was proved in Section 5. Thus once `x` reaches `N`, every composite has its exact SPF, and numbers still unmarked when visited are primes.

### Factorization Invariant

At the start of each iteration, the product of recorded prime powers **times the remaining `x`** equals the initial input `n`. Taking `p=spf[x]` and dividing out `p` `e` times gives:

**`x_old = p^e·x_new`**.

Because `p` is prime and `x_new` is no longer divisible by `p`, `(p,e)` is the exact factor pair. `x` strictly decreases while `x>1`, so the loop terminates. Reaching `x=1`, the recorded pairs multiply to `n`; unique prime factorization guarantees no missing or extra factors.

### Divisor Generation Invariant

After processing the first several prime powers, the list holds **all** products `p_i^{b_i}` within the processed exponent bounds, each combination once. Adding a new prime retains the old list for `b=0`, then appends each existing product times `p^1,...,p^e` for `b>0`. Distinct exponent tuples yield distinct integers by unique factorization, preventing duplicate divisors.

### `φ,τ,μ` Table Invariant

As `n` increases, `m=n/spf[n]` is strictly smaller than `n`, so values at `m` already exist. Testing whether `p` divides `m` distinguishes **adding another copy of an existing prime `p`** from **introducing a brand-new prime**. Each recurrence in Section 9 follows directly from the prime-power product formulas, so induction on `n` proves the tables exact across the entire domain.

## 14. Independent Verification Instead of Trusting One Sieve

Two sieve variants can share the same bug via a common assumption (such as treating `1` as prime). Therefore a strong test suite includes a **trial-division oracle** and structurally independent arithmetic checks.

### 14.1. Comparing Linear Sieve vs. Classic Sieve

For a moderate test `N`, compare **every** entry:

**`spfLinear[n]==spfClassic[n]`** for all `n∈[1,N]`.

Check individually:

- `spf[1]==1` by convention.
- `spf[2]==2`.
- `spf[n]≤n`, divides `n`, and is prime for all `n≥2`.
- If `spf[n]==n`, `n` is prime according to an independent oracle.
- For every composite, SPF must be strictly less than `n`.

### 14.2. Trial-Division Oracle

For each `n≥2`, test `d` from `2` to `√n` to find **the first positive divisor**:

~~~text
trialSPF(n):
    for d = 2 .. floor(sqrt(n)):
        if n % d == 0:
            return d
    return n
~~~

This oracle is independent of any sieve on small inputs. The first divisor `d` dividing `n` must be prime: if `d` were composite, it would have a smaller divisor `<d`, contradicting `d` being the smallest divisor from `2`.

Compare `spf[n]` against this oracle on random values, squares of primes, composites with large prime factors, and primes near `N`.

### 14.3. Verifying Factorization

For small `n`:

1. Run `factorize(n)` from SPF.
2. Run independent trial division to produce `(p,e)` pairs.
3. Compare pairs in exact order.
4. Multiply `p^e` back in **`long`** and verify equality with `n`.
5. Verify every `p` is prime and strictly increasing.

Mandatory cases include `n=1`, `n=2`, `n=p^a`, `n=p·q`, and numbers with many distinct primes.

### 14.4. Verifying `φ` and Counting Functions

For `n` up to a small threshold, avoid reusing prime-power formulas as the oracle:

- **`φ(n)`**: count directly all `i∈[1,n]` with `gcd(i,n)==1`.
- **`τ(n)`**: count directly all `i∈[1,n]` with `n%i==0`.
- **`σ(n)`**: sum directly those divisors `i`.
- **`μ(n)`**: verify via independent trial-division factorization and the square-free definition.
- **`ω(n),Ω(n)`**: count from the trial-division prime factor list.

For larger test `N`, verify that the entire precomputed `phi/tau/mu` tables **match** the per-`n` `factorize` results, and cross-check smaller `n` against the brute-force oracle. This three-tier validation catches both recurrence bugs and sieve bugs.

### 14.5. Reference Verification Suite

A thorough reference test suite can set `N=120,000` and:

- Compare **every element** of linear SPF against classic SPF across `1..120,000`.
- Compare **15,000** randomly chosen numbers against trial-division factorization.
- Compare **2,200** small numbers against `φ` via GCD and `τ/σ` via direct divisor scanning.
- Compare all **120,000** table entries of `φ, τ, μ, ω, Ω` against values derived from prime powers.
- Assert fixed cases: `30, 49, 60, 84, 97`, and `n=1`.

**Do not test only a few even examples:** many bugs surface only on squares of large primes, numbers with many factors, or near boundary `N`.

## 15. Application Problems

### 15.1. Counting Numbers in `[1,N]` with Exactly `k` Divisors

Given `τ[n]`, scan `1..N` once to build a frequency table:

~~~text
frequency[k] = count of n in [1,N] with tau[n] == k
~~~

Each query for `k` answers in `O(1)` after `O(N)` preprocessing. For a single `k`, count directly from `τ` without storing `frequency`.

### 15.2. Square-Free Numbers in a Range

An integer `n≥1` is square-free if no prime square `p²` divides it. For `n>1`:

**`μ(n)≠0 ⇔ n is square-free`.**

Build a prefix count:

**`prefixSquareFree[i]=prefixSquareFree[i−1]+[μ(i)≠0]`**.

Query the square-free count in `[L,R]` via:

**`prefixSquareFree[R]−prefixSquareFree[L−1]`**,

for `1≤L≤R≤N`. Remember `μ(1)=1`, so `1` counts as square-free.

### 15.3. Primes in a Range

From `isPrime[n]=(n≥2 && spf[n]==n)`, build:

**`primePrefix[i]=primePrefix[i−1]+[isPrime(i)]`**.

Primes in `[L,R]` equal the difference of two prefix sums. Do not include `1` as prime.

### 15.4. Counting Prime Factors with Multiplicity

With `Ω(n)`, a problem asking for "total prime factors counting multiplicity" returns `Ω[n]`. If it asks "how many distinct primes," use `ω[n]`. `84` is a great sanity check: `Ω=4`, `ω=3`.

### 15.5. Factorizing Multiple Numbers to Compute LCM/GCD

When processing many numbers `≤N`, factorize each into `(p,e)` pairs. For GCD, each prime's exponent is the **min** across inputs (missing prime means exponent `0`); for LCM, it is the **max**. For just a couple of large numbers, direct Euclidean GCD is usually faster than factoring, so do not force SPF everywhere. When computing LCM as `a/gcd(a,b)*b`, still check multiplication overflow.

### 15.6. Multiple Queries Over the Same Bound

If a problem has multiple test cases sharing `N`, build the SPF table **once outside the test loop**. If test cases have varying known limits `N`, build once for `maxN`; never reallocate and rebuild the sieve repeatedly when one shared table fits.

## 16. When Is SPF the Right Tool?

| Scenario | Recommended choice |
|---|---|
| Many factorization queries, all `x≤N` and `N` fits in RAM | SPF precomputation |
| `N` fits in RAM, need `φ/τ/μ/ω/Ω` for all `n` | SPF + `O(N)` arithmetic tables |
| Only need primes `≤N` | Boolean/`BitSet` Sieve of Eratosthenes can be leaner |
| Very small `Q`, one huge `x` | Trial division or dedicated factorization |
| Primality queries on large 64-bit numbers | Dedicated primality test, never allocate SPF up to `2^63` |
| Finding primes in `[L,R]` far from `0` | Segmented sieve |
| `N` in hundreds of millions, tight heap | Measure real RAM; consider compact storage or another model |
| Only divisors of a couple numbers | Trial division + divisor generation from prime factors |
| `N≤1` | `spf[1]` convention; no primes; `factorize(1)` is empty |
| Queries with `x>N` | Reject cleanly or delegate to another method |

**Reminder:** SPF is not a data structure for "all natural numbers" without bound. It covers **a closed finite domain**, and values outside it have no valid entries.

## 17. Common Pitfalls

1. **Treating `1` as prime:** wrong even though `spf[1]=1` by convention.
2. **Factorizing `n=0` via `while n>1` or dividing by `spf[0]`:** `0` has no finite prime factorization like `n>0`.
3. **Forgetting the array needs `N+1` elements:** index `N` is valid, and `new int[N]` lacks slot `N`.
4. **Using `int` `p*p` when `N` is large:** overflows before the bound check.
5. **Using `int` `x*p` before the bound check in the linear sieve:** wraps negative and causes invalid indexing.
6. **Omitting `p≤spf[x]` in the linear sieve:** composites get assigned repeatedly or receive non-minimal prime factors.
7. **Overwriting `spf[j]` in the classic sieve when already nonzero:** loses the smallest-factor property.
8. **Marking from `2p` instead of `p²` in the classic sieve:** still works if keeping first assignment, but repeats redundant visits without the standard optimization.
9. **Forgetting `spf[p]=p` for prime `p`:** primes remain `0` after sieving.
10. **Concluding `spf[x]==x` means prime when `x=1`:** must require `x≥2`.
11. **Assuming `x` is prime just because `spf[x]==0` after building:** a finished table must have `spf[x]≠0` for all `x≥2`.
12. **Calling `factorize(x)` beyond `N`:** causes out-of-bounds access or reads `0`.
13. **Not dividing `x` after reading `p`:** `while` loop never reaches `1`.
14. **Not grouping repeated divisions by `p` into an exponent:** yields prime factors yet makes `τ, μ`, and `σ` harder.
15. **Dividing once and moving on immediately:** loses exponents when `p²` divides `n`.
16. **Counting `1` as a prime factor:** corrupts `ω, Ω, μ`, and `φ`.
17. **Computing divisor count as `Σ(a_i+1)`:** must multiply `∏(a_i+1)`.
18. **Computing `σ` as just the sum of prime factors:** sigma is the sum of **all positive divisors**, using geometric series products.
19. **Computing `φ` via floating-point multiplication and casting to `int`:** introduces rounding bugs.
20. **Computing `μ` by counting repeated factors and flipping sign:** any `p²` must return `0`.
21. **Confusing `ω` with `Ω`:** for `84`, they are `3` and `4`, not identical.
22. **Forgetting `n=1` in `φ,τ,σ,μ`:** all four equal `1`, while `ω=Ω=0`.
23. **Multiplying newly appended elements within the same prime pass when generating divisors:** creates excessive powers and duplicates.
24. **Claiming enumerating `τ(n)` divisors takes `O(log n)`:** the output itself already has `τ(n)` elements.
25. **Not sorting when ascending divisors are required:** power generation order is not sorted.
26. **Using `int` for `sigma` or intermediate powers without overflow checks:** divisor sums can exceed `n`.
27. **Claiming linear sieve is `O(N²)` because of two nested loops:** ignores early breaks and unique composite generation.
28. **Calling the classic sieve `O(N)` without proof:** the multiple-marking sieve is `O(N log log N)`.
29. **Inferring linear build time from `O(N)` space:** time and space bounds are separate.
30. **Preprocessing a huge `N` for a single query:** wastes time and RAM.
31. **Keeping too many unnecessary `O(N)` arrays:** `phi/tau/mu/omega` arrays quickly multiply RAM usage.
32. **Rebuilding the sieve for each test case:** repeats preprocessing needlessly.
33. **Ignoring `N+1` overflow when `N=Integer.MAX_VALUE`:** creates a negative array length.
34. **Using `Math.abs(Integer.MIN_VALUE)` to support negatives:** remains negative due to overflow.
35. **Assuming segmented sieve provides SPF for all integers up to `R`:** it solves prime-range queries under a different model.
36. **Skipping prime-square test cases:** `49,121,169` catch `p²` marking bugs.
37. **Testing only even numbers:** misses bugs where the smallest prime factor is `3,5,7...`.
38. **Not testing primes near `N`:** misses forgetting `spf[p]=p`.
39. **Comparing two sieves without an independent oracle:** both might share the same boundary or convention bug.
40. **Treating every number-theory problem as an SPF problem:** GCD, modular exponentiation, and primality for huge numbers have better tools.

## 18. Practice Exercises

**Exercise 1 — Write classic sieve.** Build `spf[1..100]` using multiple marking starting at `p²`. Print `spf` of `1,2,49,60,97,100` and compare with the linear sieve.

**Exercise 2 — Prove linearity.** For composite `n`, let `p=spf[n], x=n/p`. Prove `p≤spf[x]`, and explain why `(x,p)` is the unique pair generating `n` in the linear sieve.

**Exercise 3 — Multi-query divisor count.** Given `N≤10⁶` and `Q≤10⁵`, build SPF once; for each query `n`, factorize and return `τ(n)`. Compare against testing all `d≤√n`.

**Exercise 4 — Square-free prefix.** Use `μ[n]` to build a prefix count and return the square-free count in `[L,R]`. Note `1` is square-free, and `0` is outside the domain.

**Exercise 5 — Sum of proper divisors.** Write `properDivisorSum(n)=σ(n)−n` for `n≥1`. Test `n=6` (`1+2+3=6`) and `n=28` (`1+2+4+7+14=28`), and explain perfect numbers.

**Exercise 6 — Factorize `360`.** Verify `360=2³·3²·5`, derive `τ(360)=4·3·2=24`, `φ(360)=96`, `μ(360)=0`, `ω(360)=3`, `Ω(360)=6`. Use both independent sieves to confirm `spf(360)=2`.

**Exercise 7 — Optimize prime storage.** Replace boxed `List<Integer> primes` with `int[]` and a `primeCount`. Measure build time and peak memory at `N=10⁶` and `10⁷`; explain why empirical ratios may differ from Big-O ratios.

**Exercise 8 — Divisor-count frequencies.** Use the `τ` table to count how many `n≤N` have exactly `k` divisors, and compute prefix counts over `k` for multiple queries.

**Exercise 9 — Distinct prime divisors.** Given `n`, return its **unique** prime divisors in ascending order. Compare with `factorize(n)` and explain the difference from a list with multiplicity.

**Exercise 10 — Huge range.** Suppose a problem requires factoring a few 64-bit numbers up to `10¹⁸`. Explain why allocating SPF up to `10¹⁸` is impossible and propose a workflow combining primality testing and suitable factorization, without assuming trial division up to `√n` is always fast enough.

## 19. Pre-Submission Checklist

- Did you pick `N` from the **actual query limit** and budget RAM for an `N+1` array?
- For `n≥2`, is `spf[n]` strictly **the smallest prime dividing `n`**?
- Did you make clear `spf[1]=1` while **`isPrime(1)=false`**?
- Do you reject `factorize(0)`, negative values, or `x>N` if unsupported?
- Does the classic sieve iterate primes ascending, mark from `p²`, and assign `spf[j]` only when `0`?
- Does the linear sieve check **`p≤spf[x]`** and **`x≤N/p`** before multiplying?
- Did you test prime squares like `4,9,25,49,121`?
- Did you test large primes near `N` to verify `spf[p]=p`?
- Does `factorize` divide out the full exponent of `p` before advancing?
- For `n=1`, is the factor list empty while `φ,τ,σ,μ=1` and `ω,Ω=0`?
- Did you distinguish **distinct** prime count `ω` from prime factors **with multiplicity** `Ω`?
- Does `τ` multiply `(e+1)` and `σ` multiply geometric sums?
- Is `φ` computed with integer arithmetic, processing each distinct prime once?
- Does `μ` return `0` whenever any prime factor has exponent `≥2`?
- When generating divisors, do you fix `oldSize` before multiplying by new prime powers?
- If ascending divisors are needed, did you sort and account for output cost?
- When precomputing `φ/τ/μ`, do you use `m=n/spf[n]` with both `m%p` branches right?
- Did you guard `p*p`, `x*p`, `N+1`, and divisor sums against overflow?
- Did you evaluate whether `Q` is large enough to amortize `O(N)` SPF construction?
- If `N` is too large, did you consider trial division, segmented sieve, or another factorization method?
- Did you cross-check the table against **an independent trial-division oracle** and verify `φ` via GCD on small `n`?
- Did you test `1, 2`, primes, square-free numbers, prime powers, and composites with multiple distinct primes?

**Conclusion:** **Smallest prime factor (SPF) precomputation** turns factorizing many numbers in a bounded domain into **array lookups and repeated divisions**, replacing repeated trial division per query. The Eratosthenes-style sieve builds SPF in `O(N log log N)`; the linear sieve uses `p≤spf[x]` to produce each composite exactly once and achieves `O(N)` time. From `n=∏p_i^{a_i}`, we rapidly derive `τ, σ, φ, μ, ω, Ω` and enumerate all divisors; for high query volumes, those functions can also be precomputed in `O(N)` via recurrences. Success depends on preserving primality invariants, handling `0/1` and query bounds properly, preventing multiplication/indexing overflow, accounting for output size, and choosing an `N` small enough to store efficiently.
