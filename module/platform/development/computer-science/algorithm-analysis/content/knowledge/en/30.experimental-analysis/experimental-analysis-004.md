# Measuring execution time without mixing in data generation or output

A timing measurement is only meaningful when we know where the clock starts and stops. If the goal is to measure core algorithm execution time, putting data generation, file reading, initial structure allocation, result printing, or report writing inside the same interval can obscure the true cost of the algorithm. A fast algorithm can look slow merely because output formatting takes a long time; a slow algorithm can look artificially fast if input data is already prepared in cache while a competitor must read from disk.

Therefore, before writing a benchmark, the experimental question must be defined. Do we want to measure a core operation on already-available data, a preprocessing stage, or the full journey from receiving a request to returning a result? All three questions are valid, but they measure different scopes of work and must not share the same label.

This lesson focuses on measurement boundaries: separating data generation and result output from the timed interval when they do not belong to the subject under study; while keeping those steps in when the question is end-to-end system performance. We will build a reproducible measurement workflow, choose appropriate clocks, handle warm-up, synchronize asynchronous tasks, repeat runs, and report statistics.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Empirical Analysis** chapter and focuses on measuring execution time without mixing in data generation or output.

After this lesson, you can:

- Clearly define what work lies inside and outside the timed interval.
- Distinguish core algorithm time from end-to-end time.
- Prepare data before starting the timer while preserving fair input conditions.
- Recognize when allocation, copying, preprocessing, or data reading must be counted in the result.
- Choose a monotonic clock with suitable resolution.
- Handle warm-up, cache, JIT, garbage collection, and asynchronous synchronization.
- Design benchmarks with multiple repetitions and appropriate statistics.
- Prevent the compiler from eliminating work or deferring computation outside the timed region.
- Verify correctness outside the timed interval.
- Clearly report data, environment, scope, and limitations of the measurement.

## 1. First, define the question to measure

There is no single timing number representing every aspect of an algorithm. A program typically has multiple phases, and each phase answers a different performance question.

### 1.1. Core algorithm time

Core time (kernel time) is the duration spent on the primary operation under study on already-prepared data.

For example:
- Sorting an array already in memory.
- Searching for a key in an already-built data structure.
- Running a compute loop on an allocated matrix.
- Performing an update step on an initialized state.

To compare two sorting methods, one usually needs to measure sorting time separately, without adding the time to generate a random array or print the sorted array.

### 1.2. Preprocessing time

Preprocessing is the work of preparing structures to serve the main algorithm, such as:
- Building an index.
- Pre-sorting data.
- Creating a hash table.
- Computing prefix sums.
- Converting a graph to CSR format.
- Loading a model or compiling a kernel.

Preprocessing can sit outside the core interval if the question is only query cost after the structure exists. However, if the goal is evaluating total cost of building and using the structure, preprocessing must be measured separately and added to the total.

### 1.3. End-to-end time

End-to-end latency measures from a starting point meaningful to the user or system until the result is ready.

A real request may include:
- Receiving and decoding input.
- Validating data.
- Creating or allocating state.
- Preprocessing.
- Running the algorithm.
- Transforming results.
- Serializing and sending results.

If users care about overall wait time, measuring kernel time alone is insufficient. Conversely, if studying the complexity of the algorithm core, including networking or UI in the measurement distorts the question.

### 1.4. Common measurement scopes

| Scope | Start | End | Question answered |
|---|---|---|---|
| Kernel | Data ready | Core result computed | How long does the algorithm itself take? |
| Preprocessing | Raw data available | Structure ready | What is the cost of preparing the structure? |
| Query | Structure built | Query result | How long does one operation on the structure take? |
| I/O | Read/write request starts | Data transfer completes | What is the storage or data transfer cost? |
| End-to-end | Request received | Result ready to return | How long must the user wait? |
| Throughput | Batch processing starts | Batch completes | How many units per second does the system process? |

Two numbers should not be compared if they were measured under two different scopes.

## 2. Decomposing total time into phases

An experimental program can be described by total time:

\[
T_{\text{total}} =
T_{\text{generate}}+
T_{\text{setup}}+
T_{\text{preprocess}}+
T_{\text{core}}+
T_{\text{verify}}+
T_{\text{output}}
\]

This is a conceptual decomposition model. In real systems, phases may overlap or share cache, I/O, and resources; in that case, independent measurements cannot always be summed to accurately reconstruct end-to-end time.

### 2.1. Data generation

Data generation may include:
- Generating random numbers.
- Reading data from files.
- Constructing graphs or matrices.
- Generating request sequences.
- Copying data from another source.

If the goal is measuring the algorithm on an existing input, prepare the data before the timed interval.

### 2.2. State setup

Setup may include allocating arrays, initializing buffers, creating auxiliary structures, or resetting state.

Deciding whether to include setup depends on the question:
- If the real application must allocate per request, end-to-end should count it.
- If comparing operations on an existing structure, setup can be measured separately.
- If one algorithm needs an auxiliary structure while another does not, report both construction cost and usage cost so the comparison is unbiased.

### 2.3. Core section

This is the region to measure when the question focuses on the main algorithm. The boundary should include all operations necessary to produce the genuine core result.

For instance, when measuring lookup in a constructed hash table, hashing, bucket probing, and key verification belong to the core. Building the hash table from scratch is preprocessing.

### 2.4. Result verification

Verification can include comparing with a reference solution, checking ordering, verifying checksums, or validating constraints.

If measuring only algorithm time, verification is usually placed outside the timed region. However, verification must never be dropped from the workflow: a fast algorithm returning wrong results is not a performance improvement.

### 2.5. Result output

Output can be:
- Printing to terminal.
- Writing files.
- Encoding JSON.
- Sending over network.
- Plotting charts.
- Writing detailed logs.

These operations often have large and variable costs. Unless part of the core question, perform them after stopping the clock.

### 2.6. Do not subtract two measurements to guess kernel time if direct measurement is possible

An unreliable practice is measuring the whole program, measuring data generation separately, and taking the difference to estimate algorithm time. Measurement error, cache, allocation, OS behavior, and execution order can make subtraction inaccurate.

It is better to place the clock directly around the region of interest. If phases must be measured separately, run under identical conditions and note how phases interact.

## 3. Defining measurement boundaries before writing code

A good benchmark has boundaries defined in words and clearly reflected in code.

### 3.1. Write a scope statement

Example:

> Measure the time of calling the sort function on a pre-created copy of the array; exclude data generation, array copying, order verification, and printing results.

This statement specifies:
- Data has already been prepared.
- Input copies are created outside the timed interval.
- Which function lies inside the timed interval.
- Which operations lie outside.

If the algorithm mutates the input, clarify whether each run receives a fresh array or continues using the mutated array.

### 3.2. Place the clock tightly around the operation to measure

General pattern:

    input = generate_input(seed)
    state = prepare_state(input)

    start = monotonic_clock()
    result = algorithm(state)
    stop = monotonic_clock()

    verify(result)
    report(stop - start)

Two clock calls bracket the core section. Data generation, preparation, and verification sit outside.

### 3.3. Do not put unintended work between the two marks

Inside the timed region, avoid:
- Printing logs.
- Updating UI.
- Writing report files.
- Generating random data.
- Reading configuration.
- Waiting for user input.
- Unnecessary allocations created by the harness.

If those operations are genuinely part of the algorithm or service under measurement, keep them and document the scope clearly.

### 3.4. Boundaries must be consistent across alternatives

When comparing A and B, both benchmarks need to measure the same kind of work. Do not measure only kernel for A while measuring B from file read to result write.

If two algorithms have different preparation structures, report at least:
- Preparation cost.
- Per-use cost.
- Total cost by expected number of uses.

## 4. Generating data outside the timed region

This is one of the most important rules when measuring an algorithm core.

### 4.1. Prepare beforehand

For example, to measure searching on an array:
1. Generate the array.
2. Sort the array if the problem requires it.
3. Generate the list of query keys.
4. Start the clock.
5. Run the queries.
6. Stop the clock.
7. Verify results.

If sorting is a precondition for queries, it does not need to be inside query time. But if the question is "how long does it take to build and query a new index", both phases must be measured.

### 4.2. Use a fixed seed when reproducibility is needed

A fixed seed helps recreate identical data and compare algorithms on the same input. Record the seed in the report.

However, using only one seed can produce an overly peculiar data sample. Test multiple seeds or multiple representative datasets if conclusions need to generalize.

### 4.3. Do not regenerate data inside each timed run unless within scope

If a benchmark generates a random array inside the timed loop, random number generation cost may exceed the sorting being measured. Then the result mainly reflects the data generator.

Instead, pre-generate inputs and select the corresponding input for each run.

### 4.4. Be careful with algorithms that mutate inputs

In-place sorting, partitioning, compression, or deletion algorithms modify data. If run repeatedly on the same object:
- The first run receives unprocessed data.
- Subsequent runs receive already-sorted or transformed data.

Results no longer compare the same workload.

A fresh copy can be created outside the timed region for each run. If copying is part of the real application, measure an additional end-to-end scenario that includes copying.

### 4.5. Keep data sufficiently large and diverse

Data that is too small may fit entirely in cache and time may be dominated by clock or function-call overhead. Monotonous data may trigger an unusually favorable case.

You should include:
- Small, medium, and large sizes.
- Random data.
- Structured data such as ascending or descending.
- Cases with many duplicates.
- Edge cases appropriate to the problem.

## 5. Separating result output from core time

Result output typically has unstable costs due to buffering, terminal, filesystem, network, and formatting.

### 5.1. Printing inside the timed loop distorts results

Example not to use when measuring a sorting algorithm:

    start = clock()
    sort(A)
    print(A)
    stop = clock()

Measured time includes formatting and printing every element. For large arrays, output can account for most of the total time.

### 5.2. Stop the clock before outputting

Suitable pattern:

    start = monotonic_clock()
    sort(A)
    stop = monotonic_clock()

    verify_sorted(A)
    print_summary(stop - start)

Print only a summary line after measuring, not the entire dataset.

### 5.3. Do not eliminate work by discarding results

Some compilers can eliminate computation if the result is unused and has no observable side effects. Then the benchmark might measure a program whose core was optimized away.

Consume the result after the timed region:
- Compute a checksum.
- Check an element or a meaningful property.
- Write the result to an observable variable.
- Use language benchmark mechanisms that prevent dead-code elimination.

Result consumption should sit outside the timed region if it is not part of the core operation, yet be sufficient to ensure the computed result is genuinely needed.

### 5.4. Do not put a large checksum inside the timed region unnecessarily

Computing a checksum over the entire output can be O(N) and alter the measurement. If the goal is kernel time, compute the checksum after stopping the clock. If checksum computation is part of real application work, measure it as a separate phase or in an end-to-end measurement.

## 6. Choosing the right clock

### 6.1. Monotonic clock

Use a monotonic clock to measure intervals. This clock does not jump backward due to system time synchronization or daylight saving adjustments.

Do not use a calendar clock (wall-clock date/time) to measure duration if the API can be adjusted.

### 6.2. Resolution

The clock needs resolution sufficiently fine relative to the operation being measured. If an operation takes only a few microseconds while the clock only resolves milliseconds, a single measurement is unreliable.

Solutions:
- Measure a batch of many consecutive operations.
- Increase repetitions within one timed interval.
- Divide total time by operation count.
- Use a high-resolution monotonic clock API.

### 6.3. Cost of calling the clock

Calling the clock also takes time. For very small operations, the cost of two clock reads can represent a significant fraction.

Batch measurement reduces relative impact:

\[
t_{\text{per-op}}=
\frac{t_{\text{batch}}}{k}
\]

where k is the number of operations in the batch. Choose k large enough without changing the workload or creating unrealistic cache effects.

### 6.4. Wall time and CPU time

- **Wall-clock time:** actual elapsed time from start to finish.
- **CPU time:** total CPU time actually spent running the process or thread.

An I/O-bound task can have large wall time but small CPU time. A parallel program has total CPU time larger than wall time because multiple cores work concurrently.

If the question is how long the user waits, measure wall time. If the question is how much CPU is consumed, measure CPU time. Do not substitute one for the other.

### 6.5. Measuring asynchronous tasks

If a function merely launches a task onto a GPU, thread pool, or I/O subsystem and returns immediately, measuring from call to return only reflects submission time.

To measure completion:
1. Start the clock.
2. Submit the task.
3. Wait for the completion event or synchronize with the proper API.
4. Stop the clock.

If you want to measure enqueue latency separately, measure it as a distinct metric. For GPUs, use events or synchronization mechanisms appropriate to the runtime; full-device synchronization can alter behavior if unlike real workloads.

## 7. Warm-up and system state

The first run often differs from subsequent ones. Differences can arise from JIT, cache, page allocation, library loading, branch predictors, and CPU frequency.

### 7.1. Warm-up

Warm-up means running preparatory iterations before recording official measurements so the system reaches a more stable state.

Warm-up can:
- Allow JIT to compile hot code.
- Load libraries and code pages.
- Initialize the runtime.
- Warm up caches.
- Initialize thread pools.
- Trigger common execution paths.

Do not include warm-up runs in main results if the goal is steady-state performance.

### 7.2. Cold-start and steady-state are two different questions

- **Cold-start:** measures first-run cost, including runtime initialization or data loading if that is what the user experiences.
- **Steady-state:** measures operation after the system has initialized and stabilized.

A serverless service may be very sensitive to cold-start; a continuous processing loop may care about steady-state. Measure the exact scenario under evaluation.

### 7.3. Warm cache and cold cache

Frequently accessed data can reside in CPU cache or OS page cache. Subsequent runs are faster as a result.

To measure warm-cache, reuse data purposefully. To measure cold-cache, use a controlled and permitted cache-cooling procedure in the measurement environment. Do not claim cold-cache merely because this is the first time the benchmark calls the function; the OS may already have cached the data.

### 7.4. Garbage collection

In garbage-collected runtimes, GC pauses can cause sudden latency spikes. You should:
- Record GC timestamps.
- Avoid creating unnecessary garbage in the kernel if that is not the object of study.
- If allocation is part of the real workload, keep it in end-to-end benchmarks.
- Run enough repetitions to observe the impact, without silently discarding slow runs.

### 7.5. CPU frequency and temperature

CPUs can change frequency based on load, power limits, and temperature. A machine that has just run heavy work may throttle due to heat.

Record power configuration, CPU, temperature, or throttling state if possible. Avoid comparing two algorithms under markedly different hardware conditions.

## 8. Benchmark pattern separating phases

A harness should clearly reflect the sequence of data generation, setup, measurement, verification, and output.

### 8.1. Basic pseudocode

    inputs = make_test_inputs(seed, sizes)
    warm_up(inputs)

    measurements = []

    for input in inputs:
        state = prepare_for_one_run(input)

        start = monotonic_clock()
        result = algorithm(state)
        stop = monotonic_clock()

        measurements.append(stop - start)
        verify(result, input)

    print_summary(measurements)

In this pattern:
- make_test_inputs sits outside the timed region.
- warm_up is not recorded in official samples.
- prepare_for_one_run sits outside the timed region.
- algorithm sits inside the timed region.
- verify and print_summary sit outside the timed region.

If prepare_for_one_run is a mandatory part of every real request, measure an additional scenario that includes it.

### 8.2. C++ with steady_clock

Illustrative example using the standard library monotonic clock:

    #include <chrono>
    #include <iostream>
    #include <vector>

    using Clock = std::chrono::steady_clock;

    auto input = make_input(seed);
    auto state = prepare(input);

    auto begin = Clock::now();
    auto result = algorithm(state);
    auto end = Clock::now();

    auto elapsed =
        std::chrono::duration<double, std::milli>(end - begin).count();

    verify(result, input);
    std::cout << "kernel_ms=" << elapsed << '\n';

This snippet only illustrates boundaries. In serious benchmarks, repeat multiple times, prepare fresh state if the algorithm mutates input, and consume results so the compiler does not eliminate computation.

### 8.3. Measuring multiple repetitions

    for repetition in 1..R:
        state = prepare_fresh_state(input)

        start = monotonic_clock()
        result = algorithm(state)
        stop = monotonic_clock()

        samples.append(stop - start)
        verify(result, input)

    summarize(samples)

If each run mutates state, recreate state outside the timed region. If the algorithm only reads state, it can be reused, but clearly specify whether the target is warm or cold cache.

### 8.4. Batch measurement for small operations

    state = prepare_state(input)
    start = monotonic_clock()

    for i in 1..K:
        consume(algorithm(state, query[i]))

    stop = monotonic_clock()

    average = (stop - start) / K

Here consume is a mechanism ensuring the result is used. If consuming the result has significant cost, place it outside the timed region or use a minimal sink and document it clearly. Do not let the compiler strip out all calls.

## 9. Repetitions and statistics

A single measurement cannot describe performance. OS, scheduler, cache, GC, and other processes cause timing to fluctuate.

### 9.1. Number of repetitions

Run multiple times on the same configuration and data type. Repetition count depends on variability and per-run cost; what matters is having enough to observe the distribution rather than picking a number merely for convenience.

One can run some warm-up iterations and then collect R official samples. Record R in the report.

### 9.2. Median

The median is the middle value when samples are sorted. It is less sensitive to a few unusually slow runs than the arithmetic mean.

For benchmarks with OS noise, the median is often a useful statistic for reporting typical time.

### 9.3. Mean and standard deviation

Mean:

\[
\bar t=\frac{1}{R}\sum_{i=1}^{R}t_i
\]

Standard deviation describes dispersion around the mean. Two algorithms with similar means but different variability can produce different operational experiences.

If the distribution has a long tail, the mean can be pulled up by a few very slow runs. In that case, also report median and quantiles.

### 9.4. Quantiles

P90 is the value not exceeded by roughly 90% of samples; P99 is analogous at the 99% level.

Quantiles are useful when caring about service tail latency. For short benchmarks with few samples, P99 is unstable; sufficient observations are needed and sample count must be stated.

### 9.5. Confidence intervals

When estimating uncertainty of a mean or median, use a confidence interval suited to the distribution and sampling design. Do not default to normal formulas when data is strongly skewed or sample size is too small.

Reporting confidence intervals helps distinguish likely real differences from measurement jitter.

### 9.6. Do not remove outliers arbitrarily

A slow sample may stem from another process, GC, page faults, or throttling. Before excluding, investigate the cause and define exclusion rules before viewing results.

If the goal is real-world latency, slow runs may be an important part of the distribution and should not be dropped.

## 10. Execution order and fairness

Measuring A many times and then measuring B can create bias due to temperature, cache, or system load changing over time.

### 10.1. Interleaving order

One can run in A, B, B, A order or seeded-shuffled order to reduce time-trend effects. Both A and B must receive the same input or equivalent copies.

### 10.2. Same data, same conditions

Ensure:
- Same input size and distribution.
- Same seed or same dataset.
- Same cache state per scenario.
- Same thread count and affinity.
- Same compiler, runtime, and optimization level.
- Same timing rules.

If one algorithm requires sorted input while another accepts arbitrary input, describe the difference and measure conversion cost when appropriate.

### 10.3. Avoid mutual interference

Two benchmarks running concurrently on the same CPU or device can contend for resources and distort measurements. Run sequentially in a stable environment or isolate resources when possible.

### 10.4. Record configuration

At minimum record:
- CPU and core/thread count.
- RAM and operating system.
- Language, compiler/runtime, and version.
- Optimization flags.
- Worker count.
- Input size.
- Seed and data generation method.
- Warm-up/cache state.
- Scope of measured time.

## 11. Input size and data distribution

Empirical analysis needs to check trends across n, not just a single size.

### 11.1. Use multiple sizes

Choose geometrically increasing sizes or an appropriate sequence to observe growth rate. For example:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,8\cdot10^3,\ldots\}
\]

Not every algorithm can handle large size sequences; choose a range matching available resources.

### 11.2. Measure multiple input structures

For sorting algorithms, one can try:
- Random array.
- Ascending array.
- Descending array.
- Many duplicate values.
- Nearly-ordered data.

For graph algorithms:
- Sparse graphs.
- Dense graphs.
- Uniform degree distribution.
- A few very high-degree vertices.
- Different connected components.

A conclusion valid only on one distribution must be explicitly stated as such.

### 11.3. Best, average, and worst case

Random benchmarks usually reflect one specific data distribution, not automatically the mathematical average-case analysis.

Distinguish:
- Best-case: most favorable input structure.
- Worst-case: most unfavorable valid input in the domain.
- Average-case: expectation under a defined distribution.
- Typical workload: observed practical dataset.

Without stating the distribution, the word "average" is misleading.

### 11.4. Time growth ratios

One can compare time when size doubles:

\[
R(n)=\frac{T(2n)}{T(n)}
\]

Some ideal trends:
- Linear: near 2.
- \(n\log n\): slightly above 2.
- Quadratic: near 4.
- Cubic: near 8.

These are only empirical indicators. Cache size, fixed overhead, memory allocation, and hardware limits can shift ratios considerably at small n.

## 12. Measuring stateful operations and mutated data

Many algorithms cannot run repeatedly on the same state and still receive the same workload.

### 12.1. In-place sorting

Each run needs a fresh copy of the unsorted array. Create copies outside the timed region if the goal is kernel sort time.

If you want to measure the actual cost of a request that must receive data and copy before sorting, measure end-to-end separately including copying.

### 12.2. Mutated structures

Inserting into a tree, deleting from a hash table, or updating a graph alters state. Create an identical initial state for each sample, or build a fixed sequence of operations replayed on a copy.

### 12.3. Algorithms with internal caches

If an algorithm builds its own cache or index on the first run, subsequent runs may measure the initialized fast path. This may reflect steady-state behavior, but does not represent cold-start.

State clearly whether internal caches are preserved across runs.

### 12.4. Reset state outside the timed region

If the goal is measuring core updates, recreate state before starting the clock. Yet if resetting is part of a real transaction, measure it in a separate measurement or end-to-end.

## 13. Measuring parallel algorithms

For parallel programs, measurement boundaries must include waiting for work completion, not just launching workers.

### 13.1. Wall time of the entire parallel region

Start the clock before dispatching work and stop after all workers finish. If only measuring the main thread submitting tasks, we have not measured algorithm completion time.

### 13.2. Synchronization

Use barriers, joins, future completion, or equivalent mechanisms to ensure results are ready before stopping the clock.

Do not wait extra if the API is already synchronous and guarantees completion upon return; however, understand the API contract clearly.

### 13.3. Thread pool warm-up

Creating workers the first time can carry significant cost. If measuring steady-state, initialize the pool beforehand and warm up. If the real application creates a pool per request, that cost belongs to end-to-end.

### 13.4. Throughput and latency

- Latency: time for one task or one request to complete.
- Throughput: number of tasks completed per unit time.

A system may increase throughput via batching while increasing individual request latency. Choose the metric matching the objective.

### 13.5. Speedup

With the same workload and same measurement boundary:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

If T1 measures only kernel while TP includes pool initialization, speedup is meaningless. Measurement scopes must match.

## 14. File reading, I/O, and core measurements

Generating data and reading data from files are two distinct activities. If the algorithm is studied on data already in RAM, file reading does not belong to kernel time. If the algorithm processes external-memory data, reads/writes are core parts and must be measured.

### 14.1. Separating read time

One can measure:
- Opening the file.
- Reading bytes.
- Decoding records.
- Loading data into structures.
- Algorithm processing.
- Writing results.

If the question is algorithm speed on data in RAM, prepare data beforehand. If the question is data pipeline performance, measure each phase and the end-to-end total.

### 14.2. Operating system cache

The first read may hit the storage device; subsequent reads may be served from page cache. Thus the exact same read call can take very different times.

Document whether the benchmark measures:
- Cold storage path.
- Warm page cache.
- A mixed operational state.

### 14.3. Buffering

If the runtime or library uses buffers, a write call does not necessarily mean data has been persisted to the device. When measuring durable writes, flushing or syncing per storage requirements may be needed. When measuring string building in RAM, disk flushing does not apply.

### 14.4. Do not use kernel measurements to claim I/O speed

If data is preloaded into RAM, results do not describe SSD read speed. Name benchmarks accurately and do not generalize beyond the measured scope.

## 15. Accuracy and reliability of measurements

A good clock is not enough if experimental design introduces bias.

### 15.1. Fixed overhead

For very fast operations, function call overhead, timing object creation, clock reads, and harness loops can be appreciable. One can batch many operations, while ensuring each operation remains equivalent to the real workload.

### 15.2. Measuring harness separately

One can run an empty benchmark to estimate loop and clock overhead. However, do not mechanically subtract overhead if the two cases have different cache or optimization behaviors.

It is better to reduce relative overhead via sufficiently large batches and report resolution limits.

### 15.3. Error and variability

A result should be accompanied by repetition count and statistics. If two algorithms differ in median by 1% while jitter is 8%, data is insufficient to conclude a stable difference.

### 15.4. Units

Record units clearly:
- ns: nanosecond.
- µs: microsecond.
- ms: millisecond.
- s: second.

Do not mix microsecond and millisecond figures in the same table without conversion.

### 15.5. Rounding

Maintain sufficient internal precision; round only when presenting. Do not report more digits than the reliability of the device and measurement procedure supports.

## 16. Comprehensive example: comparing two sorting algorithms

Suppose we need to compare two algorithms A and B on the same array of size n.

### 16.1. Flawed design

    start = clock()
    A = generate_random_array(n)
    sort_A(A)
    print(A)
    time_A = clock() - start

    start = clock()
    B = generate_random_array(n)
    sort_B(B)
    print(B)
    time_B = clock() - start

This design has several issues:
- The two algorithms receive two different arrays.
- Data generation time is included.
- Printing the entire array is included.
- Execution order can create bias.
- No warm-up or sufficient repetitions.

### 16.2. Suitable design for kernel time

    base = generate_random_array(n, seed)
    inputs_A = make_fresh_copies(base, repetitions)
    inputs_B = make_fresh_copies(base, repetitions)

    warm_up(A, base)
    warm_up(B, base)

    for repetition in randomized_order:
        input = fresh_input_for_this_algorithm(repetition)

        start = monotonic_clock()
        result = selected_sort(input)
        stop = monotonic_clock()

        sample[selected_algorithm].append(stop - start)
        verify_sorted(result)

Then compute median, quantiles, and dispersion. Copying and verification sit outside the timed region.

### 16.3. Additional end-to-end measurement

If the real application receives a new array, sorts it, and writes output, run a separate benchmark including:
- Receiving or creating input in a realistic manner.
- Allocation/copying if required by the real system.
- Sorting.
- Encoding or writing results.

Report the two groups separately:
- Kernel time.
- End-to-end time.

Do not pick one group and label it as the other.

### 16.4. Sample result table

| n | Algorithm | Samples | Median kernel | P90 | End-to-end |
|---:|---|---:|---:|---:|---:|
| 10,000 | A | R | measured | measured | measured separately |
| 10,000 | B | R | measured | measured | measured separately |
| 100,000 | A | R | measured | measured | measured separately |
| 100,000 | B | R | measured | measured | measured separately |

Do not fill hypothetical numbers into the table. The "measured" cells must be replaced with actual empirical results and corresponding units.

## 17. Common mistakes

### 17.1. Generating data inside the timed region

When the data generator takes significant time, the benchmark reflects the generator as well rather than the algorithm. Prepare inputs beforehand if the question is only kernel time.

### 17.2. Printing results before stopping the clock

Terminal and text formatting can be far slower than computation. Stop the clock before printing a summary.

### 17.3. Measuring only once

A single run can encounter scheduler delays, page faults, GC, or background tasks. Repeat many times and report the distribution.

### 17.4. Using a calendar clock

System clock adjustments can make intervals wrong. Use a monotonic clock to measure durations.

### 17.5. Calling un-warmed results steady-state

The first run may include JIT, library loading, or worker creation. Warm up or explicitly call it cold-start.

### 17.6. Reusing mutated inputs

Subsequent runs may receive already-sorted, compressed, or updated data. Prepare fresh state for each sample if needed.

### 17.7. Measuring enqueue instead of completion

Asynchronous tasks may not have finished when the launch function returns. Wait for completion when measuring completion time.

### 17.8. Compiler eliminates computation

If the result is unused, the benchmark may no longer measure the intended work. Consume the result after the timed region or use appropriate benchmark tools.

### 17.9. Comparing mismatched scopes

A measures only the algorithm, while B measures both data generation and output. The resulting time ratio is not a fair comparison.

### 17.10. Dropping slow samples without explanation

Slow samples can be real manifestations of tail latency. Exclude only with a predefined rule and identified cause; always record the number of excluded samples.

### 17.11. Measuring only one size

A single data point does not show growth trends. Measure across multiple n and multiple input shapes.

### 17.12. Calling a warm-cache benchmark device measurement

Data may already sit in page cache. If the goal is measuring storage, design a separate I/O scenario and document cache state.

## 18. Practical workflow

Before running a benchmark, complete the following steps:

1. **Write the measurement question.** Kernel, preprocessing, query, I/O, or end-to-end?
2. **Define start and end points.** State the first and last operations inside the timed interval.
3. **Decompose phases.** Data generation, setup, preprocessing, core, verify, and output.
4. **Decide which phases belong to the goal.** If excluding a phase, state the reason clearly.
5. **Prepare inputs.** Use the same data, seed, and distribution when comparing.
6. **Reset state.** Create copies or fresh state outside the timed region if the algorithm mutates data.
7. **Choose the clock.** Prefer a monotonic clock with sufficiently high resolution.
8. **Warm up purposefully.** Distinguish cold-start and steady-state.
9. **Synchronize.** Wait for tasks, GPU, or I/O to complete when the target is completion time.
10. **Run multiple samples.** Record repetition count and execution order.
11. **Verify results outside the timed region.** Confirm correctness after each sample or per a stated rule.
12. **Compute summary statistics.** Median, mean, quantiles, dispersion, and appropriate confidence intervals.
13. **Measure end-to-end separately if needed.** Do not use kernel time in place of user experience.
14. **Record the environment.** Hardware, software, compiler, runtime, thread count, seed, and cache state.
15. **Publish limitations.** State what was not measured and within what scope conclusions apply.

## 19. Benchmark report template

A report can use the following structure.

### 19.1. Objective

State the question clearly: comparing core time of two algorithms on data already in RAM, or measuring total pipeline time.

### 19.2. Timing scope

Record:
- Immediately before which operation timing begins.
- After which operation timing ends.
- Steps excluded from the timed interval.
- Steps measured separately.
- Whether asynchronous completion is awaited.

### 19.3. Data

Record:
- Size n.
- Data type and structure.
- Generation method or data source.
- Seed.
- Distribution and special cases.
- How state is refreshed between runs.

### 19.4. Environment

Record:
- CPU, RAM, and operating system.
- Compiler or runtime.
- Version and optimization flags.
- Worker count and affinity policy.
- Cache and warm-up state.
- Resource-competing processes if known.

### 19.5. Methodology

Record:
- Clock type.
- Number of warm-up iterations.
- Number of official samples.
- Order-shuffling method.
- Reported statistics.
- Rule for handling anomalous samples.

### 19.6. Results and interpretation

Report units, median or chosen statistics, quantiles, and variability. Clarify whether observed differences exceed measurement noise.

Do not conclude one algorithm has better asymptotic complexity from a single small benchmark. Combine empirical measurement with algorithm analysis and explain the scope of results.

## 20. Self-check exercises

### Exercise 1: Measurement boundaries

Suppose you want to measure sorting time of an array already in RAM. Where should array generation sit?

**Reference answer:** Outside the timed region. Prepare the array before starting the clock, unless the goal is measuring both data generation and sorting.

### Exercise 2: Result output

Why should you not print the entire array before stopping the clock when measuring kernel sort time?

**Reference answer:** Printing and formatting data has high cost, does not belong to the sorting operation, and can dominate results.

### Exercise 3: End-to-end

A service must read a file, analyze data, and write results. If the goal is user wait time, which scope must be measured?

**Reference answer:** End-to-end, from when the request starts until the result is ready; individual phases can be measured separately to explain bottlenecks.

### Exercise 4: Mutated input

An in-place sorting algorithm is run 10 times on the same array. Why might this design be flawed?

**Reference answer:** After the first run the array is already ordered; subsequent runs receive an input different from the initial workload. A fresh copy must be created outside the timed region for each run.

### Exercise 5: Clocks

Why use a monotonic clock instead of a calendar clock to measure intervals?

**Reference answer:** A monotonic clock does not step backward or jump due to system time synchronization, making it suitable for measuring duration.

### Exercise 6: Very fast operations

A function runs in a few tens of nanoseconds, while clock overhead is appreciable. How can the design be improved?

**Reference answer:** Measure a batch of many equivalent operations and divide total time by the operation count, while ensuring the compiler does not eliminate the result.

### Exercise 7: Warm-up

A Java benchmark runs much slower on the first run than on later runs. What is one possible cause?

**Reference answer:** JIT compiling hot code, runtime initialization, class loading, or cache warmup. Cold-start and steady-state must be distinguished.

### Exercise 8: Asynchronous execution

A GPU API returns immediately after submitting a kernel. To measure kernel completion time, what is needed?

**Reference answer:** Use events or appropriate synchronization and stop the clock after the work finishes; if only measuring enqueue, label it separately.

### Exercise 9: CPU time and wall time

A program waits for file reads for several seconds. Which metric reflects the time the user waits?

**Reference answer:** Wall-clock time. CPU time only counts time the CPU actively runs.

### Exercise 10: Median

Why is the median often useful when a few samples are unusually slow?

**Reference answer:** The median is less pulled by a few extreme values than the arithmetic mean, so it can better represent typical execution time.

### Exercise 11: Fair comparison

Algorithm A is measured on warm cache, B on cold cache. Can they be compared directly?

**Reference answer:** No. They require the same cache state or separate reporting of the two scenarios.

### Exercise 12: Compiler optimization

If a function's return value is unused, what might the compiler do?

**Reference answer:** It can eliminate computation that has no observable side effects. Consume the result or use benchmark mechanisms preventing dead-code elimination.

### Exercise 13: Multiple sizes

Why measure multiple sizes n instead of just one n?

**Reference answer:** One size does not show growth trends; multiple n help observe effects of the algorithm, cache, allocation, and system thresholds.

### Exercise 14: Preprocessing

An index is built once and used for one million queries. Which costs should be reported?

**Reference answer:** Report build time and query time separately; then compute total cost by expected query count to evaluate lifecycle usage.

### Exercise 15: Outliers

One sample is ten times slower than the others. Should it be deleted immediately?

**Reference answer:** No. Investigate GC, page faults, background processes, throttling, or harness errors; define handling rules before excluding and report transparently.

## 21. Key takeaways

Empirical time measurement begins with defining the question and boundaries. Kernel time measures the core operation on prepared data; end-to-end time measures the entire journey from request to result. Data generation, setup, preprocessing, verification, and result output are separate phases; include them in the timed interval only when they belong to the stated objective.

Prepare inputs outside the timed region when studying an algorithm's core, use identical data, and refresh state if the algorithm mutates inputs. Place a monotonic clock tightly around the operation to measure, wait for completion on asynchronous tasks, warm up according to the scenario, and prevent the compiler from stripping out work.

One run is not enough. Collect many samples, report medians or appropriate statistics, inspect quantiles and variability, check results outside the timed region, and maintain fair comparison conditions. Record size, data distribution, seed, hardware, runtime, cache state, and repetition count.

Finally, do not use kernel time to claim end-to-end performance or use a finite benchmark suite to prove worst-case bounds. Measurements answer the right question only when scope, data, environment, and aggregation methods are clearly described.
