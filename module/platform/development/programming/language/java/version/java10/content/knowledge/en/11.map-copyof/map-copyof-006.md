# Risk When a Key Mutates State Used in `equals()` and `hashCode()` — `Map.copyOf` (Java 10+)

## 1. Objective and Core Issue

`Map.copyOf(Map<? extends K, ? extends V>)` appeared in **Java 10** and is still used in modern Java to create an **unmodifiable map** from an input map. On the resulting map, you cannot use `put`, `remove`, `clear`, `replace`, or `compute` to edit the key–value mappings.

However, **an unmodifiable map does not mean every key and value object inside is immutable**. `Map.copyOf` does not automatically deep-copy each key/value. If a **key** is a mutable object and those mutable properties participate in `equals()` or `hashCode()`, mutating them **after putting the key into the map** can make lookup behavior inconsistent.

This is a very easy risk to overlook:

```java
var mutableKey = new MutableKey("DRAFT");
var source = new java.util.HashMap<MutableKey, String>();
source.put(mutableKey, "item-1");

var snapshot = java.util.Map.copyOf(source);

// Elsewhere, code still holds the mutableKey reference:
mutableKey.code = "DONE";
```

The two lines using `MutableKey` are only illustrative; the full class is in section 10. Assigning `mutableKey.code = "DONE"` **does not call a mutator on the map**, so the unmodifiable constraint of `Map.copyOf` does not block that operation. Yet if `MutableKey`'s `equals()/hashCode()` relies on `code`, the logical identity of the key has changed while the key is still inside the map.

This lesson focuses on:

1. The key's `equals()`/`hashCode()` contract and why state used in both methods must be stable.
2. What `Map.copyOf` "freezes", and what it **does not** freeze.
3. Symptoms of `get`/`containsKey` behaving against expectations, keys potentially becoming equivalent, and `Map.equals()/hashCode()` changing.
4. How to design immutable keys and copy data into immutable keys **before** calling `Map.copyOf`.
5. Pitfalls with `record`s containing mutable collections, maps with mutable values, views, and snapshots.

## 2. What does `Map.copyOf` actually guarantee?

```java
import java.util.HashMap;
import java.util.Map;

var source = new HashMap<String, Integer>();
source.put("A", 10);

var readOnly = Map.copyOf(source);
source.put("B", 20);

System.out.println(readOnly.size()); // 1
System.out.println(readOnly.get("A")); // 10
// readOnly.put("C", 30); // UnsupportedOperationException
```

This is a snippet illustrating statements inside a method, not a standalone Java file.

Key contract points:

- The result is **unmodifiable**: adding, removing, and updating mappings through the returned map are unsupported, even when holding a `Map<K,V>` reference.
- Changes to the **source map structure** after creating the copy are not reflected in a snapshot created from a valid mutable source.
- `Map.copyOf` does not accept `null` keys or values; a `null` source is also invalid.
- There is no guaranteed fixed iteration order for the result; do not use iteration order to prove anything about keys.
- If the source is already a suitable unmodifiable map, the JDK may reuse the instance; do not rely on `source == copy` or implementation class names.
- **Key and value objects remain the referenced objects**, not turned immutable just because the map disallows `put`.

Thus, `Map.copyOf` protects the **mapping set at the structural level**, without creating a "deep freeze" over the entire object graph.

## 3. The `equals()`/`hashCode()` Contract of Keys

For two keys `a` and `b`, Java's foundational rules are:

1. `equals()` must satisfy reflexivity, symmetry, transitivity, and consistency as long as the information used in comparisons has not changed.
2. If `a.equals(b) == true`, then `a.hashCode() == b.hashCode()` is mandatory.
3. Two keys with the same `hashCode()` **do not necessarily** have to be `equals()`; hash collisions are legal.
4. If state used in `equals()` changes, comparison results can change. If state used in `hashCode()` changes, the hash code can change. Java itself does not forbid a mutable object from having such logic, but **using it as a key while its state is still mutating is unsafe**.
5. The `Map` contract warns that **the behavior of a map is not specified** if a key is mutated in a way that affects `equals()` comparisons while the key is in the map.

Example of an unsafe key class:

```java
import java.util.Objects;

final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = Objects.requireNonNull(code);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey
                && code.equals(((MutableKey) other).code);
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}
```

This is a complete class that can be placed in a Java file with suitable context; it **deliberately** uses a mutable field in both `equals()` and `hashCode()` to illustrate the risk.

If you create `new MutableKey("DRAFT")` and then change `code` to `"DONE"`, it will **no longer equal** a new key with code `"DRAFT"`, and instead equal a new key with code `"DONE"`. The hash code changes accordingly. This is especially dangerous when the object sits inside a hash-based map.

## 4. Why can a key changing `hashCode()` break lookups?

Hash-based structures typically use `hashCode()` and `equals()` to locate or match keys. In `HashMap`, the key's hash code is used to determine where to store the entry upon insertion. If the key later changes fields affecting its hash, subsequent `get`/`containsKey` calls may search using a hash code **different from the hash code at insertion time**.

For `Map.copyOf`, the Javadoc also states clearly: if the keys/values contained inside are mutable and get mutated, the map may **behave inconsistently** or its contents may appear to change.

```java
var key = new MutableKey("DRAFT");
var source = new java.util.HashMap<MutableKey, String>();
source.put(key, "task");
source.put(new MutableKey("OTHER"), "other");

var snapshot = java.util.Map.copyOf(source);
System.out.println(snapshot.get(new MutableKey("DRAFT"))); // task

key.code = "DONE"; // Mutates state participating in equals() and hashCode().

// Do NOT rely on the results of the following lookups:
// snapshot.get(new MutableKey("DRAFT"))
// snapshot.get(new MutableKey("DONE"))
// snapshot.containsKey(new MutableKey("DONE"))
```

**Point requiring utmost precision:** Do not claim `Map.copyOf` **always** returns `null` when looking up by the old key or new key after mutation. The outcome when violating key stability **has no stable contract**; it can vary by implementation, entry count, and JDK version. The takeaway is not "which specific `get` call returns null", but **never mutate state affecting `equals()` while the object is serving as a key**.

Beyond losing lookup capability, you may encounter:

- `containsKey` returning results counterintuitive to iterating `keySet()`.
- Two previously distinct keys becoming `equals() == true` after mutation, making "unique keys" logic confusing.
- `Map.equals(otherMap)` or `Map.hashCode()` changing because key/value state changed, even though nobody called `put` or `remove` on the snapshot.
- A map used as a key in another map, or inside a cache/comparison system, causing cascading issues if its hash code changes.

Do not use these unspecified symptoms as a "feature" to update keys; they are design bugs.

## 5. Distinguishing Reassigning a Reference Variable from Mutating Key State

```java
var key = new MutableKey("A");
var map = java.util.Map.copyOf(
        java.util.Map.of(key, "value"));

key = new MutableKey("B"); // Only reassigns local variable to a DIFFERENT object.
```

In the snippet above, **reassigning the `key` variable** does not change the state of the `MutableKey("A")` object held by the map. If no other mutable references to that object remain and no mutation occurs, variable reassignment alone causes no hash risk.

Conversely:

```java
var key = new MutableKey("A");
var map = java.util.Map.copyOf(
        java.util.Map.of(key, "value"));

key.code = "B"; // Mutates DIRECTLY the object currently referenced by the map.
```

This is the actual problem. Even if `key` is `final`, the `code` field can still change:

```java
final var key = new MutableKey("A");
// key = new MutableKey("B"); // Error: final variable cannot be reassigned.
key.code = "B";              // Field of mutable object can still be modified.
```

**`final` on a variable does not create deep immutability for the object.** Likewise, `Map.copyOf` does not automatically mark a key's fields as `final`.

## 6. Why can even a read-only map be affected?

There are three distinct layers:

| Layer | Does `Map.copyOf` protect it? | Key point to remember |
| --- | --- | --- |
| Adding/removing/updating key–value pairs via Map API | Yes, mutators throw `UnsupportedOperationException` | `put`, `remove`, `replace` cannot be used |
| Mutable source map structure modified after copying | Yes, copy does not track source structural edits | This is a snapshot, not a live view |
| Internal state of referenced mutable keys/values | **No** | Can affect lookup, `equals`, `hashCode`, and visible data |

A `MutableKey` object used in both the source map and the result map is still **one object referenced in multiple places**. Mutating it through any reference can affect both maps, depending on how each map uses `equals`/hashing.

For the same reason, copying the map a second time **is not a deep-copy fix**:

```java
var snapshot1 = java.util.Map.copyOf(source);
var snapshot2 = java.util.Map.copyOf(snapshot1);
```

If it contains the same mutable key inside, creating `snapshot2` does not make the key immutable; the implementation may even return the same map instance when the input map is already suitably unmodifiable.

## 7. Safe Key Design: Making Identity-Defining State Immutable

### 7.1. Use keys with immutable data

If a key only needs an identifier, use `String` or a type with immutable components:

```java
var source = new java.util.HashMap<String, String>();
source.put("ORDER-001", "pending");

var snapshot = java.util.Map.copyOf(source);
System.out.println(snapshot.get("ORDER-001")); // pending
```

`String` is immutable, so content used for `equals()/hashCode()` cannot change after the key is inserted.

In Java 17+, `record` is a concise way to define keys carrying unchanging data:

```java
record OrderId(String value) {
    OrderId {
        java.util.Objects.requireNonNull(value);
    }
}

var source = new java.util.HashMap<OrderId, String>();
source.put(new OrderId("ORDER-001"), "pending");
var snapshot = java.util.Map.copyOf(source);

System.out.println(snapshot.get(new OrderId("ORDER-001"))); // pending
```

A `record` automatically provides `equals()/hashCode()` from its components, and the `String` component does not change. **`record` is a standard feature since Java 16**, not original Java 10 syntax; use Java 17+ for this example.

If a project is pinned to Java 10, you can use a `final class` with `private final String id` and `equals()/hashCode()` methods based on immutable fields. Safety comes from key design, **not** from whether `record` is used.

### 7.2. Do not use a mutable domain object as a key just for convenience

For instance, an `Order` object can change status from `DRAFT` to `DONE`. If `equals()/hashCode()` is computed from `status`, putting the entire `Order` as a key is risky. Extract a stable identity, such as `OrderId`:

```java
Map<OrderId, OrderSummary> snapshots = /* pre-built dataset */;
```

This line illustrates the data signature; `OrderId` and `OrderSummary` are hypothetical business types, not Java SE classes or standalone code. The idea is that the key holds only fields representing **stable identity**, while frequently changing states belong in the value.

Alternatively, if a mutable object has `equals()/hashCode()` based solely on an **immutable ID**, changing unrelated fields will not alter key identity. Still, for long-term API design, immutable key value objects are usually easier to test and maintain.

### 7.3. Defensive copy of **keys** before `Map.copyOf`

Writing `Map.copyOf(source)` and expecting keys to be deep-copied is not enough. If the source has mutable keys and you want a safe snapshot, **construct new immutable keys** first:

```java
record StableId(String code) { }

var stableWorking = new java.util.HashMap<StableId, String>();

for (var entry : source.entrySet()) {
    var stableKey = new StableId(entry.getKey().code);

    if (stableWorking.putIfAbsent(stableKey, entry.getValue()) != null) {
        throw new IllegalArgumentException("Duplicate logical key");
    }
}

var safeSnapshot = java.util.Map.copyOf(stableWorking);
```

This snippet must be placed in context with `source` as the map containing `MutableKey` from the earlier example and no `null` values. It uses Java 17+ because of `record`. Ensure no other process mutates keys or the source during conversion; reading keys to create the snapshot should happen within appropriate synchronization/ownership.

If multiple mutable keys share the same code after converting to `StableId`, the snippet above intentionally detects identity collisions. Do not silently overwrite one value with another if business rules require unique keys.

## 8. Watch Out: `record` Does Not Automatically Guarantee Deep Immutability

A `record` with a mutable collection component can still suffer the **exact same risk as a mutable key**, because `equals()/hashCode()` is generated from its components:

```java
record GroupKey(java.util.List<String> tags) { }

var tags = new java.util.ArrayList<>(
        java.util.List.of("team-A"));

var key = new GroupKey(tags);
int beforeHash = key.hashCode();

tags.add("team-B"); // Mutates the List sitting inside the record.
System.out.println(beforeHash != key.hashCode()); // true for this data
```

The record structure is `final` at the level of the list reference, yet **the list's contents remain mutable**. If `GroupKey` is inside a map, modifying the list can cause the key's `equals()/hashCode()` to change.

A better design:

```java
record GroupKey(java.util.List<String> tags) {
    GroupKey {
        tags = java.util.List.copyOf(tags);
    }
}
```

Here the compact constructor copies the input list into an unmodifiable list. If the list's **elements** are also immutable (such as `String`), `GroupKey` has a more stable identity. If the list holds mutable element objects used in `equals()/hashCode()`, you must still defend **at the element level**, because `List.copyOf` is only a shallow copy.

This reinforces the principle: **immutability must be ensured for all state participating in key identity**, not merely at the outer shell.

## 9. Mutable Values Are Another Risk to Know

`Map.copyOf` does not deep-copy **values**.

```java
final class MutableValue {
    String status;

    MutableValue(String status) {
        this.status = status;
    }
}

var value = new MutableValue("pending");
var snapshot = java.util.Map.copyOf(
        java.util.Map.of("ORDER-001", value));

value.status = "done";
System.out.println(snapshot.get("ORDER-001").status); // done
```

This is a class and illustrative code that must be arranged in a valid Java context. It proves that **value object state can still change**, even without `snapshot.put(...)`.

If a value has `equals()/hashCode()` based on mutable state, `Map.equals()/hashCode()` can also change along with that value. However, for "key not found" bugs, inspect the **key** first.

Solutions depending on business needs:

- Use immutable values when a snapshot stable end-to-end is required.
- Create defensive copies for values if callers must be isolated from the source object.
- If intentionally passing mutable objects, clearly document the limit of an "unmodifiable map": only the mapping structure is protected, not all element state.

## 10. Complete Java 17+ Example: Mutable Key, Stable Key, Shallow Value, and Record

Create **`MapCopyOfMutableKeyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class MapCopyOfMutableKeyDemo {
    static final class MutableKey {
        String code;

        MutableKey(String code) {
            this.code = Objects.requireNonNull(code);
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof MutableKey key && code.equals(key.code);
        }

        @Override
        public int hashCode() {
            return code.hashCode();
        }
    }

    record StableKey(String code) {
        StableKey {
            Objects.requireNonNull(code);
        }
    }

    record ShallowKey(List<String> tags) { }

    static final class MutableValue {
        String status;

        MutableValue(String status) {
            this.status = status;
        }
    }

    public static void main(String[] args) {
        var mutableKey = new MutableKey("DRAFT");
        var source = new HashMap<MutableKey, String>();
        source.put(mutableKey, "item-1");
        source.put(new MutableKey("OTHER"), "item-2");

        var snapshot = Map.copyOf(source);
        System.out.println("snapshot size=" + snapshot.size());
        System.out.println("before equals=" + mutableKey.equals(new MutableKey("DRAFT")));
        System.out.println("before lookup=" + snapshot.get(new MutableKey("DRAFT")));

        int originalHash = mutableKey.hashCode();
        mutableKey.code = "DONE";
        System.out.println("hash changed=" + (originalHash != mutableKey.hashCode()));
        System.out.println("old identity equals=" + mutableKey.equals(new MutableKey("DRAFT")));
        System.out.println("new identity equals=" + mutableKey.equals(new MutableKey("DONE")));
        System.out.println("same object stored=" + snapshot.keySet().stream().anyMatch(k -> k == mutableKey));

        try {
            snapshot.put(new MutableKey("NEW"), "item-3");
        } catch (UnsupportedOperationException ex) {
            System.out.println("put blocked=UnsupportedOperationException");
        }

        var sourceWithStableKeys = new HashMap<StableKey, String>();
        sourceWithStableKeys.put(new StableKey("DRAFT"), "item-1");
        var stableSnapshot = Map.copyOf(sourceWithStableKeys);
        sourceWithStableKeys.put(new StableKey("NEW"), "item-2");
        System.out.println("stable lookup=" + stableSnapshot.get(new StableKey("DRAFT")));
        System.out.println("stable size=" + stableSnapshot.size());

        var mutableValue = new MutableValue("pending");
        var valuesSnapshot = Map.copyOf(Map.of(new StableKey("ORDER"), mutableValue));
        mutableValue.status = "done";
        System.out.println("value status=" + valuesSnapshot.get(new StableKey("ORDER")).status);

        var mutableList = new ArrayList<>(List.of("a"));
        var shallowRecord = new ShallowKey(mutableList);
        int beforeRecordHash = shallowRecord.hashCode();
        mutableList.add("b");
        System.out.println("record hash changed=" + (beforeRecordHash != shallowRecord.hashCode()));

        try {
            Map.copyOf(Map.of("x", "ok", "y", "good"));
            System.out.println("null-free copy=ok");
        } catch (RuntimeException ex) {
            System.out.println("unexpected error");
        }
    }
}
```

Compile at Java 17 language level (due to `record` and pattern matching for `instanceof`):

```bash
javac --release 17 MapCopyOfMutableKeyDemo.java
java MapCopyOfMutableKeyDemo
```

**Verified** stdout output:

```text
snapshot size=2
before equals=true
before lookup=item-1
hash changed=true
old identity equals=false
new identity equals=true
same object stored=true
put blocked=UnsupportedOperationException
stable lookup=item-1
stable size=1
value status=done
record hash changed=true
null-free copy=ok
```

Explanation by group:

1. `snapshot size=2` and `before lookup=item-1` show creating the snapshot with the key in its initial state works as expected.
2. After `mutableKey.code = "DONE"`, both `equals()` and `hashCode()` of the key changed. `snapshot` still holds the **same key object**: `same object stored=true`. **The program intentionally does not assert the output of `get` after mutation**, because key state violated the key-stability condition and lookup behavior is unspecified.
3. `snapshot.put(...)` is blocked with `UnsupportedOperationException`, yet that does not prevent modifying `mutableKey.code` from outside the map.
4. `StableKey` uses a `record` with an immutable `String` component; changing `sourceWithStableKeys` after copying does not change the structural snapshot. A new key with the same code looks up the old value.
5. `MutableValue` changes status from `pending` to `done` and that remains visible through the snapshot.
6. `ShallowKey` is a record containing a mutable `ArrayList`; modifying the list changes the record's hash code.
7. The last line simply confirms a `null`-free map copies successfully.

The example requires no libraries outside Java SE. The unmodifiable behavior of `Map.copyOf` has existed since Java 10; the additional Java 17 syntax in the program remains valid on modern JDKs.

## 11. `Map.copyOf` and `Collections.unmodifiableMap`: Both Read-Only, Different Sources

Comparison:

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 1);

var snapshot = java.util.Map.copyOf(source);
var view = java.util.Collections.unmodifiableMap(source);

source.put("B", 2);

System.out.println(snapshot.size()); // 1
System.out.println(view.size());     // 2
```

- `snapshot` is an unmodifiable result **decoupled from source structural changes**.
- `view` is an unmodifiable wrapper **reflecting modifications made through the source reference**.
- **Neither deep-copies keys or values**, and neither allows mutators through the result variable.
- If a key itself is mutable, the problem of the key mutating state affecting `equals()/hashCode()` still must be solved independently. Switching from `Map.copyOf` to `Collections.unmodifiableMap` **is not a solution**.

`Map.of(...)` also creates an unmodifiable map, yet does not protect mutable state of keys/values inside.

## 12. Common Scenarios and Pitfalls

### 12.1. Putting an entire mutable entity as a key

A `Customer` or `Order` has mutable status fields. If `equals()/hashCode()` relies on that state, do not use the whole object as a key in a cache or map snapshot. Use an immutable ID or a dedicated value object.

### 12.2. Assuming `Map.copyOf` copies the key objects as well

False. It creates a structurally unmodifiable map, which **does not** mean deep-cloning keys/values. Mutating the key through the original reference still mutates the key object's state.

### 12.3. Thinking `final` or `record` is always enough

`final var key` only forbids reassigning the variable. A `record` with mutable reference fields does not automatically deep-copy. Immutability is required for the fields used to establish identity.

### 12.4. Mutating a key first and then "just calling `get` with the new key"

Unsafe. Once a key has changed data participating in `equals()/hashCode()` while inside a map, **no contract guarantees** `get(newKey)` or `remove(newKey)` will fix things. Do not use post-mutation lookups as a key-migration strategy.

The right approach is **never to mutate a key while it is in a map**. If identity must change, design the operation in the data-management layer: create **a new immutable key** and produce a new versioned map or edit a mutable map under controlled scope, removing the old key **before** changing any necessary state; then publish a new `Map.copyOf`.

### 12.5. Making a key from a list and assuming `record` makes it immutable

If a mutable list participates in the record's comparison or hash code, a caller mutating the list alters the key. Copying with `List.copyOf` right in the key's constructor and storing only immutable elements is a good direction.

### 12.6. Wanting a map snapshot to keep value state stable too, yet only calling `copyOf`

Insufficient. If you need a data snapshot at all levels, you must defensively copy values and appropriate nested objects as well; stable keys only solve lookup.

### 12.7. Using an already corrupted map as a rebuild source without checking

If a key was already mutated while sitting in a `HashMap`, the source structure itself may already be inconsistent. Do not assume calling `Map.copyOf(source)` automatically fixes every bug. It is better to rebuild from a data source with clear identity and check for key collisions.

### 12.8. Relying on iteration order or implementation class

`Map.copyOf` has no fixed iteration-order contract. Multi-key examples use `size()`, `get()`, or property checks instead of printing the entire map and assuming the order is always the same.

## 13. Design and Code Review Checklist

Before using `Map.copyOf` to publish a read-only data map, answer:

- [ ] **What does the key use for `equals()/hashCode()`?** Can those fields change during the key's lifetime in the map?
- [ ] **Are there external references to mutable keys?** `Map.copyOf` does not revoke permission to mutate the key object elsewhere.
- [ ] **Is the key truly immutable?** Check nested collections/arrays/objects inside `record` or final classes too.
- [ ] **Are values mutable?** If a fully stable snapshot is needed, has defensive copying of values been handled?
- [ ] **Is logical identity collision possible when converting from an entity to an ID key?** A clear detection/merge policy is needed rather than silent overwriting.
- [ ] **Are there null keys/values?** `Map.copyOf` does not allow `null`.
- [ ] **Is the source structure being modified concurrently?** Proper synchronization/ownership is required when building the snapshot.
- [ ] **Have you tested across the key lifecycle?** Create map → mutate externally → look up with an equivalent key; best to ensure keys cannot change rather than accepting undefined behavior.
- [ ] **No dependency on iteration order or immutable map implementation?** Rely only on the `Map` contract.
- [ ] **Does the map truly need an unmodifiable API?** If mappings need to change, use a mutable map to build the data, then call `Map.copyOf` at publication time.

Practical rule of thumb: **stabilize identity first, freeze the snapshot second**.

## 14. Self-Check Questions

**Question 1.** Does calling `Map.copyOf(map)` make a key object held in an outer variable immutable?

**Answer:** No. It does not deep-copy or freeze keys. If callers still hold a reference to a mutable key, callers can mutate that object.

**Question 2.** A key has `equals()/hashCode()` based on a `status` field. If `status` is mutated after the key is already in the map, can you guarantee `get` with the new key will work?

**Answer:** No. The `Map` contract does not specify map behavior when a key changes in a way that affects `equals()` while serving as a key. Subsequent lookup results must not be relied upon.

**Question 3.** If `key` is `final`, does Java automatically forbid `key.code = "NEW"`?

**Answer:** No, if `code` is a mutable field and access allows it. `final` on a variable only forbids reassigning the `key` reference.

**Question 4.** Does using `record Key(List<String> parts)` guarantee an immutable key?

**Answer:** No. External code can still mutate the original list, changing the record's contents and hash code. You can use a compact constructor `parts = List.copyOf(parts);` and ensure elements are immutable too.

**Question 5.** Does `Map.copyOf` guarantee not seeing subsequent `source.put(...)` calls on a valid mutable `HashMap` source?

**Answer:** Yes, it creates an unmodifiable structural snapshot. However, if key/value objects are shared and mutable, internal state can still change.

**Question 6.** Why can `Map.copyOf(source)` not automatically "fix" a `HashMap` that already contains a mutated key with broken hash logic?

**Answer:** `copyOf` is not responsible for restoring logical identity, deep-cloning keys, or re-validating the entire business source. Build clean data from immutable keys and check for collisions before publishing.

**Question 7.** When you need to update an entity's ID in an unmodifiable map, what should you do?

**Answer:** Do not mutate the existing key object. Create a new immutable ID key, build a new mutable/versioned map with the correct mapping, and then publish a new `Map.copyOf`.

**Question 8.** If a mutable value changes after `Map.copyOf`, can the new state be read through the snapshot?

**Answer:** Potentially yes; the copy keeps the value reference. This is why a structural snapshot is not equivalent to a deep immutable snapshot.

## 15. Current Official References

- [Java SE — `Map.copyOf` and Unmodifiable Maps](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): copy contract and mutator restrictions.
- [Java SE — `Map`, note on mutable keys](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): warning on unspecified behavior if keys mutate in a way affecting `equals()`, and properties of unmodifiable maps.
- [Java SE — `HashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): hash-based map operations.
- [Java SE — `Object.equals` and `Object.hashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): equality and hash code contracts.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): snapshots vs. views, and impact of mutable elements in unmodifiable collections.
- [OpenJDK — JEP 395: Records](https://openjdk.org/jeps/395): record syntax standardized since Java 16; records do not automatically deep-copy mutable components.
