# Choosing Random Sources for Repeatable Testing

Repeatable testing requires generating the same random data when rerun with the same configuration. In Java 21, you can use the `RandomGenerator` API to pass a random source into the code under test, and use `RandomGeneratorFactory` to select a specific algorithm. By combining an explicitly chosen algorithm with a recorded seed, a development team can reproduce a failing scenario instead of guessing what data appeared in the previous run.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), the goal is not merely generating random numbers, but also controlling the number source, seed, call order, and how sources are partitioned across parallel tasks. A hidden random source inside `Math.random()` or `ThreadLocalRandom.current()` is unsuitable when exact test data needs to be reproduced.

## RandomGenerator and RandomGeneratorFactory

Java 17 introduced the `java.util.random` package; Java 21 continues to support these APIs. `RandomGenerator` is the common interface for pseudo-random value generators. It provides methods such as `nextInt()`, `nextLong()`, `nextDouble()`, and overloads that accept value bounds.

`RandomGeneratorFactory` helps select and create generators by algorithm name. For example, JDK 21 provides the `L64X128MixRandom` algorithm from the LXM family:

```java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

long seed = 0x5EED_2021L;

RandomGeneratorFactory<RandomGenerator> factory =
        RandomGeneratorFactory.of("L64X128MixRandom");

RandomGenerator random = factory.create(seed);

System.out.println(random.nextInt(1, 101));
System.out.println(random.nextDouble(0.0, 1.0));
```

`factory.create(seed)` creates a generator starting from the chosen seed. For `nextInt(origin, bound)`, the lower bound is inclusive and the upper bound is exclusive; thus `nextInt(1, 101)` produces numbers from 1 to 100. Range-based calls clearly express the data domain being tested.

If the algorithm name does not exist in the current runtime, `RandomGeneratorFactory.of()` throws an error instead of silently picking another algorithm. You can list the algorithms provided by the runtime:

```java
RandomGeneratorFactory.all()
        .map(RandomGeneratorFactory::name)
        .sorted()
        .forEach(System.out::println);
```

Choosing an explicit name avoids depending on the runtime's default generator. `RandomGenerator.getDefault()` is convenient when algorithm control is unnecessary, but it is not a good choice when you need to reproduce a number sequence across multiple runs.

## Seed, Algorithm, and Call Order Determine the Number Sequence

For a pseudo-random generator, the seed initializes the internal starting state. When using the same algorithm, the same seed, and the same call order of generation methods, the generator reproduces the same result sequence according to the contract of that algorithm and implementation.

```java
static void printScenario(long seed) {
    RandomGenerator random = RandomGeneratorFactory
            .<RandomGenerator>of("L64X128MixRandom")
            .create(seed);

    int quantity = random.nextInt(1, 101);
    double discount = random.nextDouble(0.0, 0.30);
    boolean express = random.nextBoolean();

    System.out.printf("quantity=%d, discount=%.4f, express=%s%n",
            quantity, discount, express);
}

public static void main(String[] args) {
    long seed = 0x5EED_2021L;
    printScenario(seed);
    printScenario(seed); // Same algorithm, seed, and call order, so it yields the same result.
}
```

If another `nextInt()` call is inserted at the beginning of the method, all subsequently generated values shift in the sequence. Therefore, when reproducing a bug, you must preserve both the seed and the version of the data-generation logic, or record the generated inputs directly. The seed alone is insufficient if the call order has changed.

For tests that must be reproduced across multiple environments, record at least:

- The algorithm name, for example `L64X128MixRandom`.
- The full seed, without truncating or recording only part of it.
- The JDK version and execution environment when exact reproduction across runtimes is needed.
- The version or commit of the data-generation code and the sequence of generation calls.
- The actual input that triggered the failure, if storage cost permits.

An explicit algorithm name avoids changes to the default generator, though you should not assume every provider or JDK version ships the exact same set of algorithms. If bit-for-bit reproduction across runtime versions is required, pin a verified environment or choose an API whose sequence guarantees match the requirement. `java.util.Random` has a specified guarantee on its output sequence when given the same seed and call sequence, so it remains a valid choice when that property outweighs the characteristics of newer generators.

## Injecting the Generator into Code Under Test

Business functions should not call `Math.random()` internally or instantiate a new generator inside themselves. Accept `RandomGenerator` as a parameter so tests can control the random source:

```java
import java.util.random.RandomGenerator;

record OrderInput(int quantity, double discount) {}

static OrderInput generateOrderInput(RandomGenerator random) {
    int quantity = random.nextInt(1, 101);
    double discount = random.nextDouble(0.0, 0.30);
    return new OrderInput(quantity, discount);
}
```

The test chooses the algorithm and seed at the data-generation boundary:

```java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

long seed = 2021L;
RandomGenerator random = RandomGeneratorFactory
        .<RandomGenerator>of("L64X128MixRandom")
        .create(seed);

OrderInput input = generateOrderInput(random);
// Invoke the logic under test with repeatably generated input.
```

Passing this dependency offers several benefits:

- Tests can recreate data using a known seed.
- The same business logic can be tested with many different seeds.
- Fake or specialized generators can be used in tests that require strict control.
- Business code does not depend on a global random source.

In unit tests, create a fresh generator for each test case or scenario so test execution order does not alter the data seen by other tests. Sharing a global mutable generator lets an earlier test consume values and cause a later test to receive a different sequence.

## Recording the Seed to Reproduce Failures

When running many random scenarios, log the seed alongside test information. If an input causes a test failure, you can rerun that exact scenario:

```java
static void runScenario(long seed) {
    RandomGenerator random = RandomGeneratorFactory
            .<RandomGenerator>of("L64X128MixRandom")
            .create(seed);

    OrderInput input = generateOrderInput(random);
    verifyOrder(input);
}

public static void main(String[] args) {
    long seed = Long.parseLong(System.getProperty("test.seed", "2021"));
    System.out.println("test.seed=" + seed);
    runScenario(seed);
}
```

When CI reports a failure, preserve the `test.seed` value in the logs. You can rerun with the corresponding JVM argument, such as `-Dtest.seed=2021`. In test frameworks, include the seed in assertion messages or reports so developers can easily copy and replay the scenario.

A fixed seed makes a scenario repeatable, but does not by itself guarantee adequate test coverage. Run a stable default seed in CI to detect regressions, while optionally running an additional set of varying seeds on a schedule or separate job to broaden data coverage. When a randomized job fails, always save the seed to turn a random failure into a reproducible test.

## Using SplittableRandom When Independent Random Streams Are Needed

`SplittableRandom` implements `RandomGenerator.SplittableGenerator` and supports creating child generators via `split()`. This is useful when distributing random data across multiple execution branches or workers without sharing a mutable generator across threads.

```java
import java.util.SplittableRandom;

long masterSeed = 42L;
SplittableRandom root = new SplittableRandom(masterSeed);

SplittableRandom workerA = root.split();
SplittableRandom workerB = root.split();

int valueA = workerA.nextInt(1, 1_001);
int valueB = workerB.nextInt(1, 1_001);
```

If child generators are created in the same order from the same master seed, the generator split tree can be reproduced. Each worker has its own state, so the order in which the scheduler runs worker A or B does not alter the internal number sequence of the other worker.

The critical condition is that splitting must be deterministic. If workers race to call `split()` on the same root in an unspecified order, which child generator receives which branch can change depending on execution scheduling. Create or assign child generators in a deterministic order before running in parallel, or derive separate seeds from a stable ID for each test case.

`SplittableRandom` is not designed for concurrent calls from multiple threads on a single instance. Do not share `root`, `workerA`, or `workerB` across multiple threads mutating state simultaneously. Each worker should own its own generator.

## Reproducing Parallel Tests Independent of Scheduling

A single random source shared among multiple workers can make results depend on call order. For example, if workers A and B both call `nextInt()` on a shared generator, which worker obtains a value first depends on the scheduler. Even with the same initial seed, data assigned to each worker can differ between runs.

Assign a separate generator to each test case using a stable rule:

```java
long masterSeed = 2021L;

SplittableRandom root = new SplittableRandom(masterSeed);
SplittableRandom[] randoms = new SplittableRandom[3];

// Create and assign generators in a fixed order before running in parallel.
for (int i = 0; i < randoms.length; i++) {
    randoms[i] = root.split();
}

// Each worker uses only its own assigned generator.
```

If test cases are identified by a stable ID, you can design a function that turns an ID into an individual seed using a well-defined and tested integer mixing operation. Avoid using `String.hashCode()` as a sole identifier because collisions can occur. Whether using splitting or per-case seeds, keep the mapping from test case to generator stable so failures can be reproduced accurately.

## Comparing Common Random Sources

| Source | Seed control for tests? | Suitable for repeatable testing? | Notes |
| --- | --- | --- | --- |
| `RandomGenerator` created via `RandomGeneratorFactory` with explicit algorithm and seed | Yes | Yes | Suitable when you want to pick a specific algorithm and inject via interface |
| `Random` | Yes | Yes | Output sequence is specified to be stable for the same seed and call sequence; remains a valid API |
| `SplittableRandom` | Yes | Yes | Useful when splitting generators for independent branches or workers; do not share one instance concurrently |
| `ThreadLocalRandom.current()` | No supported application seeding API | Not suitable | Optimized for per-thread randomness, not for seed-based replay |
| `Math.random()` | No seed passed by application | Not suitable | Convenient global source, hard to control in tests |
| `SecureRandom` | Provider/seed can be configured, but goal is security | Usually not suitable | Intended for security values; do not turn it into a deterministic test generator by arbitrarily seeding it |

Do not use pseudo-random generators such as `Random`, LXM, or `SplittableRandom` to generate security tokens, passwords, keys, or nonces requiring unpredictability. For security purposes, use `SecureRandom` and do not attempt to make its sequence predictable for testing convenience. Tests should mock or inject the security-value generation boundary rather than weakening production entropy sources.

## Why ThreadLocalRandom and Math.random Are Unsuitable for Replay

`ThreadLocalRandom.current()` provides a generator bound to the current thread, useful when many threads need random numbers without contending on a shared generator. However, the API does not let applications set a seed to replay a sequence on demand. `setSeed()` is not a supported mechanism for `ThreadLocalRandom` and can throw `UnsupportedOperationException`.

`Math.random()` returns a pseudo-random `double` value from 0.0 up to less than 1.0, but does not allow callers to pass a seed or pick an algorithm. It is convenient for simple examples, but hides dependencies and makes reproducing test data harder.

In testing, replace both sources with an externally passed `RandomGenerator`. If production needs `ThreadLocalRandom` for optimization, keep that choice at the composition root or adapter; data-generation logic should depend on the interface so tests can supply a seeded generator.

## Choosing an Algorithm by Goal

Not every random algorithm shares the same properties. When using `RandomGeneratorFactory`, consider:

- **Reproducibility:** the algorithm must be explicitly chosen, the seed must be recorded, and the runtime must provide that exact algorithm.
- **Speed and throughput:** benchmark under real workloads if number generation accounts for a significant share of runtime.
- **Generator splitting:** choose a splittable generator when you need to create multiple independent number streams for parallel tasks.
- **Statistical quality:** use a generator designed for simulation/testing; do not write simple custom algorithms without understanding their statistical properties.
- **Security:** if values must be unpredictable, use `SecureRandom`, not an ordinary PRNG.

You can inspect factory capabilities before instantiating a generator:

```java
RandomGeneratorFactory.all().forEach(factory ->
        System.out.printf("%s, stateBits=%d, splittable=%s%n",
                factory.name(),
                factory.stateBits(),
                factory.isSplittable()));
```

This metadata helps discover generators provided by the runtime. Do not pick an algorithm based on a single attribute alone; read the algorithm documentation and benchmark according to your needs.

## Workflow for Designing Random Sources for Tests

1. **Define replay requirements.** Does the test only need to repeat within the same run, across multiple runs on the same JDK, or across different environments/JDKs?
2. **Choose the algorithm explicitly.** Use `RandomGeneratorFactory.of(name)` instead of relying on the default when generator control is required.
3. **Supply the seed at the test boundary.** Do not create hidden random sources inside business logic; pass `RandomGenerator` as a parameter or dependency.
4. **Record the seed and environment.** Save the algorithm, seed, JDK version, and data-generation code version when exact replay is needed.
5. **Keep call order stable.** With the same seed, changing call order alters the data assigned to each step.
6. **Separate generators in parallel runs.** Use `SplittableRandom.split()` or per-task seeds derived from stable IDs; never share one mutable generator among workers.
7. **Save failing inputs.** When a test fails, save the seed and ideally the generated input so it can be reproduced even if the data-generation algorithm later changes.
8. **Separate security goals.** Use `SecureRandom` for security-sensitive data; never use deterministic PRNGs to generate production secrets.

Repeatable random sources make randomized testing reproducible and easy to investigate. In Java 21, `RandomGenerator` and `RandomGeneratorFactory` enable explicit selection of algorithms and seeds, while `SplittableRandom` supports splitting streams for independent workers. Inject the generator, keep call order stable, log the seed and runtime, and save failing inputs so replay does not depend entirely on how future runs generate data.
