# Java 10 – Read-Only Data Design: Replacing the Entire Configuration Snapshot Instead of Mutating in Place

> **Context:** Java 10 → **Read-Only Data Design** → **Replacing the Entire Configuration Snapshot Instead of Mutating in Place**. The content focuses on knowledge still applicable on Java 17+ and modern JDKs. `Map.copyOf` and `List.copyOf` have existed since Java 10; `Map.of`/`List.of` since Java 9; `var` since Java 10; `record` used in examples since Java 16. `volatile`, the Java Memory Model, and `AtomicReference` remain standard mechanisms for publishing/updating state in modern Java.

## 1. Objectives and Core Takeaways

After this lesson, you can:

1. Describe the **build → validate → freeze → publish → read one version** strategy for shared configuration.
2. Explain why **swapping a reference to a complete snapshot** is usually better than mutating Map entries/fields of a configuration actively used by multiple threads.
3. Use `Map.copyOf`, `List.copyOf`, value objects/records, and defensive copying to prevent source modifications from corrupting published configuration.
4. Choose `volatile` when simply publishing a new version, and `AtomicReference`/CAS/locks when multiple writers must merge updates.
5. Understand `happens-before` relationships, why a `volatile Map` does not make `HashMap.put` thread-safe, and why unmodifiable collections are not automatically deeply immutable.
6. Keep each request consistent by capturing a single local snapshot rather than reading the registry multiple times.
7. Avoid lost updates with read-modify-write operations, and write `updateAndGet` callbacks without side effects.
8. Evaluate versioning, validation, rollback, resource lifecycles, and snapshot copying costs.
9. Run and analyze a Java 17+ program with two writers updating concurrently, an old snapshot, and a new snapshot.

**Principle:** When configuration data is **read very frequently yet updated rarely**, build a new immutable snapshot, **publish a single reference**, and have readers read **one reference per processing pass**. Never mutate a published version.

## 2. Problems When Mutating Shared Configuration in Place

A service has three related values: feature toggle, server endpoint, and retry limit. The snippet below illustrates discrete state fields:

~~~java
class SharedConfig {
    volatile boolean enabled;
    volatile String endpoint;
    volatile int retryLimit;
}
~~~

Writer updates:

~~~java
config.enabled = true;
config.endpoint = "api-v2";
config.retryLimit = 5;
~~~

A reader can run **between writes** and observe `enabled=true` while `endpoint` is still `api-v1`. Each `volatile` field has its own visibility/ordering, yet Java **does not** turn a sequence of three writes into a transaction. If a reader reads each field individually, there is no guarantee all three belong to the same business configuration version.

The map case:

~~~java
class RiskyConfigStore {
    private volatile java.util.Map<String, String> settings =
            new java.util.HashMap<>();

    void update(String key, String value) {
        settings.put(key, value); // Unsafe if multiple threads access concurrently
    }
}
~~~

`volatile` applies to **reading/writing the field reference**, not synchronizing `put`/`remove` calls on the underlying `HashMap`. With unprotected concurrent mutations, reading/iterating a `HashMap` can race or yield inconsistent results. Even `ConcurrentHashMap`, which makes per-entry operations thread-safe under its own contract, **does not automatically provide an atomic snapshot of multiple keys** when business logic requires them to change together.

Therefore: if a group of fields/mappings must stay consistent at the **whole-version** level, encapsulate that group in **a single state object** instead of relying on updating multiple independent slots.

## 3. The Build → Validate → Freeze → Publish → Read Model

~~~text
Writer / config-reload pipeline
    |
    +--> Parse input and normalize
    +--> Validate all related conditions
    +--> Build new state without exposing mutable builders
    +--> Defensive copy and lock down immutable elements
    |
    v
Immutable Config(generation N+1)
    |
    +--> volatile write or AtomicReference update
    |
    v
Registry.current ---> Config(N+1)
    |
    +--> Reader reads current ONCE
    |
    v
Local snapshot -> process entire request
~~~

Meaning of each step:

1. **Build:** construct the new configuration inside a scope owned by the writer; never hand an incomplete object to readers.
2. **Validate:** verify endpoints, permissions, limits, nulls, cross-field conflicts, and version.
3. **Freeze:** turn mutable builders into immutable/unmodifiable structures with immutable elements.
4. **Publish:** swap the reference to the complete object using a mechanism with proper memory semantics.
5. **Read:** the reader grabs one reference and uses all fields of that snapshot uniformly.
6. **Replace:** on the next reload, build another object and swap the reference; **do not mutate the old object**.

In this model, reader A may hold snapshot version N while reader B starts after publication and uses N+1. This is **per-invocation version consistency**, without forcing every in-flight request to switch versions instantaneously. Once nothing holds N, the garbage collector can reclaim N's data.

### 3.1. Using Immutable State as the Unit of Replacement

Java 17+ example:

~~~java
record AppConfig(long generation,
                 java.util.Map<String, String> flags,
                 java.util.List<String> endpoints) {
    AppConfig {
        if (generation < 0) {
            throw new IllegalArgumentException("negative generation");
        }
        flags = java.util.Map.copyOf(flags);
        endpoints = java.util.List.copyOf(endpoints);
    }
}
~~~

A `record` can serve as a data carrier. In the compact constructor, the `flags`/`endpoints` parameters are replaced with frozen collections before assignment to record components. `String` is immutable, so this example has stable structure after creation. The `generation` field expresses the logical version; monotonic version requirements can be logged and checked.

**Caution:** Records do not automatically deep-copy all components. If a component is `byte[]`, `StringBuilder`, `List<MutablePolicy>`, or an entity with setters, defensive copying or conversion into immutable value objects is required.

## 4. Leveraging Java 10: `Map.copyOf` and `List.copyOf`

### 4.1. Detaching Structure from Mutable Sources

~~~java
var builder = new java.util.HashMap<String, String>();
builder.put("mode", "safe");
var frozen = java.util.Map.copyOf(builder);

builder.put("mode", "unsafe");
System.out.println(builder.get("mode")); // unsafe
System.out.println(frozen.get("mode"));  // safe
~~~

Once the copy completes properly, `Map.copyOf` returns a **Map whose mappings cannot be altered**; subsequent modifications to the source do not change the result's mappings. Similarly:

~~~java
var sourceHosts = new java.util.ArrayList<>(
        java.util.List.of("api-primary"));
var snapshotHosts = java.util.List.copyOf(sourceHosts);
sourceHosts.add("api-secondary");

System.out.println(snapshotHosts); // [api-primary]
~~~

Both `copyOf` APIs from Java 10 are especially well-suited at the **transition boundary from mutable builder to read-only state**.

### 4.2. Distinguishing an Unmodifiable **View** from a Structural Snapshot

~~~java
var backing = new java.util.HashMap<String, String>();
backing.put("feature", "off");
var view = java.util.Collections.unmodifiableMap(backing);
var detached = java.util.Map.copyOf(backing);

backing.put("feature", "on");
System.out.println(view.get("feature"));     // on
System.out.println(detached.get("feature")); // off
~~~

`Collections.unmodifiableMap` returns a **view** wrapper that blocks calling mutators through the wrapper yet reflects mutations of the backing Map made via another alias. `Map.copyOf` is the right choice when **mapping updates from the source must not be reflected** after copying.

Do not conclude that every object named “unmodifiable” is independent of its source. If an already-unmodifiable Map is suitable, Java may **reuse the instance** in `copyOf`; the API does not promise `==` is always true or always false. Rely on contents and contracts, not identity or implementation class names.

### 4.3. Shallow Copy Differs from Deep Immutability

~~~java
final class MutablePolicy {
    private int maxRetries;
    MutablePolicy(int maxRetries) { this.maxRetries = maxRetries; }
    int maxRetries() { return maxRetries; }
    void change(int value) { maxRetries = value; }
}

var policy = new MutablePolicy(3);
var map = java.util.Map.copyOf(
        java.util.Map.of("primary", policy));

policy.change(9);
System.out.println(map.get("primary").maxRetries()); // 9
~~~

`Map.copyOf` **does not** copy the `MutablePolicy` object. It keeps the value reference and protects Map structure; if the value is mutated through an alias, readers still observe the change. If multiple threads mutate/read the value without synchronization, a Map snapshot does not solve that data race.

Choose a fix suited to the domain:

- Use immutable value objects such as `record Policy(int maxRetries) {}`.
- Individually copy mutable objects into immutable DTOs.
- Do not publish references to builders/sources that continue to be modified.
- For primitive arrays, `clone()` in constructors/getters or representing via immutable collections may be necessary; for arrays of mutable objects, cloning the array still does not deep-copy elements.
- Use immutable keys so `equals`/`hashCode` do not change after insertion into the Map.

### 4.4. Nulls, Ordering, Identity

| Property | Appropriate Contract |
| --- | --- |
| `Map.copyOf` | Rejects null source, null key, null value; resulting Map is unmodifiable |
| `List.copyOf` | Rejects null source/element; resulting List is unmodifiable |
| Ordering of `List.copyOf` | Preserves encounter order of suitable source |
| Ordering of `Map.copyOf` | Does not guarantee iteration order, even if source is `LinkedHashMap` |
| Nested elements | Does not deep-copy keys/values or List elements |
| New allocation | May reuse suitable unmodifiable source; does not promise identity |
| Executed concurrently with mutating mutable source | Does not automatically create an atomic snapshot; writer and copier must coordinate |

If prioritized endpoints must stay ordered, keep a `List<String>` rather than inferring order from `Map.copyOf`.

## 5. `volatile`: Publishing an Entire State Through One Reference

A simple store:

~~~java
final class VolatileConfigStore {
    private volatile AppConfig current;

    VolatileConfigStore(AppConfig initial) {
        current = java.util.Objects.requireNonNull(initial);
    }

    AppConfig snapshot() {
        return current; // volatile read
    }

    void replace(AppConfig next) {
        current = java.util.Objects.requireNonNull(next); // volatile write
    }
}
~~~

The writer builds the complete new `AppConfig` **before** assigning `current`. Readers read `current` via a volatile read and obtain a snapshot object properly published under the Java Memory Model. A volatile write to a field happens-before subsequent matching volatile reads in the synchronization order of that same field; thus construction writes prior to publication are observable via the HB relation.

`volatile` provides **visibility/ordering of the reference**, not immutability of the object the reference points to. When a snapshot contains mutable elements or the writer keeps mutating the published object itself, code can still race.

**Important limits:**

- Assigning a reference is a single action; there is no “half reference.”
- Readers may see the old or new version depending on where the read falls relative to the update schedule.
- One read of an immutable snapshot gives a consistent group of fields; **two consecutive reads from the registry can return two different versions**.
- `volatile` does not turn three writes to three fields into an atomic transaction.
- `volatile` does not prevent lost updates from multiple writers.
- These mechanisms apply within **a single JVM/process**; they do not automatically switch configuration atomically across servers or distributed caches.

### 5.1. Capture a Local Snapshot Once

**Unsuitable** example when mode and endpoint must belong to the same version:

~~~java
// Two calls to snapshot() may return two different generations:
if ("fast".equals(store.snapshot().flags().get("mode"))) {
    callEndpoint(store.snapshot().endpoints().get(0));
}
~~~

`callEndpoint` is a hypothetical application method. A reader could read `mode` from N and then `endpoint` from N+1 if a writer publishes between the two calls.

Recommended approach:

~~~java
var cfg = store.snapshot();
if ("fast".equals(cfg.flags().get("mode"))) {
    var endpoint = cfg.endpoints().get(0);
    callEndpoint(endpoint);
}
~~~

Keep the `cfg` reference fixed for the entire request or operation. Internal methods should accept `cfg` instead of re-querying the store multiple times when the same version is required.

### 5.2. Why Reading an Immutable Snapshot Can Avoid Per-Field Locks

Once the object is fully constructed, its elements are immutable/never mutated, and the reference is published via an HB relationship, read-only readers can traverse/lookup the snapshot without separate monitors on each Map entry. This is a major advantage in read-heavy systems. On updates, the writer pays the cost of building, copying, and publishing the new version.

Do not use objects from `Map.of`, `List.of`, or `copyOf` as `synchronized` monitors just because they might be reused: unmodifiable factory objects are described as value-based, and relying on their identity for locking is discouraged. When a lock is needed, create a dedicated object owned by the application.

## 6. Multiple Writers and the `lost update` Bug

Imagine an initial snapshot:

~~~text
generation = 0
flags = {}
~~~

Writer A and writer B both read version 0. A creates a new Map with `alpha=on`; B creates a new Map with `beta=on`. If both call `store.replace(...)` from independent old versions, the later `set` can overwrite the **entire** version from the earlier write. Only one key survives.

The bug is not caused by reference-assignment tearing: each `set` can be completely atomic, yet the **read → build → set** sequence is not atomic as an update dependent on the prior value.

### 6.1. `AtomicReference.updateAndGet` Solves Updates Dependent on Prior State

~~~java
final class AtomicConfigStore {
    private final java.util.concurrent.atomic.AtomicReference<AppConfig> current;

    AtomicConfigStore(AppConfig initial) {
        current = new java.util.concurrent.atomic.AtomicReference<>(initial);
    }

    AppConfig snapshot() {
        return current.get();
    }

    void putFlag(String key, String value) {
        current.updateAndGet(old -> {
            var nextFlags = new java.util.HashMap<>(old.flags());
            nextFlags.put(key, value);
            return new AppConfig(old.generation() + 1,
                                 nextFlags, old.endpoints());
        });
    }
}
~~~

`updateAndGet` computes the update from the state it reads and attempts replacement via compare-and-set. If another writer swapped the reference first, the algorithm can **re-invoke the function** with the new state; thus neither update is lost due to two writers using the same old snapshot.

**Mandatory:** The function `old -> new AppConfig(...)` must **have no external side effects**. Do not send emails, write to databases, emit events, charge accounts, log non-idempotent actions, or commit transactions inside the callback—it can run multiple times under contention. Isolate side effects after the update succeeds and manage exactly-once/idempotency at the appropriate layer.

### 6.2. `compareAndSet` and Version Conflicts

~~~java
var old = reference.get();
var candidate = transform(old); // assumed pure function
boolean published = reference.compareAndSet(old, candidate);
~~~

This is an **illustrative snippet**, with `reference` of type `AtomicReference<AppConfig>` and `transform` defined by the program. `compareAndSet` compares **reference identity** of the expected `old`; if false, the caller can retry against the current state or report a conflict. Use a dedicated generation/version token for domain meaning and when addressing ABA issues.

Do not confuse application-managed state object identity for CAS with identity of value-based `Map.copyOf`/`List.copyOf`: **do not use factory-produced collection identities as version IDs**.

### 6.3. When Is `set` Still the Right Choice?

If a source supplies **a complete configuration** and the policy is “the newly approved version replaces the previous one wholesale,” `AtomicReference.set` or a `volatile` field suffices to publish a single reference. However, if multiple loaders may finish **out of version order** (a slow older load finishes later), check monotonic version and coordinate via CAS/locks to avoid accidental rollbacks.

If multiple writers alter **different** parts of the state, merge updates using `updateAndGet`/CAS/locks rather than blind replacement based on an old snapshot.

## 7. Cross-Field Consistency: One State Instead of Multiple Volatile Fields

With state:

~~~java
record RoutePolicy(boolean enabled, String endpoint, int retryLimit) {}
~~~

the registry holds:

~~~java
private volatile RoutePolicy current =
        new RoutePolicy(false, "api-v1", 1);
~~~

The writer creates `new RoutePolicy(true, "api-v2", 5)` and assigns:

~~~java
current = new RoutePolicy(true, "api-v2", 5);
~~~

The reader reads once:

~~~java
var snapshot = current;
// Accessors on snapshot read the exact same version.
~~~

These are illustrative snippets **inside a class**, not a standalone file. If `RoutePolicy` is immutable and never mutated after publication, readers will never observe “new `enabled`, old `endpoint`” from **the same snapshot object**. Swapping a single reference helps preserve validated cross-field invariants.

Do not overextend this claim into “swapping one JVM reference is a distributed transaction”: databases, connection pools, remote services, caches on other hosts, and external side effects have their own lifecycles. Version coordination, transactions, or rollout protocols are required if those systems must transition together.

## 8. A Reliable Reload Pipeline: Validate First, Then Publish

~~~text
Receive new config
   ↓
Parse/normalize/validate input
   ↓
Check cross-field invariants, nulls, permissions, version
   ↓
Build immutable object and defensively copy Map/List
   ↓
Is candidate completely valid?
   ├── No → keep old snapshot; report clear error
   └── Yes
         ↓
   Check conflict/version if multiple writers
         ↓
   Publish exactly one reference
         ↓
   Log/record generation metrics and coordinate resource lifecycles
~~~

Conditions to check:

- If a feature is enabled, endpoint and retry settings must be valid.
- Are null keys/values/elements allowed? `Map.copyOf`/`List.copyOf` reject null.
- Are duplicate IDs/keys handled by an explicit policy before building the Map?
- Must version/generation increase monotonically, and does the data source have reliable timestamps?
- Have security rules, allowlists, tenant scopes, or quotas been validated?
- Does the builder retain any alias leading to nested mutable objects after publication?
- How must external resources (connections, file descriptors, credential leases) be created/closed per version?

If parsing/validation fails, **do not alter `current`**, because readers still need the prior valid version. This is “all-or-nothing publication” within the JVM; no field-by-field rollback is needed as with in-place mutation.

### 8.1. Versioning and Rollback

Including `generation` in immutable state helps log “request uses config N,” compare before/after, distinguish slow older loaders, enforce monotonicity, and audit. Rollback should be done by **publishing a valid snapshot** under the versioning policy, not by running a sequence of per-key mutations on the live serving version.

Do not use `System.identityHashCode` or `Map == otherMap` as generation tokens. For factory collections, identity is not a versioning contract.

### 8.2. Old Requests Continue Using the Old Snapshot

~~~text
T0: registry.current → generation 1
    Request A reads reference generation 1

T1: Writer finishes validating generation 2
T2: Writer publishes one reference → generation 2

T3: Request A still uses generation 1
    Request B reads registry and uses generation 2
~~~

This is expected behavior; no mutation occurs on generation 1. In-flight requests may keep the old snapshot alive until completion. If business requirements demand immediately stopping all requests using the old config, you need barriers, cancellation, or graceful draining—never assume a `volatile set` cancels those tasks on its own.

## 9. Verified Standalone Java 17+ Example

The program demonstrates:

- Mutable input Map/List modified after creating `AppConfig`, yet the frozen snapshot does not change.
- Writer thread publishes generation 2 via a `volatile` reference; a reader holding generation 1 still reads the old state.
- `Collections.unmodifiableMap` live view differs from `Map.copyOf` detached structural snapshot.
- Two writers update concurrently via `AtomicReference.updateAndGet`; the result contains both keys and generation increments twice.
- Deterministic output order: uses `TreeSet` when printing keys from a Map; uses `Thread.join` to ensure test completion. `join` also creates a happens-before edge, so the demo is not a benchmark isolating `volatile` visibility.

Save the file as **`ConfigSnapshotDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public class ConfigSnapshotDemo {
    record AppConfig(long generation, Map<String, String> flags,
                     List<String> endpoints) {
        AppConfig {
            if (generation < 0) {
                throw new IllegalArgumentException("negative generation");
            }
            flags = Map.copyOf(flags);
            endpoints = List.copyOf(endpoints);
        }
    }

    static final class VolatileConfigStore {
        private volatile AppConfig current;

        VolatileConfigStore(AppConfig initial) {
            current = Objects.requireNonNull(initial);
        }

        AppConfig snapshot() {
            return current;
        }

        void replace(AppConfig next) {
            current = Objects.requireNonNull(next);
        }
    }

    static final class AtomicConfigStore {
        private final AtomicReference<AppConfig> current;

        AtomicConfigStore(AppConfig initial) {
            current = new AtomicReference<>(Objects.requireNonNull(initial));
        }

        AppConfig snapshot() {
            return current.get();
        }

        void putFlag(String key, String value) {
            current.updateAndGet(old -> {
                var nextFlags = new HashMap<>(old.flags());
                nextFlags.put(key, value);
                return new AppConfig(old.generation() + 1,
                                     nextFlags, old.endpoints());
            });
        }
    }

    public static void main(String[] args) throws InterruptedException {
        var inputFlags = new HashMap<String, String>();
        inputFlags.put("mode", "safe");
        var inputEndpoints = new ArrayList<>(List.of("api-primary"));

        var initial = new AppConfig(1, inputFlags, inputEndpoints);
        inputFlags.put("mode", "unsafe");
        inputEndpoints.add("api-secondary");
        System.out.println("initial-mode=" + initial.flags().get("mode"));
        System.out.println("initial-endpoints=" + initial.endpoints().size());

        var store = new VolatileConfigStore(initial);
        var before = store.snapshot();
        var newFlags = new HashMap<>(before.flags());
        newFlags.put("mode", "fast");
        var replacement = new AppConfig(2, newFlags, List.of("api-v2"));
        var publisher = new Thread(() -> store.replace(replacement));
        publisher.start();
        publisher.join();
        var after = store.snapshot();
        System.out.println("before-generation=" + before.generation());
        System.out.println("before-mode=" + before.flags().get("mode"));
        System.out.println("after-generation=" + after.generation());
        System.out.println("after-mode=" + after.flags().get("mode"));
        System.out.println("after-endpoints=" + after.endpoints());

        try {
            after.flags().put("mode", "override");
        } catch (UnsupportedOperationException expected) {
            System.out.println("snapshot-mutation=blocked");
        }

        var backing = new HashMap<String, String>();
        backing.put("feature", "off");
        var liveView = Collections.unmodifiableMap(backing);
        var detached = Map.copyOf(backing);
        backing.put("feature", "on");
        System.out.println("live-view=" + liveView.get("feature"));
        System.out.println("detached=" + detached.get("feature"));

        var atomic = new AtomicConfigStore(
                new AppConfig(0, Map.of(), List.of()));
        var atomicBefore = atomic.snapshot();
        var go = new CountDownLatch(1);
        Thread one = new Thread(() -> {
            try {
                go.await();
                atomic.putFlag("alpha", "on");
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });
        Thread two = new Thread(() -> {
            try {
                go.await();
                atomic.putFlag("beta", "on");
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });
        one.start();
        two.start();
        go.countDown();
        one.join();
        two.join();

        var combined = atomic.snapshot();
        System.out.println("atomic-generation=" + combined.generation());
        System.out.println("atomic-flags=" + new TreeSet<>(combined.flags().keySet()));
        System.out.println("old-atomic-still-empty=" + atomicBefore.flags().isEmpty());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 ConfigSnapshotDemo.java
java ConfigSnapshotDemo
~~~

**Exact stdout** (compiled and run successfully on current JDK):

~~~text
initial-mode=safe
initial-endpoints=1
before-generation=1
before-mode=safe
after-generation=2
after-mode=fast
after-endpoints=[api-v2]
snapshot-mutation=blocked
live-view=on
detached=off
atomic-generation=2
atomic-flags=[alpha, beta]
old-atomic-still-empty=true
~~~

### 9.1. Analysis of Results

1. `initial-mode=safe`, `initial-endpoints=1`: modifying the source Map/List after record creation does not alter snapshot structure.
2. `before-generation=1`, `before-mode=safe`: the reader holding the old snapshot sees the old version.
3. `after-generation=2`, `after-mode=fast`, `after-endpoints=[api-v2]`: after publication, the registry points to a complete new object with all fields populated.
4. `snapshot-mutation=blocked`: the Map inside the record disallows `put`.
5. `live-view=on`, `detached=off`: the view wrapper still reflects the backing Map, whereas `Map.copyOf` does not receive edits after copying.
6. `atomic-generation=2` and `atomic-flags=[alpha, beta]`: two writers concurrently add separate flags, and `updateAndGet` preserves both updates.
7. `old-atomic-still-empty=true`: a reader already holding an old snapshot does not see its state change when the registry updates.

### 9.2. Limitations of the Demo

`Thread.join()` also establishes a happens-before edge and is used to wait for completion, so this output cannot serve as an isolated measurement of `volatile`'s effect. The example performs no network I/O, does not exhaustively prove all concurrent schedules, does not handle config distribution across multiple JVMs, and does not make arbitrary element types deeply immutable. Correctness must be reasoned from **Java Memory Model + immutable snapshot + update protocol**.

## 10. Cases Requiring Careful Evaluation

### 10.1. Mutable Builder Reference Still Held After Publication

Never build a new `Map`, publish it directly, and then continue calling `put` on that same Map:

~~~java
// Anti-pattern:
var builder = new HashMap<String, String>();
builder.put("mode", "safe");
// current = builder; // If current shares the mutable Map, builder keeps an alias
builder.put("mode", "unsafe");
~~~

If an independent snapshot is wanted, use `Map.copyOf(builder)` at the boundary and ensure mutable nested objects are no longer modified. A record instance using `Map.copyOf` in its constructor enforces the invariant at every construction site.

### 10.2. Source Modified **Concurrently During Copying**

~~~java
// Thread A: mutableMap.put(...)
// Thread B: Map.copyOf(mutableMap)
~~~

`Map.copyOf` is not a locking mechanism. Copying from a `HashMap` undergoing unsynchronized mutation can race or be inconsistent. If a source is shared, guard both updates and copying with the same monitor, or prepare a separate copy before publishing.

### 10.3. Mutable Nested Arrays or Objects

~~~java
record ByteSnapshot(byte[] content) {
    ByteSnapshot {
        content = content.clone();
    }
    @Override
    public byte[] content() {
        return content.clone();
    }
}
~~~

For primitive arrays, copying in the constructor and getter keeps callers from mutating the internal array. For arrays of mutable objects or Lists containing entities with setters, an additional element copying/immutability policy is required.

### 10.4. `final` Is Not the Same as Immutable

~~~java
final var map = new java.util.HashMap<String, String>();
map.put("mode", "fast"); // still valid
~~~

`final` only prevents reassigning the reference; the Map remains mutable. Likewise, `volatile` does not automatically prevent mutation, and `Map.copyOf` does not automatically make value objects inside the Map thread-safe.

## 11. Reliable Reload Sequence in Production

A controlled flow can include:

1. Receive new configuration data from a file, database, or config service.
2. Parse, normalize, and type-check.
3. Validate cross-field invariants, IDs, nulls, endpoints, retry limits, and access permissions.
4. Convert nested data into immutable value objects; call `Map.copyOf`/`List.copyOf` once builders are complete.
5. Attach an explicit `generation`/`version`; reject older versions if monotonicity is required.
6. Choose a single writer or CAS/lock mechanism to publish without lost updates.
7. Publish **one single reference**.
8. Log generation in a controlled manner, update metrics, and coordinate lifecycles of external resources.
9. Let in-flight requests using the old version complete per policy; keep the old version alive while requests still reference it.
10. If rollback is needed, **re-publish a valid snapshot**; do not manually mutate individual keys of the live serving snapshot.

If validation fails, **keep `current` unchanged** and report a concrete error, rather than publishing a half-valid object and trying to patch it afterward. This is a major advantage of full-snapshot replacement.

### 11.1. Versions Preventing Old Loaders from Overwriting New Loaders

If loader A starts earlier yet finishes after loader B, a simple `set` can publish loader A's older version. When the domain forbids downgrades, check versions with CAS/locks:

~~~java
registry.updateAndGet(old -> {
    if (candidate.generation() <= old.generation()) {
        return old;
    }
    return candidate;
});
~~~

This snippet illustrates `registry` of type `AtomicReference<AppConfig>` and an already-validated `candidate`. Do not perform I/O inside the callback. A “greater version” rule must match the real data source: if restarts/generation resets or multiple independent sources exist, define version ordering carefully.

### 11.2. Resource Lifecycles Do Not Fit Entirely Inside a Map

Changing a config pointing to a new endpoint does not atomically open new database connections, nor safely close old connections for in-flight requests. When external resources must transition, use versioned state/resource holders, draining mechanisms, rollbacks, and dedicated coordination. Snapshot replacement only solves **publishing logical state inside one JVM**.

## 12. Performance and When Not to Use Snapshot Replacement

| Situation | Recommended Choice | Caveats |
| --- | --- | --- |
| Many readers, few writers, small/medium config | Immutable snapshot + `volatile` | Lightweight hot-path reads, writer pays copy cost |
| Multiple writers, each updating a key in the same state | `AtomicReference` + CAS/`updateAndGet` or lock | May retry and copy multiple times |
| Very large Map, continuous per-entry updates | Concurrent Map or partitioned state design | Does not automatically provide multi-key consistent snapshots |
| Config replaced wholesale from a single source | Build/validate/freeze then `set` | May need monotonic version check |
| Reader needs all fields from the same generation | One immutable state object, read once | Pass reference through the call chain |
| Config tied to long-lived connections | Versioned resource lifecycle + snapshot | Requires drain/cleanup handling |
| State initialized once, never reloaded | Immutable `static final` or constructor injection | No dynamic registry needed |

Cost must be evaluated against **number of elements copied, object graph size, update cadence, and how long requests retain snapshots**. When multiple generations are kept alive by readers, memory footprint grows temporarily. `Map.copyOf` may reuse a suitable unmodifiable source; this is an implementation optimization, not an identity or speed promise. Do not claim every `copyOf` is `O(1)` or zero-allocation.

## 13. Common Code Review Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Updating multiple separate `volatile` fields | No transaction across the whole group | Immutable state + single reference |
| Assuming `volatile Map` makes `put` thread-safe | Only the reference has volatile semantics | Avoid mutating after publication |
| Treating `Collections.unmodifiableMap` as a detached snapshot | It is a live view over the backing Map | `Map.copyOf` on a stable source |
| Assuming `Map.copyOf` deep-copies value objects | Only freezes mappings/element references | Immutable values / defensive copying |
| Assuming records are automatically deeply immutable | Mutable components remain mutable | Compact constructor and deep copies when needed |
| Calling `snapshot()` multiple times in one request | Can mix generation N and N+1 | Read once into a local variable |
| Two writers both reading then calling `set` | Can cause lost updates | CAS/`updateAndGet`/lock |
| `updateAndGet` callback has side effects | CAS may retry | Pure function; perform effects after commit |
| Copying a Map while another writer mutates it | No atomic consistent snapshot | Synchronize or build data separately |
| Relying on factory Map identity | Value-based Maps promise no identity | Use logical generation/token |
| Relying on `Map.copyOf` iteration order | Not guaranteed | Use a `List`/sort |
| Treating one JVM `set` as a distributed transaction | Does not coordinate other processes/services | Version/rollout protocol |
| Publishing before validation finishes | Readers see invalid or half-valid state | Validate before publishing |
| Thinking old readers automatically switch to new | They hold the old reference | Drain/barrier policy when needed |
| Running a test once and seeing no race | Does not prove absence of races | Reason via JMM and test invariants properly |

## 14. Testing and Operations Checklist

When bringing this design into real code, verify:

1. After creating a snapshot, does mutating the mutable source change the snapshot's mappings/list? Expected: **no**.
2. Are mutator operations on the snapshot rejected? Expected: `UnsupportedOperationException` on unmodifiable collections.
3. Do value/element objects still have mutable aliases that can be modified?
4. When a reload fails validation, does the current reference keep the old valid version?
5. Does a request reading one snapshot consistently use the same generation across method calls?
6. When a writer publishes N+1, do readers holding N continue reading N stably?
7. With two writers using old state, are there lost updates? Is CAS/locking applied?
8. Is there a clear policy when an older version finishes after a newer version?
9. Does the `updateAndGet` callback have side effects that could repeat on retry?
10. Are there any null keys/values/elements in the `copyOf` source?
11. Is ordering of config entries needed? If so, do not rely on `Map.copyOf` order.
12. Are readers using resources tied to an old version gracefully drained?
13. Do tests avoid `assertSame`/`assertNotSame` on factory-produced Maps?
14. Have GC/latency been measured at real reload rates, instead of assuming copying is cheap or expensive?
15. Are generations and reload errors logged for diagnostics without leaking sensitive config secrets?

**On concurrency tests:** a stress test passing without errors does not prove a program is free of data races. Rely on JMM/happens-before reasoning and test observable invariants. Use `CountDownLatch`/`join` for test coordination rather than `Thread.sleep` as a synchronization guarantee.

## 15. Self-Check Questions and Answers

**Question 1.** Why do three separate `volatile` fields fail to guarantee readers see a same-version configuration set?

**Answer:** The fields are updated by separate writes. Readers can execute between them and mix pre- and post-update values; `volatile` does not create a multi-field transaction.

**Question 2.** Does `volatile Map<String,String> cfg = new HashMap<>()` make concurrent `cfg.put(...)` calls safe?

**Answer:** No. `volatile` applies only to the reference field; it does not turn `HashMap` into a concurrent map.

**Question 3.** Does modifying the source after `Map.copyOf(source)` make the result receive new mappings?

**Answer:** No, once the copy completes validly; the result does not reflect later source mapping changes. It does not deep-copy value objects.

**Question 4.** Does `Collections.unmodifiableMap(source)` detach contents from a mutable source?

**Answer:** No. It is a live view wrapper; modifying the source through an alias can show up when reading the view.

**Question 5.** Does `record Config(Map<String,String> flags)` copy the Map automatically in its default constructor?

**Answer:** No. `Map.copyOf(flags)` or an appropriate defensive policy is needed if callers can modify the source.

**Question 6.** If `Map.copyOf` holds a `StringBuilder` value, is the state deeply immutable?

**Answer:** Not yet. The value retains the same reference and can still be mutated; convert it to `String` or an immutable value object.

**Question 7.** A reader grabs snapshot N and then a writer publishes N+1. Does the reader automatically switch to N+1?

**Answer:** No. The reader holds reference N; if snapshot N is never mutated, the reader reads N stably.

**Question 8.** Why read `var cfg = registry.snapshot();` once per request?

**Answer:** Because consecutive snapshot calls may observe different generations if a writer publishes in between; a local reference keeps a single version for the entire operation.

**Question 9.** When is `volatile` sufficient?

**Answer:** When writers are coordinated or the intent is to replace a complete configuration snapshot wholesale, not merge read-modify-write changes from multiple writers.

**Question 10.** Two writers both read generation 0, add keys A and B respectively, and call `set`; what can happen?

**Answer:** Lost update: the final result may contain only one key. CAS/`updateAndGet`/locks are needed when both changes must be preserved.

**Question 11.** Why must the function passed to `AtomicReference.updateAndGet` be side-effect-free?

**Answer:** CAS can fail under contention and the callback may be re-executed. Side effects such as sending emails or writing to a database could run repeatedly.

**Question 12.** Is `AtomicReference.set` equivalent to a distributed transaction across multiple servers?

**Answer:** No. It swaps one reference within one JVM; other services/processes need separate coordination/versioning.

**Question 13.** If `List.copyOf` holds mutable arrays, is the list deeply immutable?

**Answer:** Not yet. The List structure does not change, yet array elements can still be mutated through aliases.

**Question 14.** Does `Map.copyOf` always create a new object?

**Answer:** No. It may reuse a suitably unmodifiable Map; identity is not part of the contract.

**Question 15.** When reloading source data fails parsing/validation, what should happen to `current`?

**Answer:** Keep the previously published snapshot; only publish a candidate that has been completely validated and frozen.

**Question 16.** Why does the demo print keys using `TreeSet`?

**Answer:** For deterministic stdout, independent of the unguaranteed iteration order of `Map`/`HashMap`.

**Question 17.** Should you continue mutating a source `HashMap` while another thread is calling `Map.copyOf(source)`?

**Answer:** Not without coordination; copying does not automatically create an atomic snapshot of a concurrently mutated mutable `HashMap`. Share a lock or build separately.

**Question 18.** When an old config is in use by active requests, how do you transition to a new endpoint without abruptly cutting off the old resource?

**Answer:** Design versioned resource lifecycles, let old requests drain, prepare new resources, and publish at the appropriate boundary. Snapshot replacement does not automatically open/close external resources.

## 16. Current Applicable Official References

1. [Java SE 17 – Map.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable mapping contract, ignores post-copy source mutations, and rejects null.
2. [Java SE 17 – List.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): List structural snapshot, ordering, nulls, and mutable elements.
3. [Java SE 17 – AtomicReference](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): `get`/`set`/`compareAndSet`/`updateAndGet`; callbacks may be re-executed under CAS contention.
4. [Java Language Specification – Threads and Locks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html): `volatile`, `happens-before`, synchronization rules, and data races.
5. [Java SE 17 – Collections.unmodifiableMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)): unmodifiable view backed by a Map.
6. [Java SE 17 – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): thread coordination and memory consistency.
7. [Java SE 17 – Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): records and responsibility for defending mutable components.
8. [Oracle – Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/17/core/creating-immutable-lists-sets-and-maps.html): differences between unmodifiable copies and views.
9. [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` since Java 10; local type inference only, imparting neither immutability nor synchronization.
10. [Java SE 17 – HashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashMap.html): mutable Map and limits on unsynchronized concurrent access.

**Conclusion:** When multiple readers rely on a related group of configuration parameters, **build and validate a complete new version**, protect the object graph from mutation, and **publish one new reference** using `volatile` or `AtomicReference`. Readers should capture **one local snapshot** per processing pass. If multiple writers update based on prior state, use CAS/`updateAndGet`/locks to prevent lost updates and avoid putting side effects inside retryable callbacks. This provides per-version consistency **within a single JVM**, not an automatic transaction across external systems.
