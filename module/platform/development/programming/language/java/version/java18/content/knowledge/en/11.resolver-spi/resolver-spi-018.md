# Designing a Thread-Safe Resolver for Concurrent Calls and Managing Shared State

## 1. Context and Goals

Since Java 18, the **InetAddress Resolver SPI** (JEP 418) lets applications provide custom name resolution via `java.net.spi.InetAddressResolverProvider` and `java.net.spi.InetAddressResolver`. This mechanism remains present on modern JDKs. This topic belongs to the **Resolver SPI** group of module `JAVA_VERSION_JAVA18`: designing a resolver that behaves correctly when multiple threads look up addresses concurrently while configuration or shared data may change.

For example, an internal service wants to map certain hostnames to IPs issued by an orchestration system, while remaining hostnames continue resolving via the JDK's default mechanism. HTTP client threads, background tasks, and request-handling threads may call `InetAddress.getAllByName(...)` concurrently. If a resolver stores a directly mutable `HashMap` or shares an `ArrayList` while updating it, threads can observe incomplete data or inconsistent results.

A safe design must meet these requirements:

- Each lookup sees **one complete configuration version**, even if a new version is published mid-lookup.
- No data races on mapping tables, statistics, caches, or refresh state.
- Honors `LookupPolicy` for IPv4/IPv6 address families and priority ordering; reverse lookups also have clear rules.
- Never calls back into `InetAddress.getByName(...)` or `InetAddress.getAllByName(...)` from inside the resolver itself to avoid bypassing the SPI, causing recursion, or depending unintentionally on caching.
- When a lookup is not handled specially, it can delegate to the built-in resolver provided by `Configuration.builtinResolver()`.
- Invalid configurations must be rejected before publication; a single lookup failure must not corrupt shared state.

> Scope: this lesson uses currently supported public APIs, such as Resolver SPI, `AtomicReference`, immutable collections, and standard Java concurrency utilities. It does not depend on internal JDK DNS APIs.

## 2. Which Components Are Actually Shared?

`InetAddressResolverProvider` is selected by the SPI mechanism and used to create an `InetAddressResolver` via `get(Configuration)`. The lookup code must be treated as **callable concurrently by multiple threads**. Never assume each thread gets its own resolver or that initialization repeats per query.

| Component | Lifecycle / Characteristics | Appropriate Management |
|---|---|---|
| Built-in resolver (`builtinResolver`) | Obtained from SPI configuration | Hold reference after initialization; use for delegation, do not call back into `InetAddress` name-resolution APIs |
| Hostname → IP table | Read concurrently by many queries, occasionally updated | Build an immutable copy and publish via `AtomicReference` |
| IP → hostname table | Must stay logically consistent with forward table | Place together inside **one snapshot** with the forward table |
| Custom-built cache | Concurrent reads/writes, expiring entries | Concurrent structure, TTL, capacity bounds, and refresh policy |
| Statistics counters | Incremented by many threads | `LongAdder` or `AtomicLong`; never unsynchronized `long++` |
| Per-lookup temporary data | Serves only a single call | Local variables; never store in fields overwritable by other threads |

A `ConcurrentHashMap` only guarantees safety for **individual map operations**. It does not automatically make a multi-key update batch atomic, nor does it keep two maps (forward and reverse) swapped together. For infrequently updated configuration data, an immutable snapshot is much easier to verify.

## 3. Design Pattern: Immutable Snapshot and Atomic Publication

Suppose a configuration version consists of two tables:

```text
Snapshot version N
 ├── forward: hostname -> list of InetAddress
 └── reverse: address bytes -> hostname

Updater thread: validate data -> build two new maps -> AtomicReference.set(N+1)
Lookup thread: AtomicReference.get() -> process entirely against the retrieved snapshot
```

`AtomicReference.get()` retrieves a safely published reference, and `set()` swaps the reference atomically. Because the maps and inner lists are never mutated after publication, a thread holding version N can finish its lookup safely even while another thread publishes version N+1. This avoids global locking on the hot lookup path.

### Complete Implementation Example

The example below targets Java 18 and later. The override table uses pre-constructed hostnames and `InetAddress` objects; updating configuration **requires no DNS queries**. Any name absent from the table is forwarded to the built-in resolver.

```java
package example.resolver;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Stream;

public final class SafeResolverProvider extends InetAddressResolverProvider {
    private record Snapshot(
            Map<String, List<InetAddress>> forward,
            Map<String, String> reverse) { }

    private static final AtomicReference<Snapshot> CURRENT =
            new AtomicReference<>(new Snapshot(Map.of(), Map.of()));

    // Should be called when the application loads config, before the first lookups.
    public static void replaceOverrides(Map<String, List<InetAddress>> input) {
        Objects.requireNonNull(input, "input");
        Map<String, List<InetAddress>> forward = new HashMap<>();
        Map<String, String> reverse = new HashMap<>();

        for (var entry : input.entrySet()) {
            String host = key(entry.getKey());
            List<InetAddress> addresses = List.copyOf(entry.getValue());
            if (addresses.isEmpty() || forward.putIfAbsent(host, addresses) != null) {
                throw new IllegalArgumentException("Invalid/duplicate host: " + host);
            }

            for (InetAddress address : addresses) {
                String bytes = HexFormat.of().formatHex(address.getAddress());
                String previous = reverse.putIfAbsent(bytes, host);
                if (previous != null && !previous.equals(host)) {
                    throw new IllegalArgumentException(
                            "Address is assigned to multiple hosts: " + bytes);
                }
            }
        }

        // Publish only after all data is validated and defensively copied.
        CURRENT.set(new Snapshot(Map.copyOf(forward), Map.copyOf(reverse)));
    }

    private static String key(String host) {
        return Objects.requireNonNull(host, "host").toLowerCase(Locale.ROOT);
    }

    @Override
    public String name() {
        return "safe-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy) throws UnknownHostException {
                Snapshot snapshot = CURRENT.get();
                List<InetAddress> configured = snapshot.forward().get(key(host));
                if (configured == null) {
                    return builtin.lookupByName(host, policy);
                }

                int flags = policy.characteristics();
                List<InetAddress> matches = new ArrayList<>();
                for (InetAddress address : configured) {
                    if (address instanceof Inet4Address
                            && (flags & LookupPolicy.IPV4) != 0) {
                        matches.add(address);
                    } else if (address instanceof Inet6Address
                            && (flags & LookupPolicy.IPV6) != 0) {
                        matches.add(address);
                    }
                }
                if (matches.isEmpty()) {
                    throw new UnknownHostException(host);
                }

                if ((flags & LookupPolicy.IPV4_FIRST) != 0) {
                    matches.sort(Comparator.comparingInt(
                            address -> address instanceof Inet4Address ? 0 : 1));
                } else if ((flags & LookupPolicy.IPV6_FIRST) != 0) {
                    matches.sort(Comparator.comparingInt(
                            address -> address instanceof Inet6Address ? 0 : 1));
                }
                return List.copyOf(matches).stream();
            }

            @Override
            public String lookupByAddress(byte[] address) throws UnknownHostException {
                Snapshot snapshot = CURRENT.get();
                String bytes = HexFormat.of().formatHex(address);
                String configured = snapshot.reverse().get(bytes);
                return configured != null
                        ? configured
                        : builtin.lookupByAddress(address);
            }
        };
    }
}
```

Points to verify in the code:

1. `Snapshot` holds **both tables**; a lookup retrieves one snapshot via `CURRENT.get()`. Both tables are constructed and swapped together, avoiding a "new forward table, old reverse table" state.
2. `List.copyOf(...)` copies the caller's list and rejects `null` elements; `Map.copyOf(...)` creates an unmodifiable map. Never store a collection that external code still holds write access to.
3. The code turns address bytes into a hex string when building the reverse table, rather than keeping caller-owned `byte[]` arrays. Using `byte[]` directly as a `HashMap` key fails because array equality defaults to reference identity.
4. Configured names are matched case-insensitively using `Locale.ROOT`. The example intentionally does **not** strip trailing dots, convert IDNs, or normalize literal IPs; for such requirements, build explicit canonicalization rules and test compatibility against JDK behavior.
5. When a hostname has an override yet no address matches `LookupPolicy`, the code throws `UnknownHostException`. It does not silently return IPv4 for an IPv6-only request, nor fall back to default DNS and break override consistency.
6. For override data, `lookupByAddress` consults the reverse table in the same snapshot. When the same IP is declared for two different hostnames, validation rejects the configuration because the example's reverse rule has no unique answer. A production service may pick another rule and must document it clearly.

### Registering the Provider

If the application uses the **classpath**, the resource file `META-INF/services/java.net.spi.InetAddressResolverProvider` contains the class name:

```text
example.resolver.SafeResolverProvider
```

If using a **named module**, declare in `module-info.java`:

```java
module example.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with example.resolver.SafeResolverProvider;
}
```

These two are alternative packaging approaches. In a real runtime environment, verify that the JDK selects the intended provider; do not assume adding a new provider to an already running JVM will replace a previously selected resolver or clear stale lookup caches.

### Loading Sample Data

`InetAddress.getByAddress(byte[])` creates an object from IP bytes without performing a name lookup through the SPI. You can use it when preparing configuration:

```java
byte[] ip = {(byte) 192, 0, 2, 10}; // TEST-NET-1: documentation address
SafeResolverProvider.replaceOverrides(Map.of(
        "api.example.test", List.of(InetAddress.getByAddress(ip))));
```

The snippet assumes placement inside a method handling `UnknownHostException` with required imports present. Loading configuration early, before clients begin issuing lookups, helps reduce the impact of names already cached by the JDK.

## 4. Important Limitations of the Snapshot Pattern

**Atomic configuration swaps do not mean every call sees the same version.** If thread A reads snapshot N and thread B reads N+1 after a reload, both results are valid. If business logic requires every operation within a single transaction to see the same version, pass the snapshot or version at the transaction level; the SPI does not provide cross-call consistency contracts itself.

**Even a forward-then-reverse lookup pair can span two versions.** The example guarantees each *call* uses one snapshot, but does not pin two independent calls to the same version. Moreover, configured reverse data may differ from public DNS PTR records; that is a resolver policy, not proof of external PTR records.

**Updating configuration does not force `InetAddress` to query the provider on the next call.** `InetAddress` caches forward lookup results and failures. The JVM's positive/negative TTL policies can hold resolved results, preventing a new snapshot from appearing immediately via `InetAddress.getByName(...)`. Design deployment, updates, and result observation with an appropriate caching policy; never promise that `CURRENT.set(...)` immediately invalidates the JDK's cache.

**Discovery order and provider lifetime belong to the SPI mechanism.** Do not place initialization logic that depends on `InetAddress` lookups inside the constructor or `get(...)`, and do not rely on unguaranteed ordering when multiple providers are registered. Any configuration with its own lifecycle (e.g., using a file watcher) needs explicit resource cleanup, avoiding creating a new watcher/executor per lookup.

## 5. When a Resolver Needs Caching or Slow Operations

Not every resolver merely reads an immutable configuration map. If it must query an orchestration service or specialized DNS, we must decide how to share in-flight computations and bound resources.

| Problem | Approach | What to Avoid |
|---|---|---|
| Multiple threads asking for the same hostname | Coalesce same-key requests (*single-flight*) or share an in-flight future | Letting hundreds of threads trigger identical external queries for one key |
| Expiring results | Store `expiresAt` via `System.nanoTime()` for intra-process intervals | Using wall-clock time for short TTLs, or keeping results forever |
| Negative results (`UnknownHostException`) | Define a separate, bounded negative TTL; clear failed task state to allow retries | Caching every network error as "hostname does not exist" forever |
| Unbounded cache growth | Bound item count/size, TTL, and eviction policy | Unbounded `ConcurrentHashMap` keyed by externally supplied hostnames |
| Reload while lookups are running | Lookups keep the old snapshot or versioned keys, per chosen policy | Mutating/deleting keys mid-read and expecting atomic results |
| Lookup counts/metrics | `LongAdder` for high-frequency counters; measure latency at API boundary | Unsynchronized `counter++` on shared fields; logging full sensitive hostnames on every request |

If using `ConcurrentHashMap.computeIfAbsent(...)` to populate a cache, the mapping function must be brief, never recurse into the same map, and avoid holding locks during slow I/O. One option for expensive lookups is storing a `CompletableFuture` per key so work starts once, callers wait on the shared result, and failed entries are conditionally removed on completion. Control timeouts, cancellation, in-flight concurrency, and cache size. A single `CompletableFuture` retained forever after failure turns a transient outage into a permanent failure.

For example, if calling an external service for IPs, separate three steps:

```text
lookup(host, policy)
    |
    +-- read current configuration snapshot and policy
    |
    +-- check valid cache by key / version
    |       +-- hit: filter IPv4/IPv6 and return result
    |
    +-- miss: coalesce same-key lookups with concurrency limit
            +-- success: cache only valid results
            +-- failure: apply retry/negative-TTL per error type
```

Do not block the entire resolver with `synchronized` wrapping network calls. A coarse global lock turns a slow query for one hostname into a bottleneck for every other hostname. If using background refresh, manage the executor lifecycle, bound queues, and stop accepting tasks on shutdown; do not let background threads accumulate unchecked.

## 6. Error Handling and API Contract Correctness

The resolver implements both `lookupByName(String, LookupPolicy)` and `lookupByAddress(byte[])`, both of which can throw `UnknownHostException`. Distinguish:

- **No override:** the example delegates directly to `builtinResolver`; the built-in resolver's exceptions and results are preserved per its contract.
- **Override present, yet no match for policy:** report no matching address found; do not return disallowed address families.
- **Invalid new configuration:** reject at `replaceOverrides`, leaving the old snapshot intact; never publish partial tables.
- **External system failure:** define when to retry, when to throw `UnknownHostException`, and when to serve stale records if policy permits. Do not equate transient infrastructure failures with the hostname genuinely not existing.
- **Untrusted input names and addresses:** enforce length limits, allowed override domains, config data validation, and valid address allowlists per business requirements. A record pointing to an internal IP or unexpected IP can directly affect connection security.

The sample code is a foundation for a trusted, administered override table, not a general-purpose DNS resolver. When needing multiple hostnames per IP, scoped IPv6 addresses, canonical names, IDNs, literal addresses, or custom name normalization rules, define and test each rule before production use.

## 7. Concurrency Testing and Runtime Observation

A good test suite must prove **behavior under contention**, not just a single successful lookup:

1. **Swap snapshots while multiple threads read:** spawn multiple lookup tasks and one thread continuously toggling between two valid configs A/B. Verify each result belongs completely to A or completely to B; no mixed IP lists or `ConcurrentModificationException`.
2. **Independent copies:** after `replaceOverrides(...)`, mutate the original `ArrayList` and `HashMap`; lookup results must remain unchanged until the next snapshot swap.
3. **Forward and reverse lookups:** given a fixed snapshot, every overridden IP must reverse-resolve to the expected hostname; test a config with two hosts sharing an IP to confirm loading rejects it atomically.
4. **IPv4/IPv6 policy:** prepare data containing both families; test filtering and priority per `LookupPolicy`, as well as when only disallowed addresses remain.
5. **Fallback correctness:** hostnames without overrides and addresses without reverse overrides must route to the built-in resolver; no loops calling back into `InetAddress` from the custom resolver.
6. **Cache and errors:** if adding a cache, test positive/negative TTL, transient failures, concurrent misses on the same key, timeouts, and entry limits. Also test stale results lingering via `InetAddress`'s cache.
7. **Integration testing:** run a separate JVM with real SPI registration, verifying the selected provider and behavior through `InetAddress`. Split tests into clean JVMs when eliminating effects of previously initialized providers or existing caches.

To create controlled contention, use an `ExecutorService` with a `CountDownLatch` to start tasks simultaneously; measure successes/failures per version. Results served through the JDK cache can prevent the provider from being called as often as expected, so include both direct resolver logic tests and SPI integration tests. In production, monitor lookup counts, custom cache hit/miss rates, resolution errors, concurrent request counts, p95/p99 latency, and currently published config version.

## 8. Pre-Production Checklist

- [ ] Verify the application runs on a JDK supporting `InetAddressResolverProvider` / `InetAddressResolver`, with the provider registered properly for classpath or module.
- [ ] Any data shared across threads is immutable after publication or explicitly synchronized.
- [ ] Each lookup uses a single snapshot; never mutate maps or lists being read by threads.
- [ ] Full handling for `LookupPolicy`, reverse lookup, and `UnknownHostException` cases.
- [ ] Fallback uses `Configuration.builtinResolver()`; never call back into `InetAddress.getByName(...)` from the resolver.
- [ ] TTL policy, resource bounds, and error handling are in place if adding custom caching or external I/O.
- [ ] Tested reloads, concurrent load, JDK caching, and real provider lifecycle.

**Core point:** a resolver's thread safety comes from its shared-data contract and state publication strategy. An immutable snapshot keeps queries consistent within each call; extra concerns like caching, I/O, hot reloads, and JVM caching must be designed and tested independently under that same contract.
