# Determinism, Floating-Point Error, and Parallel Execution Order

## Why Can the Same Computation Yield Different Results?

A parallel program splits work into multiple parts for multiple CPU cores or GPUs to process simultaneously. Parts typically finish in an order shaped by OS scheduling, system load, thread count, data structures, and runtime coordination. If parts update a shared result, the order in which values combine can vary across runs.

For non-overflowing integers, addition is associative and commutative under ordinary arithmetic. Floating-point numbers, however, have finite precision. Every operation may require rounding, so:

\[
(a+b)+c \ne a+(b+c)
\]

in certain cases. When a reduction is split into chunks and combined in a parallel tree, summation order can differ from a sequential loop. Results may differ by a few bits, even when every thread executes its share accurately.

This directly affects system correctness and reliability. A physics simulation may diverge onto a different trajectory after many steps; a data aggregation may differ in its trailing bits; a regression test may fail if it asserts bitwise equality; or an optimization algorithm may take a different branch when a value sits near a threshold.

This lesson explains why parallel results may not be bitwise deterministic, how IEEE 754 represents and rounds numbers, sources of divergence beyond addition order, and how to design reductions balancing accuracy, reproducibility, and performance.

## 1. Levels of Determinism

The word "deterministic" is used for several distinct guarantees. Specify which level a program actually requires.

| Guarantee Level | Meaning | Verification Example |
|---|---|---|
| Semantic equivalence | Runs satisfy the same specification and error tolerance | Result falls within tolerance |
| Numerical reproducibility | Stable results within a fixed environment | Same input, binary, hardware, and config yield the same output |
| Bitwise reproducibility | Output bit sequence is identical | Bitwise comparison or hash of output |
| Cross-environment reproducibility | Identical results across architectures, compilers, thread counts, or node counts | Running across different CPUs/GPUs and clusters |
| Statistical reproducibility | Distributions, expectations, or confidence intervals match even if samples differ | Comparing distributions and confidence intervals |

An algorithm can be accurate within tolerance without being bitwise reproducible. Conversely, a program can return identical bits every run while remaining numerically wrong due to algorithmic instability or misunderstood inputs.

**Execution-schedule determinism** and **numerical-result determinism** are related yet distinct. Forcing threads to follow a fixed schedule can reproduce update order. However, if a compiler changes vectorization or a CPU uses FMA, results can still vary across environments.

### Determinism Within a Parallel Run

A program with a data race can produce results depending on interleaving. For instance, multiple threads writing to one variable without synchronization create a data race; in C/C++, a data race on a non-atomic object is undefined behavior under the language memory model. Such discrepancies cannot be explained away as "floating-point rounding differences."

In contrast, a properly synchronized reduction can still yield different floating-point results across runs if the runtime merges elements in a non-fixed order. This is a numerical difference that happens even in data-race-free programs.

Distinguish among:

- **Data race:** unsynchronized conflicting memory accesses under the memory model; can completely break the program.
- **Nondeterministic reduction order:** valid operations executed across varying combination trees; floating-point results may differ in trailing bits.
- **Unstable numerical algorithm:** small input errors get heavily amplified by the problem or method.
- **Nondeterministic input:** inherently shifting input order, such as records from multiple sources or distributed message arrival order.

Identifying the true cause guides the fix. Locks cannot fix a numerically unstable algorithm; Kahan summation cannot fix a data race; and a fixed reduction tree cannot compensate for changing input order.

## 2. How Are Floating-Point Numbers Represented and Rounded?

### Normalized Binary Representation

Computers do not store most real numbers as exact mathematical values. For normalized IEEE 754 numbers, the conceptual form is:

\[
(-1)^s \times 1.f \times 2^e
\]

Where:

- \(s\) is the sign bit.
- \(f\) is the fractional part of the significand.
- \(e\) is the biased exponent in the storage format.

In binary32 (float), storage uses 1 sign bit, 8 exponent bits, and 23 fraction bits; normalized numbers have 24-bit significand precision thanks to the implicit leading 1 bit. In binary64 (double), there are 1 sign bit, 11 exponent bits, and 52 fraction bits, giving 53-bit effective precision.

| Format | Total Bits | Significand Precision | Machine Epsilon Around 1 |
|---|---:|---:|---:|
| IEEE 754 binary32 | 32 | 24 bits | \(2^{-23}\) |
| IEEE 754 binary64 | 64 | 53 bits | \(2^{-52}\) |

Machine epsilon here is the gap between 1 and the next larger representable floating-point number in that format. Under round-to-nearest, unit roundoff \(u\) is half of machine epsilon: \(u=2^{-24}\) for binary32 and \(u=2^{-53}\) for binary64.

### Why Is 0.1 Not Exactly Representable in Binary?

A fraction has a finite binary representation only if, in lowest terms, its denominator is a power of 2. \(1/10\) has a factor of 5 in the denominator, yielding an infinite repeating binary expansion. Computers store the closest representable value within available bits.

~~~python
x = 0.1
print(format(x, ".17g"))
print(0.1 + 0.2 == 0.3)
~~~

A typical output is **0.10000000000000001** when printing 17 significant digits, and the final comparison evaluates to **False**. This is not an addition bug; it is a consequence of decimal literals being rounded when converted to binary64.

Consequently, comparing floating-point numbers usually requires tolerances or domain-specific criteria. Tolerances must be justified; overly loose constants mask real bugs, while overly tight ones cause tests to fail on harmless differences of a few ULPs.

### Every Operation Can Introduce Rounding

When adding, multiplying, or dividing, the exact mathematical result may not land on a representable number. Hardware or libraries round it to a representable value under the active rounding mode.

In a simple error analysis model, assuming no overflow/underflow and standard conditions hold:

\[
\operatorname{fl}(a \circ b)=(a \circ b)(1+\delta), \quad |\delta|\le u
\]

Where \(\circ\) is an arithmetic operation, \(\operatorname{fl}\) is the rounded result, and \(u\) is unit roundoff. This approximation is useful for analysis; it does not substitute for examining edge cases like subnormals, NaNs, infinities, or alternate rounding modes.

Rounding error is tiny in a single operation. Across millions of operations, however, errors can accumulate or get amplified by subtracting two nearly equal numbers.

### Rounding Modes

IEEE 754 defines several rounding modes. The most common is round to nearest, ties to even: pick the nearest value; if exactly halfway between two representable values, pick the one with an even least-significant significand bit.

Other modes include rounding toward zero, toward \(+\infty\), or toward \(-\infty\). Changing the rounding mode changes numerical outputs. Some compilers optimize assuming the default rounding mode unless instructed to honor the floating-point environment.

In most applications, avoid arbitrarily changing the global rounding mode inside threads. If a non-default mode is genuinely needed, carefully scope the region, APIs, compiler flags, and restoration of the floating-point environment.

## 3. Floating-Point Addition Is Not Associative

### An Example Showing Order Changes Results

Consider binary64 with three values:

\[
a=10^{16},\quad b=-10^{16},\quad c=1
\]

Evaluating left to right:

\[
(a+b)+c = 0+1=1
\]

Evaluating right to left:

\[
a+(b+c)
\]

rounds \(b+c\) to \(-10^{16}\), because 1 is smaller than the ULP spacing at magnitude \(10^{16}\). Then:

\[
a+(b+c)=10^{16}+(-10^{16})=0
\]

Two groupings of the exact same three values produce 1 and 0.

~~~python
a = 1e16
b = -1e16
c = 1.0

print((a + b) + c)  # 1.0
print(a + (b + c))  # 0.0
~~~

In exact real arithmetic, both expressions are equal. In finite floating-point arithmetic, each addition rounds individually, so two evaluation trees can yield different results.

### Why Do Parallel Reductions Change the Summation Tree?

A sequential sum has the form:

\[
s_0=0,\quad s_{i+1}=\operatorname{fl}(s_i+x_i)
\]

A parallel reduction may split data into blocks, compute local sums, and then combine them:

\[
S=\operatorname{fl}(\operatorname{fl}(S_0+S_1)+\operatorname{fl}(S_2+S_3))
\]

Another runtime might combine \((S_0+S_2)+(S_1+S_3)\), or use a multi-level tree. These trees are algebraically equivalent over real numbers, not necessarily equivalent in floating-point arithmetic.

~~~mermaid
flowchart TD
    A[Input x0 ... x7] --> B[Split into blocks]
    B --> C0[Block 0: sum x0..x3]
    B --> C1[Block 1: sum x4..x7]
    C0 --> D[Merge partial sums]
    C1 --> D
    D --> E[Rounded result]
~~~

Association order can be influenced by:

- Thread or block count.
- The scheduler and when each block finishes.
- How the runtime constructs the reduction tree.
- Chunk size and data partitioning.
- How the compiler vectorizes loops.
- How multithreaded or distributed libraries implement collectives.

### OpenMP Reduction Example

~~~cpp
double sum = 0.0;

#pragma omp parallel for reduction(+:sum)
for (long long i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

OpenMP ensures the reduction obeys directive semantics, yet programs should not assume one fixed floating-point association order across runtimes, thread counts, or implementations. For non-overflowing integers, changing the summation tree does not change the result; for doubles, trailing bits may differ.

Do not assume every sum reduction changes on every single run. A specific runtime may pick the same tree across repeated runs. The point is that this order is not guaranteed across configurations or environments unless the specification promises it.

### Does Atomic Add Make Summation Deterministic?

Atomic add prevents lost updates when multiple threads add to an atomic variable. However, atomics do not fix the order in which threads acquire update access. If threads add floating-point values atomically, linearization order can vary across runs.

Thus, atomics protect update integrity without creating bitwise reproducibility. For deterministic results, control how partial results are collected and how they are merged.

## 4. Sources of Divergence Beyond Addition Order

Reduction order is a common culprit, not the only one. Two programs with identical inputs and formulas can still diverge due to execution environment differences.

### Fused Multiply-Add (FMA)

FMA computes \(a\times b+c\) with a single final rounding, rather than rounding \(a\times b\) and then rounding the addition. One rounding is generally more accurate, yet can differ from two separate rounded operations.

~~~c
double y1 = a * b + c;       /* May be contracted into FMA by compiler */
double y2 = fma(a, b, c);    /* Requests fused operation */
~~~

If bitwise reproducibility is required, specify whether FMA contraction is permitted and keep compilation consistent. Disabling FMA does not make results "more accurate"; it simply changes the arithmetic rules.

### Compiler Reassociation and Fast-Math

Compilers may vectorize, reorder expressions, or make assumptions about NaNs, infinities, and signed zero to optimize. Flags like **-ffast-math** (exact names and effects vary by compiler) permit transformations that do not strictly preserve IEEE 754 results.

For instance, a compiler may rewrite:

\[
(a+b)+c
\]

into:

\[
a+(b+c)
\]

when allowed to assume addition is associative. This can boost speed while altering outputs.

When reproducibility matters, record compiler, version, flags, target architecture, and options governing FMA, reassociation, flush-to-zero, and floating-point environment. Never assume a different binary from the same source computes identically.

### Intermediate Precision and Architecture

Some architectures or execution modes use wider intermediate precision than storage types. An expression might remain in a wider precision register before being stored back to binary64. Changing optimization levels, register allocation, or spill points changes where rounding occurs.

GPUs and CPUs also differ in format support, throughput, math libraries, and operation implementations. Bitwise equality cannot be assumed merely because both use float or double.

### Subnormals, Overflow, Underflow, and Flush-to-Zero

- **Overflow:** result exceeds finite range, typically becoming infinity per rounding mode and format.
- **Underflow:** result is too tiny; may become a subnormal or zero depending on value and hardware support.
- **Subnormal:** very small numbers represented with reduced precision, providing gradual underflow toward zero.
- **Flush-to-zero (FTZ):** some environments flush subnormal results to zero for speed.
- **Denormals-are-zero (DAZ):** some environments treat subnormal operands as zero.

If one platform enables FTZ/DAZ while another does not, algorithms sensitive to tiny values can diverge significantly.

### NaNs, Infinities, and Signed Zero

IEEE 754 includes \(+0\) and \(-0\), \(+\infty\), \(-\infty\), and NaN (Not a Number), each with specific rules:

- \(+0\) and \(-0\) compare equal under equality checks, yet behave differently under reciprocals or bit inspection.
- \(+\infty + (-\infty)\) produces NaN.
- Operations with NaN generally propagate NaN, though payloads or NaN selection can vary by operation and hardware.
- Min/max behaviors with NaNs and signed zero can vary by API.

If a reduction encounters special values, not just trailing bits but the entire result classification can differ. Define clear policies: reject NaN inputs, propagate NaN, skip NaN, or raise error flags.

### Math Libraries and Runtime Environments

Functions like sin, cos, exp, log, and sqrt may use different algorithms across libraries. IEEE 754 standardizes basic arithmetic behaviors, not identical bit-for-bit outputs across all transcendental math libraries on every platform.

In addition, hash map iteration order, message arrival order, MPI rank counts, batch partitioning, and device I/O can alter actual inputs. Reproducibility requires controlling both data and environment, not just the final summation.

## 5. Understanding and Measuring Numerical Error

### Absolute Error and Relative Error

Let \(x\) be the reference value and \(\hat{x}\) the computed result.

Absolute error:

\[
E_{\mathrm{abs}}=|\hat{x}-x|
\]

Relative error when \(x\ne0\):

\[
E_{\mathrm{rel}}=\frac{|\hat{x}-x|}{|x|}
\]

Absolute error measures deviation in units of the quantity. Relative error measures deviation relative to the reference magnitude. When the true value is near 0, relative error can blow up or lose meaning; use a combined tolerance instead:

\[
|\hat{x}-x|\le \mathrm{atol}+\mathrm{rtol}\,|x|
\]

Where atol is the absolute threshold and rtol is the relative threshold. Choose both based on units, data scale, domain requirements, and algorithmic accuracy.

### Conditioning: How Sensitive Is the Problem to Inputs?

Conditioning describes how much a problem's output changes for small input perturbations. A problem with a large condition number is ill-conditioned; even a stable algorithm can yield large output errors given slightly inaccurate inputs.

Example of subtracting two nearly equal numbers:

\[
x=1.000001,\quad y=1.000000
\]

The difference is far smaller than either number. If x and y carry rounding errors, subtraction can blow up the relative error of the result—a phenomenon called catastrophic cancellation.

Ill-conditioned problems cannot always be cured by adding threads, switching to double, or reordering additions. Sometimes you must reformulate equations, use higher precision, or accept broader error bounds inherent to the problem.

### Numerical Stability: How Does the Algorithm Amplify Error?

A numerically stable algorithm does not amplify internal errors disproportionately beyond the problem's own conditioning. Conditioning belongs to the problem; stability belongs to the algorithm solving it.

A parallel algorithm with a fixed reduction order can still be unstable. For example, summing numbers of wildly varying magnitudes by continually adding small values into a huge running total drops small contributions. Switching to pairwise summation or compensated summation reduces error without changing inputs.

### Error in Summing Many Numbers

For a sequential sum of \(n\) numbers under standard rounding without overflow/underflow, a common error bound is:

\[
|\hat{S}-S|\le \gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\quad
\gamma_k=\frac{ku}{1-ku}
\]

This formula is an upper bound under model assumptions, not an exact prediction of actual error, and applies only when \(ku<1\). It shows error can grow with operation count and the sum of absolute magnitudes.

With a balanced summation tree (pairwise reduction), combination depth drops from roughly \(n\) to \(\log_2 n\). The error bound typically scales with \(\gamma_{\lceil\log_2 n\rceil}\sum |x_i|\), depending on tree shape and arithmetic assumptions. This is one reason pairwise summation is generally more accurate than sequential summation on long arrays.

### Cancellation and Alternating Large/Small Values

Consider an array with very large positive numbers, nearly canceling negative numbers, and many small numbers. If small numbers get added into a huge running sum before large terms cancel, they can vanish for lack of significand bits. Pairing values of comparable magnitude or using a balanced tree preserves more significant digits.

Sorting values by magnitude can change error, though sorting adds runtime and alters data order, making it unsuitable in many contexts. For large datasets, pairwise or compensated summation is usually more practical.

## 6. Strategies for Improving Accuracy and Reproducibility

No single technique optimizes speed, accuracy, and bitwise reproducibility simultaneously. Choose based on application needs.

### Sequential Summation in Canonical Order

The simplest approach defines a canonical input order and sums sequentially in that order. Outputs are reproducible within the same environment, yet sequential loops sacrifice parallelism and do not automatically match across architectures or compilers.

This fits small datasets, reference checks, or cases where determinism outweighs throughput.

### Pairwise Summation: Balanced Tree Merging

Pairwise summation splits the array into pairs or blocks, sums locally, and combines via a balanced tree. It exposes parallelism while shrinking error-accumulation depth compared to sequential summation.

Example for eight values:

\[
S=((x_0+x_1)+(x_2+x_3))+((x_4+x_5)+(x_6+x_7))
\]

A fixed balanced tree produces deterministic association order within a configuration if block partitioning and intra-block summation are also fixed. Results can still differ when changing block size, compiler, or architecture.

### Kahan Compensated Summation

Kahan summation maintains a compensation variable tracking low-order bits lost in the prior addition, avoiding discarding small contributions when they cannot shift the current running sum.

~~~c
double sum = 0.0;
double correction = 0.0;

for (size_t i = 0; i < n; ++i) {
    double y = values[i] - correction;
    double t = sum + y;
    correction = (t - sum) - y;
    sum = t;
}
~~~

Kahan greatly improves accuracy on long sums. However, the loop carries sequential dependencies through sum and correction, making direct vectorization or parallelization harder than plain addition. Each block can maintain its own Kahan accumulator and merge partial accumulators in a fixed order, though the merge must be designed properly rather than blindly summing sum and correction fields independently.

Kahan is not exact arithmetic either. It has limits, especially around overflow/underflow, special values, or compilers applying transformations that violate its assumptions.

### Neumaier Summation

Neumaier is a compensated summation variant that handles cases where the incoming term is larger in magnitude than the running sum. It updates the primary sum and compensation term based on relative operand magnitudes.

~~~c
double sum = 0.0;
double correction = 0.0;

for (size_t i = 0; i < n; ++i) {
    double x = values[i];
    double t = sum + x;

    if (fabs(sum) >= fabs(x))
        correction += (sum - t) + x;
    else
        correction += (x - t) + sum;

    sum = t;
}

double result = sum + correction;
~~~

Neumaier helps with inputs spanning wide magnitudes. Like Kahan, it has sequential dependencies and does not automatically make parallel reductions bitwise reproducible. In parallel settings, each block computes a sum/compensation pair and merges via a verified deterministic rule.

### Binned Accumulators and Superaccumulators

If order-independent summation is needed, binned accumulators (grouping terms by exponent) or superaccumulators capable of holding an exact sum over supported ranges can be used. Terms accumulate into exponent bins or multi-limb integers, then normalize and round once at the end.

Advantages:

- Makes summation independent of processing order.
- Supports bitwise reproducibility across different work partitionings.
- Reduces or eliminates per-addition floating-point rounding error depending on design.

Trade-offs:

- Higher memory and instruction cost.
- Must carefully handle exponents, signs, carries, overflows, and special values.
- Can reduce throughput compared to native hardware reductions.

Reproducible BLAS libraries and exact/binned reduction algorithms use this technique when reproducibility is mandatory, such as scientific computing, verification, and multi-node consistency.

### Using Higher Precision

Switching from binary32 to binary64, or using wider supported precisions, shrinks rounding error. It does not solve non-associativity; summation order can still alter outputs, only by smaller amounts.

Note that long double does not have uniform width across platforms: some treat it as binary64 while others use wider formats. Never rely on a type name as a bitwise portability guarantee.

### Scaling Data and Reformulating Expressions

When values vary wildly in magnitude, scaling or algebraic reformulation reduces overflow, underflow, and cancellation. For instance, computing an average by dividing each element by n before summing vs. summing first and dividing at the end exhibits different rounding error and overflow risks. Pick based on value ranges.

For vector norms or variances, scale-aware algorithms avoid squaring extreme values. Using a numerically stable formula often matters more than merely raising precision.

### Quick Comparison of Methods

| Method | Typical Accuracy | Order Reproducibility | Parallelizability | Cost |
|---|---|---|---|---|
| Sequential sum | Order-dependent, error can accumulate | High if order and environment fixed | Low | Low |
| Pairwise fixed tree | Often better than sequential | High if tree is fixed | High | Low to moderate |
| Kahan/Neumaier | Strong for varying magnitudes | High under fixed order | Hard to parallelize directly | Moderate |
| Compensated block reduction | Better than plain block sum | High if blocks and merge fixed | High | Moderate |
| Binned/superaccumulator | Very high or exact by design | Can be order-independent | Yes, with proper accumulator merge | High |
| Higher precision | Reduces rounding error | Not guaranteed automatically | Hardware-dependent | Can be high |

## 7. Designing Reproducible Parallel Reductions

### Decoupling Partial Sums from Result Merging

A practical technique fixes blocks by data index so each block owns a dedicated output slot. The scheduler can run blocks in any order; because each block processes a fixed input slice and writes to its own slot, completion order does not affect partial sums. Afterwards, partial sums merge in a fixed tree order.

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>
#include <omp.h>

double deterministic_sum(const double* values, std::size_t n)
{
    constexpr std::size_t block_size = 4096;
    const std::size_t blocks =
        n / block_size + (n % block_size != 0);
    std::vector<double> partial(blocks, 0.0);

    #pragma omp parallel for schedule(dynamic)
    for (long long b = 0; b < static_cast<long long>(blocks); ++b) {
        const std::size_t begin = static_cast<std::size_t>(b) * block_size;
        const std::size_t end = begin + std::min(block_size, n - begin);

        double local = 0.0;
        for (std::size_t i = begin; i < end; ++i)
            local += values[i];

        partial[static_cast<std::size_t>(b)] = local;
    }

    for (std::size_t stride = 1; stride < blocks; ) {
        if (stride > blocks / 2) {
            partial[0] += partial[stride];
            break;
        }

        const std::size_t step = 2 * stride;
        for (std::size_t left = 0; left < blocks - stride; ) {
            partial[left] += partial[left + stride];
            if (step >= blocks - left)
                break;
            left += step;
        }
        stride = step;
    }

    return blocks == 0 ? 0.0 : partial[0];
}
~~~

In this example, schedule(dynamic) dispatches blocks to threads as they become free. Yet block 0 always processes the first input slice, block 1 the next, and the merge loop runs in a fixed order. Given the same binary, hardware, data, block size, and floating-point environment, this reproduces results across runs even when thread schedules vary.

This does not guarantee bitwise identity across different compilers or architectures. Compilers may vectorize local loops differently; FMA, intermediate precision, and fast-math flags can still alter outputs. Cross-environment reproducibility requires stronger algorithms like binned accumulators plus pinned NaN, signed-zero, rounding-mode, and math-library policies.

The snippet also serves as an illustration rather than a complete production library. Production code must validate block counts against loop and memory bounds, avoid index overflow, handle huge n, define NaN/infinity behavior, and tune block_size for cache, vector width, and workload.

### Why Does Fixing Block Size Matter?

If threads partition elements by current thread count, changing thread count alters partial-sum boundaries. For example, four threads produce four partial sums while eight threads produce eight. Even if merged in thread-ID order, the addition tree has changed.

When blocks are defined by fixed data indices and block size, thread count only decides which thread executes which block. Changing thread count does not alter the numerical partitioning—decoupling execution schedule from reduction structure.

Of course, changing block size for cache or overhead tuning can still change results. If block size is part of the reproducibility contract, version it or record it in output metadata.

### Is Deterministic Scheduling Always Required?

Not necessarily. If every task writes to a dedicated slot keyed by work index and the final merge follows a fixed order, tasks can finish in any order. What matters is preventing completion order from dictating update order into a shared accumulator.

In other situations, static schedules or fixed partitions are needed to ensure each thread sees the same data slice. The choice depends on whether the computation is stateful, has side effects, or is order-dependent.

### Avoiding Direct Updates to a Shared Accumulator

The pattern below is data-race-free with atomics, yet addition order still depends on when threads win update access:

~~~cpp
double sum = 0.0;

#pragma omp parallel for
for (long long i = 0; i < n; ++i) {
    #pragma omp atomic update
    sum += values[i];
}
~~~

For floats, atomics prevent lost updates without fixing summation order. Having each thread or block write private partial results and merging via a defined rule is preferable.

## 8. Reductions in Distributed Systems

### MPI_Allreduce and Combination Trees

In multi-node systems, each rank computes a partial result, and a collective like MPI_Allreduce combines and distributes it. MPI libraries pick ring, recursive doubling, tree, or other algorithms depending on rank count, message size, and topology.

Different collective algorithms associate values in different orders. Because floating-point addition is non-associative, changing rank count, node mapping, MPI implementation, or collective algorithm can alter results.

To achieve reproducibility, define the guarantee: is fixing rank count and MPI version sufficient, or must outputs match across rank counts and topologies? If rank-count independence is needed, use an order-independent reduction or a canonical global ordering.

### Collecting Partial Results by Index Rather Than Arrival Time

In asynchronous systems, nodes finish out of order. If a coordinator adds each message upon arrival, summation order depends on network timing. Store partial results indexed by rank or block ID, then merge in a fixed order.

This is straightforward, though it requires buffering and waiting for the slowest node. For huge workloads, binned/superaccumulators allow merging in arbitrary arrival order while preserving consistency, at higher compute and transfer cost.

### Varying Worker Counts and Reproducibility

Elastic computing adds or removes workers dynamically with load. That shifts data partitions and partial-sum counts. If an algorithm depends on worker count, outputs can change for identical inputs.

One mitigation defines fixed logical shards by key or data range; physical workers simply pull shards to process. Worker counts can scale elastically while numerical structure stays tied to the fixed shard set. Still, the final merge must follow a fixed order or use an order-independent accumulator.

## 9. Reproducibility in Simulations and Randomized Algorithms

### A Fixed Seed Is Not Enough

In Monte Carlo simulations, setting a fixed seed is expected to yield the same random sequence. However, if multiple threads share a single mutable generator, thread interleaving changes which thread draws which random value. Every thread uses the same generator, yet sample-to-element assignments shift across runs.

Improvements include:

- Give each logical task or stable-ID shard its own random stream.
- Use counter-based RNGs, where values derive deterministically from seed and counter/index independent of call order.
- Assign samples by fixed index rather than "whichever thread arrives first draws next."
- Record seed, RNG algorithm, version, sample mapping, and required configuration.

This ensures sample index i receives the same random value regardless of worker completion order. If branching alters how many RNG draws occur, key counters per event or per sample so later streams do not drift.

### Statistical Reproducibility vs. Sample-by-Sample Reproducibility

A simulation may draw different samples while still reproducing distributions within statistical bounds. If the goal is comparing expectations or confidence intervals, bitwise equality of every sample may be unnecessary. When debugging rare bugs or verifying published results, exact sample-level reproducibility is very valuable.

Clarify the goal upfront: per-sample reproducibility, distribution reproducibility, or bounded statistical error. Each requires a different seed, stream, and reduction strategy.

### Gradient Accumulation in Machine Learning

During training, gradients from mini-batches or workers are summed and averaged. Reduction order, mixed precision, loss scaling, FMA, and GPU/MPI collectives all affect gradient bits. Over thousands of steps, tiny differences can amplify into divergent training trajectories.

Bit-different runs are not automatically wrong. Distinguish among:

- Numerical accuracy of operations and gradients.
- Single-configuration run-to-run reproducibility.
- Statistical stability across random seeds.
- Model-quality equivalence on evaluation metrics.

When experiment reproducibility is required, pin seeds and RNG streams, data order, batch partitioning, kernel determinism, collective algorithms, precision policies, compiler/runtime, and hardware config; log all metadata.

## 10. Testing Determinism and Accuracy

### Do Not Use One Assertion Style for Every Problem

For integers or exact-match specs, equality checks fit. For floating-point outputs, pick criteria matching the spec:

- **Absolute tolerance:** suited when magnitudes sit near 0 or units have clear absolute error bounds.
- **Relative tolerance:** suited when allowable error scales with result magnitude.
- **ULP distance:** counts representable steps between two floats; useful for near-bit-level checks.
- **Invariant/domain checks:** verify physical or business constraints such as probability sums, energy conservation within tolerance, non-negativity, or range bounds.

Do not inspect only final outputs. In iterative simulations, track error over time; in solvers, track residuals and convergence; in machine learning, track loss, gradient norms, and validation metrics.

### Use High-Quality References

To evaluate a reduction, build references by:

- Running small datasets in higher precision or arbitrary-precision libraries.
- Using Neumaier/Kahan or pairwise summation in canonical order as a practical reference.
- Using exact/binned accumulators when a strong reference is needed.
- Testing datasets with very large values, very small values, alternating signs, and heavy cancellation.

References themselves can have limits or bugs. Document how the reference was produced, its precision, and its assumptions.

### Stress-Testing Across Configurations

A reproducibility test suite should check:

1. Repeated runs with identical binary, seed, and thread count.
2. Varying thread counts, block sizes, and scheduling policies.
3. Controlled permutations of input data order.
4. Different CPU/GPU architectures or compilers when portability is required.
5. For distributed systems, varying rank counts, node mappings, and collective implementations.
6. Measuring bitwise differences, absolute/relative errors, and domain invariants.

If outputs diverge, isolate the layer responsible: input order, schedule, reduction tree, compiler transformation, hardware math, or data race. Capture enough metadata to reproduce.

### Metadata to Record for Scientific or Production Outputs

| Category | Information to Record |
|---|---|
| Input | Data hash, record order, schema version, and preprocessing |
| Code | Commit/version, build config, dependencies |
| Compiler | Name/version, optimization flags, fast-math/FMA policy |
| Runtime | OpenMP/MPI/CUDA or relevant library versions |
| Hardware | CPU/GPU model, architecture, driver, and arithmetic modes |
| Parallel layout | Thread count, block size, rank count, mapping, and reduction algorithm |
| Numerical policy | Data types, rounding mode, FTZ/DAZ, tolerances, and NaN policy |
| Randomness | RNG algorithm, seed, stream/index mapping |
| Output | Results, checksums, errors, metrics, and relevant logs |

## 11. Selecting a Strategy by Application Requirements

| Application | Common Requirements | Implementation Approach |
|---|---|---|
| Large-scale telemetry aggregation | High throughput, small acceptable error | Pairwise/block reduction, domain-grounded tolerances |
| Reproducible scientific simulation | Reproducible across runs, sometimes across nodes | Fixed blocks, deterministic reduction tree, compensated or binned sum |
| Numerical regression testing | Distinguish real bugs from rounding noise | High-precision reference, justified tolerances, pinned environment |
| Distributed ML training | High performance and experiment repeatability | Deterministic kernels/collectives when needed, per-sample RNG, full metadata |
| Financial systems | Business rounding rules and exact decimal semantics | Decimal/fixed-point arithmetic where appropriate; explicit rounding policy |
| Control systems | Bounded error and latency | Worst-case analysis, input bounds, stability and precision guarantees |

For currency, fixed-point or decimal arithmetic usually fits better than binary floating point when business rules round to currency units. Fixed-point still has range limits and overflow risks; scaling, rounding, and processing order must still be defined.

In physics simulations, analyze conditioning and stability of the entire integrator, not just summation. In telemetry, a few ULPs rarely matter for trend dashboards, yet if a value triggers an alert threshold, examine boundary behavior carefully.

## 12. Workflow for Designing a Reliable Reduction

When building a parallel summation/reduction, follow these steps:

1. **Define the specification:** required error bounds, whether bitwise reproducibility is needed, and the target environment scope.
2. **Characterize the data domain:** magnitudes, signs, element counts, likelihood of NaNs/infinities, overflow/underflow, and cancellation.
3. **Select the numerical algorithm:** sequential, pairwise, compensated, or exact/binned accumulator.
4. **Select partitioning:** stable index-based blocks sized for caches and vectorization.
5. **Select merging scheme:** fixed tree or order-independent accumulator.
6. **Control the environment:** compiler flags, FMA, rounding mode, FTZ/DAZ, runtime, and hardware.
7. **Test thoroughly:** strong references, adversarial inputs, repeated runs, varied configs, and invariant checks.
8. **Measure performance:** throughput, latency, memory footprint, and synchronization cost.
9. **Record metadata:** store numerical config and parallel layout alongside outputs.
10. **Re-evaluate on changes:** whenever block size, compiler, or worker count changes, re-run both numerical and performance tests.

This workflow turns "results occasionally drift by a few bits" into an analyzable, measurable, manageable engineering property.

## 13. Self-Check Exercises

1. Distinguish execution-schedule determinism from bitwise reproducibility of numerical results.
2. Why is floating-point addition non-associative even though real-number addition is associative?
3. Using the three values \(10^{16}\), \(-10^{16}\), and 1, explain why two addition orders can yield different results.
4. Which bug class does atomic add eliminate? Why does it fail to guarantee a fixed reduction order?
5. Distinguish machine epsilon from unit roundoff in binary64.
6. Compare pairwise summation, Kahan summation, and binned accumulators in terms of error, parallelism, and cost.
7. How can FMA produce a different result from separate multiplication and addition?
8. Why is fixing a seed insufficient to reproduce a Monte Carlo simulation when multiple threads share a mutable RNG?
9. If MPI_Allreduce returns different results when rank count changes, list potential causes and two remedies.
10. Design a summation requiring bitwise reproducibility across varying thread counts within a single architecture and binary. Which factors will you fix?
11. When comparing two floating-point results, when should you use absolute tolerance, relative tolerance, and ULP distance?
12. Why can a bitwise-reproducible reduction still be a numerically unstable algorithm?

## Conclusion

Parallel computing changes how work is partitioned and combined. With floating-point arithmetic, operation order is part of the output because every step can round. Consequently, identical datasets can differ in low-order bits when reduction trees, schedules, compilers, or hardware change.

To build reliable systems, separate three questions: is the program data-race-free; is the algorithm numerically stable and accurate enough; and what level of reproducibility is required? Pairwise reductions, compensated summation, fixed trees, fixed blocks, and binned/superaccumulators are distinct tools for distinct requirements. Pinning seeds, compilers, runtimes, precision, and parallel layouts reproduces environments; testing with tolerances, high-quality references, and invariants verifies correctness.

The goal is not forcing every computation to return identical bits under all circumstances. The goal is defining the system's numerical contract clearly, choosing matching algorithms, and having solid evidence to explain outputs when parallel scale or execution environments change.
