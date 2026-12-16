# Defensive Copying When Receiving or Returning Mutable Data

An object can declare every field `final`, yet if it **holds a reference to a modifiable list, array, or object**, the data inside can still change after the object is created. Similarly, a getter returning an internal collection or array directly can inadvertently hand state-mutation power to the caller. That is why **defensive copying** is a core technique when designing immutable data in Java.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's goal is mastering pure-function thinking, immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, and trade-offs of functional style. Defensive copying reduces **aliasing** and isolates responsibility, laying the groundwork for transformations to behave like pure functions. However, it does not by itself guarantee deep immutability, snapshot atomicity, or concurrency safety.

**After this lesson, you will be able to:** identify aliasing when receiving/returning mutable data; distinguish `unmodifiable view`, snapshot, and deep copy; use `List.copyOf`, `Map.copyOf`, `Set.copyOf`, `clone`/`Arrays.copyOf`, and copy constructors under proper contracts; protect `record`s containing Lists, arrays, or `Date`; design composite data types exposing only immutable values; test that data stays unchanged before and after callers mutate sources or getter outputs; know when synchronization is required and when copying is too expensive.

> **Foundational rule:** If another party still holds **permission to mutate an object** and that object is part of state you intend to treat as immutable, you must **cut the alias path** via a snapshot, convert to a truly immutable data type, or design an explicit ownership contract. Protect **both on input** and **on output** whenever an API boundary exposes mutable references.

## 1. Root Problem: Two References Pointing to One Object

Consider a shopping cart management class:

~~~java
import java.util.List;

final class ShoppingCartBad {
    private final List<String> items;

    ShoppingCartBad(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
~~~

The `final` keyword on `items` only means **that field's reference** cannot be reassigned after initialization. It **does not** forbid `items.add(...)` or `items.clear()`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("A"));
ShoppingCartBad cart = new ShoppingCartBad(input);

input.add("B"); // Caller mutates the original object.
System.out.println(cart.items()); // [A, B]

cart.items().clear(); // Caller mutates state via getter.
System.out.println(input); // []
~~~

Each step above is an observable change, even though `ShoppingCartBad` itself has no setters.

~~~text
         input --------+
                       |
                       v
                   ArrayList ["A"]
                       ^
                       |
         cart.items ---+

Caller and class share access paths to the same mutable memory.
~~~

That is **aliasing**: multiple references pointing to the same object. When one side mutates the object, the other side sees the same change. In FP, this makes reasoning about values and timing difficult, even when the interface looks like a value object.

## 2. Why Does Aliasing Break Immutability Assumptions and Purity?

Suppose the class exposes only:

~~~java
int count() {
    return items.size();
}
~~~

By signature, `count()` takes no parameters and only reads state. Yet with the flawed implementation in Section 1:

~~~text
cart.count()  -> 1
input.add("B")
cart.count()  -> 2
~~~

The value changed without **any state-changing operation being invoked on `cart`**. If `cart` is used as input to a calculation requiring determinism, two calls with the same object reference can return different results.

Practical consequences:

- Tests may pass in isolation yet fail when a shared fixture is mutated.
- `equals`/`hashCode` of a value object based on a collection can change over time.
- Caches keyed by mutable objects can fail to locate entries.
- Multiple threads can observe inconsistent state.
- A configuration snapshot gets altered after being passed into the calculation core.
- Debugging struggles to identify **who had permission to mutate** and when the edit happened.

**Defensive copying** is not about making every physical object never change. It creates an **ownership boundary**: state observed from outside cannot be altered through mutable references inadvertently shared by the API.

## 3. Two Attack Vectors Against Immutability: Input and Output

Two common paths lead to bugs:

~~~text
       (A) Input Alias               (B) Output Alias

Caller -> Mutable input -> Object -> Internal mutable -> Caller
          keeps ref       keeps ref     getter returns     mutates ref
          mutates later                    ref directly
~~~

### A. On Receiving Data

The caller builds an `ArrayList`, passes it to the constructor, and mutates it later. If the constructor stores the list directly, the new object's "snapshot" is altered unintentionally.

### B. On Returning Data

The class stores an internal `ArrayList`, and the getter returns it directly. After reading, the caller can invoke `add`/`clear` on that reference, directly mutating the class's state.

Both directions must be examined. Copying only on input **is insufficient** if the getter returns an internal object that is still mutable. Copying only on output **is insufficient** if the constructor retained an external alias.

## 4. Copy-on-Input: Receiving a List and Retaining a Private Snapshot

For immutable elements like `String`, `List.copyOf` is a concise choice:

~~~java
import java.util.List;
import java.util.Objects;

final class ShoppingCartSnapshot {
    private final List<String> items;

    ShoppingCartSnapshot(List<String> items) {
        Objects.requireNonNull(items, "items");
        this.items = List.copyOf(items);
    }

    List<String> items() {
        return items;
    }

    int count() {
        return items.size();
    }
}
~~~

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("A"));
ShoppingCartSnapshot cart = new ShoppingCartSnapshot(input);

input.add("B");

System.out.println(cart.items()); // [A]
System.out.println(cart.count()); // 1
~~~

Contract achieved:

1. The stored List **cannot be modified via its API**.
2. Operations mutating `input` after construction do not affect the snapshot.
3. Because elements are immutable `String`s, there is no path to mutate element contents.
4. The getter can return `items` directly because it is a **contract-safe value view**.

**Subtlety:** `List.copyOf` may **reuse** the instance if the argument is already an appropriate unmodifiable List. It does not promise to always allocate a different object; what is guaranteed is that the returned list cannot be mutated through its API and structural changes to a mutable source collection are not reflected in the result. With **mutable elements**, deep content snapshot semantics are not yet achieved.

### Why Not Use `new ArrayList<>(items)` and Return It Directly in the Getter?

`new ArrayList<>(items)` creates an independent structural copy, yet **that copy is still mutable**:

~~~java
List<String> copied = new ArrayList<>(input);
copied.add("C"); // Valid.
~~~

If you keep it private and every access path is controlled, that may be acceptable. Yet when you want an **immutable value object**, `List.copyOf` usually expresses intent more clearly: it both detaches from mutable sources and blocks modification through the returned list.

## 5. An Unmodifiable View Does Not Mean a Snapshot

A common mistake is using `Collections.unmodifiableList` and thinking data has been copied:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);

original.add("B");

System.out.println(view); // [A, B]
~~~

`view.add("C")` will throw `UnsupportedOperationException`, yet **`original` can still be modified and `view` will see those changes**. This is a **live read-only wrapper/view**, not a snapshot.

Comparison:

~~~java
List<String> original =
        new ArrayList<>(List.of("A"));

List<String> liveView =
        Collections.unmodifiableList(original);

List<String> snapshot = List.copyOf(original);

original.add("B");

System.out.println(liveView); // [A, B]
System.out.println(snapshot); // [A]
~~~

| Creation method | Modifiable through result? | Do later mutable source edits show up? |
| --- | --- | --- |
| `sameList = original` | Yes | Yes |
| `new ArrayList<>(original)` | Yes | No, for list structure |
| `Collections.unmodifiableList(original)` | Not via wrapper | **Yes** |
| `List.copyOf(original)` | No | No, for list structure |
| `List.of("A","B")` | No | No mutable source list in this example |

**Conclusion:** distinguish **permission to mutate via a reference** from **the possibility of underlying data changing via another alias**. An *unmodifiable view* is not an *immutable snapshot*.

### What About Wrapping a Copy with `unmodifiableList`?

~~~java
List<String> isolated =
        Collections.unmodifiableList(
                new ArrayList<>(original)
        );
~~~

This both copies structure and blocks modification through the wrapper. It is useful in older Java environments or when detailed implementation control is needed; with Java 17 and non-null collections, `List.copyOf` is usually more concise.

## 6. List, Set, and Map APIs for Defensive Copying

Java 17 provides:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> names = List.copyOf(
        List.of("An", "Binh")
);

Set<Integer> ids = Set.copyOf(
        Set.of(1, 2, 3)
);

Map<String, Integer> scores = Map.copyOf(
        Map.of("A", 10, "B", 20)
);
~~~

These results are **unmodifiable** collections: add, remove, and update operations through the API are rejected. Yet understand the boundaries:

- `List.copyOf` rejects `null` elements.
- `Set.copyOf` rejects `null`; if input has duplicates, the Set holds distinct values.
- `Map.copyOf` rejects `null` keys or values.
- These operations copy primarily **structure/references**, without deep-copying elements or keys/values.
- For List, element order is preserved. For Set/Map, do not assume iteration order beyond the chosen type's contract.
- If the input is already a suitable unmodifiable collection, implementations may optimize by returning the same instance; do not write tests asserting `copy != source`.

Example failure when data contains null:

~~~java
import java.util.Arrays;
import java.util.List;

List<String> withNull =
        Arrays.asList("A", null, "B");

// Throws NullPointerException due to null element:
// List.copyOf(withNull);
~~~

**Do not silently turn every `null` into an "empty string"** just so `List.copyOf` will not throw. If missing data is valid in the domain, use a type like `Optional<T>` or an explicit data variant; if invalid, report a precondition error.

## 7. Shallow Immutability vs. Deep Immutability

An unmodifiable `List` can still contain modifiable objects:

~~~java
import java.util.ArrayList;
import java.util.List;

final class Note {
    private String text;

    Note(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    void setText(String value) {
        text = value;
    }
}

Note note = new Note("Ban đầu");

List<Note> original =
        new ArrayList<>(List.of(note));

List<Note> snapshot =
        List.copyOf(original);

note.setText("Đã sửa");

System.out.println(snapshot.get(0).text());
// "Đã sửa"
~~~

`List.copyOf` blocks `snapshot.add(...)` and detaches list structure from `original`. Yet the `Note` element remains the **same reference**.

~~~text
original List ----------+
                       |
                       +-----> Mutable Note
                       |
snapshot List ----------+
~~~

That is a **shallow copy**. For a true deep snapshot, identify and copy **all meaningful mutable layers** or replace those layers with immutable value types.

| Level | Which alias is cut? | Remaining risk |
| --- | --- | --- |
| Copy reference | Cuts no aliases | Both structure and contents are mutable |
| Copy List structure | Cuts alias to List structure | Items inside may still be mutable |
| Copy elements to value objects | Cuts alias to converted elements | Items containing deeper mutable objects if unhandled |
| Deeply immutable graph | Cuts all observable mutation paths | Complex, memory-heavy, must handle cycles |
| Persistent immutable structure | Safely shares immutable nodes | Needs custom data structures, different cost profile |

**Deep immutability is a property of the entire observable data graph**, not of a single container or keyword.

## 8. Domain-Level Deep Copying with Snapshot Records

Instead of trying to generically "clone everything", you can convert mutable objects into a **value data type**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class MutableLine {
    private String sku;
    private int quantity;

    MutableLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() {
        return sku;
    }

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}

record LineSnapshot(String sku, int quantity) {
    LineSnapshot {
        Objects.requireNonNull(sku);
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order line");
        }
    }
}

static List<LineSnapshot> snapshotLines(
        List<MutableLine> lines
) {
    Objects.requireNonNull(lines);

    List<LineSnapshot> result =
            new ArrayList<>(lines.size());

    for (MutableLine line : lines) {
        Objects.requireNonNull(line);
        result.add(new LineSnapshot(
                line.sku(), line.quantity()
        ));
    }

    return List.copyOf(result);
}
~~~

In the example, `LineSnapshot` contains only `String` and `int`, which are immutable values. After copying, callers invoking `MutableLine.setQuantity(...)` do not affect already-created `LineSnapshot`s.

**Limitation:** if `MutableLine` is modified **concurrently at the exact moment** `sku` and `quantity` are read, the snapshot can combine values from different points in time. Copying does not replace synchronization; point-in-time consistency is analyzed in the concurrency section.

### Why Prefer "Domain Snapshots" Over Automatic Deep Cloning?

A mutable object may hold caches, listeners, locks, connections, timers, circular pointers, or unneeded fields. Blindly "deep cloning" the entire graph can:

- Consume substantial memory.
- Accidentally clone un-cloneable resources.
- Lose or alter identity relationships between nodes.
- Enter infinite recursion on cyclic graphs.
- Carry over secrets or fields outside the data contract.

A **snapshot DTO/value object** containing only attributes genuinely needed for computation is usually safer and easier to test.

## 9. Records Do Not Automatically Defend Arrays or Collections

Java records make data models concise, yet records **only fix references to fields**. Fields with mutable types remain mutable:

~~~java
record PayloadBad(byte[] bytes) {}

byte[] original = {1, 2, 3};
PayloadBad payload = new PayloadBad(original);

original[0] = 99;
System.out.println(payload.bytes()[0]); // 99

payload.bytes()[1] = 88;
System.out.println(original[1]); // 88
~~~

A proper record must copy **both on input and on output**:

~~~java
import java.util.Arrays;
import java.util.Objects;

record PayloadSafe(byte[] bytes) {
    PayloadSafe {
        Objects.requireNonNull(bytes);
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

~~~java
byte[] bytes = {1, 2, 3};
PayloadSafe p = new PayloadSafe(bytes);

bytes[0] = 99;
System.out.println(p.bytes()[0]); // 1

byte[] exposed = p.bytes();
exposed[1] = 88;
System.out.println(p.bytes()[1]); // 2
~~~

**Crucial note on `record equals/hashCode` with arrays:** by default, records compare array fields using array `equals` (identity), not `Arrays.equals` (content). Two `PayloadSafe` instances with identical bytes created from different arrays **are not automatically equal by value**.

If content-based value equality on a byte array is needed, implement `equals`/`hashCode` manually using `Arrays.equals`/`Arrays.hashCode`, or pick an immutable type with suitable value equality. Defensive copying and equality design are **two separate decisions**.

## 10. Why Must We Think About Data Returned from Getters?

When storing an array, even if cloned in the constructor, a getter returning the internal array directly still grants mutation rights:

~~~java
import java.util.Objects;

final class MessageBadGetter {
    private final byte[] bytes;

    MessageBadGetter(byte[] source) {
        this.bytes =
                Objects.requireNonNull(source).clone();
    }

    byte[] bytes() {
        return bytes; // EXPOSES MUTABLE REFERENCE!
    }
}
~~~

~~~java
MessageBadGetter message =
        new MessageBadGetter(new byte[] {1, 2, 3});

message.bytes()[0] = 44;
// Internal state was mutated through the getter.
~~~

Fix by returning a copy:

~~~java
byte[] bytes() {
    return bytes.clone();
}
~~~

Or redesign the API to **never return a mutable reference**:

~~~java
int byteAt(int index) {
    return Byte.toUnsignedInt(bytes[index]);
}

int length() {
    return bytes.length;
}
~~~

The second option avoids repeated copying if callers only need to read a few elements. Yet if offering multiple state-reading methods, you must also define snapshot/atomicity contracts when the object is mutable; in this example the private array is never mutated after construction, so individual queries are stable.

## 11. Complete Java 17 Program: A Safe Invoice Snapshot

We build an object holding three kinds of data: a List of `Item`, a `byte[]` array illustrating a checksum, and `java.util.Date` (a legacy mutable date type). Callers can mutate source objects after passing them in. Callers can also mutate data obtained from getters. The object must maintain a **stable snapshot** against both mutation paths.

Place the code below in `ImmutableInvoiceDemo.java`; it uses only JDK 17:

~~~java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

public final class ImmutableInvoiceDemo {
    private ImmutableInvoiceDemo() {}

    record Item(String sku, int quantity, long unitPriceCents) {
        Item {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                        "Invalid line item");
            }
        }
    }

    static final class InvoiceSnapshot {
        private final List<Item> items;
        private final byte[] checksum;
        private final Date issuedAt;

        InvoiceSnapshot(
                List<Item> sourceItems,
                byte[] sourceChecksum,
                Date sourceIssuedAt
        ) {
            Objects.requireNonNull(sourceItems, "sourceItems");
            Objects.requireNonNull(
                    sourceChecksum, "sourceChecksum");
            Objects.requireNonNull(
                    sourceIssuedAt, "sourceIssuedAt");

            List<Item> copied = List.copyOf(sourceItems);
            if (copied.isEmpty()) {
                throw new IllegalArgumentException(
                        "Invoice must not be empty");
            }
            if (sourceChecksum.length != 4) {
                // 4-byte format purely for illustration.
                throw new IllegalArgumentException(
                        "Checksum must be 4 bytes");
            }

            this.items = copied;
            this.checksum = sourceChecksum.clone();
            this.issuedAt =
                    new Date(sourceIssuedAt.getTime());
        }

        List<Item> items() {
            // Safe because both List and Item are immutable.
            return items;
        }

        byte[] checksum() {
            return checksum.clone();
        }

        Date issuedAt() {
            return new Date(issuedAt.getTime());
        }

        long totalCents() {
            long total = 0L;
            for (Item item : items) {
                long line = Math.multiplyExact(
                        item.unitPriceCents(),
                        (long) item.quantity()
                );
                total = Math.addExact(total, line);
            }
            return total;
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Item> source = new ArrayList<>(List.of(
                new Item("A", 2, 12_000L),
                new Item("B", 1, 8_000L)
        ));
        byte[] digest = {1, 2, 3, 4};
        Date created = new Date(1_700_000_000_000L);

        InvoiceSnapshot invoice =
                new InvoiceSnapshot(source, digest, created);
        long expectedEpoch = created.getTime();

        // Attack input aliases.
        source.clear();
        digest[0] = 99;
        created.setTime(0L);

        check(invoice.items().size() == 2,
                "Source list affected snapshot");
        check(invoice.checksum()[0] == 1,
                "Source array affected snapshot");
        check(invoice.issuedAt().getTime() == expectedEpoch,
                "Source Date affected snapshot");

        // Attack List getter.
        boolean rejected = false;
        try {
            invoice.items().clear();
        } catch (UnsupportedOperationException expected) {
            rejected = true;
        }
        check(rejected, "items getter was modifiable");

        // Attack array getter.
        byte[] exposedDigest = invoice.checksum();
        exposedDigest[1] = 77;
        check(invoice.checksum()[1] == 2,
                "checksum getter exposed internal array");

        // Attack Date getter.
        Date exposedDate = invoice.issuedAt();
        exposedDate.setTime(0L);
        check(invoice.issuedAt().getTime() == expectedEpoch,
                "issuedAt getter exposed internal Date");

        check(invoice.totalCents() == 32_000L,
                "Total amount must remain unchanged");

        System.out.println("PASS: defensive copying");
    }
}
~~~

**Key takeaways from the example:**

- `List.copyOf` detaches list structure and returns an unmodifiable List. Because `Item` is a record containing only `String` and primitives, there are no mutable elements needing deeper copying.
- `checksum.clone()` in the constructor blocks aliases from the source array; `checksum()` returns a new clone each call to block reverse aliases from the getter.
- `new Date(source.getTime())` in both directions isolates the mutable `Date`. New APIs should generally use immutable `Instant` instead of `Date`.
- Summation uses `Math.multiplyExact` and `Math.addExact` to prevent silent overflow; overflow errors must be specified as part of the contract.
- The List getter is not required to always return a distinct identity, because the List is already unmodifiable and Items are immutable.
- The 4-byte array only checks copying; **it does not represent a cryptographically reliable checksum**.

The example guarantees a stable snapshot **after constructor completion**, assuming the caller does not mutate sources concurrently *during copying*. Copying does not automatically capture multiple separate sources at a single atomic instant.

## 12. 1D Arrays and Nested Arrays

Arrays in Java can always have their elements modified:

~~~java
import java.util.Arrays;

int[] source = {1, 2, 3};
int[] one = source.clone();
int[] two = Arrays.copyOf(source, source.length);

source[0] = 99;

System.out.println(one[0]); // 1
System.out.println(two[0]); // 1
~~~

For 1D primitive arrays, `clone`/`Arrays.copyOf` separates element data. However, `matrix.clone()` on `int[][]` copies only the **outer array**:

~~~java
int[][] matrix = {{1, 2}, {3, 4}};
int[][] shallow = matrix.clone();

matrix[0][0] = 500;
System.out.println(shallow[0][0]); // 500
~~~

Copy every row as well:

~~~java
import java.util.Arrays;

static int[][] snapshotMatrix(int[][] source) {
    int[][] copied = new int[source.length][];

    for (int i = 0; i < source.length; i++) {
        copied[i] = Arrays.copyOf(
                source[i],
                source[i].length
        );
    }
    return copied;
}
~~~

This function assumes each row is non-null. If `int[][]` is replaced with `MutableItem[][]`, copying two array levels still **shares `MutableItem` instances**; you must continue copying elements or convert to value objects.

**Never treat every `clone()` method as a deep copy.** Each class's contract determines whether nested objects are detached. For complex graphs, copy constructors and domain snapshot DTOs are usually clearer and easier to test.

## 13. Legacy `Date`/`Calendar` vs. `java.time` Types

`java.util.Date` is mutable (`setTime` can be called); `Calendar` also has many setters. A getter returning an internal `Date` directly can alter the object's timestamp without calling any setter on the object.

Copying `Date` by timestamp:

~~~java
import java.util.Date;

static Date defensiveDate(Date source) {
    return new Date(source.getTime());
}
~~~

You must copy **on input** and **on output** if the class still stores `Date`:

~~~java
// Constructor:
this.createdAt = new Date(inputDate.getTime());

// Getter:
Date createdAt() {
    return new Date(createdAt.getTime());
}
~~~

In modern Java APIs, you can usually use `java.time.Instant`:

~~~java
import java.time.Instant;

record AuditEntry(String action, Instant createdAt) {}

Date oldDate = new Date();
Instant pointInTime = oldDate.toInstant();

oldDate.setTime(0L); // Does not mutate pointInTime.
~~~

`Instant` is immutable; no two-way cloning is needed. Similarly, `LocalDate`, `LocalDateTime`, and `ZoneId` are designed as immutable value types in the JDK.

**Immutability of a timestamp differs from purity of the time source:** `Instant.now()` still reads the environment clock. A pure function should receive an `Instant` value already obtained at the effectful boundary.

## 14. `ByteBuffer`: Read-Only Is Not Necessarily a Snapshot

`ByteBuffer.asReadOnlyBuffer()` forbids editing contents through that view, yet **does not detach backing storage**:

~~~java
import java.nio.ByteBuffer;

byte[] bytes = {1, 2, 3};
ByteBuffer buffer = ByteBuffer.wrap(bytes);
ByteBuffer readOnly = buffer.asReadOnlyBuffer();

bytes[0] = 99;

System.out.println(readOnly.get(0)); // 99
~~~

Create a snapshot of the **remaining bytes** without changing the source's `position`:

~~~java
import java.nio.ByteBuffer;
import java.util.Objects;

static ByteBuffer readOnlySnapshot(ByteBuffer source) {
    Objects.requireNonNull(source, "source");

    ByteBuffer view = source.asReadOnlyBuffer();
    byte[] snapshot = new byte[view.remaining()];
    view.get(snapshot);

    return ByteBuffer.wrap(snapshot).asReadOnlyBuffer();
}
~~~

The returned buffer holds a private array unexposed externally, so later changes in `source` do not alter the snapshot's contents. However:

- `position`, `limit`, and `mark` of a `ByteBuffer` **remain mutable**, even if the buffer is content-read-only.
- `slice`, `duplicate`, and `asReadOnlyBuffer` are views sharing underlying data unless copied.
- Copying large/direct buffers incurs memory and CPU costs; ownership/lifecycle should be defined.
- Do not treat a `ByteBuffer` as an absolute immutable value object merely because bytes cannot be written via the API.

When long-term content storage is needed, a byte-snapshot type with indexed accessors or copy-returning methods can offer a clearer contract than returning a `ByteBuffer`.

## 15. Maps Containing Lists Need Copying at Every Mutable Layer

Suppose we receive a table of group names → permissions:

~~~java
Map<String, List<String>> permissions = ...;
~~~

`Map.copyOf(permissions)` makes the outer Map unmodifiable but does not copy the inner Lists.

One way to separate both structural layers:

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

static Map<String, List<String>> snapshotPermissions(
        Map<String, ? extends List<String>> source
) {
    Objects.requireNonNull(source, "source");

    Map<String, List<String>> copy =
            new LinkedHashMap<>();

    for (var entry : source.entrySet()) {
        String group = Objects.requireNonNull(
                entry.getKey(), "group"
        );
        List<String> rights = Objects.requireNonNull(
                entry.getValue(), "rights"
        );
        copy.put(group, List.copyOf(rights));
    }

    return Collections.unmodifiableMap(copy);
}
~~~

This is deep enough for `Map<String,List<String>>` because `String` is immutable, the outer Map is copied, and inner Lists are copied. `LinkedHashMap` preserves insertion order when needed; `Map.copyOf` does not promise a deterministic iteration order for business logic.

Cautions:

- `Collections.unmodifiableMap(copy)` is safe here **because `copy` is private, with no external mutable alias retaining it**.
- `Map.copyOf(source)` **does not** make value Lists immutable.
- If values are `List<MutablePermission>`, individual elements must also be snapshotted.
- If the source is mutated concurrently during iteration, the copy can be inconsistent.
- For Maps from sources containing null keys/values, explicitly reject them or model missing values before copying.

## 16. Mutable Keys Break `HashMap`, `Set`, and Caches

To serve as a key, an object must maintain stable `equals/hashCode` across the fields participating in key computation.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> tags) {}

List<String> tags =
        new ArrayList<>(List.of("A"));

BadKey key = new BadKey(tags);

Map<BadKey, String> cache = new HashMap<>();
cache.put(key, "computed");

tags.add("B"); // Key modified content participating in hash/equals.

// Stable key lookup is no longer guaranteed:
System.out.println(cache.get(key));
~~~

Fix by:

~~~java
import java.util.List;

record GoodKey(List<String> tags) {
    GoodKey {
        tags = List.copyOf(tags);
    }
}
~~~

With a List of immutable `String`s, `GoodKey` preserves stable hash/equality. If elements are `MutableItem`, a structural list copy alone is insufficient.

With `TreeMap`/`TreeSet`, mutating a key across fields used by `Comparator`/natural order can also break ordering invariants. Meanwhile, **mere `hashCode` collisions do not mean `HashMap` returns the wrong entry**: the Map still uses `equals` to distinguish keys.

## 17. Copy Before Validating to Check the Same Snapshot

A constructor accepting an external list often needs to validate size, contents, and relationships among elements. If you validate **on a mutable source** and then store that very source, conditions may cease to hold once the caller mutates it.

Counterexample:

~~~java
// Wrong idea if keeping the mutable alias:
// if (input.size() <= 100) {
//     this.items = input;
// }
~~~

The caller can add elements immediately after passing the `size()` check; the "validated" object now holds more than 100 items.

A clean pattern:

~~~java
import java.util.List;
import java.util.Objects;

static List<String> validatedSnapshot(
        List<String> input
) {
    List<String> snapshot =
            List.copyOf(Objects.requireNonNull(input));

    if (snapshot.size() > 100) {
        throw new IllegalArgumentException(
                "Maximum 100 elements");
    }

    for (String value : snapshot) {
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "Element must not be blank");
        }
    }

    return snapshot;
}
~~~

We use **the exact same snapshot** for both validating and storing/returning. Once `List.copyOf` succeeds and the source was not mutated during copying, external changes will not affect the result.

**Yet "copy first" is not a silver bullet for every race:**

- If another thread mutates the source **while copying is in progress**, `List.copyOf` on an ordinary mutable collection does not promise an atomic snapshot.
- If the list contains `MutableItem`, checks on element objects can still be affected by external aliases.
- If input is huge, unbounded copying before enforcing limits is a memory risk; the ingress layer must bound trusted sizes and streams.
- If fields come from multiple independent sources, you need a mechanism to capture a **version-consistent snapshot** when the business requires it.

Do not use defensive copying as a way to avoid designing concurrency.

## 18. Multi-Threading: Immutability After Publication Differs from Atomicity During Snapshotting

A mutable `ArrayList` modified concurrently while `List.copyOf` runs can yield inconsistent results or throw exceptions. The snapshot **once created** may be immutable, yet creating it still reads the source.

If the source is a `Collections.synchronizedList`, you can capture under the same lock:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> shared =
        Collections.synchronizedList(
                new ArrayList<>()
        );

// Assumes other threads interact only through shared
// and do not mutate the backing list via another alias.
List<String> snapshot;

synchronized (shared) {
    snapshot = List.copyOf(shared);
}
~~~

Locks help only when **all writers** use the same synchronization protocol. A thread keeping an alias to the backing `ArrayList` and mutating it outside the wrapper can still break consistency.

### Publishing an Immutable Snapshot via `AtomicReference`

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record ShippingRule(String region, int rate) {}

AtomicReference<List<ShippingRule>> active =
        new AtomicReference<>(List.of());

List<ShippingRule> next = List.of(
        new ShippingRule("A", 10),
        new ShippingRule("B", 15)
);

// next is immutable, and every ShippingRule is immutable.
active.set(List.copyOf(next));

// A reader grabs the whole reference to one snapshot.
List<ShippingRule> observed = active.get();
~~~

`AtomicReference.set/get` swaps **the entire snapshot reference** under the Java Memory Model. Readers do not need to mutate the published list and can continue using the old snapshot while the publisher builds a new snapshot.

If rules consist of three collections that must be consistent at the same revision, do not publish three separate `AtomicReference`s and expect a reader to always see matching versions. Bundle all three into a **single immutable snapshot record** and publish **one reference**.

### Frequently Overlooked Limits

- `ConcurrentHashMap` permits concurrent access, yet iterating over it does not by default deliver an atomic transaction snapshot.
- `CopyOnWriteArrayList` suits read-heavy, write-rare cases; each write can copy the internal array, and iterators have snapshot semantics.
- `Collections.unmodifiableList` does not make the backing list thread-safe.
- `List.copyOf` does not replace synchronization for sources being mutated concurrently.
- Immutability of **snapshot contents** does not guarantee correctness of subsequent **I/O transactions**.

## 19. Mutable Builders and the Moment of "Freezing"

In many designs, constructing an object using local mutation is completely normal. What matters is **not exposing mutable state outward when publishing**.

~~~java
import java.util.ArrayList;
import java.util.List;

final class CartBuilder {
    private final List<String> items = new ArrayList<>();

    CartBuilder add(String value) {
        items.add(value);
        return this;
    }

    List<String> buildSnapshot() {
        return List.copyOf(items);
    }
}
~~~

~~~java
CartBuilder builder = new CartBuilder();

builder.add("A");
List<String> first = builder.buildSnapshot();

builder.add("B");
List<String> second = builder.buildSnapshot();

System.out.println(first);  // [A]
System.out.println(second); // [A, B]
~~~

If `buildSnapshot()` merely returned `Collections.unmodifiableList(items)`, `first` would be a **live view**, and after adding B it would display `[A, B]`. That breaks the snapshot contract.

A behaviorally pure function can still use an internal `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> doubled(List<Integer> input) {
    List<Integer> result = new ArrayList<>();

    for (int x : input) {
        result.add(x * 2);
    }

    return List.copyOf(result);
}
~~~

Mutation in `result` is **local with no external aliases**, and the returned result cannot be modified. With a stable input, the computation is observationally pure. This is a pragmatic trade-off: using **temporary** mutation to build data efficiently while keeping the API immutable.

## 20. Ownership: When to Copy and When Sharing Is Fine

An API should clarify who **owns the data** and who **holds permission to mutate**.

| Model | Meaning | Risk |
| --- | --- | --- |
| Borrowed mutable view | Multiple parties view the same modifiable data | Aliasing, races, update ordering |
| Read-only live view | Caller cannot edit via view; owner can still mutate | Not a snapshot; values change |
| Owned immutable snapshot | Caller cannot mutate published data | Copy cost if inputs are large |
| Transfer ownership | Caller hands over ownership and promises not to mutate | Java lacks general compiler-enforced ownership types |
| Persistent immutable structure | Versions share **immutable** nodes | Needs suitable library/structure |
| Copy-on-write | Writes create new version; reads rarely copy | High cost if writes are frequent |

A public API across modules/teams is usually safer when **enforcing snapshots by contract**. Omit copies only when alias restrictions or ownership bounds are genuinely enforceable.

### Do Not Equate "Returning a Reference" with "Dangerous"

Returning an internal `List<String>` created via `List.copyOf` is content-safe when `String` is immutable and no structural mutation paths remain. There is no need to allocate a new List on **every getter call**.

Conversely, if an internal field is a `byte[]` or mutable `Date`, returning the reference directly exposes write access; cloning or changing the API is necessary. **Copying on input or output must fit the actual data type**, rather than blindly copying every object.

## 21. How Does Defensive Copying Affect Performance?

Copying a collection of `n` elements typically takes `O(n)` time to iterate/copy structure and `O(n)` extra memory for references. For deep-copying a graph, costs depend on total objects copied and relationship complexity.

Example of a getter API always allocating a new copy:

~~~java
import java.util.Arrays;

byte[] snapshot() {
    return Arrays.copyOf(
            internalBytes,
            internalBytes.length
    );
}
~~~

If `internalBytes` is a 50 MB array and a request calls the getter 20 times, each call creates another temporary 50 MB copy (unless the JVM or architecture performs very specific optimizations). This can increase heap/GC pressure.

Optimization options by access pattern:

- **Infrequent reads needing the whole snapshot:** copy-on-get can fit.
- **Frequent reads:** consider exposing an element-by-element read interface, snapshot iterator, or a once-built immutable value model.
- **Rare writes, heavy reads:** use copy-on-write or persistent immutable structures.
- **Large data where only a few fields are needed:** map to a snapshot DTO **containing only the needed parts**.
- **Cannot copy on every request:** design explicit ownership/lifecycle or synchronized access protocols.

Never optimize by exposing a mutable array if the consequence is silent data corruption or data leaks. Benchmark realistic workloads—including GC overhead and retained memory, not just the micro-cost of a tiny `clone`—before deciding.

## 22. Structural Sharing and Persistent Data Structures

An immutable data structure **does not necessarily have to copy everything** when "updating" one element. **Persistent data structures** can create a new version while **sharing already-immutable nodes** with the old version.

~~~text
Version 1: [A]---[B]---[C]---[D]
                  \
Version 2:         [B']---[C]---[D]

Only nodes along the modified path need replacing
(per the design of the specific structure).
~~~

The diagram above is conceptual, not a fixed pointer layout for every persistent list/tree.

Potential advantages:

- Avoids deep-copying all data on small changes.
- Keeps multiple versions for diffing, undo/redo, or snapshots.
- Easy to share across threads **when all nodes are genuinely immutable**.

Trade-offs:

- Extra objects/nodes and structure-specific lookup/update operations.
- Retaining references to old versions can keep memory from being freed.
- Conversion cost to/from mutable Java APIs can be significant.
- If a `MutableItem` is accidentally placed inside, structural sharing shares **a source of mutation** and is no longer safe.

**Structural sharing is safe only when shared parts cannot be mutated.** It is never an excuse to let multiple snapshots reference a mutable `ArrayList`.

## 23. `clone`, Copy Constructors, Serialization: Choose Methods with Clear Contracts

Common copying techniques:

| Approach | Advantage | Caveats |
| --- | --- | --- |
| `array.clone()` | Concise for primitive arrays | For `object[]`, copies only element references |
| `Arrays.copyOf` | Can choose length; works for arrays | Still shallow for object elements |
| `new ArrayList<>(source)` | Copies List structure | Result is still mutable |
| `List.copyOf(source)` | Unmodifiable structural snapshot | Does not deep-copy elements; forbids null |
| `Collections.unmodifiableList(source)` | Returns unmodifiable-through-view wrapper | Does not detach mutable source |
| Copy constructor | Explicitly states fields to copy | Must update when model changes |
| Static snapshot factory | Can validate and normalize | Needs clear naming/contract |
| `clone()` on objects | Reusable if class defines it properly | Not deep copy by default; hard to manage graphs |
| Serialization round-trip | Can copy supported graphs | Heavy, security risks, not a general deep-copy API |

**Do not use serialization as a "handy" deep clone for untrusted data**, or for graphs containing live resources, custom classes, and sensitive data. Deserialization carries its own attack surface, and what gets copied depends on serializer formats/contracts.

If your data has ten fields and only two are mutable, an explicit copy constructor handling those two fields is often **easier to audit and faster** than blind deep cloning.

## 24. Returning a Live View Is Sometimes Intentional, Yet Must Be Named and Contracted

Not every live view is wrong. A UI system may need a read-only list **reflecting updates immediately** when the model changes. In that case `Collections.unmodifiableList` can serve the goal, provided the API states it is a *live view*.

~~~java
final class LiveDashboard {
    private final List<String> internal =
            new java.util.ArrayList<>();

    // Live view: callers cannot edit via result,
    // yet observe updates from owner.
    List<String> liveItems() {
        return java.util.Collections.unmodifiableList(
                internal
        );
    }

    // Snapshot: preserves contents at call time.
    List<String> snapshotItems() {
        return List.copyOf(internal);
    }
}
~~~

Both methods above are sequential examples and **do not guarantee thread safety** if `internal` is concurrently written/read. Supporting concurrency requires a separate protocol.

Never name a getter `snapshotItems()` when it returns a live view, or claim an API is immutable while letting someone mutate the underlying List via another alias.

### When Copy-on-Get Without Caller Modification Is Needed

If an internal List is mutable yet a snapshot must be returned, `List.copyOf(internal)` copies the structure (unless the source is already suitably unmodifiable and reused by the implementation) while blocking caller edits. `new ArrayList<>(internal)` also detaches structure, yet the result is **mutable**; if the contract lets callers edit their own copy, that is a valid option.

## 25. Security: Immutability Is Not Encryption or Zeroization

Some byte arrays hold tokens, keys, or credentials. Defensive copying prevents one caller from mutating another object's payload, yet:

- **Copying creates extra copies of sensitive data in memory.** That is a security/retention cost to weigh.
- Even if you call `Arrays.fill(secret, (byte)0)` on one array, **other copies** created by the JVM/libraries may remain. You cannot guarantee all copies of a secret were wiped from the heap.
- `String` is immutable yet often awkward when secrets must be scrubbed from memory; type selection must follow security requirements.
- A getter returning a copied `byte[]` still **discloses contents to the caller** if the caller lacks read authorization. Copying prevents internal tampering, **not unauthorized access**.
- Never log `Arrays.toString(secretBytes)` or serialize sensitive data just to debug defensive copying.

A secure API combines **access control, data lifetimes, authorization, and logging policies**, not just immutability/defensive copying. For off-heap native/library buffers, resource ownership and release contracts are also required.

## 26. Testing Defensive Copying: Do Not Check Only Right After Construction

If you only test:

~~~java
List<String> original = new ArrayList<>(
        List.of("A")
);

ShoppingCartSnapshot cart =
        new ShoppingCartSnapshot(original);

assert cart.items().equals(List.of("A"));
~~~

the test has not proven the constructor **did not retain a mutable alias**. A buggy implementation storing `original` directly would still pass.

A strong test suite must actively "attack" both directions:

### Test A: Mutate Input After Passing It In

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> callerList =
        new ArrayList<>(List.of("A"));

ShoppingCartSnapshot snapshot =
        new ShoppingCartSnapshot(callerList);

callerList.add("B");

if (!snapshot.items().equals(List.of("A"))) {
    throw new AssertionError(
            "Snapshot affected by mutable input");
}
~~~

### Test B: Attempt to Mutate Value Returned by Getter

~~~java
boolean rejected = false;

try {
    snapshot.items().add("C");
} catch (UnsupportedOperationException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError(
            "Getter exposed mutable List");
}
~~~

Here we defined the getter to return an **unmodifiable List**, so rejecting mutations is part of the contract. If an API intentionally returns an **independent mutable copy**, the test should mutate the copy and verify the object's state stays unchanged; do not force every getter to throw exceptions.

### Test C: Array Getter Must Return a Copy

~~~java
PayloadSafe p = new PayloadSafe(
        new byte[] {10, 20, 30}
);

byte[] returned = p.bytes();
returned[0] = 99;

if (p.bytes()[0] != 10) {
    throw new AssertionError(
            "Getter exposed internal array");
}
~~~

### Test D: Nested Collections

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> rights =
        new ArrayList<>(List.of("READ"));

Map<String, List<String>> input =
        new HashMap<>();

input.put("admin", rights);

Map<String, List<String>> snapshot =
        snapshotPermissions(input);

rights.add("WRITE");
input.remove("admin");

if (!snapshot.get("admin").equals(
        List.of("READ"))) {
    throw new AssertionError(
            "Nested snapshot retained mutable alias");
}
~~~

**Code layout note:** `ShoppingCartSnapshot`, `PayloadSafe`, and `snapshotPermissions` were defined in earlier sections. These short tests are snippets **placed alongside the corresponding classes or inside same-package tests**, not standalone files that compile if copied verbatim in isolation.

## 27. Property-Based Testing for Immutability Across Arbitrary Mutations

Instead of testing a single `ArrayList` containing `["A"]`, we can generate many lists and many mutation sequences, then assert **the snapshot remains unchanged**.

A general property:

\[
\forall xs,\; \forall m,\quad
\operatorname{snapshot}(xs)
=
\operatorname{snapshot}(m(xs))
\quad\text{if }m\text{ mutates only the source after the snapshot was created}.
\]

To avoid ambiguity, state it concretely:

- Create a mutable `source` with contents `xs`.
- Call `snapshot = List.copyOf(source)`.
- Capture `expected = List.copyOf(snapshot)`.
- Mutate `source` via add/remove/clear/set within valid bounds.
- Verify `snapshot.equals(expected)`.

A jqwik 1.x example in the test source set, once jqwik is configured with JUnit Platform:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.List;

class DefensiveCopyProperties {

    @Provide
    Arbitrary<List<Integer>> numbers() {
        return Arbitraries.integers()
                .between(-100, 100)
                .list()
                .ofMinSize(0)
                .ofMaxSize(30);
    }

    @Property(tries = 200)
    void sourceMutationDoesNotChangeSnapshot(
            @ForAll("numbers") List<Integer> initial
    ) {
        List<Integer> mutable =
                new ArrayList<>(initial);

        List<Integer> snapshot =
                List.copyOf(mutable);

        List<Integer> expected =
                List.copyOf(snapshot);

        mutable.add(999);
        mutable.clear();

        if (!snapshot.equals(expected)) {
            throw new AssertionError(
                    "Source mutation leaked into snapshot");
        }
    }

    @Property(tries = 200)
    void snapshotCannotBeModifiedViaGetter(
            @ForAll("numbers") List<Integer> initial
    ) {
        List<Integer> mutable =
                new ArrayList<>(initial);

        ShoppingCartForIntegers cart =
                new ShoppingCartForIntegers(mutable);

        boolean rejected = false;
        try {
            cart.items().add(999);
        } catch (UnsupportedOperationException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError("Getter mutable");
        }
    }

    record ShoppingCartForIntegers(
            List<Integer> items
    ) {
        ShoppingCartForIntegers {
            items = List.copyOf(items);
        }
    }
}
~~~

This property tests **structural copying of `List<Integer>`**, where `Integer` is immutable. If a list holds mutable items, the generator must construct mutable objects and actively mutate **item contents after copying** to test deep-copy boundaries. Never just crank up `tries` and assume deep aliasing was tested.

### Shrinking Must Preserve the Aliasing Scenario

If a bug occurs only with a two-level `List<List<Integer>>`, the shrinker must not "shrink" down to a List of immutable `Integer`s and conclude the bug disappeared. A useful minimal counterexample is:

~~~text
source = [[1]]
snapshot = shallowCopy(source)
source[0].add(2)

expected snapshot = [[1]]
actual snapshot   = [[1, 2]]
~~~

This is a **small counterexample that still preserves the mutable alias at the nested level**. Property-test shrinkers must preserve the failure-triggering condition, not merely minimize element count.

### Passing Tests Do Not Prove Thread Safety

Tests mutating inputs **after the constructor returns** verify aliasing over sequential time. They do not prove copying while another thread mutates the source is an atomic snapshot. Concurrency needs dedicated tests and synchronization design; thread safety cannot be inferred from 200 sequential trials.

## 28. JavaScript/TypeScript: Similar Shallow Immutability Risks

Although the lesson's main examples use Java 17, aliasing is a cross-language concept. In JavaScript:

~~~ts
type MutableLine = {
  sku: string;
  quantity: number;
};

const line: MutableLine = {
  sku: "A",
  quantity: 1
};

const source = [line];
const shallow = [...source];

line.quantity = 5;

console.log(shallow[0].quantity); // 5
~~~

Spread `[...source]` creates a new array but **does not copy element objects**.

`Object.freeze` is likewise shallow:

~~~ts
const order = Object.freeze({
  metadata: { note: "old" }
});

order.metadata.note = "new";

console.log(order.metadata.note); // "new"
~~~

In TypeScript, `Readonly<T>` checks properties at the **static type level**, yet does not freeze anything at runtime nor deep-freeze the graph.

A domain snapshot design:

~~~ts
type MutableItem = {
  sku: string;
  quantity: number;
};

type ItemSnapshot = Readonly<{
  sku: string;
  quantity: number;
}>;

function snapshotItems(
  source: readonly MutableItem[]
): readonly ItemSnapshot[] {
  const copy = source.map(item =>
    Object.freeze({
      sku: item.sku,
      quantity: item.quantity
    })
  );

  return Object.freeze(copy);
}
~~~

Items in the example contain only string/number, so copying each field suffices. If items contain nested objects, continue handling nested data. `structuredClone` can copy many supported types yet is not automatic "deep immutability"; it has limits with certain objects/functions/resources and cloned results remain mutable. Thus you must **copy and then control write permissions**, not just pick a cloning API.

## 29. Common Confusions

| Confusion | Accurate understanding |
| --- | --- |
| "`final List` means the list cannot change." | Final holds the field reference; it does not lock List contents. |
| "No setters means the object is immutable." | Constructor/getter can expose mutable aliases. |
| "`Collections.unmodifiableList` is a snapshot." | It can be a live view over a mutable source. |
| "`List.copyOf` always creates a new instance." | It may reuse a suitable unmodifiable List. |
| "`List.copyOf` deep-copies elements." | It copies structure, not deep copies of items. |
| "Records are always deeply immutable." | Array/List/Date fields can still be mutable. |
| "Getters must always copy Lists." | If both List and items are immutable, returning directly is usually safe. |
| "Getters returning arrays are fine if the field is final." | Callers can mutate the array via the reference. |
| "`byte[].clone()` gives value equality." | Default array equals/hashCode rely on identity. |
| "Cloning a 2D array is a deep copy." | Cloning the outer array still shares rows. |
| "Read-only `ByteBuffer` detaches backing array." | View can still see data modified via another alias. |
| "Copy before validate solves races." | Not if the source is mutated **during copying**. |
| "`AtomicReference` makes all fields atomic together." | Swaps one reference; multi-field consistency needs a joint snapshot. |
| "`Map.copyOf` protects every List value." | Mutable List values remain shared. |
| "Pure functions cannot use mutation." | Un-leaked local mutation can satisfy observational purity. |
| "Snapshots are always cheap." | Repeatedly copying large data taxes heap/GC. |
| "Copy-on-write/persistent means no need to check items." | Sharing mutable items still introduces alias risks. |
| "Copying grants callers access control over secrets." | Copying prevents internal tampering, not access control checks. |
| "Clearing one byte array wipes all secrets." | Other copies may linger in memory. |
| "Every `AutoCloseable` can be deep-cloned for caching." | Live resources need dedicated lifecycles/ownership. |

## 30. Checklist for Designing Immutable Data APIs

Before publishing a data type, review:

1. **What immutability must be protected?** Only collection structure or entire contents?
2. **Which fields are mutable?** Arrays, `Date`, `Calendar`, `Buffer`, `List`, `Map`, custom models...
3. **Whose data is the constructor receiving?** Can callers keep mutating it?
4. **Is a snapshot taken immediately on input?** Is data copied into private ownership?
5. **Do you validate on the exact snapshot you store?** Avoid validating the source and then storing an alias.
6. **What do getters return?** Immutable value, unmodifiable snapshot, mutable copy, or live view?
7. **Does any getter expose an internal mutable reference?** If yes, change the API or copy.
8. **Are elements/nested maps mutable?** Copy enough layers that can be modified.
9. **Are there mutable aliases via static/cache/builders?** Avoid leaks via side paths.
10. **Are `equals`/`hashCode` stable?** Especially for arrays and Map keys.
11. **Do multiple threads mutate the source during copying?** Synchronization/atomic snapshots are required.
12. **Is the data very large?** Set budgets, measure allocation/GC, and consider structural sharing.
13. **Is there sensitive data?** Copying does not replace authorization or zeroization.
14. **Are there closeable resources?** Design separate lifecycles rather than mechanically cloning.
15. **Are mutation tests written in both directions?** Mutating input after construction, mutating getter output, mutating nested elements.
16. **Are there regression tests from real aliasing bugs?** Favor small, reproducible counterexamples.

## 31. Applied Exercises

**Exercise 1 — `final` references.** Explain why a `private final List<String> items` field can still have its contents changed if the constructor stores the input directly.

**Exercise 2 — Copy on input.** Write a class holding `List<String>`. Caller appends elements to the original List after object creation. Ensure the object still displays the old data.

**Exercise 3 — Unmodifiable view.** Use `Collections.unmodifiableList(original)` and then mutate `original`. Why does the view see changes even though `view.add(...)` is forbidden?

**Exercise 4 — `List.copyOf`.** Distinguish `new ArrayList<>(source)`, `List.copyOf(source)`, and `Collections.unmodifiableList(source)`.

**Exercise 5 — Nullable collections.** What happens with `List.copyOf(Arrays.asList("A", null))`? If the business allows missing values, how should it be modeled?

**Exercise 6 — Records with arrays.** Create `record Payload(byte[] bytes)` copying on input/output. Why shouldn't default array `equals` be assumed to compare by content?

**Exercise 7 — Two-dimensional arrays.** Given `int[][]`, explain why `matrix.clone()` is insufficient; write `copyMatrix` copying each row.

**Exercise 8 — Mutable objects in a List.** Does `List.copyOf(List<MutableLine>)` protect the quantity of each item? Choose how to create `LineSnapshot`.

**Exercise 9 — `Date`.** Write a getter returning a copy of `java.util.Date`, and replace it in a modern API version using `Instant`.

**Exercise 10 — `ByteBuffer`.** Given a writable `ByteBuffer` and a read-only view over the same backing array, mutate the source and explain the output; create a memory-detached read-only copy.

**Exercise 11 — Map containing Lists.** Design `snapshotPermissions(Map<String,List<String>>)` thoroughly enough that callers can mutate source Maps and Lists without changing the snapshot.

**Exercise 12 — Cache keys.** `record Key(List<String> tags)` is inserted into a `HashMap`, and then the caller mutates the List. Why can finding the entry fail? Fix the constructor.

**Exercise 13 — Builder.** `build()` returns `Collections.unmodifiableList(builder.items)`. After the builder adds new items, how does the previous snapshot change? Rewrite it.

**Exercise 14 — Validation timing.** Why should you avoid checking `input.size() <= 100` and then storing `input` itself? Explain the role of snapshotting before validation.

**Exercise 15 — Concurrency.** Does `List.copyOf(sharedArrayList)` guarantee an atomic snapshot if another thread is mutating the source? Propose two better designs.

**Exercise 16 — Persistent data.** Why is structural sharing safe only if shared nodes are immutable? Compare cost with full deep copying.

**Exercise 17 — API design.** A 50 MB array getter is called 20 times. State the trade-off of copying every time, and an approach to avoid leaking data without always copying the whole array.

**Exercise 18 — Property testing.** Write a property generating `List<Integer>`, snapshotting, and mutating the source with add/clear. Why does this test not prove deep immutability for `List<MutableItem>`?

**Exercise 19 — Security.** Copying a secret array prevents internal mutation, yet does it prevent the secret from being disclosed or guarantee zeroization? Explain.

**Exercise 20 — Architecture.** Design an order model holding immutable items, an avatar byte array, an `Instant` timestamp, and permissions as `Map<String,List<String>>`. Specify where to copy in constructors/getters and where copying can be avoided.

### Reference Hints

1. `final` only locks the reference; a mutable List can be mutated via aliases.
2. `List.copyOf(input)` in constructor, `String` elements are immutable; getter returns snapshot.
3. The wrapper disallows edits via the view yet still reflects the live backing list.
4. `ArrayList` copies structure yet is mutable; `List.copyOf` copies unmodifiable structure; `unmodifiableList(source)` is a live view.
5. Throws `NullPointerException`; use an explicit missing-value representation like `Option`/`Optional` or another contract type.
6. Clone on input/output; arrays default to identity comparison, use `Arrays.equals/hashCode` for content.
7. Outer `clone` shares rows; must copy each `int[]`.
8. No; create value objects from needed fields and then `List.copyOf`.
9. `new Date(stored.getTime())`; `Instant` is an immutable value.
10. Read-only view still shares backing storage; for a snapshot, copy bytes and create a read-only buffer over the copy.
11. Copy outer Map and inner Lists (`String`s are already immutable); expose only a wrapper over the copied Map.
12. Key's hash/equality changes after `put`; copy List structure in compact constructor.
13. Old "snapshot" shows new items because it is a live view; use `List.copyOf(items)` in `build()`.
14. Alias allows mutation after check; use one snapshot to validate and store, though concurrency still needs a protocol.
15. No; share a lock and copy, or publish immutable snapshots via `AtomicReference`.
16. Immutable nodes share safely; full deep cloning burns CPU/memory.
17. Copy-on-get taxes heap/GC; provide selective read accessors or suitable immutable value snapshots.
18. Only tests structural copying of `List<Integer>`; must actively mutate nested items to test deep copying.
19. No; other copies may exist, and read authorization and retained memory must be managed.
20. Immutable item records: `List.copyOf`; `byte[]` cloned two-way; `Instant` needs no cloning; permissions Map copies Map+Lists per domain rules.

## 32. Summary: Defensive Copying Is an Ownership Contract

The entire lesson can be summarized with three questions:

~~~text
When RECEIVING data:
  Does anyone still hold a mutation path to this object?
      |
      +-- Yes --> Copy/snapshot the necessary mutable layers.
      '-- No  --> Establish clear ownership before deciding.

When RETURNING data:
  Does the result lead to internal mutable state?
      |
      +-- Yes --> Return a copy, snapshot, or read-only API.
      '-- No  --> Immutable values can be shared safely.

When CONCURRENCY exists:
  Is the snapshot captured/published consistently?
      |
      +-- No  --> Needs synchronization or immutable snapshot protocol.
      '-- Yes --> Readers can reason over stable data.
~~~

**Takeaway:** Defensive copying cuts **mutable aliases** at object boundaries, supporting pure-function design and immutable data, yet must be applied **in the right directions, at the right layers, and under the right contracts**. `Collections.unmodifiableList` may create only a live view; `List.copyOf` protects structure without deep-copying elements; `record` and `final` do not automatically freeze arrays, `Date`, or Buffers. Immutability after copying **does not replace atomic snapshots when multiple threads write concurrently**, nor does it automatically solve memory costs, security, or live resource lifecycles. Good design clearly specifies **ownership, mutable data, capture timing, and observable APIs**, and then tests by trying to mutate both inputs and getter outputs.
