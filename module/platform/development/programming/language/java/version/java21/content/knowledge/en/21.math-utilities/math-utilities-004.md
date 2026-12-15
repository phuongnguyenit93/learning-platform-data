# Collections.shuffle with RandomGenerator

Java 21 adds the `Collections.shuffle(List<?>, RandomGenerator)` overload to shuffle a `List` using any random source implementing `java.util.random.RandomGenerator`. This API makes it easy to choose a random number generation algorithm, set a seed for reproducible results, or use `SecureRandom` when unpredictability is required.

`Collections.shuffle` modifies the element order directly in the passed list. The method uses the Fisher–Yates algorithm, runs in linear time, and produces permutations with equal probability when the random source supplies fair values.

## 1. Syntax and Overloads in Java 21

Java 21 has three main overloads:

```java
Collections.shuffle(list);
Collections.shuffle(list, random);
Collections.shuffle(list, randomGenerator);
```

| Overload | Random source | Notes |
|---|---|---|
| `shuffle(List<?> list)` | Default random source | Convenient when generator or seed control is not needed |
| `shuffle(List<?> list, Random rnd)` | A caller-supplied `Random` | Still supported for compatibility; the `RandomGenerator` overload is more flexible |
| `shuffle(List<?> list, RandomGenerator rnd)` | Any implementation of `RandomGenerator` | Available since Java 21; prefer this when designing new APIs that accept a general random source |

Simple example:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

static void shuffleCards() {
    List<String> cards = new ArrayList<>(
            List.of("A", "K", "Q", "J", "10"));

    RandomGenerator random =
            RandomGeneratorFactory.of("L64X128MixRandom").create();

    Collections.shuffle(cards, random);
    System.out.println(cards);
}
```

The `RandomGenerator` overload accepts an interface instead of requiring a concrete subclass of `Random`. As a result, code can use modern algorithms in the `java.util.random` package, `ThreadLocalRandom`, `SplittableRandom`, or `SecureRandom` without changing how `Collections.shuffle` is called.

## 2. Shuffle Modifies the List in Place

`Collections.shuffle` does not create and return a new list. It swaps element positions within the input list itself; its return type is `void`.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.random.RandomGenerator;

static List<String> shuffledCopy(
        List<String> source, RandomGenerator random) {
    List<String> result = new ArrayList<>(source);
    Collections.shuffle(result, random);
    return result;
}
```

Making a copy before shuffling is appropriate when the original order must be preserved. `new ArrayList<>(source)` creates a new mutable list; `shuffle` modifies the order only in that copy.

Elements are neither added nor removed. If the list contains duplicate elements, every position is still shuffled; two elements with the same value may cause some positional permutations to look identical when observing values.

## 3. The Fisher–Yates Algorithm

The implementation of `Collections.shuffle` traverses the list from the end toward the beginning. At each position `i`, the algorithm randomly chooses an index `j` in the range from `0` to `i`, then swaps the two elements.

```text
Initial:  [A, B, C, D, E]

i = 4: choose j in [0, 4], swap element at index 4
i = 3: choose j in [0, 3], swap element at index 3
i = 2: choose j in [0, 2], swap element at index 2
i = 1: choose j in [0, 1], swap element at index 1

Result: a permutation of the initial list
```

With a fair random source, each position is chosen uniformly from the remaining range. Consequently, every permutation has equal probability. The algorithm performs a number of operations proportional to the number of elements, i.e., O(n).

Do not implement shuffling manually by sorting a list by a random key or calling unbounded `nextInt()` and taking a modulo. Those approaches can produce biased distributions or modulo bias bugs. Use the standard API to avoid these pitfalls.

## 4. Selecting RandomGenerator and Specific Algorithms

`RandomGenerator` is the common interface for random or pseudo-random number sources. Java provides `RandomGeneratorFactory` to look up and instantiate generators by algorithm name.

```java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

static RandomGenerator createGenerator() {
    return RandomGeneratorFactory
            .of("L64X128MixRandom")
            .create();
}
```

You can obtain the default generator:

```java
RandomGenerator random = RandomGenerator.getDefault();
```

`getDefault()` picks an implementation that meets the minimum requirements of the API. The default algorithm can change between JDK releases; do not rely on it if the application needs to reproduce exact result sequences across runs or runtime upgrades.

When you need to choose an algorithm explicitly, use `RandomGeneratorFactory.of("algorithm-name")`. If the name is not supported by the current runtime, the method throws `IllegalArgumentException`. Choose an algorithm available on the target runtime and check that algorithm's documentation.

## 5. Seeding to Reproduce Shuffle Order

To reproduce results in tests or simulations, create a generator from a specific algorithm and a fixed seed:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

static List<Integer> deterministicShuffle() {
    List<Integer> values = new ArrayList<>(
            List.of(1, 2, 3, 4, 5, 6));

    RandomGenerator random = RandomGeneratorFactory
            .of("L64X128MixRandom")
            .create(2026L);

    Collections.shuffle(values, random);
    return values;
}
```

With the same algorithm, seed, input data, and generator call order, the result can be reproduced within the same implementation. Do not use `RandomGenerator.getDefault()` if you need to control the algorithm across runs.

When strict reproducibility across different environments or JDK versions is required, verify the compatibility guarantees of the specific algorithm and runtime; saving only the seed without recording the algorithm name and environment is not sufficient.

## 6. Using an Existing Random or ThreadLocalRandom

`Random` implements `RandomGenerator`, so a `Random` instance can be passed to the new overload:

```java
import java.util.Random;

Random random = new Random(42L);
Collections.shuffle(items, random);
```

The `shuffle(List<?>, Random)` overload still exists for backward compatibility. When writing new APIs that accept a random source, use the `RandomGenerator` type so callers are not restricted to generators extending the `Random` class.

`ThreadLocalRandom.current()` also implements `RandomGenerator` and is suitable when each thread shuffles its own list:

```java
import java.util.concurrent.ThreadLocalRandom;

Collections.shuffle(items, ThreadLocalRandom.current());
```

`ThreadLocalRandom` provides a per-thread random source, which is useful in multithreaded applications. However, if multiple threads modify the same list concurrently, the list itself can still suffer race conditions; a per-thread random source does not make a list thread-safe.

## 7. Generators for Parallel Processing

`RandomGenerator` implementations are not necessarily thread-safe. You should not assume an arbitrary generator can be shared across multiple threads shuffling concurrently.

Common options:

- Use `ThreadLocalRandom.current()` in each thread when each thread operates on its own list.
- Use a generator supporting split/jump to create separate random streams for each parallel task.
- Use `SecureRandom` if an unpredictable random source is needed for security purposes; weigh the cost and instance-sharing behavior according to the implementation's documentation.

For example, if tasks execute independently, create a separate generator for each task and shuffle its own list. Besides avoiding sharing a non-thread-safe generator, this makes each task's random state easier to manage.

## 8. When Unpredictability Is Needed: SecureRandom

Ordinary pseudo-random generators serve simulations, games, testing, or non-sensitive data shuffling. They are not inherently suitable for producing orders that an adversary must not be able to predict.

`SecureRandom` implements `RandomGenerator`, so it can be passed directly to `Collections.shuffle`:

```java
import java.security.SecureRandom;

SecureRandom secureRandom = new SecureRandom();
Collections.shuffle(deck, secureRandom);
```

For real-money games, security-sensitive draws, or workflows requiring unpredictability, choose `SecureRandom` and review the entire security design, including initialization, deployment, auditing, and result handling. Simply switching to `SecureRandom` does not by itself guarantee that the overall business process is fair or cheat-resistant.

Do not use `RandomGenerator.getDefault()` or a fixed seed to generate tokens, passwords, nonces, or secret orderings. For such data, use dedicated cryptographic APIs.

## 9. Requirements for Mutable Lists

`Collections.shuffle` needs to replace elements at positions in the list. If the list or its `ListIterator` does not support the `set` operation, the method throws `UnsupportedOperationException`.

| List type | Can be shuffled? | Explanation |
|---|---|---|
| `ArrayList` | Yes | Supports positional element replacement |
| `LinkedList` | Yes | Supports replacement via list iterator; the implementation avoids O(n²) sequential access by using an intermediate array for large lists |
| `Arrays.asList(...)` | Yes | Fixed size, but supports `set`, so elements can be swapped |
| `List.of(...)` | No | Immutable list; does not support element replacement |
| Unmodifiable list wrapper | No | Does not allow modification through the wrapper |

For an immutable list, create a mutable copy first:

```java
List<String> fixed = List.of("red", "green", "blue");
List<String> mutable = new ArrayList<>(fixed);
Collections.shuffle(mutable, random);
```

An empty list or a single-element list does not change order after shuffling. If a list has multiple elements but does not support `set`, the method may throw `UnsupportedOperationException`.

## 10. Complexity and Performance Notes

`Collections.shuffle` runs in O(n) time. For lists supporting `RandomAccess`, the implementation can swap directly by index. For large sequential lists that do not support `RandomAccess`, the implementation uses an intermediate array to avoid repeated indexed access causing quadratic performance.

Actual cost also depends on the generator, list size, and list type. If shuffling very large lists frequently, benchmark on real data. Avoid creating a new generator for each element; create one appropriate generator for the lifecycle of the task or component that uses it.

## 11. What Collections.shuffle Does Not Do

- Does not create a new list; the input order is mutated.
- Does not remove duplicate elements and does not change the element count.
- Does not perform a weighted shuffle; all positions are processed by a uniform permutation algorithm.
- Does not guarantee secrecy if the random source is an ordinary PRNG.
- Does not make a list thread-safe when multiple threads modify the list concurrently.
- Does not guarantee that two calls produce different orders; the outcome depends on generator state and may coincide.

If you need weighted shuffling, sampling without replacement, or draws following special business rules, you need an algorithm suited to that requirement rather than assuming `Collections.shuffle` supports it directly.

## 12. Practical Example: Shuffling a Quiz Question List

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

record Question(String id, String text) {}

static List<Question> randomizedQuestions(List<Question> source, long seed) {
    List<Question> questions = new ArrayList<>(source);
    RandomGenerator random = RandomGeneratorFactory
            .of("L64X128MixRandom")
            .create(seed);

    Collections.shuffle(questions, random);
    return questions;
}
```

The caller passes a seed so a test run can be repeated. Each call creates a new generator with the same algorithm and seed, then shuffles a copy to leave the original question list intact.

In real exam or assessment systems, determine whether the order must be secret. If unpredictability is required, use a secure random source and manage seeds according to security policy rather than logging fixed seeds.

## 13. Java 21 APIs to Remember

| API | Role |
|---|---|
| `Collections.shuffle(List<?>)` | Shuffles using the default random source |
| `Collections.shuffle(List<?>, RandomGenerator)` | Shuffles using a caller-supplied generator; available since Java 21 |
| `RandomGenerator` | Common interface for random number sources |
| `RandomGenerator.getDefault()` | Obtains the runtime's default generator |
| `RandomGeneratorFactory.of(String)` | Selects a factory by algorithm name |
| `RandomGeneratorFactory.create(long)` | Creates a generator with the specified seed |
| `ThreadLocalRandom.current()` | Obtains the generator bound to the current thread |
| `SecureRandom` | Random source suitable for security purposes |

## 14. Compiling with Java 21

The `Collections.shuffle(List<?>, RandomGenerator)` overload has been available since Java 21. Source code can be compiled with release 21 without enabling Preview features:

```bash
javac --release 21 -d out src/ShuffleDemo.java
java -cp out ShuffleDemo
```

Set the compiler release or toolchain to Java 21 to verify against the intended target API. If the project runs on a JDK older than 21, the `RandomGenerator`-accepting overload is unavailable; you must upgrade the runtime/compiler or use an overload compatible with the target version.

## 15. References

- [Java SE 21 API — Collections.shuffle(List, RandomGenerator)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#shuffle(java.util.List,java.util.random.RandomGenerator))
- [Java SE 21 API — RandomGenerator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGenerator.html)
- [Java SE 21 API — RandomGeneratorFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGeneratorFactory.html)
- [Java SE 21 API — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html)
- [Java SE 21 API — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)
