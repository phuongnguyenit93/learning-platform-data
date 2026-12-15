# Combining `copyOf` with Immutable Elements for Read-Only Data Design (Java 10+)

## 1. Lesson Objectives

In modern Java, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` (all available since **Java 10**) help create **collections whose structure or mappings cannot be modified** through the collection API. However, these methods only copy **references to elements, keys, and values**; they do not automatically deep-clone the objects inside.

Therefore, to build a **reliable read-only data model**, we usually combine two decisions:

1. **Freeze the collection at the publication boundary:** use `List.copyOf`, `Set.copyOf`, or `Map.copyOf` to prevent recipients from adding/removing/replacing elements or mappings.
2. **Use immutable elements:** choose `String`, `Integer`, `LocalDate`, value objects designed to be immutable, or `record` types whose components are immutable and defensively copied when needed.

When both the collection structure and the published elements are genuinely immutable, sharing references no longer poses a risk of remote state mutation. Conversely, **`copyOf` alone is insufficient** if elements have setters, arrays, mutable `Date`, `StringBuilder`, or nested mutable collections.

After this lesson, you can:
- Distinguish *unmodifiable collection*, *shallow copy*, and *deep immutability*.
- Recognize which kinds of elements can safely share references.
- Combine `copyOf` with `record` and defensive copying in constructors.
- Handle nested collections; avoid mistakenly assuming a default `record` is deeply immutable.
- Build APIs that publish stable data and prevent indirect mutation from callers.
- Understand `null` constraints, iteration order, equality, thread safety, and copying costs.

**Versions:** `copyOf` on `List`, `Set`, and `Map` have existed since Java 10. `record` became an official feature in Java 16; the hands-on program uses **JDK 17+**, with no preview features needed. The rules presented remain applicable in modern Java.

## 2. An Unmodifiable Collection Does Not Mean Deeply Immutable Data

Consider two different meanings of “unmodifiable”:

- **Unmodifiable collection structure:** elements/mappings stored in the collection cannot be changed via `add`, `remove`, `set`, `put`, `replace`, ...
- **Immutable internal state of each object:** after creation, there is no valid path to alter the observable state of element objects.

Illustrative example:

~~~java
var source = new ArrayList<StringBuilder>();
source.add(new StringBuilder("draft"));

List<StringBuilder> copy = List.copyOf(source);
copy.get(0).append("!"); // Valid: mutates the StringBuilder

System.out.println(source.get(0)); // draft!
System.out.println(copy.get(0));   // draft!
~~~

This snippet is placed inside a method and requires importing `java.util.ArrayList` and `java.util.List`. It uses APIs available in Java 10 and later.

`copy` is an unmodifiable list: `copy.add(...)` is rejected. Yet `StringBuilder` remains mutable. Both lists point to the same `StringBuilder`, so the change is visible from both.

Compare with immutable elements:

~~~java
var source = new ArrayList<String>();
source.add("draft");

List<String> copy = List.copyOf(source);
source.set(0, "published");

System.out.println(source.get(0)); // published
System.out.println(copy.get(0));   // draft
~~~

`String` has no operation to mutate its object contents in place. `source.set` only **replaces the element reference in the source list**; the snapshot still holds a reference to the old `"draft"` string object.

**Key takeaway:** `copyOf` restricts operations **on the container**. Immutable elements restrict operations **on the referenced data itself**. Combining both yields a broader, meaningful read-only data model.

## 3. What Does `copyOf` Copy?

### 3.1. `List.copyOf`

~~~java
List<String> names = List.copyOf(sourceNames);
~~~

With `sourceNames` being a mutable `ArrayList<String>`, the result:
- Captures the element references at copy time and does not track subsequent `add/remove/set` operations on the source.
- Disallows altering list structure through the `names` variable.
- Retains existing `String` objects without allocating new `String`s for each element.
- Rejects a `null` source and `null` elements with `NullPointerException`.

If `sourceNames` is already a suitable unmodifiable list, the implementation **may reuse the instance**. Do not treat `List.copyOf(source) != source` as an API guarantee; what you can rely on is the content and unmodifiability contract.

### 3.2. `Set.copyOf`

~~~java
Set<String> labels = Set.copyOf(sourceLabels);
~~~

The result disallows adding/removing elements. With a mutable `HashSet` as source, later membership changes on the source do not automatically update the copy. Individual element objects may still share references.

**Set-specific notes:**
- `Set.copyOf` does not guarantee **iteration order** like a source `LinkedHashSet` or `TreeSet`.
- If the input is a `Collection` containing elements equal under `equals`, the resulting set retains only distinct elements; you must not rely on which instance among duplicates is chosen.
- Does not accept `null` elements.
- Requires elements with stable equality/hashCode. Mutating fields involved in `equals` or `hashCode` while the object is already in a set is a risky design.

### 3.3. `Map.copyOf`

~~~java
Map<String, Integer> counts = Map.copyOf(sourceCounts);
~~~

The result prevents operations that change mappings (`put/remove/replace` and updates via `Map.Entry.setValue`). With an ordinary mutable `HashMap` source, later source edits do not change mappings in the snapshot.

**However, `Map.copyOf` does not deep-copy keys or values.** If a value is a `StringBuilder` or mutable entity, code can mutate that object through its reference even though the mapping itself does not change.

The resulting map:
- Does not accept `null` keys, `null` values, or a `null` input map.
- Does not guarantee iteration order.
- May reuse the instance when the source map is already suitably unmodifiable.

**General rule:** a *container snapshot* is not a *deep snapshot*. There is no general `copyOf` method that automatically knows how to clone every object graph.

## 4. Choosing Immutable Elements for Safe Reference Sharing

Types generally well-suited as immutable elements or values:

| Type or Pattern | Why Usually Safe | Points to Check |
| --- | --- | --- |
| `String` | String contents cannot change after creation | No need to construct `new String(...)` just to avoid sharing |
| `Integer`, `Long`, `BigDecimal` | Immutable value objects | Operations produce new values rather than mutating old objects |
| `LocalDate`, `LocalDateTime`, `Instant` | Immutable `java.time` date/time types | Distinguish from mutable date/time objects from other libraries |
| `UUID` | Used as an immutable value object | Do not rely on `==` identity to compare values |
| `enum` | Enum constants are fixed instances | Avoid designing enums with mutable state and setters |
| `record Product(int id, String name)` | `int` and `String` expose no mutable state | A `record` is only deeply safe when every component is also safe |
| `final` class with private final fields and defensive copies | Full control over published state | Must inspect nested references, getters, constructors, and mutability |

Example:

~~~java
record Product(int id, String name) {}

var source = new ArrayList<Product>();
source.add(new Product(1, "Paper"));

List<Product> published = List.copyOf(source);
source.add(new Product(2, "Pen"));

System.out.println(published.size());       // 1
System.out.println(published.get(0).name()); // Paper
~~~

`Product` in the example is a record composed of an `int` and an immutable `String`. You can **share the exact `Product` object** between the source list and the snapshot without worrying about a caller modifying its `id` or `name`.

**Do not equate “a `final` field” with “deeply immutable state.”** If a `final` field references a `List`, an array, or a mutable object, anyone holding that reference can still mutate the internal data.

## 5. `record` + `List.copyOf`: Defensive Copying Right in the Constructor

A very useful design pattern with Java 17+ is using a **record containing immutable value objects** and calling `List.copyOf` on externally received collections:

~~~java
import java.util.List;
import java.util.Objects;

record Item(String sku, int unitPrice, int quantity) {
    Item {
        Objects.requireNonNull(sku, "sku");
        if (unitPrice < 0 || quantity <= 0) {
            throw new IllegalArgumentException("invalid item");
        }
    }

    int subtotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

record Order(String id, List<Item> items) {
    Order {
        Objects.requireNonNull(id, "id");
        items = List.copyOf(items);
    }

    int total() {
        return items.stream().mapToInt(Item::subtotal).sum();
    }
}
~~~

**These are illustrative type definitions.** A standalone program with `main` using the same model appears in section 9.

In the **compact constructor** `Order { ... }`:
1. `items` is the constructor parameter received from the caller.
2. `List.copyOf(items)` creates an unmodifiable list containing the corresponding elements; rejects `null`.
3. The assignment `items = List.copyOf(items)` ensures **the record's component field is initialized with the controlled list**, not holding directly onto the mutable `ArrayList` passed by the caller.
4. `Item` only has `String` and `int`, neither of which can be mutated after creation. Thus, sharing `Item` objects between the caller and `Order` is safe at the state level published by this record.

Suppose:

~~~java
var mutable = new ArrayList<Item>();
mutable.add(new Item("PEN", 4, 2));

Order order = new Order("O-1", mutable);
mutable.add(new Item("BOOK", 30, 1));

System.out.println(mutable.size());    // 2
System.out.println(order.items().size()); // 1
~~~

This snippet belongs inside a method and requires importing `ArrayList`. The caller adding an element to `mutable` afterward does not change the list inside `order`.

### Why Doesn't the Record's Getter Need Another Copy in This Case?

The record generates an `items()` accessor returning the `items` field. If the field is already an unmodifiable list and `Item` elements are immutable, returning that list directly **does not expose a state mutation path** through the model's API.

~~~java
List<Item> readOnly = order.items();
// readOnly.add(new Item("X", 1, 1)); // UnsupportedOperationException
~~~

There is no need to call `List.copyOf(items)` on every getter invocation just “to be sure,” provided the constructor has already controlled incoming data and no nested mutable references are exposed.

However, when the model contains a genuinely mutable object (e.g., `byte[]`), a getter returning the array or mutable object could leak state; in that case, a defensive accessor must be designed separately. **Check both when receiving data and when publishing data** (*defensive copying at ingress and egress*).

## 6. Records Do Not Automatically Guarantee Deep Immutability

Consider:

~~~java
record Drafts(List<StringBuilder> notes) {
    Drafts {
        notes = List.copyOf(notes);
    }
}
~~~

The compact constructor prevented modifying **the list** but did not prevent modifying the `StringBuilder` elements.

~~~java
var note = new StringBuilder("draft");
var input = new ArrayList<StringBuilder>();
input.add(note);

var drafts = new Drafts(input);

note.append("!");
System.out.println(drafts.notes().get(0)); // draft!

drafts.notes().get(0).append("?");
System.out.println(note); // draft!?
~~~

Both mutation paths succeed because the list and the caller hold the same **mutable object**. Even though a record's components are automatically `final`, only **the reference to the list** is final; the mutable contents underneath do not automatically become immutable.

Another example:

~~~java
record Department(List<List<String>> teams) {
    Department {
        teams = List.copyOf(teams);
    }
}
~~~

The code above only fixes the structure of the **outer list**. If each inner list is a shared mutable `ArrayList<String>`, the caller can still modify `teams.get(0)` and cause the data observed through `Department` to change.

**Conclusion:** for deeply read-only data, you must examine **every published mutable reference path**, not just the first field or outer-level collection.

## 7. Handling Nested Collections Properly

Suppose the data is `List<List<String>>`; `String` is immutable, but **each inner list may be mutable**. Calling only `List.copyOf(outer)` is not enough because it keeps the same inner lists.

### 7.1. Insufficient Approach

~~~java
var inner = new ArrayList<String>();
inner.add("An");

var outer = new ArrayList<List<String>>();
outer.add(inner);

List<List<String>> shallow = List.copyOf(outer);
inner.add("Binh");

System.out.println(shallow.get(0)); // [An, Binh]
~~~

**Why?** `shallow` does not pick up new inner lists added to `outer`, yet it still points to the same mutable `inner`.

### 7.2. Defensive Copying Each Collection Layer

With JDK 17+:

~~~java
List<List<String>> safe = outer.stream()
        .map(List::copyOf)
        .toList();
~~~

- `List::copyOf` creates an unmodifiable inner list for each element of the outer list.
- `Stream.toList()` (Java 16+) creates an unmodifiable outer list.
- `String` is immutable, so individual `String` objects do not need to be cloned.
- If `outer` or an inner list contains `null`, copying may fail according to API rules; normalize data before copying.

A record can encapsulate that pattern:

~~~java
record Department(List<List<String>> teams) {
    Department {
        teams = teams.stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

**Safety condition:** the model assumes the innermost component is immutable `String`. If an inner list holds `MutableEmployee`, using `List.copyOf` at both levels still fails to isolate `MutableEmployee`'s state; in that case, an immutable DTO or domain-specific deep copy is required.

If the project requires Java 10 syntax, you can use `Collectors.toUnmodifiableList()` (Java 10+) instead of `Stream.toList()`:

~~~java
List<List<String>> safe = outer.stream()
        .map(List::copyOf)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
~~~

This is an illustrative snippet, not a standalone runnable file. The shared idea remains that **no mutable `List` level is shared anymore**, while immutable strings can share references.

## 8. Combining `Set.copyOf` and `Map.copyOf` with Immutable Elements

### 8.1. Sets of Immutable Labels

~~~java
var sourceTags = new HashSet<String>(List.of("office", "sale"));
Set<String> tags = Set.copyOf(sourceTags);

sourceTags.add("new");
System.out.println(tags.contains("new")); // false
~~~

Membership of `tags` does not change when elements are added to the mutable source. `String` elements cannot have their contents modified, so sharing references is appropriate.

If deterministic output order is needed for display:

~~~java
System.out.println(new TreeSet<>(tags)); // [office, sale]
~~~

`TreeSet` here is created for **sorting on display**, not because `Set.copyOf` preserves source order. The snippet assumes `HashSet`, `List`, `Set`, and `TreeSet` are imported.

### 8.2. Map from Immutable Key → Immutable Value

~~~java
var indexSource = new HashMap<String, Item>();
indexSource.put("PEN", new Item("PEN", 4, 2));

Map<String, Item> bySku = Map.copyOf(indexSource);

indexSource.put("PEN", new Item("PEN", 99, 1));
System.out.println(bySku.get("PEN").unitPrice()); // 4
~~~

With `Item` being the record from section 5, the copy retains **the original `Item` object** (price 4). Replacing the mapping in the source with a new `Item` does not change `bySku`; the old `Item` object is also immutable, so it cannot be modified in place.

### 8.3. Map Whose Values Are Collections Needs Multi-Layer Copying

With `Map<String,List<String>>`, `Map.copyOf` alone **does not** make the inner lists immutable. When source data has mutable values, you can build a new map with each list copied:

~~~java
Map<String, List<String>> safe = sourceMap.entrySet().stream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                Map.Entry::getKey,
                e -> List.copyOf(e.getValue())
        ));
~~~

`sourceMap` is an already-declared, valid `Map<String,List<String>>`; this is an illustrative snippet.

Here:
1. `Map.Entry::getKey` keeps the immutable `String` keys.
2. `List.copyOf(e.getValue())` creates a separate **unmodifiable value list** for each entry.
3. `Collectors.toUnmodifiableMap` (available since Java 10) creates an unmodifiable map.
4. The published state is safer because both **the map** and **the value lists** disallow modification and the innermost elements are `String`s.

If values contain `StringBuilder` or mutable entities, you still need to convert them to an immutable representation of the elements before publishing.

### 8.4. `Set` and `Map` Require Stable Keys

In particular, avoid letting elements in a `Set` or keys in a `Map` mutate fields involved in `equals()`/`hashCode()` after insertion into the collection. That can make lookup results unreliable, especially with hash-based implementations.

Immutable value objects are a good choice because:
- Keys can be compared by stable value.
- There are no setters changing the logical identity of the object.
- Sharing references in snapshots creates no path to corrupt lookup structures from outside.

## 9. Complete Java 17+ Program: Defensive Copying and Immutable Elements

Create the file **ImmutableCopyOfDesignDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class ImmutableCopyOfDesignDemo {

    record LineItem(String sku, int unitPrice, int quantity) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (unitPrice < 0 || quantity <= 0) {
                throw new IllegalArgumentException("invalid line item");
            }
        }

        int subtotal() {
            return Math.multiplyExact(unitPrice, quantity);
        }
    }

    record ShopSnapshot(
            List<LineItem> lines,
            Set<String> tags,
            Map<String, LineItem> bySku) {

        ShopSnapshot {
            lines = List.copyOf(lines);
            tags = Set.copyOf(tags);
            bySku = Map.copyOf(bySku);
        }

        int total() {
            return lines.stream().mapToInt(LineItem::subtotal).sum();
        }
    }

    static final class MutableNote {
        private String text;

        MutableNote(String text) {
            this.text = text;
        }

        void append(String suffix) {
            text += suffix;
        }

        String text() {
            return text;
        }
    }

    // Intentionally shows record + List.copyOf is not enough
    // if elements remain mutable.
    record LooseNotes(List<MutableNote> notes) {
        LooseNotes {
            notes = List.copyOf(notes);
        }
    }

    public static void main(String[] args) {
        var pen = new LineItem("PEN", 4, 2);
        var book = new LineItem("BOOK", 30, 1);

        var sourceLines = new ArrayList<>(List.of(pen, book));
        var sourceTags = new HashSet<>(List.of("office", "sale"));
        var sourceIndex = new HashMap<String, LineItem>();
        sourceIndex.put("PEN", pen);
        sourceIndex.put("BOOK", book);

        var snapshot = new ShopSnapshot(
                sourceLines, sourceTags, sourceIndex);

        System.out.println("initial lines = " + snapshot.lines().size());
        System.out.println("initial total = " + snapshot.total());

        // Source changes after constructor.
        sourceLines.add(new LineItem("ERASER", 3, 2));
        sourceTags.add("new");
        sourceIndex.put("PEN", new LineItem("PEN", 99, 1));

        System.out.println("source lines = " + sourceLines.size());
        System.out.println("snapshot lines = " + snapshot.lines().size());
        System.out.println("snapshot has new tag = "
                + snapshot.tags().contains("new"));
        System.out.println("source PEN price = "
                + sourceIndex.get("PEN").unitPrice());
        System.out.println("snapshot PEN price = "
                + snapshot.bySku().get("PEN").unitPrice());
        System.out.println("same immutable item = "
                + (snapshot.lines().get(0) == sourceLines.get(0)));

        // Cannot modify the copied collections.
        try {
            snapshot.lines().add(new LineItem("RULER", 2, 1));
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot list add = blocked");
        }

        try {
            snapshot.tags().remove("office");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot tag remove = blocked");
        }

        try {
            snapshot.bySku().put("PEN", new LineItem("PEN", 7, 1));
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot map put = blocked");
        }

        // A record can still hold mutable objects!
        var note = new MutableNote("draft");
        var sourceNotes = new ArrayList<>(List.of(note));
        var loose = new LooseNotes(sourceNotes);

        note.append("!");
        System.out.println("loose note after source edit = "
                + loose.notes().get(0).text());

        loose.notes().get(0).append("?");
        System.out.println("source note after snapshot edit = "
                + note.text());

        // copyOf rejects null elements.
        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException ex) {
            System.out.println("null element = rejected");
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac ImmutableCopyOfDesignDemo.java
java ImmutableCopyOfDesignDemo
~~~

**Exact output:**

~~~text
initial lines = 2
initial total = 38
source lines = 3
snapshot lines = 2
snapshot has new tag = false
source PEN price = 99
snapshot PEN price = 4
same immutable item = true
snapshot list add = blocked
snapshot tag remove = blocked
snapshot map put = blocked
loose note after source edit = draft!
source note after snapshot edit = draft!?
null element = rejected
~~~

### Detailed Explanation

1. **Initial total:** `PEN` is `4 × 2 = 8`, `BOOK` is `30 × 1 = 30`, total `38`.
2. **Changing source collections:** the caller adds `ERASER` to `sourceLines`, adds the `"new"` tag to `sourceTags`, and replaces the value for `"PEN"` in `sourceIndex`. The collections inside `snapshot` do not reflect these structural/mapping changes because the constructor called `copyOf`.
3. **Safe sharing of `LineItem`:** `same immutable item = true` shows the snapshot keeps the same original `LineItem` record. Because `LineItem` contains only `String` and integers, sharing does not allow mutating item state.
4. **Blocking mutators:** `snapshot.lines().add`, `snapshot.tags().remove`, and `snapshot.bySku().put` are all rejected with `UnsupportedOperationException`. The code intentionally catches the exceptions to demonstrate the contract.
5. **Contrast with mutable elements:** `LooseNotes` also calls `List.copyOf` yet holds `MutableNote`. When the caller edits `note`, the record sees the change; conversely, mutating through `loose.notes().get(0)` also alters the source object. **Shallow immutability is not enough.**
6. **`null` elements:** `List.copyOf` rejects them with `NullPointerException`.
7. **Deterministic output:** the program inspects `Set` via `contains` and `Map` via `get(key)`, without relying on the unguaranteed iteration order of `Set.copyOf` or `Map.copyOf`.

**Class/file name note:** The `public` class is `ImmutableCopyOfDesignDemo`, so the file must be named `ImmutableCopyOfDesignDemo.java` for the `javac` command above to work.

## 10. Things `copyOf` and Records Do Not Automatically Guarantee

### 10.1. Not Every Record Is Deeply Immutable

~~~java
record UnsafeConfig(byte[] bytes) {}
~~~

The record's field is final, yet `bytes` is a **mutable array**. Callers holding the array can mutate its contents after passing it in; the default `bytes()` accessor also returns that exact array. Using `List.copyOf` at another level does not solve an array being shared.

If you need to design with arrays, you must copy at the constructor and upon publication:

~~~java
record SafeConfig(byte[] bytes) {
    SafeConfig {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

This is an illustrative type definition running on Java 17+; if `bytes == null`, cloning throws `NullPointerException`, which fits if the contract rejects null. In an application, a clearer validation message can be added.

**Explanation:** cloning a `byte[]` array is sufficient to isolate data because the elements are primitive values. For an array containing mutable objects, cloning the array only copies **element references**, so deep state still needs review.

### 10.2. `copyOf` Does Not Prove Safety Under Concurrent Access

A genuinely immutable object graph is generally easier to share across threads because no mutation occurs after initialization. However:
- If a collection contains mutable elements, `copyOf` does not eliminate data races on those elements.
- If multiple threads modify the source while you are building a snapshot, `copyOf` **is not an atomic snapshot transaction**; access coordination or a suitable consistency mechanism is needed.
- Safely publishing objects to other threads still requires following *safe publication* rules and the program's overall synchronization design.

Avoid concluding “`Map.copyOf` is thread-safe for every object referenced by the map.” It only carries an unmodifiability contract on mappings.

### 10.3. Snapshots Can Retain Objects Longer Than the Source

A snapshot may still hold references to element objects that the source has already removed. If elements are large objects, retaining many snapshot versions can increase memory usage.

With immutable value objects, sharing references is an efficiency advantage, yet you still must manage snapshot lifetimes so unnecessary data is not retained too long.

### 10.4. Do Not Rely on the Identity of the Resulting Collection

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` may reuse the instance of a suitably unmodifiable input. Do not assert `copy != source` as a general requirement.

**Element** objects may retain the same references because this is a shallow copy; when elements are immutable, that is usually completely fine. Comparing **values** of immutable objects should use `equals` per contract, rather than assuming all equal values are the same `==` instance.

### 10.5. Do Not Confuse Unmodifiable with “Having No Mutating Methods”

~~~java
List<String> values = List.copyOf(List.of("A", "B"));
// values.add("C"); // Compiles, yet throws UnsupportedOperationException.
~~~

The `List` type still publicly declares the `add` method; unmodifiability is a **runtime behavior** of the implementation. Read the API contract and test appropriately rather than looking only at static type signatures.

## 11. Process for Designing Read-Only Data for an API

For an API providing order lists, configurations, price tables, or rule sets, you can apply the following process:

**Step 1 — Define the publication contract.** What may callers read? Do they need a snapshot preserving published contents when source data updates? Which direct or indirect mutation paths must be blocked?

**Step 2 — Choose immutable elements.** Prefer value objects consisting of `String`, numbers, `LocalDate`, or other immutable components. If using a `record`, inspect **every component**; records with a mutable `List` or array need defensive copying.

**Step 3 — Copy at the constructor/factory boundary.** For lists, `items = List.copyOf(items)`; for sets/maps, use `Set.copyOf` or `Map.copyOf`. This prevents callers from holding onto a mutable `ArrayList` or `HashMap` and altering what the model observes.

**Step 4 — Inspect nested layers.** For `Map<String, List<Product>>`, copying the map alone is not enough; the value lists must also be copied. If `Product` is mutable, convert to an immutable DTO or copy the state requiring protection.

**Step 5 — Check edge cases.** Handle `null`, duplicate elements in `Set.copyOf`, unguaranteed iteration order of sets/maps, and keys with stable `equals`/`hashCode`.

**Step 6 — Verify behavior after publication.** Try mutating the source after the constructor; try mutators on the result; try mutating a nested object through a getter. A test checking only that `list.add` throws an exception is **not enough** to prove deep immutability.

**Step 7 — Check cost.** There is no need to clone every `String` or immutable record just to isolate state: sharing immutable value objects is usually safe and memory-efficient. Do not perform expensive unnecessary deep copies merely for new object identities.

## 12. Quick Selection Table

| Data Model | Usually Suitable Publication Approach | Guaranteed Immutability Level |
| --- | --- | --- |
| `List<String>` | `List.copyOf(source)` | Unmodifiable structure; immutable `String` elements |
| `List<LocalDate>` | `List.copyOf(source)` | Unmodifiable structure; immutable `LocalDate` |
| `List<ProductRecord>`, where components are only immutable values | `List.copyOf(source)` | Can achieve immutability across the published graph |
| `List<StringBuilder>` | Convert to `String`, then `List.copyOf` | Detached from mutable builders |
| `List<List<String>>` | Copy each inner list, then copy outer list | Two unmodifiable collection levels; immutable strings |
| `Map<String, Integer>` | `Map.copyOf(source)` | Unmodifiable mappings; immutable keys/values |
| `Map<String, List<String>>` | Copy each value list, then create unmodifiable map | Both map and value lists are unmodifiable |
| `Set<ImmutableKey>` | `Set.copyOf(source)` | Unmodifiable membership; stable key equality |
| `record Config(byte[] data)` | Clone array on receipt and return, or convert to immutable representation | Avoids exposing mutable array from source or accessor |
| `List<MutableEntity>` | Snapshot into immutable DTOs, then `List.copyOf` | Prevents leaking mutable business-layer objects |

Deep immutability is not always necessary; some use cases intentionally use shared mutable state. However, when designing an API meant to be **“read-only, not externally modifiable”**, explicitly state which state is guaranteed not to change.

## 13. Common Mistakes and Misconceptions

### Misconception 1 — “`List.copyOf` deep-copies all elements”

False. It keeps references to existing elements. This is **safe when elements are immutable**, yet still exposes state when elements are mutable.

### Misconception 2 — “A `record` is always an immutable object”

False. A record only guarantees that component fields cannot be reassigned after initialization. If a component is an array, collection, or mutable object, internal state can still be altered through its reference.

### Misconception 3 — “Having called `copyOf` in the constructor, every getter is safe”

Not necessarily. If a record holds `List<MutableEmployee>`, the getter returns an unmodifiable list, yet each `MutableEmployee` may still have setters. Both **element type** and nested state must be evaluated.

### Misconception 4 — “New `String` objects must be allocated in every snapshot”

Unnecessary. `String` is immutable, so sharing references does not allow mutating string content. Creating new identities brings no benefit in this situation.

### Misconception 5 — “One outer `List.copyOf` suffices for `List<List<String>>`”

No. Inner lists may be mutable and remain shared. Each inner list must be made unmodifiable or another immutable value model constructed.

### Misconception 6 — “Unmodifiable means completely thread-safe”

No. Shared mutable objects, concurrent source access bugs, or object publication issues can still exist. Separate immutability from your synchronization strategy.

### Misconception 7 — “`Set.copyOf` preserves the exact order of `LinkedHashSet`”

Iteration order is not guaranteed. Avoid using the order of `Set.copyOf` as business data or asserting it in unit tests.

### Misconception 8 — “`Map.copyOf` protects every value object from being modified”

No. Mappings cannot be altered, yet mutable value objects can still be mutated from outside. Use immutable value objects or defensive copying tailored to the data model.

## 14. Self-Check Questions

**Question 1.** Why is `List.copyOf(List<String>)` usually a good choice for a read-only snapshot?

**Answer:** The resulting list disallows structural edits, and `String` has no mutable state. Sharing references to the strings creates no path to modify the contents of published strings.

**Question 2.** With `List<StringBuilder>`, does `List.copyOf` guarantee the string contents cannot change after publication?

**Answer:** No. `StringBuilder` can be mutated; the copy keeps references to the same builders. If immutable data is needed, convert builders to `String` before publishing.

**Question 3.** In `record Order(String id, List<Item> items)`, why write `items = List.copyOf(items)` in the constructor?

**Answer:** To avoid holding directly onto a mutable `ArrayList` supplied by the caller. After the constructor, the caller cannot add/remove elements inside the record by editing the input list. Ensure `Item` is also immutable to achieve a deeply immutable model.

**Question 4.** If `Item` is `record Item(String sku, int price)`, is it dangerous for the snapshot and source to point to the same `Item` object?

**Answer:** Not for the state represented by the `String` and `int` components, since they are immutable. There is no need to clone `Item` just for a different memory address.

**Question 5.** In `record Team(List<List<String>> groups)`, is calling `List.copyOf(groups)` enough?

**Answer:** Not enough if the inner lists are mutable. Each inner list must be copied and the outer list made unmodifiable, while `String`s can be shared.

**Question 6.** Does `Map.copyOf(Map<String, MutableAccount>)` protect the state of `MutableAccount`?

**Answer:** No. It blocks changing mappings but still shares value objects. Use an immutable DTO or deep-copy the fields that need isolation.

**Question 7.** Why should you not rely on `copy != source` to test `copyOf`?

**Answer:** The API may reuse the instance of a suitably unmodifiable input. The right criterion is the content and mutability contract, not container identity.

**Question 8.** Does `List.copyOf` accept `null` elements?

**Answer:** No. `List.copyOf` rejects `null` elements and a `null` source with `NullPointerException`. `Set.copyOf` and `Map.copyOf` enforce corresponding null restrictions.

**Question 9.** Why do we need keys with stable `equals/hashCode` when using `Set.copyOf` or `Map.copyOf`?

**Answer:** A key or set element whose fields affecting equality/hashing are mutated can make lookups inconsistent. Immutable value objects help prevent that problem.

**Question 10.** How can a record containing `byte[]` achieve immutability of its published state?

**Answer:** Clone the array in the constructor so it does not directly retain the caller's mutable array, and clone when returning it through the accessor. For an array containing mutable objects, you must also inspect element objects rather than only cloning the array.

## 15. Final Takeaways

1. **`copyOf` only locks collection structure or mappings; it does not deep-copy elements.**
2. **Combine unmodifiable collections with immutable value objects** to prevent state leaks through elements.
3. With Java 17+, **record + compact constructor using `List.copyOf`/`Set.copyOf`/`Map.copyOf`** is a clean pattern; however, a record with mutable components is not automatically deeply immutable.
4. With nested data, inspect and defensively copy **each published mutable layer**.
5. With `Set` and `Map`, use immutable keys with stable equality/hashCode; do not rely on iteration order from `copyOf`.
6. Sharing immutable objects is an **intentional efficiency win**, not a design flaw. Only deep-copy mutable state that the contract genuinely requires isolating.
7. Test read-only designs with both checks: **mutating the source after snapshot creation** and **attempting to mutate data through the published object graph**.

**Current applicable references:**
- [Java SE 17 — `List.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java SE 17 — `Set.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)).
- [Java SE 17 — `Map.copyOf(Map)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)).
- [Java SE 17 — `Record`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html).
- [Java SE 17 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()).
