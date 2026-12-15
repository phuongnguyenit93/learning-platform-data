# TreeMap, Comparator, and Key Selection

## 1. Choosing a Key Means Choosing How Data Is Found and Distinguished

Suppose a system receives two events at the exact same timestamp:

```text
10:00:00Z, E1 -> sensor-A
10:00:00Z, E2 -> sensor-B
```

If you use only the timestamp as the map key, a timestamp can hold only one mapping. The second event may overwrite the value of the first event. If you use a composite key of timestamp and event ID, both can be kept, but queries will also follow both components.

Therefore, before creating a `TreeMap`, you need to answer:

1. When are two records considered the same key?
2. In what order do you need to traverse and find neighbors?
3. Should multiple records with the same primary criterion value be preserved?
4. Do attributes participating in the key change after being added to the map?

`TreeMap<K,V>` implements `NavigableMap<K,V>`, maintaining key order via natural ordering or a provided comparator. The comparison determines both key ordering and key equivalence. See [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

This article uses APIs still applicable in modern Java; the standalone program uses Java 17 or later.

## 2. Natural Ordering and Comparator

### Use Natural Ordering When the Key Type Already Has Suitable Comparison Semantics

Illustrative snippet inside a method:

```java
NavigableMap<Integer, String> levels = new TreeMap<>();
NavigableMap<Instant, String> latestAtTime = new TreeMap<>();
```

The corresponding types must be imported. `Integer` has numeric ordering. `Instant` represents a point on the timeline and supports before/after comparison; it is suitable when the key must specify the exact instant an event occurred. See [Instant](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html).

The name `latestAtTime` also suggests a design decision: each timestamp holds only one currently retained value. If in practice all simultaneous events must be stored, that declaration is not sufficient to model the data.

### Provide a Comparator When a Custom Order Is Needed

```java
NavigableMap<Integer, String> descending =
        new TreeMap<>(Comparator.reverseOrder());
```

This is an illustrative snippet inside a method, requiring imports from `java.util`. This map still uses integer keys, but traverses from largest to smallest.

For custom key types that do not implement `Comparable`, provide an appropriate comparator. Without a supported way to compare, `TreeMap` does not guess which field of an object to sort by.

Key order is not determined by the value V. Putting a name or priority in the value does not cause the tree to sort by those attributes.

## 3. compare Returning 0 Means the Same Key in TreeMap

With comparator `c`:

```text
c.compare(k1, k2) < 0  -> k1 comes before k2
c.compare(k1, k2) > 0  -> k1 comes after k2
c.compare(k1, k2) == 0 -> k1 and k2 are equivalent in TreeMap
```

When `put(k2, value2)` encounters an existing key whose comparison is 0:

- The map does not increase the number of mappings because it treats them as the same key.
- The old value is replaced by the new value.
- `put` returns the old value, which may be null per the map contract.

This differs from the expectation that "two distinct objects are certainly two distinct keys". Object identity distinction, or `equals` alone, is not enough for two keys whose comparison returns 0 to coexist in a `TreeMap`.

The ordering should be consistent with `equals` to fully comply with the `Map` contract: comparing equal to 0 holds if and only if the two keys are equal according to `equals`. The comparator contract is described at [Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

A comparator inconsistent with `equals` can still yield deterministic tree behavior, but the structure no longer fulfills all general map expectations based on equality. That is a design flaw to understand clearly, not a default trick for merging data.

## 4. Designing a Composite Key Matching Identity and Order

For events, suppose a key is defined by the pair:

```text
(timestamp, event ID)
```

You can use an immutable record containing both components, then compare by timestamp first and ID second.

- Different timestamps: the timestamp determines order.
- Same timestamp but different IDs: the ID distinguishes the two keys.
- Same timestamp and same ID: same key, new value replaces old value.

The secondary criterion does not merely "make the order look nicer": it changes which cases make the comparator return 0. You must choose the secondary criterion according to the data model.

If business identity is truly only the event ID and the timestamp can be edited, do not assume this composite key is an appropriate model. You may need a primary map keyed by ID and a separate time index maintained deliberately.

When you only need to group events by timestamp, `NavigableMap<Instant, List<Event>>` is often appropriate: the timestamp is the key, and the list holds events sharing that timestamp. That model keeps simultaneous events without forcing timestamp queries to supply an ID.

## 5. Java Program: Under-Specified Comparator vs. Complete Composite Key

The program intentionally creates a timestamp-only comparator to observe two distinct keys being treated as duplicates, and then uses a comparator covering both components.

Save the file as `TreeMapKeyDemo.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;

public class TreeMapKeyDemo {
    record EventKey(Instant at, String id) {
        EventKey {
            Objects.requireNonNull(at);
            Objects.requireNonNull(id);
        }
    }

    public static void main(String[] args) {
        Instant at = Instant.parse("2026-01-01T10:00:00Z");
        EventKey first = new EventKey(at, "E1");
        EventKey second = new EventKey(at, "E2");
        EventKey later = new EventKey(at.plusSeconds(60), "E3");

        Comparator<EventKey> byTime =
                Comparator.comparing(EventKey::at);
        System.out.println("different.keys.equals="
                + first.equals(second));
        System.out.println("time.only.compare="
                + byTime.compare(first, second));

        NavigableMap<EventKey, String> coarse =
                new TreeMap<>(byTime);
        coarse.put(first, "sensor-A");
        String replaced = coarse.put(second, "sensor-B");
        System.out.println("time.only.previous=" + replaced);
        System.out.println("time.only.size=" + coarse.size());
        System.out.println("time.only.get.E1=" + coarse.get(first));

        Comparator<EventKey> byTimeAndId =
                byTime.thenComparing(EventKey::id);
        NavigableMap<EventKey, String> events =
                new TreeMap<>(byTimeAndId);
        events.put(later, "sensor-C");
        events.put(second, "sensor-B");
        events.put(first, "sensor-A");

        System.out.println("complete.size=" + events.size());
        System.out.println("complete.ids="
                + events.navigableKeySet().stream()
                        .map(EventKey::id).toList());
        System.out.println("complete.higher.E1="
                + events.higherKey(first).id());
        System.out.println("complete.floor.E1="
                + events.floorKey(new EventKey(at, "E1")).id());
        System.out.println("complete.replace="
                + events.put(new EventKey(at, "E1"), "sensor-A2"));
        System.out.println("complete.size.after.replace="
                + events.size());

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");
        System.out.println("decimal.equals=" + a.equals(b));
        System.out.println("decimal.compare=" + a.compareTo(b));

        NavigableMap<BigDecimal, String> decimals = new TreeMap<>();
        decimals.put(a, "A");
        System.out.println("decimal.previous=" + decimals.put(b, "B"));
        System.out.println("decimal.size=" + decimals.size());
        System.out.println("decimal.get=" + decimals.get(a));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 TreeMapKeyDemo.java
java TreeMapKeyDemo
```

Stdout:

```text
different.keys.equals=false
time.only.compare=0
time.only.previous=sensor-A
time.only.size=1
time.only.get.E1=sensor-B
complete.size=3
complete.ids=[E1, E2, E3]
complete.higher.E1=E2
complete.floor.E1=E1
complete.replace=sensor-A
complete.size.after.replace=3
decimal.equals=false
decimal.compare=0
decimal.previous=A
decimal.size=1
decimal.get=B
```

Points to verify:

1. `first` and `second` are not equal by the record's rules because their IDs differ, yet the time-only comparator returns 0.
2. Map `coarse` retains only one mapping; looking up `first` returns `sensor-B` because keys are recognized via the comparator.
3. The comparator over both timestamp and ID keeps all three events; data is traversed as E1, E2, E3 even though insertion order differed.
4. Adding a new key with the same two components as E1 updates the value without increasing size.
5. In the composite-key map, `higherKey(first)` can return E2 at the same timestamp, because the ordering also includes the ID component.

## 6. BigDecimal: Natural Ordering Must Also Be Checked

Not only custom comparators can differ from `equals`. `BigDecimal("1.0")` and `BigDecimal("1.00")` have the same numeric value but different numbers of represented decimal places (scale).

- `compareTo` considers these two numeric values equal.
- `equals` requires both numeric value and representation to match, so it returns false.
- A `TreeMap` using natural ordering will treat them as the same key.

This behavior is explicitly documented in [BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html).

You must decide what the application wants to distinguish:

- If two representations are genuinely the same business key, normalize the key data according to a uniform convention.
- If scale is meaningful distinguishing information, design the key and comparator to account for it.
- Do not infer from the behavior of an `equals/hashCode`-based structure that `TreeMap` will identify keys identically.

The example in the program only illustrates the comparison contract of the numeric type; it does not recommend arbitrarily using any quantity as a key by default.

## 7. Composite Keys Change How You Query

`floorEntry(new EventKey(time, id))` searches by the entire ordered pair, not "any event near timestamp time".

In the example, when timestamps are equal, the ID still participates in deciding which element comes before or after. Therefore, a query that knows only the time without an ID does not naturally form a complete composite-key query.

Before choosing a key, list the primary queries:

| Primary requirement | Modeling direction |
| --- | --- |
| Each threshold keeps only one active configuration value | Map keyed by timestamp |
| Keep multiple records at a threshold and look up by threshold | Map keyed by timestamp, value is a group of records |
| Traverse and look up by (timestamp, ID) pair | Map using a well-defined composite key |
| Unique lookup by ID, timestamp is only an attribute | Map keyed by ID; separate time index if genuinely needed |
| Only need to present data in a different order | Consider sorting a result collection instead of changing key identity |

Do not invent a "minimum" or "maximum" string as a sentinel ID and treat it as a universal bound for all data. If you need to query by individual components, design the boundary contract or data structure to express that condition explicitly.

## 8. Keeping Comparisons Stable and Correct

### Do Not Mutate Key Attributes While the Key Is in the Tree

If a key is mutable and a field used by the comparator is modified, the tree does not automatically move the mapping to its new position. Lookups and iteration may no longer match the ordering rule.

The example uses `Instant` and `String` in a record: those components are immutable, suitable for keeping keys stable. A record only prevents reassigning components; if a component is itself a mutable object, that object's state must still be considered.

When business logic requires changing a key, remove the mapping under the old key first and then insert with the new key, while handling the possibility that the new key already exists.

### Do Not Let the Comparator Depend on External Mutable State

A comparator that reads priorities from an external table which later changes can cause the same two keys to swap ordering without the tree being reorganized.

Likewise, do not attempt to sort keys by reading mutable values stored in the map itself. Keep key identity, index criteria, and updatable payload separate.

### Do Not Use Subtraction Instead of Integer Comparison

With two `int` keys or fields, `a - b` can overflow and return the wrong sign. Use `Integer.compare(a,b)` or `Comparator.comparingInt(...)`.

With multiple criteria, chain `thenComparing` after the primary criterion. Never return random or time-dependent values just to "break ties between two keys"; a comparator must satisfy consistency and transitivity.

### Specify Null Handling Explicitly

A `TreeMap` using natural ordering does not accept null keys. A comparator can be designed to handle nulls, but you should choose the data contract deliberately.

In the example, `EventKey`'s constructor rejects null components. Consequently, the comparator can compare directly without guessing how to order a missing timestamp or ID.

## 9. Self-Check

1. Can a comparator based solely on string length keep both `"AB"` and `"CD"` as two distinct keys in a `TreeMap`?
2. Why does changing `hashCode` not solve two keys having `compare` equal to 0?
3. If an application needs all events at the same timestamp, why can using just `Map<Instant,Event>` lose data?
4. Is a comparator by timestamp then ID suitable if the application treats ID as the unique identity and timestamps can change?
5. Name two things that must be checked before choosing an existing key type.

Guidance: (1) no, equal lengths make the comparator return 0; (2) the tree identifies keys via comparison; (3) each key holds only one mapping; (4) the model and indexes need to be reconsidered; (5) ordering semantics and consistency between comparison and equality, along with key stability.

A suitable key must simultaneously distinguish records accurately, support query ordering, and keep its comparison rules stable for as long as it remains in the map.
