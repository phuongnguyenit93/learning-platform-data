# Testing Concurrent Calls, Shared State, and Response Deadlines of a Resolver

## Objectives and Scope

This lesson belongs to the **Resolver Verification** chapter of the **JAVA_VERSION_JAVA18** module. Java 18 introduced an extension mechanism for Internet-address resolution via `java.net.spi.InetAddressResolverProvider` and `java.net.spi.InetAddressResolver`. These remain relevant APIs when verifying name resolution on modern JDKs, alongside `InetAddress`, reflection, and other API contracts covered in the module.

A resolver that behaves properly on single calls is not guaranteed to behave properly when multiple threads share state. Likewise, a fast or slow timing measurement of `InetAddress.getAllByName` alone does not prove how many DNS queries occurred, which cache layer answered, or where a call blocked.

After completing this lesson, you will be able to:

- Test multiple concurrent calls with a shared start signal, ensuring the test genuinely creates **overlapping calls**.
- Verify that shared state (counters, caches, in-flight request tables) does not lose updates or mix data across requests.
- Test both address-returning branches and `UnknownHostException` branches in a concurrent batch.
- Set a **caller-side** wait limit, accurately understanding what timeouts and `Future` cancellation mean.
- Separate resolver-logic testing from integration testing via `InetAddress` and operating-system resolution layers.
- Interpret metrics within the scope of actual evidence, avoiding reliance on outdated behavior or implementation details not guaranteed by the API.

## 1. Which Boundaries Need Verification?

When an application calls:

```java
InetAddress[] addresses = InetAddress.getAllByName("service.example");
```

the call may obtain data from a cache, local name configuration, the OS resolver, or a provider-supplied resolver. There is no guarantee that **every API call generates a DNS query on the network**. For numeric IP addresses, network name resolution may not even occur.

The SPI added in Java 18 allows registering an `InetAddressResolverProvider` to supply name and address resolution. The `InetAddressResolver` interface has two directional responsibilities: finding addresses by name (`lookupByName`) and finding a name by address (`lookupByAddress`). For `lookupByName`, the return type is `Stream<InetAddress>` and the call receives a `LookupPolicy` parameter. Directly testing a custom resolver requires checking **stream consumption**, not merely creation of the stream object.

Distinguish three verification layers:

| Verification Layer | Appropriate Question | What It Does Not Prove on Its Own |
| --- | --- | --- |
| Resolver logic with a fake data source | Are answers right? Is shared state safe under concurrent load? Is there a caller-side timeout? | That the JVM selected the provider or queried DNS |
| Integration with `InetAddress` on a JVM configured for the provider | Was the provider loaded? Does the public API return expected results/exceptions? | That every API call reached the resolver exactly once |
| Network and DNS observation | Are real packets/queries sent? What are network-layer latencies and response codes? | Looking only at `getAllByName` duration is enough to identify the result source |

A reliable test suite typically begins at the logic layer with deterministic data, then runs integration tests in separate processes. Doing so separates resolver synchronization bugs from machine configuration and caching effects.

## 2. Required Scenarios When Multiple Calls Run Concurrently

A small yet useful scenario set:

| Scenario | Verifiable Expectation |
| --- | --- |
| Multiple threads query the same resolving name | Each caller gets the right result; shared state suffers no lost updates |
| Multiple threads query different names | Addresses for name A never leak into name B |
| Successes and `UnknownHostException` occur together | A failing request does not corrupt another request's result |
| One slow blocking operation | Caller-side deadline overrun is observable; caller timeout is not equated with task termination |
| Shared data is updated | Execution counts recorded by the *test double* match the number of calls made to that *test double* |
| Cancelling an operation after timeout | Resources are cleaned up; the simulated blocker can release or respond to interruption |

**Note on counters:** When measuring provider callback counts in an `InetAddress.getAllByName` integration test, do not expect that count to always equal the API call count. Caching, JVM resolution coordination, and related configuration can cause the two numbers to differ. Only when testing **a test double or concrete resolver directly**, with call counts controlled by the test itself, can you demand exact counter parity.

## 3. Concurrent Testing Pattern Using a Fake Data Source

This example uses standard Java, compatible with JDK 18 and modern JDKs. It tests a small `NameLookup` boundary, which can be swapped for an adapter calling an actual resolver. The fake dataset uses the `192.0.2.0/24` documentation range and creates addresses via `InetAddress.getByAddress(byte[])`; the test **generates no DNS lookups**.

Save `ConcurrentResolverCheck.java`:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentResolverCheck {
    @FunctionalInterface
    interface NameLookup {
        InetAddress[] resolve(String host) throws UnknownHostException;
    }

    record Observation(String host, String ip, boolean failed, long nanos) {}

    static final class FakeResolver implements NameLookup {
        private final ConcurrentMap<String, AtomicInteger> calls =
                new ConcurrentHashMap<>();
        private final CountDownLatch allEntered;

        FakeResolver(int expectedCalls) {
            allEntered = new CountDownLatch(expectedCalls);
        }

        @Override
        public InetAddress[] resolve(String host) throws UnknownHostException {
            // AtomicInteger updates must also remain safe under concurrent writes.
            calls.computeIfAbsent(host, key -> new AtomicInteger())
                    .incrementAndGet();

            // Allow returning results only after all threads have entered the resolver.
            allEntered.countDown();
            try {
                if (!allEntered.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Not all concurrent calls reached resolver");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Test interrupted", e);
            }

            if (host.equals("absent.test")) {
                throw new UnknownHostException(host);
            }

            int lastOctet = switch (host) {
                case "node-1" -> 1;
                case "node-2" -> 2;
                case "node-3" -> 3;
                default -> throw new IllegalArgumentException(host);
            };

            return new InetAddress[] {
                    InetAddress.getByAddress(
                            new byte[] {(byte) 192, 0, 2, (byte) lastOctet})
            };
        }

        int countFor(String host) {
            AtomicInteger count = calls.get(host);
            return count == null ? 0 : count.get();
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> inputs = List.of(
                "node-1", "absent.test", "node-2", "node-3",
                "node-1", "absent.test", "node-2", "node-3");

        int parallelism = inputs.size();
        FakeResolver resolver = new FakeResolver(parallelism);
        ExecutorService pool = Executors.newFixedThreadPool(parallelism);
        CountDownLatch ready = new CountDownLatch(parallelism);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Observation>> futures = new ArrayList<>();

        try {
            for (String host : inputs) {
                Callable<Observation> task = () -> {
                    ready.countDown();
                    start.await();

                    long begin = System.nanoTime();
                    try {
                        InetAddress[] result = resolver.resolve(host);
                        return new Observation(
                                host, result[0].getHostAddress(), false,
                                System.nanoTime() - begin);
                    } catch (UnknownHostException e) {
                        return new Observation(
                                host, null, true, System.nanoTime() - begin);
                    }
                };
                futures.add(pool.submit(task));
            }

            require(ready.await(5, TimeUnit.SECONDS),
                    "Workers did not become ready");
            start.countDown();

            // A single shared deadline avoids stacking individual Future timeouts.
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
            for (int i = 0; i < inputs.size(); i++) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    throw new TimeoutException("Whole test exceeded deadline");
                }

                Observation seen = futures.get(i).get(
                        remaining, TimeUnit.NANOSECONDS);
                String expectedHost = inputs.get(i);

                require(seen.host().equals(expectedHost),
                        "Host/result mismatch");

                if (expectedHost.equals("absent.test")) {
                    require(seen.failed(), "Expected UnknownHostException");
                } else {
                    require(!seen.failed(), "Unexpected lookup failure");
                    String suffix = expectedHost.substring("node-".length());
                    require(seen.ip().equals("192.0.2." + suffix),
                            "Cross-request result corruption");
                }

                System.out.printf("%s -> %s (%.3f ms)%n",
                        seen.host(),
                        seen.failed() ? "UnknownHostException" : seen.ip(),
                        seen.nanos() / 1_000_000.0);
            }

            // Each name appears twice in the test input list.
            for (String host : List.of(
                    "node-1", "node-2", "node-3", "absent.test")) {
                require(resolver.countFor(host) == 2,
                        "Lost shared-state update for " + host);
            }
            System.out.println("PASS: concurrent calls and shared state");
        } finally {
            // Prevent threads from waiting on start forever if setup fails.
            start.countDown();
            for (Future<Observation> future : futures) {
                future.cancel(true);
            }
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac ConcurrentResolverCheck.java
java ConcurrentResolverCheck
```

### Why Is This Test Meaningful?

- `ready` waits for all eight tasks to be ready before firing `start`. Because the pool also has eight workers, this creates a coordinated burst rather than eight sequential calls.
- `allEntered` sits **inside** the fake resolver. Every call proceeds only once all calls have entered the resolver, proving genuine overlap at the boundary under test.
- `ConcurrentHashMap` protects the count table; `AtomicInteger.incrementAndGet()` protects incrementing each value. Simply using `ConcurrentHashMap<String, Integer>` with `get + 1` and `put` can still lose updates.
- Each observation is matched against that task's own hostname. Two calls for the same name, different names, and a failing name all execute in one burst.
- `Future.get(remaining, NANOSECONDS)` enforces **one shared deadline**. If each `Future` waited up to ten seconds individually, the test could take several times longer than intended.
- The counting mechanism asserts **exactly two entries into `FakeResolver` per name**. It does not represent DNS query counts or resolver callback counts when going through `InetAddress`'s cache.
- The millisecond timings printed in the example include waiting at the `allEntered` barrier. Treat them purely as test observations, **not as latency benchmarks** for real-system resolution.

`CountDownLatch` is single-use by design. When repeating hundreds of iterations, create a fresh test double and fresh latches per iteration, and record seeds and inputs to reproduce failures. For larger loads, do not spawn unbounded threads; pick a pool and concurrency level appropriate for the test environment.

## 4. Testing Wait Timeouts Without Depending on DNS or the Network

A blocked resolver can stall calling threads indefinitely. `InetAddress.getAllByName(String)` has no per-call timeout parameter. In an application, `Future.get(timeout, unit)` can **cap how long the caller waits for a result**, but it does not automatically guarantee that the underlying resolution stopped.

The following example intentionally blocks a fake resolver with a latch. The test confirms that the waiting side receives `TimeoutException` even while the task remains blocked inside the resolver.

Save `ResolverDeadlineCheck.java`:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class ResolverDeadlineCheck {
    @FunctionalInterface
    interface NameLookup {
        InetAddress[] resolve(String host) throws UnknownHostException;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        NameLookup deliberatelyBlocked = host -> {
            entered.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                // Test exception; do not disguise it as a DNS error.
                throw new IllegalStateException("Interrupted test resolver", e);
            }
            return new InetAddress[] {
                    InetAddress.getByAddress(
                            new byte[] {(byte) 192, 0, 2, 10})
            };
        };

        ExecutorService pool = Executors.newSingleThreadExecutor();
        Future<InetAddress[]> pending =
                pool.submit(() -> deliberatelyBlocked.resolve("blocked.test"));

        try {
            if (!entered.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Task never entered resolver");
            }

            try {
                pending.get(100, TimeUnit.MILLISECONDS);
                throw new AssertionError("Expected caller-side timeout");
            } catch (TimeoutException expected) {
                System.out.println("PASS: caller stopped waiting at deadline");
                System.out.println("Task was still blocked before cleanup: "
                        + !pending.isDone());
            }
        } finally {
            release.countDown();
            pending.cancel(true);
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac ResolverDeadlineCheck.java
java ResolverDeadlineCheck
```

Three supported conclusions follow from this example:

1. `TimeoutException` is the outcome of **`Future.get` timing out**; it is not a resolver `UnknownHostException`.
2. When `get` returns due to timeout, the task submitted to the pool **may still keep running**. Do not conclude that the OS, socket, or DNS operation was aborted.
3. `cancel(true)` is an **interruption request**, not a guarantee of aborting every blocking call. The fake resolver above supports interruption for predictable cleanup; real I/O or resolvers may need dedicated timeout policies, cancellation hooks, and resource isolation.

In real production systems, timeouts must be designed at **every layer capable of blocking**, including task queues, resolvers, I/O, and subsequent connection operations. A UI or API timeout does not automatically become a DNS query timeout. Avoid spawning a new thread per request and abandoning it after timeout; use bounded pools and monitor in-flight tasks.

## 5. Shared Data: Bugs Easily Masked

A custom resolver may maintain caches, counters, metrics, or tables of in-flight requests. When multiple threads call into one instance concurrently, all mutable state requires explicit consistency design.

| Design | Risk or Benefit | How to Verify |
| --- | --- | --- |
| `HashMap` or `ArrayList` mutated directly from multiple threads | Data races, missing entries, corrupted results, undefined behavior | Run concurrent calls with matching and distinct keys; check final state |
| `ConcurrentHashMap` holding unprotected mutable values | Map is safe, yet objects inside the map can still race | Use atomic or proper synchronization per operation |
| Read counter, add one, write back | Two threads can overwrite each other's updates | Compare against `AtomicInteger.incrementAndGet` or atomic `compute` |
| Shared buffer reused across requests | Result A can bleed into B if sharing mutable objects | Assert result isolation by name and context |
| Holding a global lock across slow I/O | Unrelated names block behind one another | Measure throughput, concurrent in-flight counts, and tail latency |
| Failure cache without expiration policy | Errors may live longer than intended | Test cache lifecycle with a fake clock or controllable source |
| Results produced by a stream with side effects | Failures may surface only when the stream is consumed | Fully consume streams in tests and assert exceptions at consumption time |

`volatile` provides cross-thread visibility rules, yet **does not make `counter++` atomic**. Similarly, thread safety of a map does not automatically protect a compound "check, load data, populate cache" sequence.

If a resolver coalesces duplicate concurrent requests (*single-flight*), define the exact contract: do identical hostnames wait on one shared lookup, do errors propagate to all waiters, and how does cancelling one waiter affect others? **Do not make "provider invocation count equals `InetAddress` call count" a hard requirement** when caching or request coalescing exists.

## 6. Measuring Response Deadlines Meaningfully

There are at least four distinct time intervals:

```text
Caller submits work
    |<-- queue wait -->|
Worker begins execution
    |<-- resolver execution + related cache/I/O -->|
Worker returns result or exception
    |<-- result handoff / caller processing -->|
Caller receives result
```

When setting an overall request deadline, measure the total elapsed time from submission to receipt by the caller. When diagnosing slowness, separately record queue time, time inside the resolver, and I/O wait time where observable independently.

Use `System.nanoTime()` for elapsed intervals via subtraction; do not treat its value as wall-clock time. For log reports correlated across services, record wall-clock timestamps via `Instant.now()` outside latency-sensitive measurement brackets. Do not include formatting, logging, or reverse lookups inside the measured span when measuring `lookupByName` or `getAllByName` specifically.

A latency test table might include:

| Metric | Meaning | Do Not Infer |
| --- | --- | --- |
| Total requests, successes, exceptions | Outcome distribution at the API | DNS server error rate solely from `UnknownHostException` |
| Latency p50, p95, p99 | Median and tail latency in the observed sample | Guarantees across all machines when sample size is tiny |
| In-flight requests and queue wait time | Resource contention level | That every waiting thread corresponds to a DNS query |
| Caller timeout count | Frequency of exceeding application deadlines | That the underlying resolver was successfully cancelled |
| Provider callback count | How often the provider actually received calls in the experiment | Number of DNS packets on the network |

Deadlines such as **100 ms**, **1 s**, or **5 s** are merely illustrative parameters in exercises. Choose deadlines based on application requirements, network characteristics, and runtime environment; separate user-facing SLA budgets from CI test-stability thresholds. A single measurement can be skewed by JIT compilation, OS scheduling, class initialization, caches, and CPU load.

## 7. Moving from a Fake Resolver to a Real `InetAddressResolverProvider`

To take tests all the way to the SPI rather than stopping at a fake layer, add a controlled integration step:

1. **Isolate the JVM process per scenario.** `InetAddress`'s provider is chosen via JVM configuration/service loading; do not swap providers repeatedly inside one process assuming the switch will take effect. Resolution caching can also affect subsequent calls.
2. **Use clear data and policies.** For a concrete resolver, verify right results, `UnknownHostException`, lookup policies, and reverse lookups if supported. When calling `InetAddressResolver.lookupByName` directly, fully consume the `Stream<InetAddress>` to exercise deferred execution.
3. **Separate concurrency tests at the resolver layer from integration tests.** The `NameLookup` test above verifies concurrency on a test double; when swapped for a real adapter, verify shared state inside the resolver itself. Integration tests via `InetAddress.getAllByName` verify how the application receives results, though caching may keep callbacks from firing every time.
4. **Confirm the provider was selected.** Use controlled logs or instrumentation inside the provider itself; make sure not to confuse them with `InetAddress` call counts. For names resolvable by local mechanisms, direct evidence of which callback fired is even more critical.
5. **Observe DNS from an independent source if that is the question.** Only logs from a test-controlled DNS server or packet/network measurements provide evidence of network queries.
6. **Clean up thoroughly.** Release latches, free resources, shut down executors, avoid abandoned tasks after timeouts, and run each scenario in a reproducible context.

In particular, a custom provider must clearly design how it uses the built-in resolver. Unconditionally calling `InetAddress.getAllByName` back from inside the provider's own resolution path can cause re-entrant loops or implementation-dependent behavior. Delegation, when needed, must go through the mechanism provided by the SPI and be tested separately.

### Self-Check Questions

**Scenario A.** Eight tasks simultaneously call `getAllByName("example.test")`, yet the provider's counter increments only once. Can you conclude the other seven calls failed?

No. If all calls returned valid results, a provider counter differing from the API call count may reflect caching, request coalescing, or the path chosen by the JVM. Determining the exact cause requires data from each corresponding layer.

**Scenario B.** `Future.get(100, MILLISECONDS)` throws `TimeoutException`. Can you assert that resolution stopped after 100 ms?

No. It establishes only that the waiting thread timed out. You must inspect the underlying task's state and actual cancellation support.

**Scenario C.** After 1,000 concurrent calls, the result map contains all keys, yet the total counter sum is under 1,000. Can you conclude `ConcurrentHashMap` is broken?

Not yet. Check how **values inside** the map are updated. If an integer is incremented via `get + 1 + put`, updates can be lost even though the map is concurrent; if calls went through `InetAddress`, also check whether all 1,000 calls actually reached the callback.

**Scenario D.** A failing name returns `UnknownHostException` very quickly on subsequent calls. Can you conclude the DNS server immediately returned NXDOMAIN?

No. The failure may come from a cache, a local resolver, different configuration, or a resolution error unrelated to NXDOMAIN.

## 8. Principles to Uphold

- Concurrency tests must **prove overlap**, for example using `ready/start` latches and a wait point inside the resolver, rather than merely submitting tasks to an executor.
- Verify the full output contract per request: addresses, exceptions, lookup policies, and shared state. Never allow an error in request A to corrupt request B's outcome.
- Use concurrent data structures and atomic updates appropriately. Thread safety of a container does not automatically protect mutable data inside it.
- Distinguish caller-side wait deadlines from true resolver or I/O timeouts. `Future.cancel(true)` likewise does not guarantee every background operation terminates immediately.
- Separate stable fake-data tests from integration tests involving the OS, caching, and DNS. State conclusions strictly about observed behavior, on the exact JDK and configuration tested.

By keeping verification boundaries sharp, we can verify how a resolver behaves under concurrent load and deadlines on modern JDKs without relying on the false assumption that every Java call maps one-to-one to a new DNS query.
