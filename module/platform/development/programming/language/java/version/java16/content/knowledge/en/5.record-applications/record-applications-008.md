# Designing Collection Components with Clear Null and Mutability Contracts

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records are well-suited for describing snapshots and value objects with explicit data structures. When a component is a `List`, `Set`, or `Map`, declaring a `final` field alone is not enough to protect the data: the collection may still be mutable, may contain mutable elements, and has specific rules for `null`. This lesson explains how to design clear collection contracts covering null values, mutability, ordering, and reference isolation.

## Objectives

After this lesson, you will be able to:

- Distinguish a `null` collection reference, an empty collection, and a `null` element.
- Choose between `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and `Collections.unmodifiable...` wrappers.
- Understand the difference between an unmodifiable view and an unmodifiable snapshot.
- Protect collection components inside a record's compact constructor.
- Provide mutable copies when callers need to edit data.
- Handle ordered collections and nested collections.
- Avoid confusing unmodifiable, deeply immutable, and thread-safe.

## 1. Why Do Collections in Records Need Explicit Contracts?

Consider the record:

```java
import java.util.List;

public record Team(String name, List<String> members) {}
```

Record components are stored in `private final` fields. That prevents reassigning the `members` reference after initialization, but does not prevent the list's contents from changing:

```java
List<String> source = new ArrayList<>(List.of("An", "Bình"));
Team team = new Team("Platform", source);

source.add("Chi");
System.out.println(team.members()); // [An, Bình, Chi]
```

The record holds the exact same reference to the input list. Callers can also modify the list through the accessor if that list is mutable:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An", "Bình"));
Team team = new Team("Platform", source);
team.members().add("Dũng"); // Modifies the list if it is mutable
```

Therefore, designing a collection component must answer four questions:

1. **Is the collection allowed to be null?** Does `members == null` mean data has not been loaded yet, or is it equivalent to an empty list?
2. **Are null elements allowed?** Does a null member carry business meaning, or is it invalid input?
3. **Who is allowed to mutate?** Do callers only read a snapshot, or do they need a separate copy to edit?
4. **Does order matter?** Does the list preserve input order? Do sets or maps need to preserve insertion or sorted order?

Without explicit rules, consumers of the type must guess how to handle it and can inadvertently mutate shared state.

## 2. Distinguishing the Three Null and Empty Cases

These three cases have distinct semantics:

| Value | Possible meaning | Decision needed |
|---|---|---|
| Collection reference is `null` | Unknown, not loaded, not provided, or input error | Should this state be allowed? |
| Empty collection | Known, currently has zero elements | Is this a valid state? |
| Collection containing a `null` element | Slot exists with unknown/absent value | Does this carry specific business meaning? |

Do not treat all three states as interchangeable without explicit rules.

### 2.1. Common Policy: Required Collection, Empty When Zero Elements

For DTOs or snapshots, a straightforward policy is to reject `null` collection references and represent "no elements" with an empty collection:

```java
import java.util.List;
import java.util.Objects;

public record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(
                Objects.requireNonNull(members, "members"));
    }
}
```

Result:

- Passing `null` for `members` throws `NullPointerException`.
- Passing an empty list is valid.
- Any `null` element inside the list is rejected by `List.copyOf`.
- The list stored in the record cannot be mutated via the accessor.
- Structural changes to the source list after creating `Team` do not affect `Team`.

This policy fits well when the list is always present in the contract, while its element count may be zero.

### 2.2. When Should Null Be Normalized to an Empty Collection?

If the input contract explicitly defines "omitted list" as equivalent to "no elements", you can normalize `null` to empty:

```java
import java.util.List;
import java.util.Objects;

public record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name, "name");
        members = members == null
                ? List.of()
                : List.copyOf(members);
    }
}
```

After the constructor runs, the accessor always returns a non-`null` list. This simplifies callers since they do not need null checks before iterating.

However, do not normalize if `null` has a distinct meaning such as "list not loaded", "not permitted to view", or "not provided". When the three states mean different things, represent them explicitly using a status type or dedicated result type.

### 2.3. Should Null Elements Be Allowed?

`List.copyOf` rejects `null` elements. When `null` has no valid meaning, this is helpful: errors are caught immediately upon record creation.

If the contract genuinely requires preserving `null` elements, create a structural copy and wrap it with an unmodifiable wrapper:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public record ImportedValues(List<String> values) {
    public ImportedValues {
        Objects.requireNonNull(values, "values");
        values = Collections.unmodifiableList(new ArrayList<>(values));
    }
}
```

This creates a new list, avoids retaining an alias to the source list, blocks structural mutation through the accessor, and preserves `null` elements if present in the source.

Use this only when `null` is an intentional part of the contract. In many domain models, a `null` value inside a list is less clear than an explicit representation such as `Optional<String>` or a record representing an unknown state.

Example using `Optional` to distinguish present and absent values:

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public record ImportedValues(List<Optional<String>> values) {
    public ImportedValues {
        Objects.requireNonNull(values, "values");
        values = List.copyOf(values);
        // List.copyOf rejects null Optional elements.
        // Optional.empty() represents an intentionally absent value.
    }
}
```

`Optional.empty()` is not the same as a `null` element: the `Optional` itself is a valid object explicitly representing absence. Only use `Optional` in components when the contract genuinely needs that distinction; for JSON APIs or serialization frameworks, check how your library maps `Optional`.

## 3. Unmodifiable Snapshots: `copyOf`

The factories `List.copyOf`, `Set.copyOf`, and `Map.copyOf` have existed since Java 10; they remain standard, idiomatic APIs in modern Java and are highly useful for record components. `Stream.toList()` was added in Java 16 and is covered in section 8.

### 3.1. `List.copyOf`

`List.copyOf` creates an unmodifiable list, preserves the source's iteration order, and allows duplicate elements. It rejects `null` collections and `null` elements.

```java
import java.util.List;
import java.util.Objects;

public record Playlist(String title, List<String> tracks) {
    public Playlist {
        Objects.requireNonNull(title, "title");
        tracks = List.copyOf(Objects.requireNonNull(tracks, "tracks"));
    }
}
```

If the source is an `ArrayList` and the caller later adds or removes elements, the list inside `Playlist` does not reflect those structural changes.

### 3.2. `Set.copyOf`

`Set.copyOf` creates an unmodifiable `Set` and rejects `null` collections or `null` elements. Sets do not retain duplicate elements under equality; if the source contains equal elements, the result keeps only one of them. Do not rely on which specific equal instance is retained or on iteration order.

```java
import java.util.Objects;
import java.util.Set;

public record Permissions(Set<String> roles) {
    public Permissions {
        roles = Set.copyOf(Objects.requireNonNull(roles, "roles"));
    }
}
```

Do not rely on the iteration order of a `Set` created by `Set.copyOf`. If insertion order is part of the contract, use a `LinkedHashSet` copy wrapped with `Collections.unmodifiableSet`.

### 3.3. `Map.copyOf`

`Map.copyOf` creates an unmodifiable `Map` and rejects `null` source maps, `null` keys, or `null` values:

```java
import java.util.Map;
import java.util.Objects;

public record UserSettings(Map<String, String> options) {
    public UserSettings {
        options = Map.copyOf(Objects.requireNonNull(options, "options"));
    }
}
```

`Map.copyOf` does not guarantee iteration order. If insertion order must be preserved, make a `LinkedHashMap` copy and wrap it with `Collections.unmodifiableMap`. If comparator ordering is required, use `TreeMap` and `Collections.unmodifiableSortedMap`.

### 3.4. Quick Selection Table

| Factory | Allows duplicates? | Allows null? | Ordering |
|---|---|---|---|
| `List.copyOf` | Yes | Rejects null collection or null elements | Preserves source iteration order |
| `Set.copyOf` | No, equal elements are deduplicated | Rejects null collection or null elements | No guaranteed order |
| `Map.copyOf` | Keys are unique per Map | Rejects null map, keys, or values | No guaranteed order |

These methods create unmodifiable collections. They do not make mutable objects held inside the collection deeply immutable.

## 4. How Is an Unmodifiable View Different from a Snapshot?

`Collections.unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap` create an **unmodifiable view** over a backing collection. The wrapper blocks mutation through the view itself, yet if another reference can still mutate the backing collection, the view observes those changes.

### 4.1. Wrapping the Source Collection Directly: View Only

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");

System.out.println(view); // [A, B, C]
view.add("D");             // UnsupportedOperationException
```

`view` cannot be mutated through its own reference, yet it reflects changes made via `source`. This is not an isolated snapshot.

### 4.2. Copy First, Then Wrap: Ordered Snapshot

To preserve insertion order while isolating from the source collection:

```java
List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(source));
```

A dedicated `ArrayList` copy is created, and the wrapper blocks mutation through the returned reference. No mutable reference to the copy is retained, so the snapshot structure cannot be modified from outside.

For typical needs, `List.copyOf(source)` is shorter and generally preferred. The "copy then wrap" pair is useful when you must preserve specific collection characteristics or need a different `null` policy than `copyOf`.

### 4.3. Choosing an Ordered Wrapper Appropriately

Example preserving insertion order of a `Set`:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

Set<String> sourceRoles = new LinkedHashSet<>(List.of("reader", "editor"));
Set<String> orderedRoles = Collections.unmodifiableSet(
        new LinkedHashSet<>(sourceRoles));
```

Example preserving the comparator order of a `SortedMap`:

```java
import java.util.Comparator;
import java.util.Collections;
import java.util.SortedMap;
import java.util.TreeMap;

SortedMap<String, Integer> sourceScores = new TreeMap<>(Comparator.reverseOrder());
sourceScores.put("advanced", 3);
sourceScores.put("basic", 1);

SortedMap<String, Integer> sorted = Collections.unmodifiableSortedMap(
        new TreeMap<>(sourceScores));
```

In both examples, a copy is created before wrapping. The `TreeMap(SortedMap)` constructor preserves the source `SortedMap`'s comparator. Writing only `Collections.unmodifiableSet(sourceRoles)` or `unmodifiableSortedMap(sourceScores)` leaves the wrapper exposed to mutations via the mutable source reference.

## 5. Mutability in the API: Read-Only or Mutable Copy?

A record typically represents a value or snapshot. The simplest contract is for accessors to return unmodifiable collections. If callers need to edit, you can provide a method returning a **mutable copy** whose name clearly communicates that behavior.

Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public record Course(String code, List<String> topics) {
    public Course {
        Objects.requireNonNull(code, "code");
        topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
    }

    public List<String> newMutableTopicsCopy() {
        return new ArrayList<>(topics);
    }

    public Course withTopics(List<String> newTopics) {
        return new Course(code, newTopics);
    }
}
```

Usage:

```java
Course original = new Course(
        "JAVA16",
        List.of("record", "Stream"));

List<String> draft = original.newMutableTopicsCopy();
draft.add("pattern matching");

Course revised = original.withTopics(draft);
```

`original` does not change. `draft` is a mutable copy for the caller to manipulate; `revised` is a new value whose constructor again produces an unmodifiable snapshot.

Names like `newMutableTopicsCopy()` clarify ownership and mutability for callers. Avoid returning internal collections directly when the goal is maintaining a stable snapshot.

### 5.1. When an API Genuinely Needs to Return a Mutable Collection

If business requirements dictate that callers should be able to edit a working copy, return a mutable copy. Never have the `topics()` accessor return a shared mutable collection merely for convenience.

A clean separation:

| API | Contract |
|---|---|
| `topics()` | Returns an unmodifiable snapshot |
| `newMutableTopicsCopy()` | Returns a dedicated copy the caller is allowed to mutate |
| `withTopics(newTopics)` | Creates a new `Course` from new data |

This prevents two callers from accidentally mutating a shared collection at the same time.

### 5.2. Do Not Confuse Unmodifiable Collections with Deeply Immutable Collections

An unmodifiable collection means callers cannot alter the collection's structure through mutator methods. It does not mean every element is immutable.

Example:

```java
import java.util.List;

final class MutableLabel {
    private String value;

    public MutableLabel(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }

    public void rename(String newValue) {
        this.value = newValue;
    }
}

record LabelGroup(List<MutableLabel> labels) {
    public LabelGroup {
        labels = List.copyOf(labels);
    }
}
```

Callers cannot add or remove elements from `labels`, yet can still call `labels.get(0).rename(...)`. If a deeply immutable snapshot is required, convert each mutable element into an immutable record/value object upon construction:

```java
record LabelSnapshot(String value) {}

public record LabelGroup(List<LabelSnapshot> labels) {
    public LabelGroup {
        labels = List.copyOf(labels);
    }
}
```

Deep copying requires understanding the structure and semantics of each element type. Java does not provide a general-purpose deep copy that is safe for arbitrary object graphs.

## 6. Contracts for Nested Collections

A record may hold a `Map` of `List`s, a `List` of other records, or multi-level structures. Every level exposed by the API must be protected.

Example feature configuration:

```java
public record FeatureConfig(Map<String, List<String>> flagsByModule) {
    public FeatureConfig {
        Objects.requireNonNull(flagsByModule, "flagsByModule");

        Map<String, List<String>> copy = new LinkedHashMap<>();
        flagsByModule.forEach((module, flags) -> {
            Objects.requireNonNull(module, "module");
            Objects.requireNonNull(flags, "flags");
            copy.put(module, List.copyOf(flags));
        });

        flagsByModule = Collections.unmodifiableMap(copy);
    }
}
```

This snippet assumes imports for `java.util.Collections`, `java.util.LinkedHashMap`, `java.util.List`, `java.util.Map`, and `java.util.Objects`. Policy:

- The outer map must not be null.
- Module keys must not be null.
- Each flags list must not be null.
- Null elements in each list are rejected by `List.copyOf`.
- Each child list is an unmodifiable snapshot.
- The outer map is an unmodifiable copy preserving insertion order.

Using only `Map.copyOf(flagsByModule)` protects the outer map, while child lists remain mutable and still open to mutation via source references. Therefore, copy every collection level observable from outside.

### 6.1. Map Keys and Values Must Also Be Stable

When a `Map` sits inside a record, not only values but keys too can be mutable objects. If a key changes its `equals()`/`hashCode()` after insertion into the map, lookups can break. Use immutable keys such as `String`, enums, or records with immutable components.

If values are collections, copy each inner collection. If values are mutable objects, convert them to snapshots or establish an explicit ownership policy.

### 6.2. Updating One Branch of a Nested Structure

To add a flag to one module, create a new `Map`, create a new `List` for the updated branch, and construct a new `FeatureConfig`:

```java
public FeatureConfig withFlag(String module, String newFlag) {
    Objects.requireNonNull(module, "module");
    Objects.requireNonNull(newFlag, "newFlag");

    Map<String, List<String>> updated = new LinkedHashMap<>(flagsByModule);
    List<String> flags = new ArrayList<>(
            updated.getOrDefault(module, List.of()));

    flags.add(newFlag);
    updated.put(module, flags);

    return new FeatureConfig(updated);
}
```

This is an additional method inside `FeatureConfig` from the previous example. It requires importing `java.util.ArrayList`. `FeatureConfig`'s constructor copies the map and inner lists again, leaving the old instance untouched.

If duplicate flags must be prevented, check with `contains` first or switch the structure to a `Set` if domain semantics disallow duplicates.

## 7. Collection Type and Ordering Are Part of the Contract

Choosing `List`, `Set`, or `Map` is not merely picking an API; each carries different semantics:

| Type | Characteristics | When suitable |
|---|---|---|
| `List<T>` | Ordered, allows duplicates | Display order or position matters |
| `Set<T>` | Deduplicates by equality | Collection of unique values |
| `Map<K,V>` | Unique keys mapped to values | Lookup by identifier |

If order is part of the contract:

- Use `List.copyOf` when iteration order must be preserved and duplicates are allowed.
- Use a `LinkedHashSet` copy with `Collections.unmodifiableSet` when deduplication is needed while keeping insertion order.
- Use a `LinkedHashMap` copy with `Collections.unmodifiableMap` when entry insertion order must be preserved.
- Use `TreeSet` or `TreeMap` with the corresponding sorted wrapper when comparator ordering is required.

`Set.copyOf` and `Map.copyOf` do not guarantee iteration order. Never depend on observed order from one run if the API does not guarantee it.

## 8. Collections from Streams and Mutability Contracts

Since Java 16, `Stream.toList()` returns an unmodifiable list. This API fits well when a pipeline result should be a snapshot disallowing adding, removing, or replacing elements:

```java
import java.util.List;

record User(String name) {}

List<User> users = List.of(new User("An"), new User("Bình"));
List<String> names = users.stream()
        .map(User::name)
        .toList();
```

If a mutable list is needed, request it explicitly:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> editableNames = users.stream()
        .map(User::name)
        .collect(Collectors.toCollection(ArrayList::new));
```

Or:

```java
List<String> editableNames = new ArrayList<>(
        users.stream().map(User::name).toList());
```

Do not rely on `Collectors.toList()` to guarantee a specific mutable collection; the API makes no guarantee on concrete implementation or mutability. `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, and `toUnmodifiableMap()` produce unmodifiable results; these unmodifiable collectors reject `null`s per their contract.

Regardless of which API is chosen, the mutability of returned collections should be made clear in the method signature, method name, or API documentation.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Declaring only a `final` component and keeping the source collection | Callers can mutate record contents indirectly | Defensive copy in constructor |
| Calling `Collections.unmodifiableList(source)` directly | View still reflects changes from `source` | Copy first then wrap, or use `List.copyOf` |
| Using `List.copyOf` when null elements are valid | Constructor throws `NullPointerException` | Define null rules explicitly; pick a suitable representation or wrapper |
| Normalizing every null collection to empty | Loses distinction between unknown and zero elements | Normalize only when the contract defines both states as equivalent |
| Assuming `Map.copyOf` preserves insertion order | Callers rely on unguaranteed ordering | Use a `LinkedHashMap` copy and unmodifiable wrapper |
| Copying only the outer collection | Inner collections remain mutable | Copy every observable layer |
| Calling an unmodifiable list of mutable objects deeply immutable | Elements can still mutate state | Convert elements into immutable snapshots |
| Returning an internal collection for callers to edit | Multiple callers can mutate shared state concurrently | Return a clearly named mutable copy |
| Assuming `Stream.toList()` returns a mutable list | Can hit `UnsupportedOperationException` on edit | Create a separate `ArrayList` if editing is needed |

## 10. Checklist for Designing Collection Components

Before putting a collection into a record, check:

1. Must the collection reference be non-null?
2. Does an empty collection differ in meaning from an unprovided collection?
3. Are null elements allowed? If so, what do they mean?
4. Does the constructor create a defensive copy?
5. Is the collection returned by the accessor unmodifiable?
6. Are the contained elements mutable?
7. If collections are nested, is every layer protected?
8. Is insertion order or sort order part of the contract?
9. Do callers need a dedicated mutable copy?
10. Is the record used as a `Map`/`Set` key with stable components?

## 11. Practice Exercises

**Exercise 1 — Team members list:** Create `Team(String name, List<String> members)`. Reject null collections and null elements, while allowing an empty list. Prove that mutating the source list does not affect `Team`.

**Exercise 2 — Imported data with nulls:** Create a record accepting imported values where `null` means "unspecified". Use defensive copying and an unmodifiable wrapper that permits nulls. Compare with representing absence via `Optional<String>`.

**Exercise 3 — Preserving order:** Create `OrderedRoles` using `LinkedHashSet` to deduplicate while keeping insertion order. Wrap a copy so callers get read-only access. Verify order after creation.

**Exercise 4 — Nested map:** Create `FeatureConfig` holding a `Map` of `List`s. Copy the outer map and each inner list. Test mutating the source map, source lists, map via accessor, and inner lists via accessor.

**Exercise 5 — Mutable copy API:** Create a `Course` record with a read-only accessor and a `newMutableTopicsCopy()` method. Edit the copy and construct a new instance using `withTopics`. Demonstrate that the old instance remains intact.

---

**Remember:** Collection components in records need an explicit contract for nulls, ordering, and mutability. Use defensive copying to isolate from source data, use unmodifiable collections for read-only snapshots, and return mutable copies only when callers genuinely need to edit. Inspect contained elements too, because unmodifiability at the outer layer does not guarantee deep immutability.
