# Fixed seeds, reproducibility, and limitations of randomized experiments

A randomized algorithm uses random choices to decide how to execute. In real programs, these choices are usually produced by a pseudorandom number generator (PRNG). A PRNG starts from an initial state called a **seed**, and then generates a sequence of values according to a deterministic rule.

When fixing the seed and keeping the same algorithm, generator, call order, and execution environment, we can reproduce the same sequence of choices and the same run. This is very useful for finding bugs, comparing two versions, and recording an experiment. However, a reproducible run does not prove that the algorithm has good average performance, nor does it prove that the random outcome is representative of all cases.

This lesson explains the relationship between seeds, PRNG state, and reproducibility; distinguishes re-running for debugging from independent repetition for statistical evidence; presents how to design experiments, measure uncertainty, and report results; and points out the limitations of fixed seeds in parallel programs and security systems.

## 1. Learning objectives

After this lesson, you can:

- Explain how a seed initializes the state of a PRNG.
- State the conditions required to reproduce a randomized run.
- Distinguish repeating the same seed from running multiple independent trials.
- Design a protocol to record seeds, generators, and execution environments.
- Distinguish reproducibility, statistical validity, and generalizability.
- Compute sample mean, standard deviation, and basic confidence intervals.
- Recognize when a running-time distribution has a heavy tail and the mean can be skewed.
- Distinguish Monte Carlo algorithms from Las Vegas algorithms.
- Explain how to amplify success probability via independent runs.
- Manage random streams in parallel programs.
- Recognize when a fixed or public seed is unsuitable for security requirements.

## 2. Seeds and pseudorandom number generators

### 2.1. A PRNG is a deterministic state machine

A PRNG maintains an internal state \(s_t\). Each time it is called, it updates the state and returns a value:

\[
s_{t+1}=F(s_t),
\qquad
u_t=G(s_t).
\]

Where:

- \(s_t\) is the state at step \(t\).
- \(F\) is the state transition function.
- \(G\) converts the state into the output value \(u_t\).
- \(s_0\) is the initial state.

The seed is used to create the initial state:

\[
s_0=I(\text{seed}),
\]

with \(I\) being the generator's initialization rule.

Once the seed has been fixed, the output sequence:

\[
u_1,u_2,\ldots,u_k
\]

is determined by the PRNG and the number of calls. Therefore, a PRNG does not create fresh physical randomness on each call; it deterministically computes the next pseudorandom value from its current state.

### 2.2. Example of reproducibility

Suppose an algorithm chooses a pivot by calling a PRNG to draw an index in the current subarray.

If the first run starts with seed 20261205, it may generate the indices:

    7, 2, 5, 1, 4, ...

When re-running with the same:

- Algorithm.
- PRNG version.
- Seed.
- Input.
- PRNG call order.

we obtain the same sequence of indices and usually obtain the same execution path.

If the seed changes, the index sequence usually changes. If the PRNG call order changes, even when the seed is unchanged, the values used at individual decisions may also change.

### 2.3. The seed is not the entire state

A seed usually only initializes the PRNG. During a long run, the state has evolved over many steps. If a program needs to resume from the middle of a run, saving only the initial seed may not be enough.

To resume accurately from a checkpoint, it may be necessary to save:

- The current state of the PRNG.
- The position or counter in the random stream.
- The state of the algorithm.
- Work queues or the state of processing threads.
- Relevant input data and configuration.

This is the difference between **restarting from the beginning** and **resuming an in-progress run**.

### 2.4. What properties does a good PRNG need?

A PRNG used for simulations and algorithms is typically evaluated by:

- **Determinism:** the same state produces the same sequence.
- **Sufficiently long period:** the sequence does not repeat too early within the scope of use.
- **Output distribution:** values have a distribution matching the requirements.
- **Correlation:** parts of the sequence do not have correlated structure that biases measurements.
- **Performance:** generation cost does not dominate the algorithm being measured.
- **Reproducibility:** the algorithm and state can be saved for re-execution.

A PRNG does not automatically guarantee these properties simply because it has a seed. Quality depends on the generator's design, initialization method, and usage.

## 3. What does a fixed seed help reproduce?

### 3.1. Reproducing an execution path

A run of a randomized algorithm can be modeled as:

\[
C(A,x,r),
\]

where \(x\) is the input, \(r\) is the random sequence used by the algorithm, and \(C\) is the cost.

If the PRNG and seed determine \(r\), we can write:

\[
C(A,x,\operatorname{PRNG}(\text{seed})).
\]

With the same \(x\) and seed, a run can be reproduced. This helps to:

- Reproduce a bug that only appears with a rare pivot choice.
- Inspect a specific randomized execution branch.
- Compare results before and after a code fix.
- Save a tricky case in a regression test suite.
- Allow others to investigate the exact same example.

### 3.2. Conditions for truly identical results

Using the same seed is a helpful condition, but not always sufficient to get bit-for-bit identical output.

Reproducibility also depends on:

1. **Input:** data must be identical, including ordering and encoding.
2. **PRNG:** the generator algorithm and version must be identical.
3. **Distribution:** how random integers are converted into floats, indices, or weighted choices must be identical.
4. **Call order:** conditional branches can cause the program to call the PRNG a different number of times.
5. **Parallelism:** execution schedules and the order in which random numbers are consumed can change.
6. **Environment:** library versions, compilers, hardware, and floating-point operations can affect results.
7. **External state:** timing, data streams, filesystems, or network services can introduce additional nondeterminism.

Therefore, when a result cannot be reproduced, one should not check only the seed. One must check all conditions that make the execution path deterministic.

### 3.3. Reproducing output and reproducing performance are two different things

A program can produce the exact same output yet have different running times due to:

- Different system load.
- Warm or cold caches.
- CPU or I/O contention.
- Operating system scheduling.
- Garbage collector activity.
- CPU frequency scaling.

A seed mainly helps reproduce random choices. It does not fix all factors affecting actual wall-clock time.

## 4. Re-running the same seed does not produce multiple independent samples

This is a very important point when conducting experiments.

Suppose we run an algorithm ten times with the same input and the same seed. If the program is completely deterministic given that seed, all ten runs use the exact same random sequence. We are merely observing the same random realization ten times.

Those runs can be useful for measuring system-induced timing variability, but they do not provide ten independent samples of the algorithm's randomized behavior.

### 4.1. Two different purposes

| Purpose | How to run | What can be concluded |
|---|---|---|
| Debugging an execution path | Repeat the same seed and input | Can reproduce the same random decisions |
| Measuring variation due to the algorithm | Use multiple independent seeds by design | Can estimate the cost distribution across seeds |
| Measuring system noise | Repeat the same configuration at different times or conditions | Assesses environmental fluctuation |
| Comparing two algorithms | Use the same input set and a controlled seed design | Can reduce noise in paired comparisons |

One should not use repeated runs with the same seed to claim having collected multiple independent samples of an algorithm's randomized behavior.

### 4.2. Independent seeds are not just different numbers

Two different seeds do not automatically guarantee two mathematically independent output sequences. The quality of stream separation depends on the PRNG and initialization method.

A good experimental design needs to:

- Use a generator designed for that purpose.
- Generate seeds or streams via a documented method.
- Avoid inventing simple seed formulas without knowing the PRNG's properties.
- Not reinitialize the same seed in every worker thread if the goal is to produce distinct sequences.
- Check whether the library supports stream splitting or independent counters.

### 4.3. When should the same seed be used?

The same seed is very useful when comparing two versions of an algorithm on the same random decisions.

For example, suppose we have version A and version B of a pivot-selection algorithm. Running both on the same input and the same seed helps reduce part of the variance caused by differing random decisions.

This is a paired comparison design. For each seed \(i\), record:

\[
D_i=T_{A,i}-T_{B,i}.
\]

Then analyze the mean of the differences:

\[
\overline D=\frac{1}{m}\sum_{i=1}^{m}D_i.
\]

If the two outcomes in a pair are positively correlated, this method typically reduces the variance of the difference compared to pairing unrelated runs. However, the benefit depends on how the two algorithms consume random numbers; the same seed does not guarantee they make the same logical decisions.

## 5. Designing a reproducible randomized experiment

A valuable experiment needs to be both reproducible and statistically well-designed.

### 5.1. Define the question before running

Examples:

- Does algorithm A have a lower average running time than B?
- How much does the algorithm's comparison count vary across seeds?
- What is the probability that the algorithm exceeds a time limit?
- Does the algorithm maintain solution quality as input size grows?

The question determines the quantity to measure. If the question is about average running time, recording only the fastest run is inappropriate.

### 5.2. Fix the factors to be controlled

For a meaningful comparison, one must record and control:

- The input set.
- Input sizes and structures.
- Source code version.
- Algorithm configuration.
- Random number generator and initialization method.
- Number of runs.
- Timing measurement method.
- Hardware and software environment.
- Rules for excluding failed runs or outliers.

One must distinguish factors held fixed for comparison from factors varied to measure effects.

### 5.3. Separate debugging experiments from statistical experiments

A practical workflow typically has two phases:

**Debugging phase**

- Use a fixed seed.
- Reproduce the failure.
- Inspect state and decisions.
- Fix the bug and re-run with the same seed.
- Save the failing case as a regression test.

**Measurement phase**

- Choose the number of runs and seed-selection rule in advance.
- Use multiple appropriate seeds or random streams.
- Run on an input set representative of the question.
- Save per-run results.
- Compute summary statistics and uncertainty.
- Disclose how seeds were generated and the run conditions.

The debugging phase answers “why did this run fail?”. The measurement phase answers “how does the algorithm's behavior vary under the chosen model?”.

### 5.4. Do not pick seeds after viewing results

Suppose an experimenter runs 100 seeds and reports only the seed with the best running time. This result suffers from selection bias.

Similarly, if one tries many seeds until the algorithm produces a nice solution and keeps only that solution, one no longer has an honest estimate of the quality of a typical randomized run.

To limit selection bias:

- Specify the seed generation or selection rule before running.
- Save all results, including poor ones.
- Do not discard a run just because it is slow or yields a bad solution.
- If data must be excluded due to an environment error, state the criterion and number of excluded runs.
- Separate seeds used for parameter tuning from seeds used for final evaluation.

### 5.5. Store seeds and results per run

A results table should contain at minimum:

| Field | Meaning |
|---|---|
| run_id | Run identifier |
| input_id | Input identifier |
| input_size | Input size |
| seed | Seed used or secure reference ID |
| rng_name | Generator name |
| rng_version | Generator or library version |
| algorithm_version | Algorithm version |
| elapsed_time | Running time |
| operation_count | Operation count if measurable |
| result_quality | Solution quality or outcome |
| success | Success status |
| environment | Execution environment |
| notes | Errors or special conditions |

If a seed contains sensitive information in a security system, do not write the secret seed directly into a public report. One can store a reference to a protected record or a controlled reproduction mechanism.

## 6. Statistics over multiple runs

Let \(X_i\) be the measured cost on the \(i\)-th run, for \(i=1,\ldots,m\).

If the runs are designed as independent samples from the same distribution, the sample mean is:

\[
\overline X=\frac{1}{m}\sum_{i=1}^{m}X_i.
\]

The sample mean is a natural estimator for the expected cost:

\[
E[X].
\]

However, reporting only the mean is insufficient, especially when the cost distribution has large spread.

### 6.1. Sample variance and standard deviation

Sample variance:

\[
s^2=\frac{1}{m-1}\sum_{i=1}^{m}(X_i-\overline X)^2.
\]

Sample standard deviation:

\[
s=\sqrt{s^2}.
\]

The standard deviation indicates how spread out the runs are around the mean. Two algorithms with the same mean but different standard deviations can produce very different operational behavior.

### 6.2. Standard error of the mean

If the samples are independent and have finite variance, the estimated standard error of the mean is:

\[
SE(\overline X)=\frac{s}{\sqrt m}.
\]

As the sample size increases, the standard error typically decreases as \(1/\sqrt m\). To cut the standard error in half, roughly four times as many samples are usually needed, holding other conditions constant.

Increasing the number of runs does not fix a flawed design. If every run uses the same seed and the same state, we gain no additional information about variation across seeds.

### 6.3. Confidence interval for the mean

When appropriate assumptions hold, an approximate \(1-\alpha\) confidence interval for the expectation has the form:

\[
\overline X
\pm
t_{m-1,1-\alpha/2}\frac{s}{\sqrt m}.
\]

Where \(t\) is the quantile of the Student's t-distribution with \(m-1\) degrees of freedom.

Note that:

- A confidence interval describes the uncertainty of the mean estimate under the sampling model.
- It does not say that individual runs fall within that interval.
- It does not fix biased seed selection.
- If the distribution is heavily tailed or the sample size is small, the approximation may be poor.
- If the runs are dependent, the standard error formula above may be invalid.

### 6.4. When cost is bounded

If the measured quantity always lies in the interval \([a,b]\), Hoeffding's inequality for independent samples states:

\[
P(|\overline X-E[X]|\ge\varepsilon)
\le
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right).
\]

To ensure the probability of deviating by more than \(\varepsilon\) is at most \(\delta\), a sufficient condition is:

\[
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac{2}{\delta}.
\]

This formula is useful for understanding the relationship between the number of runs, accuracy, and confidence level. It requires a justified bound \([a,b]\) and independent samples. It should not be applied mechanically to unbounded running times or heavy-tailed distributions.

## 7. Do not look only at the mean

The running time of a randomized algorithm can be strongly skewed. A small number of very slow runs can raise the mean substantially.

One should also examine:

- **Median:** the middle value when the runs are sorted.
- **90th, 95th, 99th percentiles:** describe slow runs in the tail.
- **Standard deviation:** spread around the mean.
- **Threshold-exceedance rate:** empirical probability that time exceeds a limit.
- **Success rate:** number of runs meeting correctness or quality criteria divided by total runs.
- **Distribution of solution quality:** important for randomized optimization algorithms.

For example, two algorithms have average running times of 1 second and 1.1 seconds respectively. If the second algorithm has a 99th percentile of only 1.3 seconds while the first frequently exceeds 10 seconds, the mean alone fails to capture the operational risk.

### 7.1. Heavy tails and limits of small sample sizes

With a heavy-tailed distribution, a small sample may contain no extremely slow run. In that case, the sample mean can underestimate the risk.

One should:

- Increase the number of runs if tail estimation is needed.
- Report percentiles alongside sample count.
- Explicitly state timeouts and how timed-out runs are handled.
- Not replace a timeout with an arbitrary value without explanation.
- Use statistical methods appropriate for the distribution and measurement goal.

If many runs are stopped at a time limit, the timing data is censored at that threshold. One cannot treat all of them as runs that finished right at the threshold.

## 8. Monte Carlo and Las Vegas algorithms

Fixed seeds are especially useful when analyzing the two types of randomized algorithms.

### 8.1. Monte Carlo algorithms

A Monte Carlo algorithm has a bounded running time under its model, but can return a wrong result with small probability.

For example, a property-testing algorithm may answer correctly with probability at least \(1-\varepsilon\), for every valid input under its assumptions.

For a specific seed, the algorithm may:

- Answer correctly.
- Answer wrongly within the allowed probability bound.

Re-running with the same seed usually reproduces the same wrong or right result. That is useful for debugging, but does not reduce the statistical error probability.

### 8.2. Las Vegas algorithms

A Las Vegas algorithm always returns a correct result, but its running time can be random.

For example, a data structure or search algorithm may use random choices to determine the number of steps, yet still verify the condition before returning the result.

With a fixed seed, we obtain a concrete running time. Many different seeds allow estimating the expectation and tail of the running time.

### 8.3. Comparison

| Feature | Monte Carlo | Las Vegas |
|---|---|---|
| Correctness | Bounded error probability | Always correct |
| Cost | Typically has a clear time bound under the model | Time can be random |
| Fixed seed | Reproduces right or wrong result | Reproduces execution path and time |
| Quantities to evaluate | Error probability, cost | Expectation and distribution of running time |
| How to improve | Amplify correctness probability | Improve running-time distribution |

A practical algorithm may combine both kinds of properties. When describing it, state clearly what is guaranteed and what is random.

## 9. Amplifying success probability

If a Monte Carlo algorithm has success probability at least \(1-\varepsilon\), we can run it multiple times independently and combine the results to reduce the error probability.

Suppose each run has error probability at most \(\varepsilon<1/2\), the runs are independent, and the results can be combined by majority voting. Then, the probability of a wrong majority decreases rapidly with the number of repetitions.

One form of the Chernoff bound shows:

\[
P(\text{majority is wrong})
\le
\exp\left(-2k(1/2-\varepsilon)^2\right),
\]

where \(k\) is the number of independent runs, in the model where runs have error probability at most \(\varepsilon\).

The independence condition is crucial. Re-running with the same seed does not create independent trials. If all runs repeat the exact same pseudorandom sequence, the error of the first run can repeat identically.

### 9.1. Result combination must fit the problem

Majority voting fits when runs return the same discrete answer. For optimization algorithms, one can keep the best solution by the objective function if solutions can be evaluated. For sampling algorithms, one can merge samples or estimate using an appropriate formula.

One should not repeat an algorithm mechanically. One must determine:

- Which outcomes count as success.
- Whether the runs are independent.
- The rule for combining outputs.
- The added cost.
- The error probability after amplification.

## 10. Seeds in testing and debugging

### 10.1. Recording seeds when a failure occurs

When a randomized test fails, the failure report should record:

- Seed.
- Input or how the input was generated.
- PRNG version.
- Algorithm version.
- Configuration.
- State or step where the error occurred, if available.
- Expected result and actual result.

A test can print the seed upon failure so developers can reproduce it.

Pseudocode example:

    seed = choose_seed()
    rng = RandomGenerator(seed)
    result = run_algorithm(input, rng)

    if not check(result):
        print("FAILED_SEED =", seed)
        save_input(input)
        save_algorithm_version()

When reproducing the bug, reuse the saved seed and input. If the program changes how it consumes random numbers, the same seed may no longer reproduce the exact old bug; in that case additional state or intermediate data must be saved.

### 10.2. Regression test suites with fixed seeds

After finding a bug, that case should be turned into a regression test.

A good test suite may include:

- Several fixed seeds representing known cases.
- Edge-case inputs.
- Directly saved randomized inputs.
- Invariants to check.
- A batch of newly generated seeds in each extended test run.

Fixed seeds prevent known bugs from slipping back out of the test suite. New seeds continue exploring unknown cases.

### 10.3. Avoid relying on a single seed

If all tests use only one seed, the program might happen to work well on that specific sequence while failing on other sequences.

One should combine:

1. Deterministic tests with fixed seeds.
2. Randomized tests with multiple seeds.
3. Edge-case and worst-case input tests.
4. Saving every failing case for reproduction.

## 11. Seeds and performance measurement

### 11.1. Distinguishing algorithm time from generation time

If an algorithm calls the PRNG very frequently, generation cost can account for a significant share of running time.

There are two different questions:

- How many core operations does the algorithm perform if drawing a random number is treated as an abstract operation?
- How long does the actual program take when using a concrete PRNG?

When measuring an implementation, PRNG cost should be included if it is part of the program. When analyzing a model, state clearly how random operations are accounted for.

### 11.2. Reproducible benchmarking protocol

A useful benchmark should record:

- Source code or commit.
- Compiler and compiler flags.
- Runtime and library versions.
- CPU, RAM, operating system.
- Input set and how inputs were generated.
- PRNG, version, and seeds.
- Number of runs.
- Warm-up or cold-start rules.
- Timing method and units.
- Reported statistics.

Initialization should be separated from measurement if the question concerns only processing. If the question is total system cost, initialization must also be measured.

### 11.3. Comparing algorithms using paired design

When comparing A and B, using the same inputs and a pre-designed set of seeds can reduce some confounding noise.

For each input-seed pair, compute:

\[
D_i=T_{A,i}-T_{B,i}.
\]

Then report:

- Mean of \(D_i\).
- Standard deviation of \(D_i\).
- Appropriate confidence interval.
- Timing percentiles if the tail matters.

If A and B consume random numbers differently, the same seed does not guarantee corresponding identical decisions. When comparing over the same logical random samples is needed, one can design an event-based or index-based generator, ensuring that the mapping does not alter the distribution required by the algorithms.

## 12. Randomness in parallel programs

In a sequential program, the PRNG call order is usually determined by the execution path. In a parallel program, multiple threads may call the generator in an order that varies with the execution schedule.

### 12.1. Sharing a stateful PRNG

If multiple threads access a single stateful PRNG:

- Lock contention can arise.
- Draw order depends on scheduling.
- One thread may consume a number that another run gave to a different thread.
- Results may not be reproducible when thread count or scheduling changes.

Synchronization locks can protect the state, but do not automatically guarantee mapping the same number sequence to the same task across runs.

### 12.2. Splitting random streams

One approach is to assign a dedicated random stream to each task or group of tasks.

One must ensure:

- Streams are initialized using a method supported by the PRNG.
- The same state is not accidentally reused.
- Task identifiers are stable if reproducibility is required.
- Worker count and work partitioning are recorded.
- It is not assumed that seed plus thread ID always produces independent streams.

### 12.3. Counter-based or event-keyed PRNGs

Some designs compute a pseudorandom value from a key, counter, and event identifier:

\[
u=H(\text{key},\text{counter},\text{event\_id}).
\]

This organization can make results independent of thread call order unlike a shared stateful PRNG, provided event IDs are defined stably and without collisions.

However, using an arbitrary counter or hash function does not automatically create a quality PRNG. Analyzed designs and appropriate libraries must be used.

### 12.4. Parallel reproducibility has other factors

Even when random streams are properly split, floating-point results can differ due to summation order, reduction order, or data races. Floating-point addition is not strictly associative:

\[
(a+b)+c \ne a+(b+c)
\]

in floating-point arithmetic.

Therefore, parallel reproducibility may require fixing task partitioning, result-merging order, and nondeterministic operations.

## 13. Fixed seeds and security

Fixed seeds are great for simulation and debugging, but are not always suitable for security purposes.

### 13.1. Do not use public seeds for secrets

If an ordinary PRNG is initialized with a public or predictable seed, an attacker can predict the output sequence.

Simulation PRNGs with fixed seeds must not be used to generate:

- Authentication tokens.
- Password reset codes.
- Cryptographic keys.
- Nonces that must be unpredictable.
- Random values protecting access control.

These cases require a cryptographic random number generator (CSPRNG) and an appropriate entropy source.

### 13.2. Secret seeds must also be managed

In a security system, a seed can be sensitive data. One must:

- Use a secure seed generation source.
- Protect the seed from unauthorized reading.
- Not write secret seeds into public logs.
- Not reuse seeds in a way that leaks relationships between streams.
- Use cryptographic APIs designed for the specific purpose.

If a security incident needs to be reproduced, necessary data can be stored in an access-controlled vault with proper authorization and auditing procedures.

### 13.3. Public seeds in public algorithms

A public seed can be useful for transparency or verifying a reproducible computation. However, if an adversary is allowed to choose the input after learning the seed, they can exploit the known sequence.

One must determine the ordering:

1. Is the input committed before or after the seed is revealed?
2. Can the seed be re-selected?
3. Who controls the seed source?
4. Can an adversary try multiple seeds to pick a favorable outcome?

A seed-disclosure mechanism can provide transparency, but does not automatically prevent cherry-picking or manipulation.

## 14. Limitations of randomized experiments

Testing and experiments are tools for observation and verification, not a substitute for proofs.

### 14.1. Cannot test every seed

The seed space is usually huge. An experiment observes only a small subset of initial states. Observing no failures in tested runs does not prove that no failures exist.

### 14.2. One good sample does not prove good expectation

One seed may produce a very fast running time, while other seeds may produce bad partitions or long execution paths.

Multiple runs suited to a statistical model are required to estimate the expectation or tail.

### 14.3. Experiments do not prove independence

Choosing different seeds does not by itself prove that PRNG sequences are independent. One must rely on the generator's properties and stream-splitting method.

### 14.4. Experiments do not prove correctness for all inputs

An algorithm can return correct results on millions of samples yet still fail on an edge-case input.

One must combine:

- Correctness proofs.
- Invariant checks.
- Boundary testing.
- Randomized testing.
- Regression testing.
- Probabilistic analysis if the algorithm has error.

### 14.5. Experiments do not prove the model distribution matches reality

If a benchmark uses uniform permutations while production data is ordered or clustered, results may not generalize.

One must verify distributional assumptions and how data is generated.

### 14.6. Testing many configurations creates a selection problem

If one tries many parameters, seeds, inputs, and versions and publishes only the best result, estimates will be biased.

One should separate data used for development from data used for final evaluation, and record all experiments performed.

## 15. Comprehensive example: evaluating randomized Quicksort

Suppose we need to compare two versions of Quicksort:

- A chooses pivots randomly using a stateful PRNG.
- B chooses pivots using another implemented mechanism.

An experimental procedure can proceed as follows.

### Step 1: Define the question

Compare running time and comparison counts on arrays of size \(n\), under specified input distributions.

### Step 2: Choose the data

Construct a suite of inputs:

- Random arrays.
- Already sorted arrays.
- Reverse-sorted arrays.
- Arrays with many duplicate values.

Save the exact input data or data-generation rules.

### Step 3: Lock the seed protocol

Choose the seed list or seed-generation rule in advance. Do not change seeds just because results are unfavorable.

Record the PRNG version and how outputs are converted into pivot indices.

### Step 4: Run experiments and save raw data

For each run, save:

- Input identifier.
- Seed.
- Version A or B.
- Comparison count.
- Running time.
- Whether the sort output is correct.

### Step 5: Verify correctness

After each run, verify:

- Is the output array sorted?
- Does the output preserve the multiset of elements?
- Are any elements missing or duplicated?

### Step 6: Analyze results

Compute mean, standard deviation, median, and high percentiles. Plot or tabulate by input size.

If comparing A and B using the same inputs and seeds, analyze paired differences. State explicitly whether the same seed produces the same logical decision sequence or merely uses the same initial value.

### Step 7: Interpret scope properly

If A is faster in the experiment, the appropriate conclusion is that A is faster on the tested dataset, seeds, configuration, and environment, with the reported uncertainty.

One cannot conclude from that alone that A is always faster on all inputs or in all environments.

## 16. Reproducibility checklist

Before publishing a result, check:

- [ ] Seed or seed-generation method has been recorded.
- [ ] PRNG name and version have been recorded.
- [ ] Input or input-generation rules have been recorded.
- [ ] Algorithm version and configuration have been recorded.
- [ ] Hardware and software environment have been recorded.
- [ ] Clearly distinguished whether runs are for debugging or statistical measurement.
- [ ] Statistical runs do not merely repeat the same seed.
- [ ] Per-run data has been saved, not only aggregate results.
- [ ] Sample count and dispersion have been reported.
- [ ] Handling of timeouts and failed runs has been explained.
- [ ] Limitations of the input distribution have been stated.
- [ ] Security requirements have been checked before disclosing seeds.

## 17. Self-check exercises

### Exercise 1: Same seed

A program uses a PRNG and is run twice with the same input, same seed, same library version, and same call order. What is expected?

**Solution.** The pseudorandom sequence and decisions based on that sequence will be reproduced. If other factors are also deterministic, the execution paths can be identical.

### Exercise 2: Ten runs with the same seed

A team runs an algorithm ten times with the same seed and uses the ten running times to estimate variation across seeds. Is this approach valid?

**Solution.** No. The runs repeat the same random sequence, so they are not ten independent samples of behavior across seeds. They can measure system timing noise, but cannot measure the cost distribution across different random choices.

### Exercise 3: Saving seeds when a test fails

A randomized test fails without saving the seed. Why is investigation harder?

**Solution.** It is not easy to reproduce the sequence of decisions that led to the bug. One must save the seed, input, PRNG, algorithm version, and relevant state.

### Exercise 4: Picking the best result

A researcher tries 200 seeds and reports only the seed with the fastest running time. What is the problem?

**Solution.** This is post-observation cherry-picking. The best time does not represent the expectation or typical percentiles. One must report the full protocol and statistics of the pre-specified runs.

### Exercise 5: Confidence interval

An experiment has \(m\) independent runs with sample standard deviation \(s\). How is the standard error of the mean estimated?

**Solution.**

\[
SE(\overline X)=\frac{s}{\sqrt m}.
\]

The formula assumes independent and identically distributed runs with finite variance.

### Exercise 6: Monte Carlo vs. Las Vegas

An algorithm always returns the correct result, but its running time varies with the seed. Which type is it?

**Solution.** This is characteristic of a Las Vegas algorithm: correctness is guaranteed, while cost is random.

### Exercise 7: Probability amplification

An algorithm has error probability less than \(1/3\). Does running it again multiple times with the same seed reduce the error probability?

**Solution.** No. Independent runs and an appropriate combining rule are required, such as majority voting when each run returns the same type of answer.

### Exercise 8: Parallel programs

Multiple threads call a shared stateful PRNG. Why can results vary between runs even when the seed is unchanged?

**Solution.** The order in which threads draw values depends on the scheduler. Each thread can receive different segments of the random sequence. Dedicated streams or event-based generators with stable assignment are needed.

### Exercise 9: Security

Should a public fixed seed be used to generate login tokens?

**Solution.** No. Tokens must be unpredictable. A CSPRNG and an appropriate entropy source must be used, not a simulation PRNG with a public seed.

## 18. Recommended practical workflow

When developing a randomized algorithm, one can apply the following workflow:

1. Choose a PRNG suited to the intended purpose.
2. Specify how seeds are initialized and stored.
3. Record the PRNG version and output conversion rule.
4. Use fixed seeds to reproduce bugs and create regression tests.
5. When measuring statistics, choose multiple seeds or streams under a pre-specified protocol.
6. Verify run independence and distributional assumptions.
7. Save raw data for every run.
8. Compute mean, dispersion, and percentiles suited to the question.
9. Report confidence intervals or error bounds when appropriate assumptions hold.
10. Check the effects of parallelism, environment, and generation cost.
11. Do not cherry-pick seeds or results after observing outcomes.
12. Check security requirements before saving or publishing seeds.

## 19. Conclusion

A fixed seed turns a pseudorandom run into a reproducible case, aiding debugging and regression testing. For reliable reproduction, one must also save the input, PRNG, version, call order, and influential environmental factors.

Reproducing the same seed and collecting multiple independent samples are two different goals. Measuring performance or success probability requires a pre-determined experimental protocol, an appropriate number of runs, raw data, and uncertainty statistics. The mean should be examined alongside dispersion and tails, especially when running times can vary widely.

Randomized experiments help explore behavior and provide empirical evidence, but do not replace correctness proofs or guarantees across all inputs. For parallel programs, random streams and computation order must be managed. For security applications, a CSPRNG and secure seed management are needed; a fixed simulation seed is not a mechanism for generating secrets.
