# Applying Convolution to Pair Counting and Sum Distributions

## 1. Motivation: From Two Sequences to All Possible Sums

Given two integer arrays A and B, for every integer `s`, count the number of **index pairs** `(i,j)` with `i` in A and `j` in B such that `A[i]+B[j]=s`. Two elements sharing the same value at different indices count as distinct choices. If `|A|=n` and `|B|=m`, there are `n*m` total pairs.

Example: `A=[-1,0,0,2]` and `B=[0,1,1]`. The counts by sum `s` are:

| s | -1 | 0 | 1 | 2 | 3 |
|---:|---:|---:|---:|---:|---:|
| Pair count | 1 | 4 | 4 | 1 | 2 |

Check: `1+4+4+1+2=12=4*3`. Sum `s=0` has 4 pairs: 2 pairs from `-1+1` and 2 pairs from `0+0`. Convolution builds the **entire sum distribution** at once instead of computing each `s` separately.

## 2. Histograms, Generating Polynomials, and the Convolution Formula

Let `fA[x]` be the frequency of value `x` in A, and similarly `fB[y]` in B. The number of pairs summing to `s` is:

**C[s] = sum over all x of fA[x] * fB[s-x].**

For a pair summing to `s` whose first element equals `x`, the second must equal `s-x`; there are `fA[x]` ways to pick the first index and `fB[s-x]` ways to pick the second. Groups for different `x` are disjoint, so summing gives the exact pair count.

When values are non-negative, write generating polynomials `F_A(z)=sum fA[x]*z^x` and `F_B(z)=sum fB[y]*z^y`. The coefficient of `z^s` in `F_A(z)*F_B(z)` is precisely `C[s]`.

In array algorithms, if `a` has length p and `b` has length q, their linear convolution `c` has length `p+q-1`:

**c[k] = sum a[i]*b[j] with i+j=k.**

This is polynomial multiplication, **not element-wise multiplication at matching indices**.

### 2.1. Coefficient-by-Coefficient Multiplication Example

The shifted histogram of A is `[1,2,0,1]` for values `-1,0,1,2`. The histogram of B is `[1,2]` for values `0,1`. Multiplying:

```text
a=[1,2,0,1], b=[1,2]
c=[1,4,4,1,2]

c[0]=1*1=1
c[1]=1*2+2*1=4
c[2]=2*2+0*1=4
c[3]=0*2+1*1=1
c[4]=1*2=2
```

Result index `k` corresponds to sum `s = min(A)+min(B)+k`. Here the offset is `-1`, so `c[1]` corresponds to sum `0`.

### 2.2. Negative Numbers and Origin Shifting

With `minA=min(A)` and `maxA=max(A)`, create `a[i]` holding the frequency of `minA+i` for `i` from 0 to `maxA-minA`, and similarly for B. Result `c[k]` corresponds to sum **`minA+minB+k`**. Compute offsets and sums in `long` to avoid overflow when `int` elements have large magnitudes.

Shifting avoids negative array indices. However, if `min=-10^9` and `max=10^9`, a dense histogram would be enormous despite having only a few elements. When the value span is huge and sparse, use a sparse `Map`; never allocate billion-element arrays.

## 3. Three Pair-Counting Variants You Must Not Conflate

### 3.1. Pairs Across Two Distinct Arrays

`Cross(A,B)`: `(i,j)` with `i` in A and `j` in B. The convolution `fA*fB` is the direct answer; `sum c[s] = |A|*|B|`. If A or B is empty, the distribution is empty and the total pair count is 0.

### 3.2. Ordered Pairs Within a Single Array

For array X of length n, `C=f*f` counts **all pairs `(i,j)`**, including `i=j` and both orderings `(i,j)` and `(j,i)`. The sum of all coefficients is `n^2`, not `n(n-1)/2`.

### 3.3. Unordered Pairs of Distinct Indices `i<j`

The diagonal `i=j` contributes once at sum `2*X[i]`. Let `D[s]` be the count of indices `i` with `2*X[i]=s`. Whenever a value `v` appears `f[v]` times, **`D[2*v]+=f[v]`**, not just adding 1 once.

After subtracting D from C, every pair of distinct indices still appears twice (in both orders), so:

**U[s] = (C[s] - D[s]) / 2**.

`U[s]` counts pairs `i<j`, with total `sum U[s] = n(n-1)/2`. Every `C[s]-D[s]` **must be even**, providing a handy invariant to catch bugs.

### 3.4. Example with Duplicate Elements

`X=[1,1,2,3]`, histogram `f=[2,1,1]` at values `1,2,3`.

```text
Sum s                       2  3  4  5  6
C=f*f (includes i=j)        4  4  5  2  1
D (only i=j)                2  0  1  0  1
C-D                         2  4  4  2  0
U=(C-D)/2                   1  2  2  1  0
```

The `i<j` distribution is `{2=1, 3=2, 4=2, 5=1}`, totaling 6 pairs. Two `1`s at **different indices** still form a valid pair summing to 2. Asking for **distinct values** is a different problem from asking for **distinct indices**.

## 4. Sum Distributions of Random Variables

If two random variables X and Y are **independent** and integer-valued, with PMFs `pX[k]=P(X=k)` and `pY[k]=P(Y=k)`, then:

`P(X+Y=s)=sum pX[k]*pY[s-k].`

This is still convolution, except coefficients are real probabilities whose sum equals 1 for valid PMFs. For example, if X has probabilities `(0.5,0.5)` on `0,1` and Y has `(0.25,0.75)`:

```text
P(X+Y=0)=0.125
P(X+Y=1)=0.500
P(X+Y=2)=0.375
Total=1.000
```

**Independence is essential in this formula when only marginal distributions are known.** If X and Y are dependent, you need the joint distribution `P(X=x,Y=y)`. Modular integer NTT cannot directly compute real probabilities; use direct real convolution or error-bounded FFT instead.

## 5. Direct O(p*q) Convolution

```text
c = zero array of length p+q-1
for i=0..p-1:
    for j=0..q-1:
        c[i+j] += a[i]*b[j]
```

Time complexity is `O(p*q)`, and output memory is `O(p+q)`. This algorithm is trivial to prove, has zero floating-point error, fits small inputs well, and serves as an oracle for fast transforms. Using `Math.multiplyExact`/`Math.addExact` on `long` in Java catches overflow instead of silently corrupting counts.

For many sum queries `s`, precomputing `c` answers each query in O(1). If only **one** target sum `s` is needed, a frequency `HashMap` over B plus one pass over A summing `freqB[s-A[i]]` runs in expected O(n+m), usually simpler than building the full convolution.

## 6. NTT: Accelerating Convolution While Proving Exactness

**NTT** (Number Theoretic Transform) performs an FFT-like transform in the finite field modulo a prime. Transforming, multiplying pointwise, and inverting produces the convolution **modulo P**.

The code picks **`P=998244353`**, primitive root 3, supporting power-of-2 transform lengths `N<=2^23`. To compute **linear convolution** of arrays of lengths `p` and `q`, zero-pad to `N>=p+q-1`; insufficient padding computes cyclic convolution and mixes unrelated sums.

Steps: (1) copy/pad `a,b`; (2) forward NTT; (3) pointwise multiply modulo P; (4) inverse NTT and scale by `N^{-1} mod P`; (5) slice the first `p+q-1` coefficients.

### 6.1. One Modulus Does Not Automatically Yield Exact Counts

If a true count equals `P+7`, single-modulus NTT returns `7`. Therefore **never** treat residues as exact counts without a bound.

For two non-negative histograms, every count is `<= totalA*totalB = |A|*|B|`. The sufficient condition **`|A|*|B| < P`** guarantees every coefficient lies in `[0,P-1]` and is thus recovered exactly by a single modulus. This bound is conservative, simple, and safe.

In the code, `convolveNTTExact` rejects inputs lacking this bound or exceeding valid N. `convolveExact` uses NTT only when certified safe, falling back to exact `long` direct convolution otherwise (which can be slower). To combine speed and exactness for huge counts, use **multiple NTT primes + CRT** with a modulus product exceeding the bound, or suitable arbitrary-precision arithmetic.

### 6.2. Modular Multiplication and `long`

Both residues are `<998244353`, so their product is `<10^18 < Long.MAX_VALUE (~9.22*10^18)`; `long` multiplication before `% P` is safe. Note this proves only that **residue products do not overflow**, not that true counts stay below P.

### 6.3. Complexity

For histograms of lengths `p, q` and power-of-2 `N>=p+q-1`: NTT takes `O(N log N)` time and `O(N)` memory; schoolbook takes `O(p*q)` time and `O(p+q)` memory. Building histograms takes `O(|A|+|B|+p+q)`. If falling back to schoolbook when `totalPairs>=P`, do not claim the overall method runs in `O(N log N)` for all inputs.

## 7. Choosing an Algorithm Based on Value Domain

**Dense histogram:** suitable for narrow value ranges, even with negatives; fast for many sum queries.

**Sparse Map:** when distinct values are few yet spread far apart, store frequencies in `Map<Long,Long>` and multiply distinct key pairs in `O(uA*uB)` into an output map, avoiding allocation of `max-min+1`.

**Two-sum HashMap:** best when querying a single target sum instead of the full distribution.

**Real FFT:** handles floating-point weights with roundoff error; for large exact integer counts, prefer NTT+CRT or schoolbook/`BigInteger`.

**Modular NTT:** strictly distinguish **modulo-P counts** from **exact counts**. For non-negative frequency arrays, bounding total pairs makes exactness easy to verify.

## 8. Program Contract

The Java 17 program below accepts `int[]` arrays, stores sums as `long`, and stores frequencies/pair counts as `long`. Dense histograms cap span at **`max-min+1<=100000`** to prevent out-of-memory errors. Wider sparse spans throw `IllegalArgumentException` advising sparse counting; this is a demo policy, not a mathematical limit of convolution.

API:

- `cross(A,B)` counts index pairs across two arrays;
- `orderedAll(X)` counts all `(i,j)`, including self-pairs `i=j`;
- `unorderedDistinct(X)` returns `i<j` counts by subtracting the diagonal and halving;
- `Distribution.get(sum)` queries a single sum using the offset;
- `convolveNaive` and `convolveNTTExact` enable independent verification of coefficient multiplication;
- `TreeMap` oracle loops directly over **original array indices**, independent of histograms.

To verify NTT accuracy, the demo generates length-128 histograms with entries in `0..3` whose frequency product stays below `MOD`, comparing 180 NTT runs against schoolbook.

## 9. Complete Java 17+ — `PairSumConvolutionDemo`

Create `PairSumConvolutionDemo.java`. Runs on JDK 17 or later with no external libraries.

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.StringJoiner;
import java.util.TreeMap;

public final class PairSumConvolutionDemo {
    private PairSumConvolutionDemo() {}

    static final long MOD = 998_244_353L;
    static final long ROOT = 3L;
    static final int MAX_NTT_N = 1 << 23;
    static final int MAX_WIDTH = 100_000;

    public record Distribution(long offset, long[] count) {
        public long get(long sum) {
            long index = sum - offset;
            if (index < 0 || index >= count.length) return 0;
            return count[(int) index];
        }

        public long total() {
            long result = 0;
            for (long x : count) result = Math.addExact(result, x);
            return result;
        }

        @Override
        public String toString() {
            StringJoiner out = new StringJoiner(", ", "{", "}");
            for (int i = 0; i < count.length; i++) {
                if (count[i] != 0) {
                    out.add((offset + i) + "=" + count[i]);
                }
            }
            return out.toString();
        }
    }

    private record Hist(long min, long[] freq) {}

    private static Hist histogram(int[] data) {
        Objects.requireNonNull(data, "data");
        if (data.length == 0) return new Hist(0, new long[0]);

        int lo = data[0], hi = data[0];
        for (int x : data) {
            lo = Math.min(lo, x);
            hi = Math.max(hi, x);
        }

        long width = (long) hi - (long) lo + 1;
        if (width > MAX_WIDTH) {
            throw new IllegalArgumentException(
                "value span too wide: use sparse counting"
            );
        }

        long[] freq = new long[(int) width];
        for (int x : data) {
            freq[(int) ((long) x - lo)]++;
        }
        return new Hist(lo, freq);
    }

    private static long sumNonnegative(long[] a) {
        long result = 0;
        for (long x : a) {
            if (x < 0) throw new IllegalArgumentException(
                "frequency must not be negative"
            );
            result = Math.addExact(result, x);
        }
        return result;
    }

    public static long[] convolveNaive(
            long[] a, long[] b) {
        if (a.length == 0 || b.length == 0) return new long[0];

        int size = Math.addExact(a.length, b.length - 1);
        long[] c = new long[size];

        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                long term = Math.multiplyExact(a[i], b[j]);
                c[i + j] = Math.addExact(c[i + j], term);
            }
        }
        return c;
    }

    private static long power(long base, long exp) {
        long result = 1;
        while (exp > 0) {
            if ((exp & 1) != 0) {
                result = result * base % MOD;
            }
            base = base * base % MOD;
            exp >>= 1;
        }
        return result;
    }

    private static void transform(long[] a, boolean inverse) {
        int n = a.length;

        // Bit-reversal permutation.
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>= 1;
            }
            j ^= bit;

            if (i < j) {
                long tmp = a[i]; a[i] = a[j]; a[j] = tmp;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            long wlen = power(ROOT, (MOD - 1) / len);
            if (inverse) wlen = power(wlen, MOD - 2);

            for (int start = 0; start < n; start += len) {
                long w = 1;
                int half = len >> 1;

                for (int j = 0; j < half; j++) {
                    long u = a[start + j];
                    long v = a[start + j + half] * w % MOD;

                    long add = u + v;
                    if (add >= MOD) add -= MOD;

                    long sub = u - v;
                    if (sub < 0) sub += MOD;

                    a[start + j] = add;
                    a[start + j + half] = sub;
                    w = w * wlen % MOD;
                }
            }
        }

        if (inverse) {
            long invN = power(n, MOD - 2);
            for (int i = 0; i < n; i++) {
                a[i] = a[i] * invN % MOD;
            }
        }
    }

    // Exact only after proving every coefficient < MOD.
    public static long[] convolveNTTExact(
            long[] a, long[] b) {
        if (a.length == 0 || b.length == 0) return new long[0];

        int needed = Math.addExact(a.length, b.length - 1);
        long countA = sumNonnegative(a);
        long countB = sumNonnegative(b);

        if (countA == 0 || countB == 0) {
            return new long[needed];
        }
        if (countA > (MOD - 1) / countB) {
            throw new IllegalArgumentException(
                "one NTT modulus cannot certify exact counts"
            );
        }

        int n = 1;
        while (n < needed && n < MAX_NTT_N) n <<= 1;
        if (n < needed) {
            throw new IllegalArgumentException(
                "NTT length exceeds 2^23"
            );
        }

        long[] fa = new long[n];
        long[] fb = new long[n];
        for (int i = 0; i < a.length; i++) fa[i] = a[i] % MOD;
        for (int i = 0; i < b.length; i++) fb[i] = b[i] % MOD;

        transform(fa, false);
        transform(fb, false);

        for (int i = 0; i < n; i++) {
            fa[i] = fa[i] * fb[i] % MOD;
        }

        transform(fa, true);
        return Arrays.copyOf(fa, needed);
    }

    private static long[] convolveExact(
            long[] a, long[] b) {
        if (a.length == 0 || b.length == 0) return new long[0];

        int size = Math.addExact(a.length, b.length - 1);
        if (size <= 128) return convolveNaive(a, b);

        long countA = sumNonnegative(a);
        long countB = sumNonnegative(b);

        int n = 1;
        while (n < size && n < MAX_NTT_N) n <<= 1;

        if (countB > 0
                && countA <= (MOD - 1) / countB
                && n >= size) {
            return convolveNTTExact(a, b);
        }

        // Exact fallback, possibly slower than NTT.
        return convolveNaive(a, b);
    }

    public static Distribution cross(int[] a, int[] b) {
        Hist ha = histogram(a);
        Hist hb = histogram(b);

        if (ha.freq().length == 0 || hb.freq().length == 0) {
            return new Distribution(0, new long[0]);
        }

        return new Distribution(
            ha.min() + hb.min(),
            convolveExact(ha.freq(), hb.freq())
        );
    }

    public static Distribution orderedAll(int[] x) {
        Hist h = histogram(x);
        if (h.freq().length == 0) {
            return new Distribution(0, new long[0]);
        }

        return new Distribution(
            2L * h.min(),
            convolveExact(h.freq(), h.freq())
        );
    }

    // Count index pairs i<j (no self-pair, no double-order).
    public static Distribution unorderedDistinct(int[] x) {
        Hist h = histogram(x);
        if (h.freq().length == 0) {
            return new Distribution(0, new long[0]);
        }

        long[] c = convolveExact(h.freq(), h.freq());

        // Remove diagonal (i,i) at sum 2*x[i].
        for (int i = 0; i < h.freq().length; i++) {
            c[2 * i] -= h.freq()[i];
        }

        for (int i = 0; i < c.length; i++) {
            if (c[i] < 0 || (c[i] & 1) != 0) {
                throw new AssertionError(
                    "diagonal/parity invariant failed"
                );
            }
            c[i] /= 2;
        }

        return new Distribution(2L * h.min(), c);
    }

    // Oracle: loop over original indices, not histograms.
    private static Map<Long, Long> bruteCross(
            int[] a, int[] b) {
        Map<Long, Long> out = new TreeMap<>();
        for (int x : a) {
            for (int y : b) {
                out.merge((long) x + y, 1L, Long::sum);
            }
        }
        return out;
    }

    private static Map<Long, Long> bruteUnordered(int[] x) {
        Map<Long, Long> out = new TreeMap<>();
        for (int i = 0; i < x.length; i++) {
            for (int j = i + 1; j < x.length; j++) {
                out.merge((long) x[i] + x[j], 1L, Long::sum);
            }
        }
        return out;
    }

    private static void verify(
            Distribution actual,
            Map<Long, Long> expected, long total) {
        for (Map.Entry<Long, Long> e : expected.entrySet()) {
            if (actual.get(e.getKey()) != e.getValue()) {
                throw new AssertionError(
                    "wrong sum=" + e.getKey()
                );
            }
        }
        if (actual.total() != total) {
            throw new AssertionError("wrong total pairs");
        }
    }

    public static void main(String[] args) {
        int[] a = {-1, 0, 0, 2};
        int[] b = {0, 1, 1};
        int[] x = {1, 1, 2, 3};

        Distribution ab = cross(a, b);
        Distribution all = orderedAll(x);
        Distribution unique = unorderedDistinct(x);

        System.out.println("Cross A x B: " + ab);
        System.out.println("Cross total=" + ab.total());
        System.out.println("Cross sum=0: " + ab.get(0));
        System.out.println("Ordered all X: " + all);
        System.out.println("Ordered total=" + all.total());
        System.out.println("Unordered i<j X: " + unique);
        System.out.println("Unordered total=" + unique.total());
        System.out.println(
            "Empty cross: " + cross(new int[0], b)
        );

        verify(ab, bruteCross(a, b), 12);
        verify(unique, bruteUnordered(x), 6);

        Random random = new Random(416L);

        for (int trial = 0; trial < 2_500; trial++) {
            int[] left = new int[random.nextInt(9)];
            int[] right = new int[random.nextInt(9)];

            for (int i = 0; i < left.length; i++) {
                left[i] = random.nextInt(11) - 5;
            }
            for (int j = 0; j < right.length; j++) {
                right[j] = random.nextInt(11) - 5;
            }

            verify(cross(left, right),
                bruteCross(left, right),
                (long) left.length * right.length);
        }

        for (int trial = 0; trial < 2_500; trial++) {
            int[] v = new int[random.nextInt(10)];
            for (int i = 0; i < v.length; i++) {
                v[i] = random.nextInt(11) - 5;
            }

            long n = v.length;
            verify(unorderedDistinct(v),
                bruteUnordered(v), n * (n - 1) / 2);
        }

        for (int trial = 0; trial < 180; trial++) {
            long[] f = new long[128];
            long[] g = new long[128];
            for (int i = 0; i < 128; i++) {
                f[i] = random.nextInt(4);
                g[i] = random.nextInt(4);
            }

            if (!Arrays.equals(
                    convolveNTTExact(f, g),
                    convolveNaive(f, g))) {
                throw new AssertionError(
                    "NTT trial=" + trial
                );
            }
        }

        System.out.println("Brute random cross: 2500 PASS");
        System.out.println("Brute random unordered: 2500 PASS");
        System.out.println("NTT exact vs naive: 180 PASS");
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 PairSumConvolutionDemo.java
java PairSumConvolutionDemo
```

**Expected stdout:**

```text
Cross A x B: {-1=1, 0=4, 1=4, 2=1, 3=2}
Cross total=12
Cross sum=0: 4
Ordered all X: {2=4, 3=4, 4=5, 5=2, 6=1}
Ordered total=16
Unordered i<j X: {2=1, 3=2, 4=2, 5=1}
Unordered total=6
Empty cross: {}
Brute random cross: 2500 PASS
Brute random unordered: 2500 PASS
NTT exact vs naive: 180 PASS
```

## 10. Proof of Correctness

**Cross:** Every index pair `(i,j)` generates one value pair `x=A[i], y=B[j]` with `x+y=s`, contributing 1 to `fA[x]*fB[y]`. Conversely, `fA[x]*fB[y]` counts all ways to pick indices holding those values. Summing over `x+y=s` neither misses nor double-counts pairs. Hence the convolution coefficient equals the pair count.

**Unordered `i<j`:** `f*f` counts all `n²` ordered pairs including self-pairs. The diagonal has `f[v]` pairs at each sum `2v`. Removing the diagonal leaves `n(n-1)` ordered pairs `i!=j`. Both `(i,j)` and `(j,i)` correspond to the same unordered pair with identical sum; halving gives exactly `n(n-1)/2` pairs `i<j`. Evenness of every coefficient after diagonal subtraction is a forced invariant.

**Exact NTT:** NTT computes coefficients modulo `MOD`. Every histogram coefficient is non-negative and at most `totalA*totalB`. Whenever this bound is strictly below `MOD`, the modular residue equals the true integer count. When uncertified, the code refuses to treat residues as exact integers and falls back to overflow-checked direct multiplication.

## 11. Testing and Edge Cases

The `TreeMap<Long,Long>` oracle counts **original index pairs directly**, completely independent of histograms, convolution, and NTT. The program tests 2,500 random cross-array pairs and 2,500 random self-paired arrays covering negatives, zeros, duplicates, and empty arrays. NTT is separately cross-checked 180 times on 128-element histograms against schoolbook.

Cases to include:

```text
A=[-1,0,0,2], B=[0,1,1] => {-1:1,0:4,1:4,2:1,3:2}
X=[1,1,2,3], i<j        => {2:1,3:2,4:2,5:1}
X=[1,1,2,3], all ordered => {2:4,3:4,4:5,5:2,6:1}
A=[] or B=[]            => no pairs
X=[] or X=[7], i<j      => no pairs
A=[Integer.MAX_VALUE], B=[Integer.MAX_VALUE]
  => sum=4294967294 (long), 1 pair
```

Returned array length is `p+q-1` for two non-empty histograms. When an array is empty, the demo returns an empty distribution. Never equate testing with proof: the proofs in Sections 2, 3, and 10 guarantee correctness for all inputs under the contract.

## 12. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only distinct values, ignoring frequencies | Misses pairs on duplicates | Multiply occurrence counts |
| Multiplying `a[i]*b[i]` instead of `i+j=k` | Wrong convolution | Sum over `i+j=k` |
| Forgetting negative offset | `c[k]` maps to wrong sum | `minA+minB+k` |
| Adding two `int`s before casting to `long` | Sum overflow | Cast before adding |
| Using `f*f` directly for `i<j` | Counts `i=j` and both orders | Subtract diagonal, divide by 2 |
| Subtracting 1 at `2v` when `v` repeats | Under-subtracts self-pairs | Subtract `f[v]` |
| Dividing `C[s]` by 2 before subtracting diagonal | Corrupts self-pair subtraction | `(C-D)/2` |
| Confusing index pairs with distinct-value pairs | Violates problem requirement | Check `i<j` vs. `x!=y` |
| Dense histogram over huge sparse range | Out of memory | Sparse `Map` |
| Insufficient NTT padding | Circular convolution | `N>=p+q-1` |
| Treating single-prime NTT residue as exact | Fails when counts `>=MOD` | Prove bound or use CRT |
| Using floating-point FFT and uncontrolled rounding | Corrupts large integer counts | Exact NTT/CRT or schoolbook |
| Skipping total-count invariant check | Hides frequency bugs | `Cross=n*m`; `i<j=n(n-1)/2` |
| Convolving marginal PMFs when X,Y are dependent | Wrong sum PMF | Use joint distribution |
| Testing only positive arrays without duplicates | Misses diagonal/offset bugs | Brute-force random index checks |

## 13. Exercises with Answers

**Exercise 1.** `A=[0,0]`, `B=[1,1,1]`, how many pairs sum to 1? *Answer:* 6.

**Exercise 2.** `A=[-1,0,0,2]`, `B=[0,1,1]`. Sum distribution? *Answer:* `{-1:1,0:4,1:4,2:1,3:2}`.

**Exercise 3.** Why is `c[k]=sum a[i]*b[k-i]`? *Answer:* Every index pair summing to `k` is uniquely determined by first index `i` and second index `k-i`.

**Exercise 4.** How long is the linear convolution array? *Answer:* `p+q-1` when `p,q` are positive.

**Exercise 5.** Crossing two 5-element arrays gives how many total pairs? *Answer:* 25.

**Exercise 6.** For `X=[1,1,2,3]`, what is `f*f` at sum 4? *Answer:* 5 ordered pairs including self-pair `(2,2)`.

**Exercise 7.** For the same `X`, how many `i<j` pairs sum to 4? *Answer:* 2.

**Exercise 8.** Why subtract `f[v]` at sum `2v`? *Answer:* Because there are `f[v]` self-pairs `(i,i)`.

**Exercise 9.** Formula for `i<j`? *Answer:* `U[s]=(C[s]-D[s])/2`.

**Exercise 10.** Total `i<j` pairs for `n=10`? *Answer:* 45.

**Exercise 11.** For `X=[7]`, how many `i<j` pairs exist? *Answer:* None (0).

**Exercise 12.** For `A=[-3]`, `B=[-4]`, what are the sum and offset? *Answer:* `-7` and coefficient `c[0]=1`.

**Exercise 13.** Why compute the sum of two `int`s as `long`? *Answer:* To avoid overflow during addition.

**Exercise 14.** Why zero-pad for NTT? *Answer:* To get linear convolution instead of circular convolution.

**Exercise 15.** What role does `P=998244353` play? *Answer:* It is an NTT-friendly prime supporting power-of-2 lengths up to `2^23` with primitive root 3.

**Exercise 16.** If the maximum pair count is 1,000, is one NTT prime exact? *Answer:* Yes, since every count `<=1000<MOD`.

**Exercise 17.** If the true count is `MOD+7`, what does single-prime NTT output? *Answer:* `7`, not the exact integer.

**Exercise 18.** What to do if the bound exceeds `MOD`? *Answer:* Multi-prime + CRT with bound, or exact integer convolution.

**Exercise 19.** For data in `[-10^9,10^9]`, is a dense histogram appropriate? *Answer:* No; use a sparse `Map`.

**Exercise 20.** If only one target sum is queried, what is an alternative algorithm? *Answer:* Frequency `HashMap` plus a single array scan.

**Exercise 21.** If X and Y are dependent, can you convolve their marginal PMFs? *Answer:* No; you need their joint PMF.

**Exercise 22.** Two PMFs `[0.5,0.5]` and `[0.25,0.75]`: what is the probability of sum 1? *Answer:* `0.5`.

**Exercise 23.** Why is `C-D` even for every coefficient? *Answer:* `(i,j)` and `(j,i)` are the two orderings of the same distinct index set.

**Exercise 24.** Why is index-level brute force a good oracle? *Answer:* It is independent of histograms, offsets, NTT, and diagonal subtraction.

## 14. Pre-Submission Checklist

1. Does the problem ask for **index** pairs or **value** pairs, ordered or `i<j`?
2. Are self-pairs `i=j` included, and can elements repeat?
3. Does the histogram count duplicate occurrences accurately?
4. Are negative values shifted by an offset, with sums computed in `long`?
5. Did you pick dense histogram vs. sparse `Map` based on value span?
6. Does linear convolution have `p+q-1` slots and sufficient NTT padding?
7. Is NTT treated as modular or exact? If exact, is the bound proven?
8. For `i<j`, did you subtract `f[v]` at `2v` before dividing by 2?
9. Did you check total-pair invariants (`cross=n*m`, `i<j=n(n-1)/2`)?
10. Have you tested empty arrays, singletons, negatives, duplicates, and `int` limits?
11. Did you verify against an index-level brute-force oracle rather than another NTT?
12. For probabilities, are the two variables independent and do PMFs sum to 1?

## Key Takeaways

**Cross:** `C[s] = sum over x of fA[x]*fB[s-x]`.

**Single-array `i<j`:** `U[s] = (C[s] - D[s])/2`, `C=f*f`, `D[2v]=f[v]`.

**NTT:** accelerates dense convolution, yet computes **modulo P** by default. Obtaining exact integer counts requires proving a bound or using CRT/another exact multiplier.

Always derive correctness from index pairs without confusing order, self-pairs, or duplicate counts; then choose the algorithm suited to the **value domain and query pattern**.
