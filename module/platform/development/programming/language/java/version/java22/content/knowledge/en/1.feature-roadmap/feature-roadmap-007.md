# Structured Concurrency and the Vector API: Learning by Status with the API of Your Active JDK

Java 22 highlights two important development tracks for modern Java programs: Structured Concurrency helps manage the lifecycle of concurrent tasks; the Vector API expresses operations across multiple elements simultaneously to leverage CPU SIMD instructions. Both remain worth learning, though their development status and usage today differ significantly.

This article uses Java 22 as a historical milestone, then guides you on choosing study topics and APIs based on your actual JDK. Do not copy preview or incubator examples from JDK 22 verbatim into newer JDKs: Structured Concurrency has changed its API and moved close to final status, whereas the Vector API remains in the incubator stage.

> **Status baseline:** content is updated as of November 24, 2026. JDK 27 is the latest GA feature release; JDK 25 is the latest LTS. JDK 28 is under development and targeted for GA in March 2027. Therefore, JDK 28 statuses in this article reflect the development branch, not an already published GA release.

## 1. Two Features, Two Different Problems

| Feature | Core Problem | When to Pay Attention |
| --- | --- | --- |
| Structured Concurrency | Managing a group of subtasks, results, errors, timeouts, and cancellation within the parent task's lifecycle. | A request or job needs to call multiple independent services and coordinate results before completing. |
| Vector API | Expressing lane-wise operations so the JVM can use SIMD on supported hardware. | An application has numerical computations over arrays or large datasets that have been measured and identified as a performance bottleneck. |

Structured Concurrency belongs to task-level concurrency. The Vector API belongs to element-level data computation. The two features do not replace each other and do not have to be learned at the same time. For typical backend applications, Structured Concurrency is usually closer to everyday needs. The Vector API fits specialized workloads such as signal processing, image processing, simulation, data analytics, or certain computation steps in AI.

## 2. Check JDK Status Before Learning the API

Three statuses to distinguish:

- **Final API:** has become a stable part of Java SE. Can be used without preview flags or incubator modules.
- **Preview:** an API or language feature provided for testing and feedback. Preview must be enabled at compile time and runtime; signatures or behavior may still change before finalization.
- **Incubator:** an independent experimental module/API. The scope of change can be larger than preview and the API could be removed. The module must be added at compile time and runtime; do not treat it as a stable API contract for libraries or production applications.

### 2.1. Structured Concurrency Across JDKs

| JDK | JEP | Status | Significance for Learners |
| --- | --- | --- | --- |
| 19 | 428 | First Incubator | Starting milestone of Structured Concurrency. |
| 20 | 437 | Second Incubator | Continued experimentation before becoming a preview feature. |
| 21 | 453 | First Preview | Brought the API into the preview stage. |
| 22 | 462 | Second Preview | Milestone for this Java 22 module; the ideas and API at that time were not final. |
| 23 | 480 | Third Preview | Continued refinement. |
| 24 | 499 | Fourth Preview | Continued preview. |
| 25 | 505 | Fifth Preview | Significant API redesign: uses `StructuredTaskScope.open(...)` and `Joiner` instead of constructing scopes directly and using the old policy subclasses. |
| 26 | 525 | Sixth Preview | Continued refining coordination and result policies. |
| 27 | 533 | Seventh Preview | API takes a shape close to final, including a dedicated exception type for `join()`. |
| 28 | 543 | Final API integrated into development branch | No longer preview in JDK 28; API retains the shape from the seventh preview. JDK 28 is not yet GA as of the update date. |

JEP 462 is a historical milestone to recognize when studying Java 22. For new code, learn the JDK 27 API or the JDK 28 build integrating JEP 543. Do not use the old `ShutdownOnFailure` and `ShutdownOnSuccess` classes from earlier preview APIs as templates for new code; current policies are expressed via `Joiner`.

JDK 27 still requires enabling preview for Structured Concurrency. On the JDK 28 branch integrating JEP 543, the API became final and needs no separate preview flag for this feature. However, JDK 28 should only be used for evaluation on Early Access builds until GA is released.

### 2.2. Vector API Across JDKs

| JDK | JEP | Status | Significance for Learners |
| --- | --- | --- | --- |
| 16 | 338 | First Incubator | Introduced the Vector API. |
| 17 | 414 | Second Incubator | Continued refinement. |
| 18 | 417 | Third Incubator | Continued refinement. |
| 19 | 426 | Fourth Incubator | Continued refinement. |
| 20 | 438 | Fifth Incubator | Continued refinement. |
| 21 | 448 | Sixth Incubator | Continued refinement. |
| 22 | 460 | Seventh Incubator | Milestone for this Java 22 module. |
| 23 | 469 | Eighth Incubator | Continued refinement. |
| 24 | 489 | Ninth Incubator | Continued refinement. |
| 25 | 508 | Tenth Incubator | Still an incubator API. |
| 26 | 529 | Eleventh Incubator | Still an incubator API. |
| 27 | 537 | Twelfth Incubator | Current status in the latest GA JDK as of the update date. |
| 28 | 548 | Candidate for Thirteenth Incubator | Proposes adding `Float16` vectors; as of the update date it is only in Candidate status, not yet integrated or confirmed as a JDK 28 feature. |

The Vector API has gone through many incubator rounds without yet becoming a final API. That does not mean SIMD concepts are outdated: SIMD remains how hardware processes multiple data elements in parallel. What is not yet finalized is the experimental Java API contract. JEP 548 continues to depend on capabilities from Project Valhalla before the team can move the Vector API into preview.

Therefore, you can learn SIMD concepts and practice the Vector API to understand how to optimize computations. For applications requiring a stable Java SE contract, use primitive data types and ordinary Java loops; let the JVM optimize where possible. Only place the incubating Vector API inside an isolated portion of code when you accept that JDK upgrades may require code changes.

## 3. Choosing a Study Path by Target JDK

Before starting, identify the JDK used for compiling, running tests, and deploying. A development machine may have multiple JDKs installed; therefore, check both `java -version` and `javac -version`, then verify that your IDE, build tool, test runner, and runtime use the exact matching toolchain.

| Target JDK | Structured Concurrency | Vector API | Suitable Approach |
| --- | --- | --- | --- |
| JDK 22 | Second Preview, historical API | Seventh Incubator | Use to understand the introductory milestone and compare its evolution. Do not choose as a new baseline: JDK 22 is a non-LTS feature release and is past Oracle's support window. |
| JDK 25 LTS | Fifth Preview; API differs from JDK 27 | Tenth Incubator | Can be studied on the LTS JDK in active use, while keeping preview/incubator code in experiments and checking the exact JDK 25 Javadoc. |
| JDK 27 GA | Seventh Preview | Twelfth Incubator | Latest GA environment at the update date for learning the near-final Structured Concurrency API and the latest released Vector API. |
| JDK 28 Early Access | JEP 543 integrated final API in dev branch | JEP 548 is only Candidate | Use to experiment and prepare upgrades. Do not treat JDK 28 as a production baseline before GA release. |

If a project needs stable APIs today, do not expose preview Structured Concurrency or the incubating Vector API on public API surfaces. On JDK 25 LTS, you can use virtual threads alongside `ExecutorService`, `Future`, or `CompletableFuture` to organize work; you must manually manage awaiting, errors, and cancellation in line with the application lifecycle. For numerical computation, start with primitive arrays and simple loops so the JVM has opportunities to optimize.

## 4. Structured Concurrency Learning Path

### 4.1. Review Required Foundations

Before opening a scope, understand the following concepts:

- Threads, tasks, `Callable`, `Future`, and `ExecutorService`.
- Virtual threads, finalized in Java 21, and the difference between lightweight threads and task lifecycle management.
- Interrupts, `InterruptedException`, timeouts, and how a task cooperates with cancellation requests.
- Exception propagation: how failures in a subtask are propagated back to the parent task.

Structured Concurrency does not replace thread knowledge. It provides a clearer way to express parent-child relationships and coordinate results.

### 4.2. Learn the Lifecycle of a Scope

A scope has an owner, which is the thread that creates the scope. The owner spawns subtasks with `fork`, waits for results with `join`, processes results, and closes the scope. Child threads must finish before control leaves the scope.

The example below uses the JDK 27 API; the same API shape was integrated into JDK 28 by JEP 543:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Dashboard(User user, List<Order> orders) {}

Dashboard loadDashboard(String userId)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var userTask = scope.fork(() -> findUser(userId));
        var ordersTask = scope.fork(() -> findOrders(userId));

        // join() waits for all tasks to succeed or stops when a task fails.
        scope.join();

        // Read results after join() completes successfully.
        return new Dashboard(userTask.get(), ordersTask.get());
    }
}
```

`User`, `Order`, `findUser`, and `findOrders` are application-defined types/methods. In the example:

1. `open()` creates a scope with the default policy.
2. Each `fork(...)` starts a new thread, defaulting to a virtual thread.
3. `join()` waits for tasks to complete. If a task fails, the scope cancels remaining tasks and `join()` throws `ExecutionException`.
4. Once `join()` succeeds, the owner can retrieve results via `Subtask.get()`.
5. `try-with-resources` closes the scope; execution cannot exit the scope while child threads are still running.

### 4.3. Learn `Joiner` Policies

`Joiner` determines what condition the scope considers completion. Several built-in policies:

| Joiner | Use When |
| --- | --- |
| `awaitAllSuccessfulOrThrow()` | All tasks must succeed; then read results from each `Subtask`. |
| `allSuccessfulOrThrow()` | Tasks share the same result type and you want `join()` to return a list of results. |
| `anySuccessfulOrThrow()` | Tasks are interchangeable and only one successful result is needed. |
| `allUntil(predicate)` | You need to stop based on a custom condition over task state/results. |

Example when data is needed from only one replica:

```java
String readFromAnyReplica(String key)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
        scope.fork(() -> readReplica("replica-a", key));
        scope.fork(() -> readReplica("replica-b", key));
        return scope.join();
    }
}
```

Use this policy only when the results from the replicas are genuinely equivalent. Do not use it for tasks where every result is required, such as fetching a user profile and an order list to assemble a single response.

### 4.4. Study Timeouts, Cancellation, and Observability

After understanding `open`, `fork`, `join`, and `Joiner`, practice:

- Configuring timeouts with `Configuration.withTimeout(Duration)`.
- Naming scopes and configuring a `ThreadFactory` when thread tracking or customization is needed.
- Distinguishing subtask failures from timeout failures.
- Testing behavior when one task is slow, one task fails, or a thread is interrupted.
- Passing immutable context across tasks using Scoped Values when appropriate; do not use mutable thread-locals as an arbitrary way to share state.

Task cancellation is not a forced termination command. The scope sends an interrupt to incomplete child threads. Subtasks must respond to interrupts, release resources, and never swallow `InterruptedException` silently. If an underlying network call or library cannot be interrupted, configure a separate timeout at that layer.

### 4.5. Choose Compilation Flags by Status

On JDK 27, Structured Concurrency is preview. Preview must be enabled at both compiler and runtime:

```bash
javac --release 27 --enable-preview -d out src/Main.java
java --enable-preview -cp out Main
```

On JDK 28 using a build with JEP 543, Structured Concurrency is a final API, so `--enable-preview` is not needed for this feature. Before JDK 28 reaches GA, only use Early Access builds for experimentation. With JDK 25, consult JDK 25's Javadoc and flags; the API there is the fifth preview and cannot be assumed compatible with JDK 27 examples.

## 5. Vector API Learning Path

### 5.1. Understand SIMD Before Writing Vector Code

SIMD stands for *Single Instruction, Multiple Data*. A single vector instruction can apply the same operation across multiple data lanes. For example, instead of adding two elements at a time, a vector addition can add several pairs of elements in a single hardware operation.

The Vector API provides types such as `IntVector`, `LongVector`, `FloatVector`, and `DoubleVector`. A vector has a fixed lane count according to `VectorSpecies`; operations such as `add`, `mul`, comparisons, masks, and shuffles operate across those lanes. `SPECIES_PREFERRED` selects the vector shape preferred by the current platform rather than hardcoding a hardware size in code.

The API still runs correctly on platforms without matching SIMD hardware, though it will not necessarily deliver performance gains. Actual optimization also depends on CPU architecture, JDK, data, and operation patterns.

### 5.2. Practice with Array Addition

The following example uses the JDK 27 Vector API to add two `float` arrays. The vector loop handles full blocks; the final scalar loop handles leftover elements:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

final class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void add(float[] left, float[] right, float[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int bound = SPECIES.loopBound(left.length);

        for (; i < bound; i += SPECIES.length()) {
            var a = FloatVector.fromArray(SPECIES, left, i);
            var b = FloatVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Handle the tail smaller than one full vector.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
    }
}
```

Key parts:

- `FloatVector.SPECIES_PREFERRED`: selects the platform-preferred species for `float` elements.
- `SPECIES.length()`: number of lanes in one vector.
- `SPECIES.loopBound(length)`: finds the largest bound so the loop reads only full-lane blocks.
- `FloatVector.fromArray(...)`: loads data from an array into a vector.
- `add(...)`: adds lane by lane.
- `intoArray(...)`: writes the resulting lanes back to an array.

The scalar tail is crucial: an arbitrary array length is not guaranteed to be divisible by the lane count. Masked operations can handle the tail with vectors, but start with a scalar loop because it is easy to verify for correctness.

### 5.3. Enable the Incubator Module

On JDK 27, the Vector API belongs to the `jdk.incubator.vector` module. This is an incubator API, not a preview feature; therefore, the module must be added at compile time and runtime:

```bash
javac --add-modules jdk.incubator.vector -d out src/VectorAdd.java
java --add-modules jdk.incubator.vector -cp out app.Main
```

In the run command, `app.Main` is the class with the application's `main()` that calls `VectorAdd.add(...)`; replace this name with your project's actual entry point.

Do not use `--enable-preview` merely to enable the Vector API. The preview flag is for preview features like Structured Concurrency on JDK 27; `--add-modules` is for incubator modules. If an application uses both features on JDK 27, configure both kinds of flags accordingly.

### 5.4. Benchmark Before Deciding

The Vector API does not guarantee every loop will be faster. Before keeping vector code:

1. Write a readable scalar version and verify its results.
2. Measure using a benchmark with warmup, multiple iterations, and representative data; JMH is a solid choice for JVM microbenchmarks.
3. Compare on the exact target JDK, CPU, operating system, and data sizes.
4. Test small datasets, large datasets, array tails, and edge cases.
5. Keep the scalar version if vectorization does not improve enough to justify added complexity and upgrade risk.

Do not infer performance solely from lane counts. Memory access, cache, bandwidth, conditional branches, data layout, and JIT optimizations all affect results. For many simple scalar loops, the JIT can auto-vectorize without calling the Vector API.

### 5.5. Understand Incubator Limitations

JDK 27 ships the Vector API in JEP 537, the twelfth incubator. JEP 548 is the thirteenth incubator proposal, still in Candidate status as of November 24, 2026; a notable proposed addition is support for vectors with `Float16` lanes in IEEE 754 binary16 format. Do not write code depending on this addition until an official JDK release includes the API and Javadoc confirms its final signatures.

Because the Vector API is not yet stable, you should:

- Keep incubator types out of the public API of shared libraries.
- Isolate vector code inside an internal module or class so it can be replaced.
- Retain the scalar path as a correct, easily verifiable baseline.
- Check release notes and Javadoc on every JDK upgrade; do not assume incubator code stays binary- or source-compatible across versions.

## 6. Recommended Learning Order

A practical path can follow this order:

| Step | Topic | Target Outcome |
| --- | --- | --- |
| 1 | Identify JDK/toolchain and distinguish final, preview, and incubator. | Know which examples compile on the project's JDK and which flags are required. |
| 2 | Review threads, virtual threads, `ExecutorService`, `Future`, interrupts, and timeouts. | Understand how tasks execute, wait, fail, and cancel. |
| 3 | Learn Structured Concurrency with `open`, `fork`, `join`, `close`, and `Joiner`. | Build a request that calls multiple services and coordinates results safely. |
| 4 | Practice timeouts, cancellation, concurrent errors, observability, and Scoped Values. | Know how to handle operational scenarios, not just happy paths. |
| 5 | Review primitive arrays, locality, caching, SIMD, and numerical operations. | Identify code segments that may benefit from vectorization. |
| 6 | Learn `VectorSpecies`, vector lanes, lane-wise operations, masks, and array tails. | Write a vector kernel producing results equivalent to the scalar version. |
| 7 | Benchmark across platforms and evaluate JEP status. | Keep vector code only when gains are measurable and incubator cost is acceptable. |

For backend work, you can stop after step 4 and adopt Structured Concurrency once your target JDK provides the final API. For numerical processing or high-performance computing, continue through steps 5–7. You do not need to learn the Vector API merely because it appeared in Java 22.

## 7. Things Not to Carry Over from Old Examples into New Projects

- Do not use the old `StructuredTaskScope` API with constructors and `ShutdownOnFailure`/`ShutdownOnSuccess` subclasses as though it were the current API.
- Do not assume Structured Concurrency is already final on JDK 25 or JDK 27. Its status depends on the exact JDK: preview on those releases, final on the JDK 28 branch integrating JEP 543.
- Do not confuse the incubating Vector API with a preview API or a final API. Activation flags and stability guarantees differ.
- Do not use JDK 22 as a new baseline just because it appears in this learning module's name. JDK 22 is a non-LTS feature release; pick a vendor-supported JDK, preferring an LTS release if the project needs a long lifecycle.
- Do not ship preview/incubator features to production without a clear decision on JDK upgrades, regression testing, and replaceability.
- Do not claim vector code is faster without benchmarking on real workloads.

## 8. Self-Check After Studying

You have mastered this roadmap when you can answer the following questions:

1. Which lifecycle problem does Structured Concurrency solve that spawning separate threads or standalone `Future`s does not automatically solve?
2. Why must `join()` be called before reading a `Subtask`'s result?
3. How do `Joiner.awaitAllSuccessfulOrThrow()` and `Joiner.anySuccessfulOrThrow()` differ in completion conditions?
4. Why does canceling a scope require subtasks to respond to interrupts?
5. On JDK 27, why does Structured Concurrency require `--enable-preview`, whereas the Vector API requires `--add-modules jdk.incubator.vector`?
6. How do `VectorSpecies` and `SPECIES_PREFERRED` help code adapt to the underlying platform?
7. Why must a vector loop handle the tail when the array length is not divisible by the lane count?
8. What factors should be measured before concluding that the Vector API delivers a performance benefit?

If you cannot answer questions 1–4 yet, revisit the Structured Concurrency section. If you cannot answer questions 5–8 yet, review the module status and Vector API practice sections.

## 9. References

**Structured Concurrency**

- [JEP 462: Structured Concurrency (Second Preview, JDK 22)](https://openjdk.org/jeps/462)
- [JEP 505: Structured Concurrency (Fifth Preview, JDK 25)](https://openjdk.org/jeps/505)
- [JEP 525: Structured Concurrency (Sixth Preview, JDK 26)](https://openjdk.org/jeps/525)
- [JEP 533: Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency (JDK 28)](https://openjdk.org/jeps/543)
- [Java SE 27 API: `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)

**Vector API**

- [JEP 460: Vector API (Seventh Incubator, JDK 22)](https://openjdk.org/jeps/460)
- [JEP 508: Vector API (Tenth Incubator, JDK 25)](https://openjdk.org/jeps/508)
- [JEP 529: Vector API (Eleventh Incubator, JDK 26)](https://openjdk.org/jeps/529)
- [JEP 537: Vector API (Twelfth Incubator, JDK 27)](https://openjdk.org/jeps/537)
- [JEP 548: Vector API (Thirteenth Incubator, Candidate)](https://openjdk.org/jeps/548)
- [Java SE 27 API: `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 API: `VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)

**JDK Versions and Support**

- [JDK Releases: release schedule and support lifecycle](https://ops.java/releases/)
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
