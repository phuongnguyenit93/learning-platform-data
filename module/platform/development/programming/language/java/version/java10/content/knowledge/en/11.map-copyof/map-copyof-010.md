# Java 10 – Map.copyOf: Possibility of Reusing a Suitable Source Map

> **Context:** Java 10 → **Map.copyOf** → **Possibility of reusing a suitable source Map**. This lesson focuses on rules still in effect for Java 17+ and modern JDKs. `Map.copyOf` was added in Java 10; `Map.of` and `Map.ofEntries` have existed since Java 9. The main examples use Java 17 or earlier syntax and are verified with `javac --release 17`.

## 1. Objectives and Core Message

After this lesson, you can:

1. Explain why `Map.copyOf(source)` **can reuse** a suitable source Map that is already unmodifiable, instead of always allocating a new Map.
2. Clearly distinguish the **API guarantee** regarding snapshot content from the **implementation note** about avoiding copying / possible identical identity.
3. Understand why two Maps equal in content under `equals` are not necessarily the same object (`==`), and why you should not rely on the identity of unmodifiable factory results.
4. Distinguish a truly structurally unmodifiable Map from an **unmodifiable view** created with `Collections.unmodifiableMap` over a backing Map that can still be modified.
5. Predict what happens when the source is a mutable `HashMap`/`LinkedHashMap`, `Map.of`, another `Map.copyOf` result, an unmodifiable wrapper, or a custom Map.
6. Distinguish a **shallow structural snapshot** from **deep immutability** of keys and values.
7. Apply these principles when designing DTOs, configs, cache snapshots, and multithreaded systems; avoid inventing assumptions about performance, iteration order, serialization, or synchronization.
8. Properly test specified behaviors across multiple Java versions without accidentally testing an internal optimization.

**Key message:** `Map.copyOf` publishes a **structurally unmodifiable Map** with the key/value pairs at copy time; the API may **not need to create a new Map** when the source is already suitable. **There is no guarantee that the result is the same object or a different object.** Code must rely on **content and contract**, not on identity or assumptions about allocation counts.

## 2. Signature and Contract of `Map.copyOf`

In `java.util.Map`:

~~~java
static <K,V> Map<K,V> copyOf(Map<? extends K, ? extends V> map)
~~~

Key points from the Java SE documentation:

- Takes a source `Map` and returns an **unmodifiable Map** containing the entries from the source.
- Does not accept a `null` source argument.
- Does not accept any `null` key or `null` value in the source.
- If the source is **modified after the copy operation completes**, the result Map **does not reflect** those structural/key/value mapping changes.
- Does not allow adding, removing, or updating entries through the returned Map API. Mutators such as `put`, `remove`, `clear` are defined as unsupported.
- The **iteration order** of entries/keys/values in Maps from these unmodifiable factories is **not guaranteed**.
- Keys/values are **object references**; the method does not perform a deep copy of those objects.
- The API has an **Implementation Note**: if the input is already an unmodifiable Map, a `copyOf` call generally may not need to create a copy.

The eighth point relates directly to this topic. The documentation intentionally phrases it in terms of **implementation**, without turning it into a promise about identity, object allocation, or fixed complexity in every scenario.

### 2.1. Distinguishing the API's "copy" from always allocating anew

The name `copyOf` can easily lead readers to assume a new object is always created. However, the primary goal is **protecting the published Map structure from modification**. If the source is already in a structurally unmodifiable form and does not depend on a mutable backing Map, reusing that object can still satisfy the goal.

A library class may choose to:

- Create a new unmodifiable Map with the source's entries;
- Return the source itself, recognized as a suitable unmodifiable form;
- Reuse a singleton/canonical instance for special cases like an empty Map;
- Change optimization strategies across JDK versions/implementations, as long as the API contract holds.

**Do not infer** that a specific class, such as `java.util.ImmutableCollections$...`, is part of a stable contract. Internal class names can change and are not something business code should depend on.

### 2.2. How do the API Contract and Implementation Note differ?

| Assertion | Level |
| --- | --- |
| Result Map is unmodifiable | **Contract** |
| Result contains the source's mappings at valid processing time | **Contract** |
| Modifying source Map afterward does not change result mappings | **Contract** |
| Source/keys/values cannot be null | **Contract** |
| Unmodifiable source **may** be reused, avoiding a copy | **Implementation note / optimization possibility** |
| `Map.copyOf(source) == source` is always true | **Not guaranteed** |
| `Map.copyOf(source) != source` is always true | **Also not guaranteed** |
| Only takes `O(1)` when source is unmodifiable | **No general performance guarantee** |
| Result preserves insertion order or has a specific internal class | **Not guaranteed** |

In code reviews, a better question than "does it allocate a new object?" is: *"If the source Map is modified, will my snapshot stay accurate? Are the key/value objects actually safe to share?"*

## 3. Suitable Sources That May Be Reused

### 3.1. `Map.of` creates an unmodifiable Map from the start

~~~java
import java.util.Map;

Map<String, Integer> base = Map.of("a", 1, "b", 2);
Map<String, Integer> result = Map.copyOf(base);

System.out.println(result.equals(base)); // true
System.out.println(result.get("a"));      // 1
~~~

`Map.of` since Java 9 creates an unmodifiable Map, with no mutable backing `HashMap` passed into a constructor. An implementation can recognize such a source and **reuse** it when handling `Map.copyOf(base)`. Yet whether reuse happens or not, `result.equals(base)` remains a valid contract check.

Do not write:

~~~java
// Not an API contract check:
assert result == base;
~~~

`==` may be true on a current JDK or with a specific set of implementations, but an application must not depend on that to work correctly.

### 3.2. `Map.ofEntries` also produces suitable unmodifiable data

~~~java
var base = Map.ofEntries(
    Map.entry("region", "VN"),
    Map.entry("tier", "gold")
);
var result = Map.copyOf(base);
~~~

With an entry set built by an unmodifiable factory, the Map already has structural unmodifiability. `copyOf` can optimize copy creation. However, **do not depend on having the same identity**, and do not use `result.entrySet().iterator().next()` assuming the first entry is always `region`.

`Map.of`/`Map.ofEntries` reject null keys/values and duplicate keys passed when constructing the Map; `Map.copyOf` takes an **already existing** Map (which by contract cannot have two entries with the same key), so it is not an API for handling duplicate keys before a Map is formed.

### 3.3. A `Map.copyOf` result can serve as input to a subsequent call

~~~java
Map<String, Integer> first = Map.copyOf(Map.of("x", 1));
Map<String, Integer> second = Map.copyOf(first);

System.out.println(first.equals(second)); // true
~~~

Semantically, `second` has the same mappings as `first` and is unmodifiable. The implementation can save cost by reusing `first`; there is no reason an application needs to ask whether it allocated a new object.

**Testing rule:** use `assertEquals(first, second)` or compare mappings for each key. Do not enforce `assertSame(first, second)`/`assertNotSame(first, second)` when the goal is verifying the Java SE contract.

### 3.4. Empty Map and singletons

~~~java
var empty = Map.<String, Integer>of();
var copiedEmpty = Map.copyOf(empty);

System.out.println(copiedEmpty.isEmpty()); // true
~~~

The implementation may use a reusable empty instance. However, do not design an application singleton based on `empty == copiedEmpty`. If you need a shared named constant, hold the reference explicitly in a field:

~~~java
private static final Map<String, Integer> NO_COUNTERS = Map.of();
~~~

This is an explicitly declared constant in the application; its value cannot be modified, yet do not use this factory-produced Map itself as a synchronization lock (`synchronized(NO_COUNTERS)`), because unmodifiable Maps from static factories are value-based and do not guarantee stable identity suitable for synchronization.

## 4. Mutable Sources: Producing a Result Independent in **Structural Mappings**

Example with a `LinkedHashMap` source:

~~~java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("count", 1);

var snapshot = java.util.Map.copyOf(source);

source.put("count", 2);
source.put("new", 3);

System.out.println(source.get("count")); // 2
System.out.println(snapshot.get("count")); // 1
System.out.println(snapshot.containsKey("new")); // false
~~~

`snapshot` does not receive the new value for key `count` and does not automatically gain key `new`. This is **API behavior that must hold**, not an implementation detail. The source may be a `HashMap`, `LinkedHashMap`, or another mutable Map satisfying the preconditions; the principle applies whenever the copy operation completes properly.

`Map.copyOf` is not a **live view** linked to the source. Unlike:

~~~java
var backing = new java.util.LinkedHashMap<String, String>();
backing.put("key", "old");

var live = java.util.Collections.unmodifiableMap(backing);
backing.put("key", "new");

System.out.println(live.get("key")); // new
~~~

The `live` wrapper prevents callers from calling `live.put(...)`, yet `backing` remains mutable and can still alter the contents observed through the wrapper.

### 4.1. Important consequence when copying an **unmodifiable view**

~~~java
var backing = new java.util.LinkedHashMap<String, String>();
backing.put("key", "old");

var view = java.util.Collections.unmodifiableMap(backing);
var detached = java.util.Map.copyOf(view);

backing.put("key", "new");

System.out.println(view.get("key"));     // new
System.out.println(detached.get("key")); // old
~~~

This is a situation easily misunderstood upon hearing "if the source is unmodifiable, Map.copyOf can reuse it".

- `view` is an **unmodifiable Map with respect to calling mutators through the view reference**.
- Yet `view` is still a **direct view** over a mutable backing Map.
- `Map.copyOf(view)` must uphold the contract of not reflecting source edits occurring **after** a successful copy; modern JDKs, for example, create a result structurally decoupled from the source backing map.
- Do not interpret the Implementation Note as a rule saying "whenever it's `Collections.unmodifiableMap`, `copyOf` returns the wrapper as-is".
- Distinguish **being unable to call mutators through a reference** from **data changing through another reference/alias**.

An application-defined custom unmodifiable Map is also not necessarily recognized by the JDK for reuse. The compiler/JVM has no obligation to optimize every external Map type based on class name or `put` throwing an error. Choose `copyOf` for its **snapshot protection contract**, not to force a particular optimization.

### 4.2. What if you use `new HashMap<>(source)`?

~~~java
var source = java.util.Map.of("a", 1);
var mutableCopy = new java.util.HashMap<>(source);
mutableCopy.put("b", 2); // VALID
~~~

`new HashMap<>(source)` creates a mutable Map and can contain nulls per `HashMap` rules; `Map.copyOf(source)` returns an unmodifiable Map and rejects nulls. Both use the input's mappings for initialization, but their **contracts differ**. If the goal is building further mutable data, use `HashMap`; if you want to freeze the structure and publish a read-only snapshot, use `Map.copyOf`.

## 5. A "Copy" of a Map Does Not Necessarily Deep-Copy Keys/Values

`Map.copyOf` handles the **mapping structure** between keys and values. It does not automatically create new key/value objects.

Consider a mutable value:

~~~java
final class MutableValue {
    private String label;
    MutableValue(String label) { this.label = label; }
    void rename(String next) { label = next; }
    String label() { return label; }
}

var value = new MutableValue("draft");
var source = new java.util.HashMap<String, MutableValue>();
source.put("id", value);

var snapshot = java.util.Map.copyOf(source);
value.rename("changed");

System.out.println(snapshot.get("id").label()); // changed
~~~

**Why do we see `changed`?** The mapping `"id" → value reference` did not change, yet a field of the **same value object** was modified. Even if the JVM allocates a new Map instance, the value element remains the same object unless code explicitly performs its own copy.

Therefore:

- `Map.copyOf` protects structure: mappings cannot be added/removed/replaced via the result.
- `Map.copyOf` **does not** turn `MutableValue` into an immutable type.
- If a value is a mutable `List`, array, or custom entity with setters, a caller still holding an alias can alter data observed through the Map.
- If a key is an object with fields used in `equals`/`hashCode` and those fields are mutated after insertion into the Map, lookups can become unreliable; use **immutable keys**.

### 5.1. A structurally independent copy does not mean a deeply immutable snapshot

| Level | Guaranteed by `Map.copyOf`? | Example |
| --- | --- | --- |
| Cannot add new keys through result | Yes | `result.put("x", value)` is rejected |
| Cannot remove keys through result | Yes | `result.remove("x")` is rejected |
| Cannot replace mappings through result | Yes | `result.replace("x", other)` is rejected |
| Does not reflect source `put/remove` after copy | Yes, once copy completes validly | Source changes `count=1` to `count=2` |
| Does not change value object state | No | `MutableValue.rename` still works |
| Does not change key object state | No | Mutable keys can break invariants |
| Always allocates a separate Map object | No | A suitable immutable source may be reused |
| Always preserves insertion order | No | Iteration order is not guaranteed |

### 5.2. How to create a data snapshot with immutable values

An example using `record` (standard feature since Java 16):

~~~java
record Settings(java.util.Map<String, String> entries) {
    Settings {
        entries = java.util.Map.copyOf(entries);
    }
}
~~~

If keys/values are both immutable `String`s, the record has no setters, and the constructor freezes the input Map, this is a simple structure to publish a snapshot. When the passed-in `entries` variable is a mutable `HashMap`, the caller modifying that map after creating `Settings` does not alter the record's mappings either.

~~~java
var input = new java.util.HashMap<String, String>();
input.put("mode", "safe");
var settings = new Settings(input);

input.put("mode", "unsafe");
System.out.println(settings.entries().get("mode")); // safe
~~~

If the Map contains `MutableValue`, a record holding `Map.copyOf` is still **not deeply immutable**. Convert each value into an immutable DTO or appropriate defensive copy before building the Map. Returning `entries()` directly is suitable when the Map and nested objects genuinely cannot change; if values are mutable, callers can still mutate elements through the getter.

## 6. Map Identity: `==` Is Not the Right Criterion for `copyOf`

This is the easiest area to fall into misguided optimizations.

### 6.1. Content equality differs from identical identity

~~~java
var source = java.util.Map.of("a", 1);
var copy = java.util.Map.copyOf(source);

boolean sameMappings = source.equals(copy); // true
boolean sameReference = source == copy;     // May be true or false; do not rely on it
~~~

`Map.equals` compares mapping contents per the Map contract; `==` checks whether two references point to **the same object**. Normally, application problems need `sameMappings`, not `sameReference`.

If you need to check whether a system changed **data version**, use an explicit `version`, `generation`, or `timestamp` contract or an application-managed version token; do not use the identity of a factory-produced Map as a version number.

### 6.2. Why should you not use a factory Map as a monitor lock?

Maps returned from `Map.of`, `Map.ofEntries`, and `Map.copyOf` are described as value-based: programs should not assume stable identity of the returned objects.

Do not do:

~~~java
// Do NOT do this in concurrent code:
var state = java.util.Map.of("ready", true);
// synchronized (state) { ... } // avoid synchronizing on value-based Map identity
~~~

If a lock is needed, use a **dedicated monitor object owned by the application**:

~~~java
private final Object lock = new Object();

void doWork() {
    synchronized (lock) {
        // update protected mutable state
    }
}
~~~

This is an **illustrative snippet inside a class**, not a standalone program. The `final` keyword on a reference or the Map being unmodifiable does not make it a lock whose identity the API recommends using.

### 6.3. Do not use identity test observations for business decisions

A local experiment:

~~~java
var src = java.util.Map.of("a", 1);
var copy = java.util.Map.copyOf(src);
System.out.println(src == copy);
~~~

You might see `true` on a particular OpenJDK build. That is an **observation of the running implementation**, not standard stdout to use in cross-JDK tests or a reason to remove `copyOf` where a defensive snapshot contract is needed. Future code, another VM, or a custom Map could produce a different result while still complying with Java SE.

## 7. What Must a "Suitable" Source Satisfy?

For a copy operation to potentially optimize into reuse while staying API-compliant, consider at least the following characteristics:

1. The source genuinely cannot have its **structure and mappings** modified after returning the result, even via aliases/backing Maps.
2. The result must support unmodifiable behavior per Java SE.
3. All keys and values in the source must be **non-null**; the source itself must be non-null.
4. Generic type parameters and mappings must match the `Map.copyOf` signature; do not depend on raw-type tricks.
5. Do not add requirements absent from the API, such as "the result Map must preserve insertion order".
6. For **genuinely deep-stable data state**, keys/values must also be immutable or separately protected. This is not always a prerequisite for `Map.copyOf` to work, yet it is a prerequisite for many **shared-state** scenarios.

These are **factors for understanding the validity of an optimization**, not a checklist you can inspect in source code to conclude with certainty that the JVM will return the same object. The Java API provides no `isReusableMap` function or public criterion guaranteeing identity.

| Source | What can be inferred about the result? | Guaranteed to reuse the same reference? |
| --- | --- | --- |
| `Map.of("a", 1)` | Unmodifiable, no external mutable backing by design | **No**; optimization may occur |
| `Map.ofEntries(...)` | Unmodifiable, finalized mappings | **No** |
| `Map.copyOf(previous)` | Unmodifiable structural snapshot | **No** |
| `new HashMap<>(...)` | Mutable source; result must isolate structure from later edits | **No** |
| `new LinkedHashMap<>(...)` | Mutable source; source insertion order is not result order | **No** |
| `Collections.unmodifiableMap(backing)` | Wrapper unmodifiable **through wrapper**, backing can change | **No**; must not assume reuse |
| Custom immutable Map | Depends on the Map's contract and implementation | **No** |
| Map with mutable values | Result Map disallows editing mappings, yet value state can still change | **No** |

In production, base the decision to use `Map.copyOf` on **data boundary requirements**; let the JDK decide whether to reallocate/copy or not.

## 8. Unmodifiable Maps and Null/Duplicates/Order

### 8.1. Null keys or values are rejected

~~~java
var source = new java.util.HashMap<String, String>();
source.put("key", null);

// java.util.Map.copyOf(source); // throws NullPointerException at runtime
~~~

Same for a null key:

~~~java
var source = new java.util.HashMap<String, String>();
source.put(null, "value");

// java.util.Map.copyOf(source); // throws NullPointerException at runtime
~~~

`Map.copyOf(null)` also throws `NullPointerException`. Before publishing configuration from external data sources, validate/normalize nulls per business rules instead of expecting them to be preserved. `HashMap` can hold null, whereas unmodifiable factory Maps disallow it.

### 8.2. Duplicate keys are not a problem solved by `Map.copyOf`

~~~java
// mapFactory attempts to create two entries with the same key:
java.util.Map.of("a", 1, "a", 2); // throws IllegalArgumentException
~~~

A valid Map cannot contain **two mappings** with the same key under `equals`. Once a source `Map` exists, duplicate-key `put` calls normally replace the old value; `Map.copyOf` only copies the remaining mappings. It cannot know which original events were overwritten before the Map was formed.

If real-world data has multiple pairs with the same key and needs a first/last/reject-duplicates policy, handle it while constructing the Map or use `Collectors.toMap` with an explicit merge function. `Map.copyOf` is not a duplicate-key processor capable of recovering lost records.

### 8.3. Result Map iteration order is not guaranteed

~~~java
var linked = new java.util.LinkedHashMap<String, Integer>();
linked.put("first", 1);
linked.put("second", 2);
var immutable = java.util.Map.copyOf(linked);
~~~

Do not write tests demanding `immutable.keySet()` always iterates in `first, second` order. `LinkedHashMap` has insertion order, but `Map.copyOf` returns an unmodifiable Map type that makes no commitment to iteration order. If the application needs report output order, sort keys or use a separate structure:

~~~java
var sortedKeys = immutable.keySet().stream().sorted().toList(); // Java 16+
System.out.println(sortedKeys); // [first, second]
~~~

Or keep an ordered `List` alongside the Map, depending on the domain. Do not turn factory-produced Map ordering into an implicit contract for JSON/APIs or tests.

## 9. When Is Reusing the Source Truly Helpful?

### 9.1. Avoiding redundant copies when data is already finalized

Suppose a module has already normalized an immutable config:

~~~java
Map<String, String> canonical = Map.of(
    "region", "ap-southeast",
    "mode", "strict"
);
~~~

Another class wants to accept the config under a "structurally unmodifiable" contract:

~~~java
class ReaderConfig {
    private final Map<String, String> entries;

    ReaderConfig(Map<String, String> entries) {
        this.entries = Map.copyOf(entries);
    }

    Map<String, String> entries() { return entries; }
}
~~~

When the caller passes `canonical`, the implementation can avoid copying again because the source is already suitable. When the caller passes a mutable `HashMap`, the call **still protects** the result from source mapping changes. This is a major benefit of writing a **simple constructor with a uniform contract**, rather than writing multiple branches guessing concrete Map classes.

### 9.2. No need to manually optimize with `instanceof` on internal implementations

Avoid:

~~~java
// Avoid code depending on implementation details:
if (map.getClass().getName().contains("ImmutableCollections")) {
    // assuming identity will be kept, skipping the contract-enforcing step
}
~~~

Internal class names are unstable and are not a criterion for evaluating whether a source has mutable backing/other aliases. If your API requires an unmodifiable snapshot Map, write `Map.copyOf(map)`. The JVM/JDK is free to reuse when appropriate.

### 9.3. Do not infer absolute speed from the words "copyOf"

- For some sources, copying creates and finalizes new entries; cost depends on entry count or structural details.
- For suitable sources, the implementation can reuse, avoiding some allocation.
- In certain workloads, CPU/GC from repeatedly creating snapshots can be significant; benchmark on the **exact JDK version, data size, source type, and call frequency**.
- Do not promise that `Map.copyOf` is `O(1)` or "zero allocation" for every unmodifiable Map.
- Avoid using reflection to access and depend on internal `ImmutableCollections` classes. Choose contract-based design and measure performance with evidence.

### 9.4. If you do not need a snapshot, do not copy only to keep mutating

For example, while building a mutable index:

~~~java
var index = new java.util.HashMap<String, Integer>();
index.put("one", 1);
index.put("two", 2);

// Only freeze when ready to publish:
var snapshot = java.util.Map.copyOf(index);
~~~

Do not call `Map.copyOf(index)` after every single `put` if the goal is just finishing a builder on the same thread. When a system needs multiple snapshot versions for concurrent readers, weigh the tradeoff between copy cost and consistency requirements.

## 10. Verified Complete Java 17+ Example

Save the following program into **`MapCopyReuseDemo.java`**. The run does not depend on `Map.copyOf` preserving identity, nor does it print an entire HashMap in unguaranteed order. It only checks **mappings** by key, wrapper behavior, and value objects.

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class MapCopyReuseDemo {
    static final class MutableValue {
        private String label;
        MutableValue(String label) { this.label = label; }
        void rename(String next) { this.label = next; }
        String label() { return label; }
    }

    record Settings(Map<String, String> entries) {
        Settings { entries = Map.copyOf(entries); }
    }

    public static void main(String[] args) {
        Map<String, Integer> immutable = Map.of("a", 1, "b", 2);
        var maybeReused = Map.copyOf(immutable);
        System.out.println("same-content=" + maybeReused.equals(immutable));
        System.out.println("immutable-a=" + maybeReused.get("a"));

        var source = new LinkedHashMap<String, Integer>();
        source.put("count", 1);
        var snapshot = Map.copyOf(source);
        source.put("count", 2);
        source.put("new", 3);
        System.out.println("source-count=" + source.get("count"));
        System.out.println("snapshot-count=" + snapshot.get("count"));
        System.out.println("snapshot-has-new=" + snapshot.containsKey("new"));

        try {
            snapshot.put("blocked", 9);
        } catch (UnsupportedOperationException e) {
            System.out.println("snapshot-write=blocked");
        }

        var backing = new LinkedHashMap<String, String>();
        backing.put("key", "old");
        var view = Collections.unmodifiableMap(backing);
        var detached = Map.copyOf(view);
        backing.put("key", "new");
        System.out.println("live-view=" + view.get("key"));
        System.out.println("detached-copy=" + detached.get("key"));

        var value = new MutableValue("draft");
        var values = new HashMap<String, MutableValue>();
        values.put("v", value);
        var shallow = Map.copyOf(values);
        value.rename("changed");
        System.out.println("mutable-value=" + shallow.get("v").label());

        var mutableSettings = new LinkedHashMap<String, String>();
        mutableSettings.put("mode", "safe");
        var settings = new Settings(mutableSettings);
        mutableSettings.put("mode", "unsafe");
        System.out.println("settings-mode=" + settings.entries().get("mode"));

        var withNullValue = new HashMap<String, String>();
        withNullValue.put("key", null);
        try {
            Map.copyOf(withNullValue);
        } catch (NullPointerException e) {
            System.out.println("null-value=rejected");
        }

        var withNullKey = new HashMap<String, String>();
        withNullKey.put(null, "value");
        try {
            Map.copyOf(withNullKey);
        } catch (NullPointerException e) {
            System.out.println("null-key=rejected");
        }

        var repeated = Map.copyOf(snapshot);
        System.out.println("repeat-equal=" + repeated.equals(snapshot));

        var registry = new AtomicReference<Map<String, String>>(Map.of());
        var next = new HashMap<String, String>();
        next.put("flag", "on");
        registry.set(Map.copyOf(next));
        next.put("flag", "off");
        System.out.println("published-flag=" + registry.get().get("flag"));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac --release 17 MapCopyReuseDemo.java
java MapCopyReuseDemo
~~~

**Exact stdout** of the program:

~~~text
same-content=true
immutable-a=1
source-count=2
snapshot-count=1
snapshot-has-new=false
snapshot-write=blocked
live-view=new
detached-copy=old
mutable-value=changed
settings-mode=safe
null-value=rejected
null-key=rejected
repeat-equal=true
published-flag=on
~~~

### 10.1. Interpreting the output

1. `same-content=true`: the two Maps are equal in mappings; does not check `==`, since identity is not a contract.
2. `immutable-a=1`: reading the result from a valid `Map.of` source.
3. `source-count=2`, `snapshot-count=1`, and `snapshot-has-new=false`: `Map.copyOf` does not reflect mapping updates made **after** copying.
4. `snapshot-write=blocked`: cannot modify the result's structure via `put`.
5. `live-view=new` while `detached-copy=old`: the unmodifiable wrapper still reads the backing Map, whereas `Map.copyOf(view)` yields a result that does not reflect post-copy updates.
6. `mutable-value=changed`: the value object in the result was still mutated via an alias; no deep copy occurred.
7. `settings-mode=safe`: the record holds a Map snapshot of a mutable source containing String/String, isolating configuration mappings.
8. `null-value=rejected` and `null-key=rejected`: `Map.copyOf` rejects null keys/values.
9. `repeat-equal=true`: the two snapshots have identical mappings; do not infer identity or allocation count.
10. `published-flag=on`: the application publishes an immutable mapping via `AtomicReference`, and modifying the mutable source afterward does not affect the published snapshot. This is only a sequential logic example; evaluating real concurrency requires considering memory consistency contracts of atomic operations and immutability of keys/values.

## 11. Safe API Design When Receiving a Map from a Caller

### 11.1. Recommended pattern for small configuration data

~~~java
public final class FeatureFlags {
    private final Map<String, Boolean> flags;

    public FeatureFlags(Map<String, Boolean> input) {
        this.flags = Map.copyOf(input);
    }

    public boolean enabled(String name) {
        return Boolean.TRUE.equals(flags.get(name));
    }

    public Map<String, Boolean> all() {
        return flags;
    }
}
~~~

This is an **illustrative snippet for a class file with `import java.util.Map`**, not a standalone runnable program. Because `String` and `Boolean` are immutable, storing `Map.copyOf(input)` protects mappings from caller alias mutation. The `all()` getter returns an unmodifiable Map, so callers cannot replace mappings through the getter.

The `enabled` policy above treats a nonexistent key as `false`. If business logic distinguishes "unconfigured" from `false`, publish an explicit rule (potentially returning `Optional<Boolean>` or another method).

### 11.2. Pattern for DTOs with mutable elements

If values are mutable objects:

~~~java
record RequestLimit(int perMinute) {}

static Map<String, RequestLimit> snapshotLimits(
        Map<String, MutableLimit> incoming) {
    var converted = new java.util.HashMap<String, RequestLimit>();

    incoming.forEach((key, value) -> {
        converted.put(key, new RequestLimit(value.perMinute()));
    });

    return Map.copyOf(converted);
}
~~~

This is an **illustrative snippet requiring a `MutableLimit` class with a `perMinute()` method**, not a standalone program. The important idea is converting each value object into an immutable value object **before** finalizing the Map. Do not assume `Map.copyOf(incoming)` already creates a deep copy.

### 11.3. Only enforce at boundaries, avoid pointless `copyOf` loops

If a service always returns `Map.copyOf` with immutable keys/values, many callers can accept the result without manually cloning. Still, another module may call `Map.copyOf` again to enforce its own contract; the JDK is entitled to optimize via reuse. When profiling shows significant cost from building snapshots, optimize data design/cadence first rather than replacing `copyOf` with a fragile `instanceof` branch.

## 12. Sharing Maps Across Threads: Reuse Does Not Mean Safe Publication

There are three separate concerns:

1. **Can a mutable source change mappings after copying?** `Map.copyOf` protects the result mappings once the operation completes properly.
2. **Are keys/values mutable?** `Map.copyOf` does not freeze element objects.
3. **Do other threads receive/observe the snapshot properly?** You need a `happens-before` relationship or a sharing mechanism with memory-consistency guarantees when publishing/updating the reference.

### 12.1. Snapshot + `AtomicReference` example

~~~java
final class Registry {
    private final java.util.concurrent.atomic.AtomicReference<
            java.util.Map<String, String>> current =
            new java.util.concurrent.atomic.AtomicReference<>(java.util.Map.of());

    void replace(java.util.Map<String, String> next) {
        current.set(java.util.Map.copyOf(next));
    }

    java.util.Map<String, String> snapshot() {
        return current.get();
    }
}
~~~

This is an illustrative snippet placed inside a compilable class when imports/types are complete, not a standalone `main` program. `AtomicReference.set/get` carry memory guarantees equivalent to appropriate volatile operations; building the Map and calling `set` is a way to publish a snapshot to other threads.

Readers should call `snapshot()` once and use that same instance within a single operation when per-version consistency is needed. If a writer can swap the snapshot between two reads, a reader calling `snapshot()` twice may observe two different versions. Do not rely on Map instance identity to identify versions; use a separate version token when needed.

### 12.2. Copying a concurrently modified source does not automatically give an atomic snapshot

~~~java
// Thread A: source.put(...)
// Thread B: Map.copyOf(source)
~~~

If the source is a mutable `HashMap`/`LinkedHashMap` and threads mutate/iterate without synchronization, `Map.copyOf` does not lock the source. There is a risk of data races, iteration failures, or inconsistent data. With `ConcurrentHashMap`, concurrent operations are supported per its own contract, yet iterators may be weakly consistent; copying is not automatically an atomic point-in-time global snapshot.

If a consistent snapshot is needed, protect updates and copying with the same lock or design versioned immutable state for publication:

~~~java
final class SafeConfigSource {
    private final Object lock = new Object();
    private final java.util.Map<String, String> mutable =
            new java.util.HashMap<>();

    void put(String key, String value) {
        synchronized (lock) {
            mutable.put(key, value);
        }
    }

    java.util.Map<String, String> snapshot() {
        synchronized (lock) {
            return java.util.Map.copyOf(mutable);
        }
    }
}
~~~

All operations must obey the same locking protocol; do not expose `mutable` outside for callers to edit directly. With multiple writers doing read-modify-write, a single `AtomicReference.set` does not prevent lost updates; in that case use CAS/`updateAndGet` or a lock as required.

### 12.3. An unmodifiable Map itself does not automatically make value objects thread-safe

~~~java
var flags = java.util.Map.copyOf(mutableValues);
~~~

If `mutableValues` contains internally mutable objects (such as `StringBuilder` or entities with setters), multiple threads concurrently reading/mutating those objects can race even though the Map disallows adding/removing keys. For safe sharing, choose immutable keys/values and publish properly. `final` on a Map reference field also does not replace synchronization for mutable elements.

## 13. Testing the Contract Rather Than Testing an Optimization

### 13.1. Assertions you should have

~~~java
var source = new java.util.HashMap<String, Integer>();
source.put("a", 1);

var snapshot = java.util.Map.copyOf(source);

assert snapshot.get("a") == 1;
source.put("a", 2);
assert snapshot.get("a") == 1;
assert snapshot.size() == 1;
~~~

Note on Java's `assert`: assertions may be disabled by default at runtime; if using a test framework like JUnit, use the framework's assertions. The snippet above only illustrates **valid conditions to verify**, not a standalone runnable test.

You should add tests for exceptions when the source has nulls, tests that mutator methods are rejected, and tests for immutable DTO values after the caller mutates the source. In cross-JDK tests, do not depend on Map iteration order.

### 13.2. Assertions you should NOT have

~~~java
var base = java.util.Map.of("a", 1);
var copied = java.util.Map.copyOf(base);

// Not part of the Java SE contract:
assert copied == base;
assert copied != base;
// Do not assume class name:
assert copied.getClass().getName().contains("ImmutableCollections");
~~~

Those test implementation details. Neither `assertSame` nor `assertNotSame` reflects the learning/correctness value of `Map.copyOf` in this case. Even if an OpenJDK build today returns the same instance, another JDK/VM can still satisfy the contract without doing so.

### 13.3. Observing identity only for investigation, not for driving behavior

If you are studying performance, you can print `base == Map.copyOf(base)` to observe the optimization in a specific environment, yet **never use that output as a correctness criterion**. To evaluate true cost, measure your workload and JVM with proper profiling/benchmarking tools. Avoid comparing allocations with a few isolated `System.nanoTime` calls because JIT, escape analysis, warmup, and GC can skew results.

## 14. Misconceptions to Fix in Code Reviews

| Incorrect claim | Accurate understanding |
| --- | --- |
| "`Map.copyOf` always creates a new HashMap" | It returns an unmodifiable Map; the implementation may reuse a suitable Map |
| "If the source is unmodifiable, `copyOf` definitely returns the exact same instance" | The Implementation Note does not guarantee identity; do not use `==` as a contract |
| "`Collections.unmodifiableMap` is always an independent copy" | It is a view; the backing Map may still change through aliases |
| "`Map.copyOf` will reuse an unmodifiable view as-is" | Must not be inferred; the result must still protect mappings from post-copy source edits |
| "`Map.copyOf` deep-copies both keys and values" | No; key/value objects keep the same references |
| "A new Map with different identity guarantees the data is deeply immutable" | Different Map identity does not turn mutable values into immutable ones |
| "`Map.copyOf` allows null like HashMap" | No; null source/keys/values are rejected |
| "`Map.copyOf` preserves LinkedHashMap insertion order" | Iteration order of unmodifiable Maps is not guaranteed |
| "`Map.copyOf` resolves duplicate keys in raw events" | The source Map already has unique keys; merge during Map construction |
| "Reusing an unchanging Map makes everything thread-safe" | Safe publication and inner mutable objects still must be handled |
| "`copyOf` has fixed performance complexity for all sources" | No general guarantee; measure in practice when needed |
| "You can synchronize using `synchronized(mapCopy)`" | Factory Maps are value-based; avoid using identity as a monitor |
| "Changing the source Map yet keeping the same object after copying must be avoided" | Valid reuse can happen; callers should rely on mappings and contract |
| "Test on one JVM version and write cross-platform identity tests" | Implementation observations are not Java SE guarantees |

## 15. Self-Check Exercises with Answers

**Exercise 1.** Given `var a = Map.of("x", 1); var b = Map.copyOf(a);`, what is guaranteed?

**Answer:** `a.equals(b)` is `true`, and `b` is unmodifiable. **Neither** `a == b` nor `a != b` is guaranteed.

**Exercise 2.** Why can the JVM avoid copying when `source` is an already finalized factory-produced Map?

**Answer:** Because that Map already disallows modifying mappings, so returning a suitable reference can still satisfy the contract of not reflecting source structural changes. The API does not mandate a fresh allocation.

**Exercise 3.** Must `Map.copyOf(new HashMap<>(Map.of("a",1)))` allow `put`?

**Answer:** No. Even though the source is mutable, the result of `Map.copyOf` is an unmodifiable Map, so `put` is rejected.

**Exercise 4.** A mutable source has `"a"→1`, a snapshot is created, then the source executes `put("a",2)`. What value does the snapshot have?

**Answer:** Still `1`, provided the source copy operation completed properly before modification; `Map.copyOf` is not a live view.

**Exercise 5.** Is `Collections.unmodifiableMap(backing)` always safe to store as a configuration snapshot?

**Answer:** No, because the wrapper generally reflects updates to `backing` from code holding an alias. When a mapping-independent snapshot is needed, use `Map.copyOf` over a consistently read source.

**Exercise 6.** Why must you not conclude `Map.copyOf(view) == view` when `view` is an unmodifiable wrapper?

**Answer:** That is not an identity contract, and the wrapper's backing map can still be modified via an alias; `Map.copyOf` must uphold the requirement not to reflect post-copy source mapping edits.

**Exercise 7.** Does `Map.copyOf` create a separate copy of a `MutableValue` object?

**Answer:** No. Value objects keep the same references; mutating fields through an alias can show up when reading from the result Map.

**Exercise 8.** If a key contains a field used in `hashCode` and that field is mutated after placing it into the Map, what is the danger?

**Answer:** The Map may no longer look up the key consistently because hash/equality changed while the entry was stored under the old state. Use immutable keys.

**Exercise 9.** Does `Map.copyOf` preserve the iteration order of a source `LinkedHashMap`?

**Answer:** Not guaranteed. If order matters, keep a separate ordered list or sort keys/entries when outputting.

**Exercise 10.** Must `Map.copyOf(Map.of())` allocate a new Map?

**Answer:** No. The empty form may reuse an unmodifiable instance; identity is still not an API contract.

**Exercise 11.** When should you use `new HashMap<>(source)` instead of `Map.copyOf(source)`?

**Answer:** When you need a **mutable Map** to continue adding/removing mappings. `Map.copyOf` fits when you need to publish or store a structurally unmodifiable Map.

**Exercise 12.** Can multiple threads synchronize on a Map returned by `Map.of`/`Map.copyOf`?

**Answer:** Do not do so, because factory-produced objects are described as value-based and lack an identity contract suitable for acting as a monitor. Use an application-owned lock object or synchronization primitives.

**Exercise 13.** Can `Map.copyOf` succeed when the source contains null keys/values?

**Answer:** No, it throws `NullPointerException`. Validate/normalize nulls before building the snapshot.

**Exercise 14.** A `HashMap` source is modified by a writer while another thread calls `Map.copyOf`. Is the copy an atomic snapshot?

**Answer:** No guarantee. Mutations and copying must be synchronized, or use a versioned snapshot architecture.

**Exercise 15.** Why is testing `assertSame(base, Map.copyOf(base))` unsuitable for a cross-platform Java library?

**Answer:** Because reference reuse is an optimization subject to change; the correctness of `Map.copyOf` does not depend on identity. Test content, unmodifiability, null handling, and isolation from post-copy source edits.

**Exercise 16.** If a record holds a `Map<String,String>` defensively copied via `Map.copyOf`, does it automatically have safe publication across all threads?

**Answer:** Data immutability and reference publication are two separate concerns. The record has state suitable for sharing, yet replacing/transferring state across threads must obey Java Memory Model synchronization/handoff mechanisms where needed.

## 16. Checklist for Modern Java Applications

When using `Map.copyOf`, consider:

1. Do I want an **unmodifiable mapping** or a **mutable copy** for further editing?
2. Is the source a factory immutable Map, a mutable Map, or an **unmodifiable view** with mutable backing?
3. Am I relying on `==`, class names, or an unspecified iteration order?
4. Could keys/values be null? Are source validation rules clear?
5. Do keys/values have nested mutable objects? Are deep copies / immutable DTOs needed?
6. Are source mappings read **consistently** or being changed by another writer?
7. Is the result published to other threads via a mechanism with clear `happens-before`?
8. Do Map size / snapshot frequency warrant profiling? Am I copying in a hot loop?
9. Do tests assert **API behavior** rather than internal optimizations?
10. Does the public API contract clearly document unmodifiable snapshots, nulls, ordering, and thread safety?

## 17. Current Official References

- [Java SE 17 – `Map.copyOf(Map)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): Java 10 signature, unmodifiable contract, null rejection, isolation from source edits, and Implementation Note on avoiding creating a new copy.
- [Java SE 25 – `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): characteristics of unmodifiable Maps, value-based identity, iteration order, and current factories.
- [Oracle Java 25 – Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): distinguishing unmodifiable copies from views and why an already unmodifiable source may be reused.
- [Java SE 17 – `Collections.unmodifiableMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)): read-only view wrapper with a backing Map.
- [Java SE 17 – `HashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashMap.html): mutable Map and null support differing from factory Maps.
- [Java SE 17 – `AtomicReference`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): how to publish/swap references with memory semantics.
- [Java Language Specification – Threads and Locks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html): Java Memory Model, happens-before, and final-field semantics.
- [OpenJDK – JEP 269](https://openjdk.org/jeps/269): convenience factory methods in Java 9; foundation for modern unmodifiable collections.
- [OpenJDK – JEP 286](https://openjdk.org/jeps/286): `var` in Java 10, used in examples to avoid local type repetition.

**Conclusion:** `Map.copyOf` can save allocations by **reusing a suitable source Map**, yet that is an **implementation optimization privilege**, not an identity guarantee. For callers, what matters long-term is that the resulting Map **cannot have its mappings modified**, **does not reflect mapping updates to the source after copying**, and contains no null keys/values. When genuinely immutable and safely shared data is required, also manage mutable keys/values, consistency while reading the source, and safe publication across threads.
