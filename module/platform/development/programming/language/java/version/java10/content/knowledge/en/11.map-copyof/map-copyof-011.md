# Designing Lookup Tables and Configuration Snapshots with `Map.copyOf`

> **Scope:** `Map.copyOf(Map)` was added in Java 10 and remains the standard API on modern JDKs. This guide covers designing **read-only lookup tables** and unmodifiable **configuration snapshots**, while distinguishing them from mutable `HashMap` and live-view `Collections.unmodifiableMap`. Only knowledge, APIs, and design patterns still applicable today are used; there is no need to install an outdated Java 10 release.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the exact contract of `Map.copyOf`: a snapshot of entries at creation time, an unmodifiable result, and rejection of `null` keys or values.
2. Choose between `Map.of`, `Map.ofEntries`, `Map.copyOf`, `HashMap`, or `Collections.unmodifiableMap` based on data source, mutability, and ownership.
3. Design lookup tables from input data using **validate → build mutable → publish unmodifiable**, instead of letting callers directly mutate internal data.
4. Use configuration snapshots to stay independent of later changes to the source `Map`; distinguish a **structural snapshot** from a **deep copy** of key/value objects.
5. Design a versioned configuration update model with `AtomicReference<Map<K,V>>` when multiple reader threads exist; understand the limits of `Map.copyOf` regarding thread safety.
6. Properly handle duplicate keys, iteration order, `null`, missing-key lookups, copy cost, and testing without relying on implementation details.
7. Compile, run, and explain the output of a standalone Java program.

## 2. Why does `Map.copyOf` fit lookup tables and snapshots?

Lookup tables are usually **key → value** mappings: status code → HTTP code, configuration name → value, product code → tax rate, feature name → on/off flag. Once construction finishes, many such tables only need to be read. If callers can call `put` or `remove` directly, reads elsewhere may observe data that no longer satisfies its contract.

See a short example (code placed **inside a method**):

```java
var working = new java.util.HashMap<String, Integer>();
working.put("timeoutMs", 500);
working.put("retries", 2);

var published = java.util.Map.copyOf(working);

working.put("retries", 9);
System.out.println(working.get("retries")); // 9
System.out.println(published.get("retries")); // 2
```

`published` is an unmodifiable snapshot of the entries in `working`. Structural changes or value reassignments on `working` **after** copying do not alter the published map.

**However,** the example above is only safe as a stable value snapshot because both keys (`String`) and values (`Integer`) are immutable. If a value is a mutable object, `Map.copyOf` still keeps a reference to that object; see section 9.

Do not call `Map.copyOf` a way to "lock" the `working` object itself. It creates **an unmodifiable result map**; `working.put(...)` still executes normally.

## 3. Contract of the Java 10 API

General signature in `java.util.Map`:

```java
static <K, V> Map<K, V> copyOf(
        Map<? extends K, ? extends V> map)
```

- **Input:** an existing `Map`; not a list of loose key/value pairs.
- **Output:** `Map<K,V>` containing the same key/value mappings as the source at creation time, disallowing adding, removing, or updating entries through the map API.
- **When modifying the result:** modification operations are unsupported; for example, `put` and `remove` throw `UnsupportedOperationException`.
- **When the source changes afterward:** the result does not reflect adding/removing/replacing values in the source. It is a snapshot of the **entry structure**.
- **`null`:** a `null` source map itself, `null` keys, or `null` values are all invalid, typically throwing `NullPointerException` during copying.
- **Ordering:** the iteration order of entries/keys/values in the result map **is not guaranteed**; do not infer it from a `LinkedHashMap` source.
- **Object identity:** if the source is already a suitable unmodifiable map, `copyOf` may reuse the object. Do not use `==` to verify "was copied" and do not depend on object identity of value-based collections.
- **Concurrency:** the API does not automatically acquire locks, create transactions, or guarantee consistency if someone modifies the source **while** copying.

These are the distinctions needed to place `Map.copyOf` properly at **data boundaries**.

### Quick comparison of options

| API | Creation source | Can result be modified? | Do later source map changes reflect in result? | Common scenario |
| --- | --- | --- | --- | --- |
| `new HashMap<>(source)` | Existing Map | Yes | Not at entry-structure level | Independent working copy, still needing `put/remove` |
| `Map.of("A", 1, "B", 2)` | Direct constant pairs | No | No source map | Small, inline fixed lookup table |
| `Map.ofEntries(...)` | `Map.entry(k,v)` items | No | No source map | More fixed pairs than `Map.of` convenience overloads |
| `Map.copyOf(source)` | Any valid source Map | No | No | Lookup table/snapshot from computed or externally loaded data |
| `Collections.unmodifiableMap(source)` | Source Map | Not through the view | **Yes**, if source is modified via another reference | Intentional live view so readers observe source state |
| `Collectors.toUnmodifiableMap(...)` | Stream of elements | No | No source map | Collecting data into a read-only map after a pipeline |

`Map.of` and `Map.ofEntries` have existed since **Java 9**, while `Map.copyOf` and `Collectors.toUnmodifiableMap` were added in **Java 10**. All remain useful on supported JDKs. Do not mistakenly attribute every API in the table to Java 10.

## 4. Design Pattern: build mutable → validate → publish

Clearly separate the time spent **building data** from **publishing data to readers**.

```text
Input (file/config/API)
        |
        v
Parse / normalize / validate
        |
        v
Mutable HashMap or LinkedHashMap owned by one component
        |
        v
Check required keys, values, nulls, and key collisions
        |
        v
Map.copyOf(builder)
        |
        v
Publish unmodifiable Map<K,V> to readers
```

Workflow for a snapshot:

1. **Define the schema:** which keys are accepted? Must values be positive numbers or non-empty strings? Do missing keys have defaults? Are nulls accepted? These rules belong to business logic; `Map.copyOf` does not know them on its own.
2. **Create a private builder:** use `HashMap` or `LinkedHashMap` inside the loading method, without sharing the reference while populating entries.
3. **Normalize:** e.g., `trim` key names, parse numbers, check range for `timeoutMs`. Do not assume every key can change case unless the contract says so.
4. **Detect duplicates per business rules:** if two records with the same key are an error, detect **before** putting into the map or while calling `putIfAbsent`. Once a `Map` has been built, the map itself cannot contain two entries with the same key.
5. **Freeze the snapshot:** call `Map.copyOf(builder)` when the builder is stable and not being modified concurrently.
6. **Publish by contract:** getters/APIs return `Map<K,V>`, documenting that the result is unmodifiable; avoid returning the mutable builder reference.
7. **When a new version is needed:** create a new builder or copy from the old snapshot, edit on the private builder, and publish **a new snapshot**.

For immutable lookup tables written entirely in code, `Map.of` is usually more concise. `Map.copyOf` shines when the source map is computed, loaded, or currently mutable.

## 5. Designing Read-Only Lookup Tables

### 5.1. Small tables declared inline

If keys/values are known at coding time:

```java
static final Map<String, Integer> HTTP_CODES = Map.of(
        "OK", 200,
        "NOT_FOUND", 404,
        "CONFLICT", 409);
```

This is a **field declaration inside a class**; `import java.util.Map;` is required if used standalone. `Map.of` is unmodifiable and suits a small number of pairs. With many pairs, you can use `Map.ofEntries(Map.entry(...), ...)` or build a builder and call `Map.copyOf`.

`Map.of` and `Map.ofEntries` reject duplicate keys at construction with `IllegalArgumentException`; do not silently take "the last value". They also reject null keys/values.

### 5.2. Tables built from lists or external data

Suppose an application loads code → value pairs from validated data. One strategy:

```java
// Example inside a method, where entries is a domain List<Entry>.
var builder = new java.util.HashMap<String, Integer>();

for (var entry : entries) {
    var key = entry.code();
    var number = entry.value();

    java.util.Objects.requireNonNull(key);
    if (number <= 0) {
        throw new IllegalArgumentException("Value must be positive");
    }
    if (builder.putIfAbsent(key, number) != null) {
        throw new IllegalArgumentException("Duplicate key: " + key);
    }
}
var published = java.util.Map.copyOf(builder);
```

This snippet is **illustrative** and assumes `Entry` is a business record/class with `code()` and `value()`; it is not a standalone runnable program. `number` is a primitive integer in the example; `putIfAbsent` detects duplicates when values already inserted into the map are non-null.

If the requirement is "later record overwrites earlier record", use `put` intentionally and document the policy. Otherwise, detecting duplicates avoids silent configuration overrides. `Map.copyOf` takes a **snapshot from the final map**, without deciding the duplicate-record policy during building.

### 5.3. Lookups when a key does not exist

```java
var codes = Map.of("OK", 200, "NOT_FOUND", 404);
var known = codes.get("OK");                   // 200
var absent = codes.get("MISSING");             // null
var fallback = codes.getOrDefault("MISSING", -1); // -1
```

`get` returns `null` when there is no mapping (in the example map, values cannot be null). Choose among:
- **A default value** via `getOrDefault` if the domain has a clear fallback.
- **Failing fast** when the key must exist: use `containsKey` or check the `get` result and throw an appropriate exception.
- **Returning `Optional<V>`** at the API layer if absence is normal. Do not assume every lookup has a value.

Do not treat fallback `-1` as a universal rule. It is only an illustrative value for stable output; in real systems, set it according to the contract.

## 6. Designing Configuration Snapshots

A configuration can be loaded from a file, environment variables, or a service. During a single request, we usually want parameters such as `timeoutMs` and `retries` to be read **from the same version**.

```java
var builder = new java.util.HashMap<String, Integer>();
builder.put("timeoutMs", 500);
builder.put("retries", 2);

var configV1 = java.util.Map.copyOf(builder);
builder.put("timeoutMs", 800);
var configV2 = java.util.Map.copyOf(builder);

System.out.println(configV1.get("timeoutMs")); // 500
System.out.println(configV2.get("timeoutMs")); // 800
```

`configV1` and `configV2` are two distinct state versions of **key/value mappings**. Editing `builder` does not "upgrade" the old version. Each reader can hold one snapshot reference throughout its computation.

### 6.1. Why not return `Collections.unmodifiableMap(builder)`?

`Collections.unmodifiableMap(builder)` creates a **view**. If another component holds `builder` and calls `put("timeoutMs", 800)`, readers of the view see the new value. This is appropriate **only when** the contract genuinely wants a live view.

Conversely, `Map.copyOf(builder)` does not reflect adding/removing/replacing entries after copying. For versioned configuration, a snapshot is usually easier to reason about because a request will not have its parameters changed mid-flight just because someone else edited the builder.

### 6.2. Configuration does not mean all objects are immutable

If a map holds `Map<String, List<String>>` and a value is a mutable `ArrayList`, `Map.copyOf` **does not freeze the inner list**. To publish deeper state:

```java
// Inside a method; source has type Map<String,List<String>>.
var stable = new java.util.HashMap<String, java.util.List<String>>();
for (var entry : source.entrySet()) {
    stable.put(entry.getKey(), java.util.List.copyOf(entry.getValue()));
}
var published = java.util.Map.copyOf(stable);
```

Copying sub-lists prevents modifying **list structure**. If list elements are themselves mutable objects, they must still be copied/frozen per contract. With immutable values like `String`, `Integer`, or value objects designed to be immutable, keeping snapshots safe is much easier.

### 6.3. Version control and traceability

A large application can wrap the snapshot together with a version number and publication timestamp in a separate immutable object, rather than injecting metadata into the configuration Map itself. Benefits:

- Knowing whether a request used `v1` or `v2` when debugging.
- Comparing old/new snapshots before publishing.
- Being able to roll back to an old snapshot by **swapping a reference** if that policy is allowed.
- Not turning `Map.copyOf` into an automatic history store or transaction mechanism: those capabilities must be designed by the application.

## 7. Thread-Safe Configuration Updates for Multiple Readers Using `AtomicReference`

A useful design direction is holding a reference to an **unmodifiable Map**, then swapping that reference whenever a new version arrives. `AtomicReference<Map<String,Integer>>` is one approach on modern JDKs.

```java
private final AtomicReference<Map<String, Integer>> current =
        new AtomicReference<>(Map.of("timeoutMs", 500, "retries", 2));

Map<String, Integer> snapshot() {
    return current.get();
}

void replace(Map<String, Integer> supplied) {
    current.set(Map.copyOf(supplied));
}
```

These are **members of a class**, not a standalone program. When `current.set(snapshot)` runs, every `current.get()` read obtains a **complete map reference** instead of observing partial `put` calls on the same mutable map.

**An important rule for readers:** read the reference once to use consistently within a single task.

```java
var config = store.snapshot();
var timeoutMs = config.get("timeoutMs");
var retries = config.get("retries");
```

If you call `store.snapshot()` separately for each key, an update might occur between the two reads, resulting in values drawn from **two different versions**. Holding one local snapshot keeps consistency at the **same entry-version** level (assuming keys/values are suitably immutable objects).

### 7.1. Copy-on-write incremental updates

Since the published version is unmodifiable, do not call `current.get().put(...)`. Instead:

```java
void update(String key, int value) {
    current.updateAndGet(previous -> {
        var next = new java.util.HashMap<>(previous);
        next.put(key, value);
        return java.util.Map.copyOf(next);
    });
}
```

`AtomicReference.updateAndGet` uses an atomic update mechanism that may **re-invoke the update function** upon thread contention. Therefore, the lambda should have no side effects beyond building and returning the new map; do not send emails, write exactly-once business logs, or write to a database inside that lambda.

- **Readers** continue seeing either the old snapshot or the new snapshot, never a map partially modified mid-update.
- **Writers** produce a new map result; updating does not mutate the old snapshot's contents.
- **Publication** via `AtomicReference` establishes appropriate visibility guarantees for the reference itself and the state built prior to publication. This does not automatically make **mutable value objects** thread-safe.
- **Performance:** each update copies the entire map; suitable for read-heavy, write-rare workloads with moderate map sizes. For large data or frequent updates, consider different data structures and concurrency models.

### 7.2. Do not directly copy a concurrently modified map and treat it as a transaction

If another writer is still calling `put` on a source `HashMap` **while** `Map.copyOf(source)` runs, the API does not promise a consistent single-point-in-time snapshot. There is no transaction mechanism in `Map.copyOf`; unexpected results or thread-safety bugs can occur.

The clean design is to create a builder **owned exclusively by the constructing thread**, validate it and then snapshot, or apply proper synchronization before copying a shared source. `ConcurrentHashMap` has its own concurrent access guarantees, yet copying from a continuously changing map is not automatically an atomic snapshot across all entries.

For configurations updated at high frequency, event-driven reads/writes, or cross-field consistency requirements, explicitly design the state/version structure and publication mechanism rather than just adding `copyOf`.

## 8. Complete Java Program: Lookup, Snapshot, and Version Updates

### 8.1. Preparation

Use a vendor-supported, patched JDK (for example, a supported JDK 21 or 25 LTS distribution). `Map.copyOf` is a Java 10 API and still exists on modern JDKs; there is no need to use an outdated Java 10 runtime.

```bash
java -version
javac -version
```

Create the file **`ConfigSnapshotLab.java`** matching the following public class name:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class ConfigSnapshotLab {
    static final class ConfigStore {
        private final AtomicReference<Map<String, Integer>> current =
                new AtomicReference<>(
                        Map.of("timeoutMs", 500, "retries", 2));

        Map<String, Integer> snapshot() {
            return current.get();
        }

        // Caller passes a map that remains stable during copying.
        void replace(Map<String, Integer> supplied) {
            current.set(Map.copyOf(supplied));
        }

        void update(String key, int value) {
            current.updateAndGet(previous -> {
                var draft = new HashMap<>(previous);
                draft.put(key, value);
                return Map.copyOf(draft);
            });
        }
    }

    public static void main(String[] args) {
        // Mutable builder -> unmodifiable snapshot.
        var draft = new LinkedHashMap<String, Integer>();
        draft.put("timeoutMs", 500);
        draft.put("retries", 2);
        var snapshot = Map.copyOf(draft);

        draft.put("retries", 9);
        System.out.println("source retries: " + draft.get("retries"));
        System.out.println("snapshot retries: " + snapshot.get("retries"));
        System.out.println("snapshot size: " + snapshot.size());

        try {
            snapshot.put("retries", 7);
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot write: blocked");
        }

        // Unmodifiable view still sees changes to the backing map.
        var view = Collections.unmodifiableMap(draft);
        System.out.println("view sees source: " + view.get("retries"));

        // Small constant lookup table, no builder needed.
        var lookup = Map.of("OK", 200, "NOT_FOUND", 404);
        System.out.println("lookup OK: " + lookup.get("OK"));
        System.out.println("lookup absent: "
                + lookup.getOrDefault("UNKNOWN", -1));

        // Publish an entire new versioned map through one reference.
        var store = new ConfigStore();
        var oldConfig = store.snapshot();
        System.out.println("store initial timeout: "
                + oldConfig.get("timeoutMs"));

        var incoming = new HashMap<String, Integer>();
        incoming.put("timeoutMs", 800);
        incoming.put("retries", 3);

        store.replace(incoming);
        incoming.put("timeoutMs", 900);
        System.out.println("source after replace: "
                + incoming.get("timeoutMs"));
        System.out.println("stored after source edit: "
                + store.snapshot().get("timeoutMs"));
        System.out.println("old snapshot timeout: "
                + oldConfig.get("timeoutMs"));

        var priorUpdate = store.snapshot();
        store.update("retries", 4);
        System.out.println("updated retries: "
                + store.snapshot().get("retries"));
        System.out.println("prior snapshot retries: "
                + priorUpdate.get("retries"));

        // Map.copyOf rejects null in keys or values.
        var nullable = new HashMap<String, Integer>();
        nullable.put("bad", null);
        try {
            Map.copyOf(nullable);
        } catch (NullPointerException ex) {
            System.out.println("copy null value: NullPointerException");
        }

        // Map.of checks duplicate keys in direct pair arguments.
        try {
            Map.of("A", 1, "A", 2);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Map.of duplicate key: IllegalArgumentException");
        }

        // Map.copyOf only snapshots entries, does not deep-copy values.
        var mutable = new HashMap<String, StringBuilder>();
        mutable.put("banner", new StringBuilder("v1"));
        var shallow = Map.copyOf(mutable);
        mutable.get("banner").append("-v2");
        System.out.println("mutable value: " + shallow.get("banner"));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac ConfigSnapshotLab.java
java ConfigSnapshotLab
```

### 8.2. Exact Output

```text
source retries: 9
snapshot retries: 2
snapshot size: 2
snapshot write: blocked
view sees source: 9
lookup OK: 200
lookup absent: -1
store initial timeout: 500
source after replace: 900
stored after source edit: 800
old snapshot timeout: 500
updated retries: 4
prior snapshot retries: 3
copy null value: NullPointerException
Map.of duplicate key: IllegalArgumentException
mutable value: v1-v2
```

The program does not print raw `Map.toString()`, so it does not depend on the iteration order of `Map.of` or `Map.copyOf`. Every output line relies on a specific key, `size()`, or an intentional exception caught by type.

### 8.3. Output Explanation

1. `draft` was modified to `retries=9` after taking the snapshot, yet `snapshot.get("retries")` remains `2`. The result has exactly two entries because the builder had two keys at copy time.
2. `snapshot.put("retries",7)` throws `UnsupportedOperationException`; blocking modification belongs to the result map's contract.
3. `view` is a wrapper over the mutable `draft`, so it sees `retries=9`. This wrapper is not equivalent to a snapshot.
4. The `lookup` table declared with `Map.of` returns `200` for `OK`; missing keys fall back to `-1`. There are no null issues in constant pairs.
5. `oldConfig` retains the initial snapshot `timeoutMs=500`. After `replace(incoming)`, the store holds the new version with `800`. The caller mutating `incoming` to `900` after `replace` does not change the store.
6. `store.update("retries",4)` creates a new map from the previous one, updates the target key, and publishes it. `priorUpdate` stays the old snapshot with `retries=3`; the new version has `4`.
7. `Map.copyOf(nullable)` detects the null value and throws `NullPointerException`. `Map.of("A",1,"A",2)` receives a duplicate key and throws `IllegalArgumentException`.
8. `StringBuilder` is a mutable value: `Map.copyOf` does not deep-copy. When the object has `-v2` appended, `shallow.get("banner")` shows `v1-v2`.

**Scope note:** this lab illustrates validly constructed structures; it is not a complete production configuration system with parsers, authentication, persistence, or auditing. Add domain validation, error reporting, and reload strategies suited to a real project.

## 9. Limitations to Know Before Applying

### 9.1. Null keys, null values, and null maps

```java
var m = new java.util.HashMap<String, Integer>();
m.put(null, 1);
java.util.Map.copyOf(m); // NullPointerException

m.clear();
m.put("A", null);
java.util.Map.copyOf(m); // NullPointerException
```

Even when `HashMap` accepts null, `Map.copyOf` still rejects it. If null denotes "unconfigured", decide clearly: drop the entry, use a default value, or reject the input. Do not try turning null into a special string without a contract.

### 9.2. Duplicate keys must be handled before `Map.copyOf`

A `Map` **cannot hold two entries with equal keys at the same time**. If you build:

```java
var builder = new java.util.HashMap<String, Integer>();
builder.put("A", 1);
builder.put("A", 2);
var snapshot = java.util.Map.copyOf(builder);
System.out.println(snapshot.get("A")); // 2
```

`Map.copyOf` **cannot** detect that `A=1` ever appeared, because the builder already overwrote it with `A=2` before copying. If duplicates are errors, check during the parse/build stage.

When data flows through a Stream, `Collectors.toUnmodifiableMap(keyMapper,valueMapper)` throws `IllegalStateException` on duplicate keys. The overload with a **merge function** lets you resolve conflicts according to a chosen rule. That is the collector's policy, **not a rule that `Map.copyOf` applies on its own**.

### 9.3. Iteration order is not guaranteed

`Map.copyOf(new LinkedHashMap<>(...))` does not commit to preserving the source's insertion order; therefore, do not compare `Map.toString()` strings against a fixed order in unit tests.

If an API must return **ordered** data, choose another suitable contract: for example, an ordered `List<Entry<K,V>>` sorted by an explicit comparator, or a `TreeMap` snapshot wrapped with `Collections.unmodifiableSortedMap` keeping the backing copy private. The latter is a **view over an application-owned copy**, not `Map.copyOf`; keep that copy private so callers cannot mutate it through another path.

### 9.4. Mutable keys pose lookup risks

A key whose `equals/hashCode` depends on mutable fields is unsuitable for hash-based structures if those fields are mutated after insertion into the map. `Map.copyOf` cannot cure this problem. Prefer `String`, `UUID`, or immutable domain value objects for keys. When custom keys are needed, define equality that stays stable across the key's lifetime.

### 9.5. Mutable values, thread safety, and safe publication

`Map.copyOf` only makes the map structure unmodifiable through its API. If values are `ArrayList`, beans with setters, or arrays, anyone still holding a reference can alter inner contents. If the application requires unchanging state, handle nested data as well.

Snapshots with `AtomicReference` let a reader obtain a complete map version, yet do not prove the entire system is thread-safe. You must ensure the builder is not concurrently modified during copying, keys/values are appropriate, related dependencies are safely published, and update functions have no unintended side effects.

### 9.6. Copy cost and version counts

Each snapshot created from a mutable map may need to iterate/copy entries, so a whole-map copy model makes more sense when **reads are frequent and updates are rare**. Do not take a snapshot after every `put` inside a long loop if intermediate versions are not needed. Instead, build once and publish. If updating thousands of times per second on a large map, measure with benchmarks and consider alternative data models rather than assuming `copyOf` is always cheap.

## 10. Applied Blueprint: From Configuration Source to API Getter

A simple yet clear API can apply four principles:

- **Validate at input:** check required keys, value types, value ranges, nulls, and duplicates. Provide error messages with enough context for operators to fix config files.
- **Do not leak builders:** mutable data used for construction stays within the owning method/system. Do not return it directly to readers.
- **Publish read-only contracts:** the return type remains `Map<String,Integer>`, yet the API contract must state that the result is **unmodifiable** and a snapshot; do not leave callers guessing from `var` or concrete classes.
- **Versioned updates:** the loader builds a new snapshot, validates it thoroughly, and performs a single reference swap. If parsing fails, keep the currently active snapshot rather than publishing a half-populated config map.

Example pseudo-flow translatable into a real architecture:

```text
parse(resource)
    -> validate all keys and values
    -> build private HashMap
    -> Map.copyOf(validMap)
    -> AtomicReference.set(newSnapshot)
    -> reader: var currentVersion = snapshot()
    -> perform all lookups on currentVersion
```

This pattern does not dictate whether the config source is JSON, YAML, or a database. `Map.copyOf` handles **an already constructed Map object**; it does not read files, parse text, or persist results to durable storage.

### When should you only use `Map.of`?

When data consists of small constants already known in source code, `Map.of` expresses intent directly. Do not create a mutable builder and call `copyOf` just to store two constant pairs in source code when there is no computation or external input involved.

### When is a mutable map needed?

When there is genuine update traffic, such as a cache with continuous writes/deletes or record aggregation, an appropriate mutable map with clear ownership can be more efficient. Do not apply `Map.copyOf` as a synchronization substitute for caches. If per-key concurrent updates are required, consider `ConcurrentHashMap` and its contract, while remembering it is a **different model** from an immutable configuration snapshot.

## 11. Practice Exercises with Answers

### Exercise 1 — Snapshot or live view?

Given:

```java
var input = new java.util.HashMap<String, Integer>();
input.put("retry", 1);
var copy = java.util.Map.copyOf(input);
var view = java.util.Collections.unmodifiableMap(input);
input.put("retry", 5);
```

**Question:** What are `copy.get("retry")` and `view.get("retry")`?

**Answer:** `1` and `5`. `Map.copyOf` creates an entry snapshot; `unmodifiableMap` creates a view reflecting the source.

### Exercise 2 — Small lookup table

An application has a constant table `"OK"→200` and `"ERROR"→500`, needing no edits or external loading. Which API should you choose?

**Answer:** `Map.of("OK",200,"ERROR",500)`. `Map.copyOf` is only needed when you already have a source map or are building data across multiple steps.

### Exercise 3 — Configuration modified after publish

```java
var builder = new java.util.HashMap<String, Integer>();
builder.put("timeoutMs", 1000);
var config = java.util.Map.copyOf(builder);
builder.put("timeoutMs", 2000);
```

**Answer:** `config.get("timeoutMs")==1000`. If you want the `2000` version, you must create and publish a new snapshot.

### Exercise 4 — Can `Map.copyOf` "catch duplicates"?

Input data has two records with the same key `"region"`. You call `builder.put(...)` sequentially, then `Map.copyOf(builder)`. Will the result throw a duplicate error?

**Answer:** Not because of the earlier duplicate. The builder map already kept a single value for key `region`. If duplicates are an error, check while reading each record (`putIfAbsent` or `containsKey` before `put`), or use a collector with an appropriate duplicate policy.

### Exercise 5 — Choosing keys/values

You need a `Map<String, List<String>>` table, yet the value lists are still mutable. Does calling only `Map.copyOf` create a deep immutable snapshot?

**Answer:** Not yet. The map disallows editing entries, but the value lists can still be mutated. Create a `List.copyOf` copy for each list before putting it into the result map; if list elements are mutable, handle them per contract as well.

### Exercise 6 — Concurrency: reading two keys

A request calls `store.snapshot().get("timeoutMs")` and then separately calls `store.snapshot().get("retries")`. What can happen if the config reloads between the two reads?

**Answer:** The two values may come from two different versions. Read `var config = store.snapshot();` once and look up both keys on `config`. Keys/values must have appropriate immutability to preserve snapshot semantics.

### Exercise 7 — Update function with side effects

`AtomicReference.updateAndGet` takes a lambda containing a charge-money or send-notification command. Is this safe to guarantee the action runs exactly once?

**Answer:** No. Under contention, the update function may be evaluated multiple times. Keep the lambda pure, creating and returning the new map; business actions requiring exactly-once execution must be designed in another orchestration layer.

### Exercise 8 — Null and ordering

```java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("B", 2);
source.put("A", 1);
var snapshot = java.util.Map.copyOf(source);
```

Can you assert `snapshot.toString().equals("{B=2, A=1}")`? And what if `source.put("C", null)` is added before `copyOf`?

**Answer:** Do not assert display order; `Map.copyOf` does not commit to iteration order. A null value makes `Map.copyOf` throw `NullPointerException`. Test `size` and `get(key)` to verify contents.

### Exercise 9 — Distinguishing cache and config

A cache sees very frequent `put/remove` calls every second, while feature-flag configuration changes only a few times a day and is read by many threads. Should both use the same `copyOf`-after-every-update strategy?

**Answer:** Not necessarily. For rarely changing config, snapshot + atomic reference can fit very well. For a frequently updated cache, choose a mutable/concurrent structure and benchmark performance and consistency per requirements. Do not treat `Map.copyOf` as the sole answer to every map problem.

## 12. Project Review Checklist

- [ ] Know when to choose `Map.of`, `Map.ofEntries`, `Map.copyOf`, and mutable `HashMap`.
- [ ] Distinguish a structural snapshot from a `Collections.unmodifiableMap` live view.
- [ ] Do not expect `Map.copyOf` to accept null keys/values or preserve insertion order.
- [ ] Do not assume `Map.copyOf` can detect duplicates already overwritten by `put` in a builder.
- [ ] Do not compare object identity of the returned map to verify unmodifiability.
- [ ] Choose `Map<String,ImmutableValue>` or defensive copies if deep immutable state is needed.
- [ ] Validate keys/values per domain rules before publishing.
- [ ] Do not share a mutable builder while `Map.copyOf` is running.
- [ ] If there are multiple readers and reloads, read a single snapshot reference once per request.
- [ ] Understand that `AtomicReference.updateAndGet` may re-run the lambda; avoid side effects inside the lambda.
- [ ] Consider copy cost if updates are frequent or maps are large.
- [ ] Run `ConfigSnapshotLab.java` and match all **16 lines of stdout** exactly.

## 13. Key Takeaways

**Mutable maps are for building and updating; `Map.copyOf` is for publishing finalized state so many callers can look up entries without modifying them through the result map.** For small constant tables, `Map.of` suffices. For configurations that must reload, build a new snapshot and swap the published reference, keeping old snapshots intact for in-flight tasks. These guarantees apply only at the map structure level and under the API contract; mutable values, mutable keys, concurrently modified sources, and copy cost must still be designed for explicitly.

This is Java 10 knowledge **still applicable in modern Java**; it does not depend on legacy libraries or legacy JDKs.

## Official Documentation

- [Oracle Java SE 25 — Map API: `copyOf`, `of`, `ofEntries`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): unmodifiable maps, nulls, duplicates, ordering, and copy contract.
- [Oracle Java SE 25 — Collections.unmodifiableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)): distinguishing read-only **views** from snapshots.
- [Oracle Java SE 25 — Collectors.toUnmodifiableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): building maps from Streams and handling duplicate keys.
- [Oracle Java SE 25 — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): reference publication, `get`, `set`, `updateAndGet`.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): practical guide to `copyOf` and unmodifiable factories.