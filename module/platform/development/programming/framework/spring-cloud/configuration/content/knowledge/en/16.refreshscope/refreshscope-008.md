# Consistency When Multiple Threads Read Changing Configuration

A Spring Boot application can serve hundreds of concurrent requests while configuration is being refreshed from Spring Cloud Config. When a change updates multiple related properties—such as `capacity` and `refill-period` of a rate limiter—running threads need a consistent view. If a request reads half of the old values and half of the new values, behavior can be wrong even when each individual value is valid.

Spring Cloud Context provides mechanisms to refresh the Environment and `@RefreshScope` beans. However, a refresh is not an atomic transaction spanning every bean, every request, and every instance. To guarantee an operation reads from a single configuration version, design immutable snapshots, replace snapshots in an atomic operation, and clearly define consistency boundaries.

This article explains race conditions during refresh, `@RefreshScope` target lifecycles, how to safely publish new configuration using `AtomicReference`, how to capture one snapshot per request, and how to test multiple reader threads during updates.

## 1. The Problem When Multiple Threads Read Concurrently

Suppose the order service has a request-limiting policy consisting of two properties:

```yaml
api:
  rate-limit:
    capacity: 100
    refill-period: 1m
    revision: rate-limit-v1
```

The operations team wants to change this to:

```yaml
api:
  rate-limit:
    capacity: 50
    refill-period: 10s
    revision: rate-limit-v2
```

These two values form a single policy. Capacity 100 pairs with a 1-minute refill period; capacity 50 pairs with a 10-second refill period. If code reads the two properties at two different moments while a refresh occurs, it can observe a combination that was never published.

Example execution flow:

```text
Thread A: read capacity = 100
Thread B: refresh Environment to capacity=50, refill-period=10s
Thread A: read refill-period = 10s
Thread A: apply policy (100, 10s)
```

The combination `(100, 10s)` belongs neither to the old configuration version nor to the new version. This is a torn/mixed snapshot read.

Not every property read causes a bug. If a property is independent and read once, either the old or new value may be acceptable. Risk arises when multiple values are interdependent, when a request reads configuration multiple times, or when components must share the same policy version.

## 2. Refresh Is Not an Application-Wide Atomic Transaction

Spring Cloud Context can refresh the Environment, emit property change events, rebind certain beans, and invalidate targets of `@RefreshScope` beans. These actions do not form an atomic transaction spanning all running threads.

Several scenarios must be distinguished:

- The Environment is updated, yet a regular bean still retains a copy of the old configuration.
- A mutable bean is updated across multiple fields or setters; concurrent readers have no guarantee that multiple reads will see the same version.
- The target of an `@RefreshScope` bean is evicted from cache, yet in-flight requests may still be using the old target.
- A single request calling a proxy multiple times at different moments can hit different targets if a refresh occurs between calls.
- Multiple instances receive refresh events at different times; there is no guarantee they all switch configuration at one global instant.

Therefore, do not interpret a successful refresh endpoint response as proof that every request has switched to the same configuration version.

## 3. Target Lifecycle of `@RefreshScope`

`@RefreshScope` creates a scoped proxy for a bean. The proxy grants access to the current target; the target is stored in the scope cache. When the scope is refreshed, cached targets are invalidated and resource destruction callbacks are invoked if present. The next call through the proxy creates a new target and binds values from the current Environment.

Example:

```java
@Component
@RefreshScope
public class OrderPolicy {

    @Value("${api.rate-limit.capacity:100}")
    private int capacity;

    @Value("${api.rate-limit.refill-period:1m}")
    private Duration refillPeriod;

    public PolicySnapshot snapshot() {
        return new PolicySnapshot(capacity, refillPeriod);
    }
}
```

`OrderPolicy` is injected into services through a proxy. When the scope is refreshed, a new target will be created on the next access.

This mechanism lets you swap bean targets without restarting the whole JVM, yet keep these points in mind:

- In-flight requests holding a reference to the old target can continue executing with that target.
- If a single request makes multiple method calls through the proxy, a refresh can occur between calls.
- If the target manages resources such as connections, executors, or stateful clients, target destruction callbacks must be designed not to close resources while operations are still using them.
- Invalidating multiple refresh-scoped beans does not mean all new targets are created at the same instant.
- `@RefreshScope` does not by itself provide a consistent snapshot across an entire object graph or an entire request.

For a bean that only supplies immutable configuration and a method returning a single snapshot, the proxy is often an appropriate boundary. If a request needs multiple components to read the same policy version, capture the snapshot once at the request boundary and pass it through processing.

## 4. Why Mutable Configuration Beans Can Produce Intermediate State

A mutable configuration bean might look like this:

```java
@Component
@ConfigurationProperties(prefix = "api.rate-limit")
public class MutableRateLimitProperties {

    private int capacity;
    private Duration refillPeriod;

    public int getCapacity() {
        return capacity;
    }

    public void setCapacity(int capacity) {
        this.capacity = capacity;
    }

    public Duration getRefillPeriod() {
        return refillPeriod;
    }

    public void setRefillPeriod(Duration refillPeriod) {
        this.refillPeriod = refillPeriod;
    }
}
```

If properties are updated individually, two getters called at different times can observe values from two different updates. Marking each field `volatile` only improves per-field visibility; it does not turn multi-field updates into an atomic operation.

Similarly, calling `Environment.getProperty(...)` multiple times does not create a snapshot-read transaction. If the Environment or underlying configuration source changes between reads, the application must not assume results belong to the same version.

For related properties, bind them into an immutable object and swap the entire reference when a new version is ready. Reader threads then fetch the reference once and use fields from that single object.

## 5. The Immutable Snapshot Pattern

A snapshot is an object representing the entire set of values needed for an operation. Use a record or immutable class with no setters and no field mutations after construction.

Example:

```java
import java.time.Duration;

public record RateLimitPolicy(
        int capacity,
        Duration refillPeriod,
        String revision) {

    public RateLimitPolicy {
        if (capacity < 1) {
            throw new IllegalArgumentException(
                    "capacity must be greater than 0");
        }
        if (refillPeriod == null
                || refillPeriod.isZero()
                || refillPeriod.isNegative()) {
            throw new IllegalArgumentException(
                    "refillPeriod must be greater than 0");
        }
        if (revision == null || revision.isBlank()) {
            throw new IllegalArgumentException(
                    "revision must not be blank");
        }
    }
}
```

Construct the new snapshot only after binding and validating all properties. If any value is invalid, do not publish that snapshot. The current snapshot remains in use until a valid replacement is published.

The `revision` field can be a pipeline-issued config version ID, a Git commit, or an application-managed generation number. It helps logs and metrics indicate which config set a request used without recording sensitive values.

## 6. Publishing Snapshots with `AtomicReference`

`AtomicReference` allows replacing the current reference in a single atomic operation. Reader threads observe either the entire old object or the entire new object; they cannot observe half the fields from each object if the object is immutable and readers keep the same reference.

Example provider:

```java
package com.example.orders.config;

import java.util.concurrent.atomic.AtomicReference;

import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.cloud.context.environment.EnvironmentChangeEvent;
import org.springframework.context.event.EventListener;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class RateLimitPolicyProvider {

    private final Environment environment;
    private final AtomicReference<RateLimitPolicy> current;

    public RateLimitPolicyProvider(Environment environment) {
        this.environment = environment;
        this.current = new AtomicReference<>(loadAndValidate());
    }

    public RateLimitPolicy currentSnapshot() {
        return current.get();
    }

    @EventListener
    public void onEnvironmentChange(EnvironmentChangeEvent event) {
        boolean relevant = event.getKeys().stream()
                .anyMatch(key -> key.startsWith("api.rate-limit."));

        if (!relevant) {
            return;
        }

        // Bind and validate first before publishing the snapshot.
        RateLimitPolicy candidate = loadAndValidate();
        current.set(candidate);
    }

    private RateLimitPolicy loadAndValidate() {
        return Binder.get(environment)
                .bind("api.rate-limit", RateLimitPolicy.class)
                .orElseThrow(() -> new IllegalStateException(
                        "Missing api.rate-limit configuration"));
    }
}
```

In this example, the event listener reacts only to keys under `api.rate-limit`. It binds the whole group into a record, and the record's constructor performs validation. Only when binding and validation succeed does `current.set(candidate)` swap the active reference.

Unused imports in illustrative snippets can be trimmed when integrating into a real project. Dependencies and `EnvironmentChangeEvent` registration must match your Spring Cloud Context version. If the system needs strict control over update ordering, place snapshot creation in a dedicated refresh coordinator invoked after the Environment has been updated.

If binding or validation fails, do not replace the current reference. The application continues using the last known valid snapshot, while clearly reporting the error via logs/metrics and marking the refresh attempt as failed. Never silently treat the new Environment as applied while the provider is still serving the old snapshot.

## 7. Capturing the Snapshot Once per Request

Even when the provider uses `AtomicReference`, each request must still read the reference once. Calling `currentSnapshot()` multiple times within the same execution flow allows a refresh between reads, causing the request to use two different revisions.

Example:

```java
@Service
public class OrderRequestService {

    private final RateLimitPolicyProvider policyProvider;
    private final LocalTokenBucket tokenBucket;

    public OrderRequestService(
            RateLimitPolicyProvider policyProvider,
            LocalTokenBucket tokenBucket) {
        this.policyProvider = policyProvider;
        this.tokenBucket = tokenBucket;
    }

    public OrderResult process(String clientId, OrderCommand command) {
        RateLimitPolicy policy = policyProvider.currentSnapshot();

        if (!tokenBucket.tryConsume(clientId, policy)) {
            throw new TooManyRequestsException();
        }

        return createOrder(command, policy.revision());
    }

    private OrderResult createOrder(
            OrderCommand command,
            String configRevision) {
        // Business processing; revision can be attached to trace metadata.
        return new OrderResult("accepted", configRevision);
    }
}
```

The request captures the snapshot at the start of the operation and passes it to downstream components. Even if a refresh occurs between checking quota and creating the order, the entire operation records the same revision. If a business process spans multiple steps or messages, decide whether the snapshot is held for the whole workflow or each step uses updated configuration; the two options have different semantics.

Do not let each component independently call the provider and grab its own snapshot if components must stay consistent within a single request. Passing the snapshot as an explicit parameter makes version boundaries clear and testable.

## 8. Atomic Swap Does Not Automatically Resolve All Mutable State

An immutable snapshot solves consistency for configuration values read together. It does not by itself define how business state transitions from the old policy to the new policy.

For example, a rate limiter has buckets holding tokens. When capacity drops from 100 to 50, several policies are possible:

- Reset buckets to the new capacity.
- Keep current token counts, capped at the new capacity.
- Keep old buckets until the current window ends, then apply the new policy.
- Apply the new policy only to client keys created after refresh.

Each choice affects traffic differently. Separate the **policy snapshot** from **bucket state**, then explicitly define how state transitions when the revision changes.

If buckets live in each JVM's memory, each instance has independent state. An atomic swap in one instance does not enforce a cluster-wide quota. If cluster-wide limits are required, use a gateway or distributed state store and design policy updates according to that system's mechanisms.

## 9. Consistency Across Multiple Beans

Some business flows require multiple beans to use the same revision. For instance, a quota-checking bean and a fee-calculation bean both read `billing.policy`. If each bean refreshes independently, a request can observe bean A already on the new revision while bean B is still on the old revision.

There are three design approaches:

1. **Group related properties into one policy aggregate**: a single immutable object contains all values that must stay synchronized; components receive the same snapshot.
2. **Capture at the workflow boundary**: controllers, message handlers, or application services grab the snapshot once and pass it down to lower layers.
3. **Use version/generation identifiers**: every snapshot carries a revision; components can reject or retry if they detect incompatible revisions.

Do not treat multiple separate `@RefreshScope` beans as a multi-bean transaction. Refresh scope can invalidate multiple targets, yet it does not provide an atomic commit point across the whole object graph.

If multiple components must switch versions simultaneously inside one JVM, construct a single aggregate snapshot and atomically swap that aggregate's reference. When an operation starts, it grabs the aggregate reference once and uses all child policies from that same version.

## 10. Consistency Limits Across Instances

Spring Cloud Bus can broadcast refresh events to multiple instances, yet event delivery is asynchronous. Each instance receives, loads, and publishes configuration at its own pace. Therefore, during a transition window, instance A may serve the new revision while instance B still serves the old revision.

Bus distributes events; it does not create a simultaneous commit transaction across the whole cluster. If you need to observe and manage the transition:

- Attach a revision or generation ID to every snapshot.
- Log the revision when an instance publishes a new policy.
- Expose a metric showing how many instances run each revision.
- Track elapsed time from triggering refresh until each instance confirms.
- Consider rollout complete only once all target instances report the target revision.
- Prepare a rollback plan if some instances fail to load or validate the new revision.

For incompatible changes, use a two-phase rollout: deploy a backward-compatible configuration version first, upgrade applications, and only then switch to the new policy. If every cluster-wide request must strictly use the same revision at an exact point in time, you need stronger coordination such as traffic quiescing, revision-based routing, or a centralized policy system with explicit synchronization semantics.

## 11. Testing Multi-Threaded Consistency

A useful test verifies snapshot invariants rather than merely checking that the refresh endpoint returns HTTP 200.

Suppose a policy has two valid versions:

- Revision `v1`: capacity 100, refill period 60 seconds.
- Revision `v2`: capacity 50, refill period 10 seconds.

The two cross combinations `(100, 10s)` and `(50, 60s)` are invalid. You can stress-test multiple readers fetching snapshots while a writer swaps the reference:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class PolicySnapshotConcurrencyTest {

    record Policy(int capacity, Duration refillPeriod, String revision) {
        boolean isValidPair() {
            return (capacity == 100
                    && refillPeriod.equals(Duration.ofSeconds(60))
                    && revision.equals("v1"))
                || (capacity == 50
                    && refillPeriod.equals(Duration.ofSeconds(10))
                    && revision.equals("v2"));
        }
    }

    @Test
    void readersAlwaysObserveOneCompleteRevision() throws Exception {
        Policy v1 = new Policy(100, Duration.ofSeconds(60), "v1");
        Policy v2 = new Policy(50, Duration.ofSeconds(10), "v2");
        AtomicReference<Policy> current = new AtomicReference<>(v1);

        int readerCount = 8;
        ExecutorService pool = Executors.newFixedThreadPool(readerCount + 1);
        CountDownLatch start = new CountDownLatch(1);

        Future<?> writer = pool.submit(() -> {
            await(start);
            for (int i = 0; i < 100_000; i++) {
                current.set((i & 1) == 0 ? v2 : v1);
            }
        });

        Future<?>[] readers = new Future<?>[readerCount];
        for (int i = 0; i < readerCount; i++) {
            readers[i] = pool.submit(() -> {
                await(start);
                for (int j = 0; j < 100_000; j++) {
                    Policy snapshot = current.get();
                    assertThat(snapshot.isValidPair()).isTrue();
                }
            });
        }

        start.countDown();
        writer.get();
        for (Future<?> reader : readers) {
            reader.get();
        }
        pool.shutdown();
        assertThat(pool.awaitTermination(5, TimeUnit.SECONDS)).isTrue();
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
    }
}
```

This illustrative test proves that readers acquiring a single reference observe one of the two complete snapshots. It does not exercise the full Spring Cloud refresh pipeline; integration tests should add updating the Environment, emitting `EnvironmentChangeEvent` or calling the refresh endpoint, and verifying the provider publishes the new revision.

An integration test should include these steps:

1. Start the application with revision v1.
2. Send multiple concurrent requests and record each request's snapshot revision.
3. Update the configuration source to v2.
4. Trigger refresh.
5. Verify requests that already captured v1 complete with v1 as designed.
6. Verify requests starting after v2 is published use only v2.
7. Deliberately supply invalid configuration and confirm the last valid snapshot is retained.
8. Check metrics/logs indicating whether the instance switched revisions.

## 12. Handling Errors When Creating a New Snapshot

A refresh can fail due to missing keys, wrong data types, or constraint violations. If a provider mutates individual fields before detecting an error, active state can become corrupted.

A safe sequence is:

1. Read all required keys from the new Environment.
2. Bind into a temporary object.
3. Validate all constraints and cross-field relationships.
4. Attach the revision/generation.
5. Only after all steps succeed, atomically swap the reference.
6. On failure, keep the current snapshot, emit alert metrics/logs, and require rollback or configuration fixes.

Never update the `AtomicReference` first and validate afterward. Also never report refresh success if the provider failed to publish the new snapshot according to application policy. Distinguish successful Environment refresh from successful policy aggregate refresh.

If using an `EnvironmentChangeEvent` listener, pay attention to when the event fires in the refresh lifecycle and the listener ordering in your application. For logic that must run after all refresh steps finish, create a dedicated orchestration service to invoke refresh and publish snapshots in a deterministic order rather than relying on incidental ordering across multiple listeners.

## 13. Common Design Pitfalls

| Practice | Problem | Improvement |
| --- | --- | --- |
| Reading individual keys from Environment at different times | Can mix values from two revisions | Bind and capture one immutable snapshot |
| Mutating multiple mutable fields directly | Readers can observe intermediate state | Construct a new object and atomically swap the reference |
| Letting each bean fetch its own snapshot | One request can use multiple revisions | Capture at the request/workflow boundary |
| Assuming `@RefreshScope` refreshes an entire object graph | Scope does not provide multi-bean transactions | Group related properties into an aggregate |
| Assuming refresh endpoint success means all requests switched | Running requests may still use old targets | Record revisions and monitor per-instance status |
| Resetting all state without evaluation | Can cause token bursts or abrupt quota shifts | Define a state transition policy |
| Using `AtomicReference` per individual field | Does not guarantee multi-field consistency | Use one reference for the entire aggregate |
| Testing only refresh HTTP status | Misses mixed snapshots or behavioral bugs | Stress-test readers/writers and write integration tests |

## 14. Operational Principles

- Group related properties into an immutable policy aggregate.
- Bind and validate the entire candidate before publishing.
- Use a single atomic swap to replace the active snapshot.
- Each request or workflow captures the snapshot once if end-to-end consistency is required.
- Use `@RefreshScope` for beans suited to recreation lifecycles; do not treat it as an application-wide atomic transaction.
- Distinguish configuration loaded in the Environment from the policy snapshot used by executing components.
- Attach revision/generation to snapshots and observe per-instance refresh progress.
- Specify transition rules for config-dependent state such as buckets, caches, pools, or clients.
- Test concurrency, invalid configuration, and asynchronous refresh before production rollout.
- Never log secrets; secure refresh and diagnostic endpoints.

Consistency during refresh is a matter of read boundaries and configuration publication. `@RefreshScope` helps recreate target beans after scope invalidation, yet does not by itself guarantee all threads, beans, or instances switch at a single instant. An immutable snapshot published via `AtomicReference`, paired with capturing the snapshot at request boundaries, ensures each operation uses one complete set of values. Adding revisions, validation, concurrency tests, and per-instance monitoring lets teams change configuration dynamically while still explaining exactly which policy version each request ran under.
