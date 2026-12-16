# Distinguishing Process-, Class-, and Method-Level Parallelism

Running tests in parallel shortens feedback time and increases CI/CD throughput. However, three levels must be distinguished: multiple independent processes/JVMs, multiple test classes running concurrently, and multiple test methods running concurrently within the same class. Each level has a different scope of shared memory, lifecycle, and resources.

## 1. The Three Levels of Parallelism

| Level | Concurrent execution unit | Memory scope |
| --- | --- | --- |
| Process-level | Multiple processes/JVMs | Each process has its own heap, static fields, and threads |
| Class-level | Multiple test classes in the same runtime | Same JVM; static state and external resources may be shared |
| Method-level | Multiple test methods, possibly in the same class | Can share static state, class-scoped resources, and the test instance |

Process-level parallelism establishes a stronger memory boundary. Class-level and method-level parallelism typically use multiple threads within the same JVM. Even when running across multiple processes, tests can still concurrently write to the same database, file, port, queue, or external service.

## 2. Process-Level Parallelism

In Java testing, build tools typically spawn multiple JVM forks. Each JVM has its own heap, garbage collector, static fields, classloaders, and threads. A crash in one process does not usually destroy the heap of another process directly.

Maven Surefire uses `forkCount` to limit the number of JVM forks. Gradle uses `maxParallelForks` to limit worker processes. CI can also split a suite into multiple jobs or shards across separate runners.

The advantage is isolating static state and containing crash impact. The limitation is that each process consumes additional RAM and CPU; databases, files, ports, queues, and external services can still collide. Fixed test data and shared report paths can also be overwritten.

## 3. Maven and Gradle

Maven Surefire example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
~~~

Gradle example:

~~~kotlin
tasks.test {
    maxParallelForks = 2
}
~~~

`forkCount` and `maxParallelForks` control process-level parallelism, not the number of methods running concurrently inside a JVM. JUnit Platform can still control internal concurrency if enabled.

## 4. Class-Level Parallelism

Class-level parallelism runs multiple test classes simultaneously within a single JVM. Classes can share static fields, singletons, the Spring application context, caches, databases/schemas, queues, files, ports, browser grids, and system properties.

This level is suitable when classes are independent in terms of data and resources and setup does not mutate global state. Caution is required if multiple classes share test accounts, fixed record IDs, concurrently reset the database, or bind to a fixed port. When class-level parallelism is enabled, do not assume `BeforeAll` across all classes runs sequentially.

## 5. Method-Level Parallelism

Method-level parallelism runs multiple test methods concurrently. By default, JUnit Jupiter typically uses `PER_METHOD`, creating a separate instance for each method. Nevertheless, static fields, singletons, and external resources can still be shared. With `PER_CLASS`, methods share a single instance, and mutable fields can be accessed concurrently.

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class ShoppingCartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsBook() {
        items.add("book");
        assertEquals(1, items.size());
    }
}
~~~

Create local fixtures or separate instances per method if state does not need to be shared. Only use synchronization when sharing is genuinely part of the requirement.

## 6. JUnit 5 Configuration

JUnit Jupiter parallel execution must be explicitly enabled. Example `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

The configuration above favors class-level concurrency. To run methods concurrently, you can set `mode.default` to `concurrent` or use the appropriate `Execution` annotation. Do not assume a parallelism of four bounds total concurrent operations if the build tool also spawns multiple forks/JVMs.

## 7. Control Annotations

`Execution(CONCURRENT)` allows a node to run concurrently when parallel execution is enabled. `Execution(SAME_THREAD)` keeps a node on the same thread as its parent node within JUnit's execution context. `Isolated` separates a class from other tests within the same JUnit execution context. `ResourceLock` locks a logical resource among tests within the same engine.

These mechanisms are not distributed locks and do not protect resources across multiple JVMs or CI runners.

## 8. Test Instance Lifecycle

| Mechanism | Meaning | Note |
| --- | --- | --- |
| PER_METHOD | New instance per method | Does not isolate static or external state |
| PER_CLASS | One instance for the entire class | Mutable fields can be accessed concurrently by multiple methods |
| SAME_THREAD | Same thread along the node hierarchy | Does not protect against other processes |
| CONCURRENT | Allows nodes to run concurrently | Requires thread-safe state |

## 9. Isolating Data and Resources

- Separate database/schema per process or worker.
- Separate tenant/namespace by run ID and worker ID.
- Unique ID per test invocation.
- Separate fixtures, with ownership-based cleanup.
- Separate browser session, profile, and download directory.
- Dynamic ports instead of fixed ports.
- Separate queue/topic or test account when needed.

Transaction rollback only isolates data if all operations actually execute within that transaction. Do not let one test's teardown delete resources that another test is still using.

## 10. Choosing the Level by Test Type

| Test type | Suitable level | Condition |
| --- | --- | --- |
| Pure unit test | Class or method | Independent fixtures |
| Database integration | Process/worker or class | Isolated DB/schema |
| Browser UI | Process/worker | Separate browser session |
| Migration test | Separate process/schema, sequential within schema | No other worker alters the schema |
| Test modifying system properties | Process or isolated class | Locking/isolation mechanism in place |
| End-to-end | Shard/process | Separate account and data |

## 11. Calculating Total Concurrency

Concurrency can multiply across CI jobs, build forks, and JUnit workers. For example, three CI jobs, each with two JVM forks, and each JVM with parallelism four, produce a theoretical maximum load of roughly 24 test workers. This is an upper-bound estimate, not a guarantee that the scheduler always runs that many simultaneously.

Monitor CPU, RAM, GC, database connections, lock waits, browser Grid queues, timeouts, retries, and flaky rates. Adding workers can speed up a suite, but it can also overload the database or dependent services.

## 12. Strategy for Safely Enabling Parallelism

1. Run sequentially and confirm the suite is stable.
2. Enable process-level parallelism with a small fork count.
3. Isolate data and artifacts per worker.
4. Enable class-level parallelism for classes that do not share state.
5. Enable method-level parallelism only when fixtures and resources are safe.
6. Measure duration, resource usage, and failure rate.
7. Increase concurrency gradually and keep a baseline for comparison.

## 13. Common Failures

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Passes sequentially, fails in parallel | Shared state or race condition | Isolate fixtures, check thread safety |
| Two forks overwrite a file | Fixed output path | Include worker ID in the artifact path |
| Port already in use | Multiple processes bind the same port | Use dynamic ports |
| Database duplicate key | Fixed IDs across workers | Namespace by run/worker/test |
| Browser interacts with the wrong tab | Shared WebDriver | Separate session per test/worker |
| Pool exhausted | Total connections exceed capacity | Calculate total concurrency and bound the pool |
| Migration conflict | Multiple workers alter the same schema | Separate schemas or sequential migrations |

## 14. Checklist

- [ ] Parallelism level identified: process, class, or method.
- [ ] Total concurrency calculated across CI jobs, forks, and JUnit workers.
- [ ] Tests run stably sequentially.
- [ ] No implicit dependency on test execution order.
- [ ] Static state, singletons, and test instances evaluated for thread safety.
- [ ] Browsers, databases, files, ports, queues, and accounts are isolated.
- [ ] Setup/teardown has clear ownership and cleanup.
- [ ] `PER_CLASS` does not share unsafe mutable state.
- [ ] Process workers have separate data namespaces and artifact paths.
- [ ] Pools, databases, and Grid have sufficient capacity for total load.
- [ ] Reports record process/fork/worker/shard ID and test attempt.
- [ ] Duration, resource usage, timeouts, and flaky rates measured after enabling parallel execution.

Process-level, class-level, and method-level parallelism are three distinct mechanisms that can be combined. Processes establish heap/JVM boundaries; class concurrency shares a runtime across classes; method concurrency can cause multiple tests in the same class to access state simultaneously. By choosing the right level, isolating data and resources, managing setup/teardown, calculating total load, and measuring both speed and stability, teams can shorten test duration while keeping results reproducible and traceable in CI/CD.
