# Atomic Initialization and Safe Publication Across Threads

Module **JAVA_VERSION_JAVA26** examines changes across HTTP, pattern matching, structured concurrency, the Vector API, security, and JVM performance. This lesson focuses on a library API concerning the initialization of data shared across multiple threads. In Java 26, **Lazy Constants** were introduced as a preview API via JEP 526. By JDK 27, the API continues in its third preview under JEP 531. A key property of LazyConstant is atomic initialization: multiple threads can call get() concurrently, yet only one thread runs the value-computing function; the remaining threads wait for the result. Initialization has a happens-before relationship with reads of the initialized content, thereby safely publishing the object to threads receiving the value.

This lesson belongs to module **JAVA_VERSION_JAVA26**, so it is important to understand the API in Java 26 and how it continues evolving in JDK 27. As of 2026-11-27, JDK 27 is the current release; LazyConstant remains a preview API, not yet a stable Java SE API. Primary examples use JDK 27 to reflect the latest API contract. Do not place preview APIs into libraries or public interfaces requiring long-term compatibility.

## 1. API Status and Versions

| Release | JEP | Name and Status |
|---|---|---|
| Java 25 | JEP 502 | Stable Values, first preview; the API was named StableValue at that time |
| Java 26 | JEP 526 | Lazy Constants, second preview |
| Java 27 | JEP 531 | Lazy Constants, third preview; still a preview API |

JDK 27 was released on 2026-09-15. Java SE 27 documentation marks **java.lang.LazyConstant** as a preview API. Therefore, to compile and run code using this API, preview must be enabled in both the compiler and the JVM using JDK 27.

There is an important difference between the two releases:

- The Java 26 API includes the **isInitialized()** and **orElse(...)** methods. The Java 26 API specification also states that if the computing function throws an exception, the exception is forwarded to the caller and the lazy constant remains uninitialized; a subsequent get() call may retry computation.
- The Java 27 API exposes only **of(...)**, **get()**, **equals(...)**, **hashCode()**, and **toString()**. Do not rely on isInitialized() or orElse() in code targeting JDK 27.
- In Java 27, if the computing function throws an unchecked exception or returns null, the lazy constant transitions to an error state. The first get() throws NoSuchElementException with a cause; subsequent get() calls also throw NoSuchElementException without re-running the computing function.

Accordingly, do not copy Java 26 LazyConstant examples verbatim to JDK 27 without checking the API and failure behavior. The examples in this lesson use the API subset common to both releases while clearly explaining error-handling differences.

## 2. What Does LazyConstant Guarantee?

LazyConstant is a holder containing a value computed on demand. Creating a LazyConstant does not compute its content. On the first call to **get()**, the Supplier function passed to **LazyConstant.of(...)** computes the value. Once initialized successfully, the content cannot be replaced; subsequent get() calls return that same content.

There are three core guarantees:

1. **At-most-once initialization:** for a given LazyConstant instance, only one thread is chosen to execute the Supplier, even when multiple threads call get() concurrently.
2. **Safe publication:** executing the Supplier and initializing the content happens-before reading the initialized content. Threads receiving the value observe the state established during object construction, including final fields of the newly created object.
3. **Immutable value after initialization:** the holder prevents replacing the content with another value. This immutability gives the JVM optimization opportunities such as constant folding, similar to certain optimizations for final fields.

The Supplier function runs on the caller thread that won the initialization race; LazyConstant does not spawn a separate worker thread. Other threads calling get() during initialization block until a result is produced or computation fails. Therefore, initialization can increase first-request latency if that request is the first caller.

## 3. Distinguishing Atomic Initialization from Safe Publication

These two concepts are closely related yet answer two different questions.

**Atomic initialization** answers: in a race among multiple threads, how many threads actually execute the value-creation function? With a LazyConstant, only one thread executes the Supplier. Other threads do not create competing copies.

**Safe publication** answers: when a thread receives a reference to a newly created object, does it see the complete state established during construction? The happens-before relationship guarantees that content initialization occurs before the content is read. Hence, final fields set in the constructor are safely published along with the object.

For example, if the Supplier creates a configuration record with an endpoint and timeout, threads calling get() receive the same fully initialized record. They will not observe a half-constructed object or an improperly published reference.

This does not make every contained object deeply immutable. LazyConstant guarantees the content reference cannot be replaced; the object the reference points to may still be mutable, such as an ArrayList. If one thread modifies the list after initialization while another reads it, the application must still use appropriate synchronization for those operations.

## 4. Example of Multiple Threads Initializing a Configuration Concurrently

The following example creates a LazyConstant holding an application configuration. Eight threads wait on a start signal and then call get() almost simultaneously. AtomicInteger is used solely to count how many times the Supplier executes in this exercise.

    import java.lang.LazyConstant;
    import java.util.ArrayList;
    import java.util.List;
    import java.util.concurrent.CountDownLatch;
    import java.util.concurrent.ExecutorService;
    import java.util.concurrent.Executors;
    import java.util.concurrent.Future;
    import java.util.concurrent.atomic.AtomicInteger;

    public class LazyPublicationDemo {

        record AppConfig(
                String endpoint,
                int timeoutMillis,
                List<String> regions) {
        }

        private static final AtomicInteger COMPUTE_COUNT =
                new AtomicInteger();

        private static final LazyConstant<AppConfig> CONFIG =
                LazyConstant.of(() -> {
                    COMPUTE_COUNT.incrementAndGet();

                    return new AppConfig(
                            "https://api.example.test",
                            2500,
                            List.of("ap-southeast-1", "ap-southeast-2")
                    );
                });

        public static void main(String[] args) throws Exception {
            int workerCount = 8;

            CountDownLatch ready = new CountDownLatch(workerCount);
            CountDownLatch start = new CountDownLatch(1);

            try (ExecutorService pool =
                         Executors.newFixedThreadPool(workerCount)) {

                List<Future<AppConfig>> results = new ArrayList<>();

                for (int i = 0; i < workerCount; i++) {
                    results.add(pool.submit(() -> {
                        ready.countDown();
                        start.await();
                        return CONFIG.get();
                    }));
                }

                ready.await();
                start.countDown();

                AppConfig first = results.get(0).get();
                boolean sameInstance = true;

                for (Future<AppConfig> result : results) {
                    sameInstance &= result.get() == first;
                }

                System.out.println(
                        "Supplier executions: " + COMPUTE_COUNT.get()
                );
                System.out.println(
                        "All threads got same instance: " + sameInstance
                );
                System.out.println(
                        "Endpoint: " + first.endpoint()
                );
                System.out.println(
                        "Regions: " + first.regions()
                );
            }
        }
    }

Compile and run with JDK 27:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/LazyPublicationDemo.java
    java --enable-preview -cp out LazyPublicationDemo

Logically expected output:

    Supplier executions: 1
    All threads got same instance: true
    Endpoint: https://api.example.test
    Regions: [ap-southeast-1, ap-southeast-2]

Thread completion order is non-deterministic, but CONFIG's Supplier runs only once. Each Future receives the exact same AppConfig reference. The record has final components; the region list is created via List.of so it cannot be modified through the returned reference.

If CONFIG is replaced with multiple distinct LazyConstant instances, each instance has its own initialization lifecycle. The at-most-once guarantee applies per instance, not across all Suppliers sharing the same code or all instances of the same class.

## 5. Happens-Before and Boundaries of Memory Guarantees

The Java SE 27 documentation explicitly states: invoking the computing function and initializing the lazy constant content happens-before reading the initialized content. This is the foundation for safely publishing objects to competing threads.

The sequence can be visualized as follows:

    Thread A                         Thread B
    --------                         --------
    calls CONFIG.get()
    runs Supplier
    creates AppConfig
    completes initialization
          |                              |
          |  happens-before              |
          +----------------------------->|
                                      get() receives content
                                      reads initialized fields

Waiting threads do not need to wrap get() in an additional lock to guard LazyConstant's initialization step. Synchronization belongs to the LazyConstant implementation.

However, the API also warns that subsequent reads may be eliminated by the JVM via constant folding. Consequently, there are no additional ordering or visibility guarantees for later get() calls simply because they are invoked again. Specifically:

- Do not use get() as a memory barrier for mutations occurring after the object has been initialized.
- Do not modify mutable fields after publication and expect the next get() call to automatically publish those changes to another thread.
- If the content contains a mutable object, use synchronized, volatile, locks, atomics, or an appropriate concurrent data structure for subsequent updates and reads.
- Prefer records, final fields, immutable collections, and configuration objects that do not change after creation.

LazyConstant solves creating and publishing a value once. It does not replace the entire Java Memory Model and is not a general-purpose synchronization mechanism.

## 6. Supplier Runs on the Caller Thread and Waiting Threads

The first thread calling get() when the constant is uninitialized executes the Supplier. If the Supplier reads configuration files, parses large data, or builds a complex client, that processing time is billed to the caller thread.

Competing threads calling get() during this time will block. The API provides no timeout or cancellation mechanism for initialization. If the Supplier blocks indefinitely, threads waiting on the same LazyConstant may also block indefinitely.

Thread interruption does not cancel initialization. If the computing thread is interrupted, LazyConstant does not clear the thread's interrupt status and get() does not throw InterruptedException. The Supplier must still define how to handle interruption if its internal work is interruptible.

Therefore, the Supplier should perform bounded, predictable initialization. Do not put an unbounded network operation or an infinitely waiting task inside the Supplier. If the application needs to avoid first-request latency, it can proactively call get() during a controlled startup phase to pre-initialize it.

## 7. Initialization Error Handling in JDK 27

This is an important detail when migrating from JDK 26 to JDK 27.

In JDK 27, if the Supplier throws an unchecked exception (RuntimeException or Error), LazyConstant transitions to an error state. The first get() throws **NoSuchElementException** with the original exception as its cause. Subsequent get() calls also throw NoSuchElementException, without re-running the Supplier and without retaining the original cause in the new exception.

If the Supplier returns null, LazyConstant cannot store null. The first get() throws NoSuchElementException with NullPointerException as its cause. To represent a potentially absent value, use Optional as the content:

    static final LazyConstant<Optional<String>> OPTIONAL_NAME =
            LazyConstant.of(() -> Optional.empty());

If the Supplier recursively calls the same LazyConstant currently being initialized, JDK 27 reports NoSuchElementException with IllegalStateException as its cause. Avoid creating circular dependencies between lazy constants; design a unidirectional dependency graph without cycles.

| Scenario in JDK 27 | Outcome |
|---|---|
| Supplier returns a non-null object | Content is initialized and retained |
| Supplier throws RuntimeException or Error | Error state; first get() throws NoSuchElementException with cause |
| Calling get() after already in error state | NoSuchElementException; Supplier is not executed again |
| Supplier returns null | NoSuchElementException with NullPointerException as cause |
| Supplier recursively calls the initializing LazyConstant | NoSuchElementException with IllegalStateException as cause |

In the JDK 26 second preview, the API contract differed: if the Supplier threw a throwable, the throwable was propagated to the caller and the lazy constant remained uninitialized; a later get() call could retry. JDK 26 also reported null with NullPointerException and recursion with IllegalStateException. Do not carry JDK 26 retry expectations over to JDK 27.

This directly impacts Supplier design. If creating a configuration or resource can fail transiently, do not assume LazyConstant will automatically retry. Decide on the retry policy at the application layer before propagating an unchecked exception, or build a dedicated recovery mechanism matching the resource lifecycle.

## 8. Composing Dependent Lazy Constants

One LazyConstant can depend on another LazyConstant. For instance, a service needs configuration before creation:

    record DatabaseConfig(String url, String username) {
    }

    final class DatabaseClient {
        private final DatabaseConfig config;

        DatabaseClient(DatabaseConfig config) {
            this.config = config;
        }

        String endpoint() {
            return config.url();
        }
    }

    final class Services {
        static final LazyConstant<DatabaseConfig> DATABASE_CONFIG =
                LazyConstant.of(() ->
                        new DatabaseConfig(
                                "jdbc:postgresql://db.example.test/app",
                                "app_user"
                        )
                );

        static final LazyConstant<DatabaseClient> DATABASE_CLIENT =
                LazyConstant.of(() ->
                        new DatabaseClient(DATABASE_CONFIG.get())
                );

        static DatabaseClient database() {
            return DATABASE_CLIENT.get();
        }
    }

On the first call to Services.database(), DATABASE_CLIENT begins initialization. Its Supplier calls DATABASE_CONFIG.get(), so the database configuration is created first; afterward, DatabaseClient is constructed and published. Subsequent accesses reuse the initialized contents.

This model suits a unidirectional dependency graph: foundational configuration is created first, and dependent services are created later. Avoid cycles such as A needing B in its constructor while B calls A.get(). Recursion or circular dependencies can push the constant into an error state and cause later accesses to keep failing.

If multiple services share one configuration, share a single configuration LazyConstant. Creating two separate LazyConstants running the same Supplier produces two distinct holders that may create two separate objects.

## 9. LazyConstant and JVM Optimizations

The content of a LazyConstant does not change after successful initialization. The JVM can treat this content as a constant value and perform **constant folding**, eliminating some reference reads and using the previously observed value.

This optimization is conditional. Java SE 27 documentation describes the case of a direct reference from a **static final** field to LazyConstant, or a chain of trusted fields leading from static final to LazyConstant. Trusted fields may include static final fields, record fields, and final instance fields in hidden classes.

The CONFIG example in this lesson is declared static final, so its reference structure may qualify for JVM optimization. However, the API only permits JVM optimization; it does not guarantee every runtime, every execution, or every access pattern will be constant-folded. Measure with an appropriate benchmark if performance is the primary reason for adoption.

LazyConstant also maintains a strong reference to its content after initialization. Content cannot be removed from the holder; if the LazyConstant stays reachable, the inner object stays reachable too. Therefore, do not use it for caches needing eviction, data needing refresh, short-lived sessions, or resources that must be closed and released on schedule.

LazyConstant does not make the inner object immutable by itself. If the holder contains an ArrayList, an array, or an object with mutable state, those components still require their own management policy. The API documentation also notes that LazyConstant is not Serializable and implementations are permitted to synchronize on the LazyConstant instance itself; do not use synchronized(lazyConstant) as an application locking protocol.

## 10. Compiling and Running Preview on the Matching Version

LazyConstant is a preview API in both JDK 26 and JDK 27. The API resides in module **java.base**, so no extra module needs to be added with --add-modules.

With JDK 27, use the same release for compiler and runtime:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/LazyPublicationDemo.java
    java --enable-preview -cp out LazyPublicationDemo

With JDK 26 second preview, you must use the JDK 26 compiler and runtime:

    javac --enable-preview --release 26 -encoding UTF-8 -d out src/LazyPublicationDemo.java
    java --enable-preview -cp out LazyPublicationDemo

Do not invoke JDK 27 javac with --release 26 expecting to enable JDK 26 preview; preview is enabled only for the compiler's current release. Class files depending on preview features of a release must also run on a JVM of the same release with --enable-preview.

In an IDE or build tool, check the project JDK, compiler toolchain, test worker, and application runner separately. Enabling preview in the compiler alone is insufficient if the test JVM does not enable preview. When switching from JDK 26 to JDK 27, recompile all preview-dependent class files and verify the API differences noted earlier.

## 11. When to Use It and When to Choose Another Approach?

LazyConstant is suitable when you need a value that is:

- Computed on first use when truly needed.
- Initialized only once per holder.
- Immutable after creation.
- Shareable across multiple threads after initialization.
- Expensive enough to construct that deferral is worthwhile, yet needs no refresh or eviction.

Suitable examples include immutable metadata, parsed configuration, read-only registries, loggers, or shared services with application lifetime.

Do not use LazyConstant for:

- Caches needing content eviction or replacement.
- Tokens, credentials, or configurations needing periodic rotation.
- Continuously changing request/session state.
- Objects with lifecycles requiring explicit resource closing and release.
- Initialization tasks that may block indefinitely or require timeout/cancellation.
- Mutable data requiring repeated synchronization after publication.

If data must change, use an updatable state model with explicit synchronization, such as AtomicReference or a suitable concurrent data structure. If you simply need a value created during class initialization without deferral, a regular static final or instance final field remains the simpler choice.

## 12. Multi-Thread Safety Verification Checklist

1. Verify the exact JDK and preview status of LazyConstant in the release in use.
2. Create a single LazyConstant instance for the value to be shared.
3. Keep the holder in a final or static final field with an appropriate lifetime.
4. Ensure the Supplier finishes building the entire object state before returning.
5. Do not let the object escape during constructor or Supplier setup.
6. Have multiple threads call get() concurrently and verify the Supplier runs only once.
7. Inspect final fields and configuration data after receiving the value from get().
8. Do not rely on subsequent get() calls to publish mutable changes occurring after initialization.
9. Define the failure policy: in JDK 27, unchecked exceptions or null put the constant into an error state without automatic retry.
10. Avoid dependency cycles, indefinitely blocking Suppliers, and retaining resources beyond their intended lifetime.
11. Enable --enable-preview at both compile time and runtime with the same JDK release.
12. Measure real performance before concluding that constant folding yields significant gains.

## Official Documentation

- [Java SE 27 API — LazyConstant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): current API contract, error handling, atomic initialization, happens-before, safe publication, and constant folding.
- [Oracle — Lazy Constants, Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): guide on using LazyConstant, composition, and on-demand initialization examples.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Lazy Constants as third preview under JEP 531.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): overview of JDK 27 changes.
- [Java SE 26 API — LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): reference for second preview, methods, and JDK 26 failure semantics.
- [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms Lazy Constants as second preview under JEP 526.

As of 2026-11-27, LazyConstant remains a preview API in JDK 27. Atomic initialization and safe publication guarantees are core parts of the API contract; however, preview features may change or be removed in a future release. Use it only for practice or controlled experimentation until the API becomes final and the project re-verifies compatibility.
