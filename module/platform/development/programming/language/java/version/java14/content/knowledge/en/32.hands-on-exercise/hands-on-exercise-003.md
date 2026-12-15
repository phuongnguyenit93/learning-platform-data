# Data Modeling with Records Using Validation and Defensive Copying

## Objective

When a Java application receives data from an API, form, message queue, database, or another module, we often need an object that **carries validated data and cannot be mutated unintentionally** after creation. A `record` fits this kind of model well, but you must understand that **a record is immutable only at the level of its component references, not automatically deeply immutable**.

For example, `record Order(List<Line> lines) {}` has a `final` `lines` field, but if external code still holds the `ArrayList` passed in, it can mutate the list and change the contents of `Order`. A record `record Blob(byte[] bytes) {}` is even riskier: the array can be modified both **before being passed to the constructor** and **after being retrieved via the accessor**. Therefore, a solid data model requires combining **record + input validation + normalization + defensive copying at the proper depth + invariant testing**.

This hands-on exercise focuses on these skills:

1. Choosing `record` when the model is a **data carrier with a fixed set of components**.
2. Writing a **compact canonical constructor** to validate and normalize arguments.
3. Distinguishing **type validation**, **business validation**, and **overflow checks**.
4. Defensively copying collections with `List.copyOf`/`Map.copyOf`, understanding their `null`-rejection behavior.
5. Copying primitive arrays on **constructor input** and **accessor output**.
6. Understanding that a **shallow copy** does not freeze mutable objects inside a `List`/`Map`.
7. Converting mutable DTOs into immutable record components via a **per-element snapshot** step.
8. Handling `equals`, `hashCode`, and `toString` when a record contains an array.
9. Testing **preserved values**, **intentional external mutation**, **invalid inputs**, and **record invariants**.
10. Compiling and running a complete Java 17+ program; knowing version milestones so Java 14 preview is not confused with current standard syntax.

**Versions:** Records were introduced in **Java 14 as a preview** (JEP 359), remained in preview in Java 15 (JEP 384), and became a **standard feature in Java 16** (JEP 395). This article uses **stable Java 17+ syntax**, compiling without `--enable-preview`. `List.copyOf` and `Map.copyOf` have existed since Java 10 and work normally in current JDKs. Do not use old preview syntax or internal tricks to fake immutability.

## 1. What Does a Record Provide, and What Does It Not Provide?

A record is very concise:

~~~java
record Point(int x, int y) {}
~~~

Java automatically generates the core members:

- Two **private final component fields** corresponding to `x` and `y`.
- A **canonical constructor** accepting parameters `int x, int y`.
- Public accessors `x()` and `y()`, **not generated following the JavaBean `getX()` pattern**.
- `equals(Object)` comparing components per the record contract.
- `hashCode()` and `toString()` derived from the components.
- The record class is `final` and implicitly extends `java.lang.Record`; it cannot extend another application class, though it can implement interfaces.

Example:

~~~java
Point p = new Point(3, 4);
System.out.println(p.x());                     // 3
System.out.println(p.y());                     // 4
System.out.println(p.equals(new Point(3, 4))); // true
~~~

Records are well suited for objects like `Coordinate`, `Money`, `OrderLine`, `DateRange`, `SearchQuery`, `AuditEntry`, or computed result snapshots. They are **not necessarily** suitable if an object has independent identity and many state transitions like an entity with a complex lifecycle.

### 1.1. Shallow immutability, not deep immutability

Consider a record **intentionally missing defensive copying**:

~~~java
import java.util.List;

// Unprotected pattern, do not use as-is for data requiring immutability.
record UnsafeBasket(List<String> items) {}
~~~

What can happen:

~~~java
List<String> source = new java.util.ArrayList<>();
source.add("PEN");
UnsafeBasket basket = new UnsafeBasket(source);

source.add("PAPER");
System.out.println(basket.items().size()); // 2, even though basket was created earlier!
~~~

`items` is a **final reference**, yet it still points to a mutable `ArrayList`. `final` ensures the **field cannot be reassigned**, not that methods on the referenced object are locked down.

With `byte[]`, the issue is similar:

~~~java
record UnsafeBytes(byte[] data) {}

byte[] source = {1, 2};
UnsafeBytes value = new UnsafeBytes(source);
source[0] = 99;       // Mutates data "inside" the record.
value.data()[1] = 88; // The accessor also exposes the original array.
~~~

This is why claiming "records are automatically immutable" is **inaccurate**. The Javadoc describes records as **shallowly immutable**: component references are fixed, while referenced objects can still be mutable.

## 2. Checks Needed at the Data Boundary

For an order line, we may want to guarantee:

- `sku` is **non-null** and **non-empty after normalization**.
- `quantity` must be **greater than 0**.
- `unitPriceCents` must be **non-negative** per the sample rules.
- Money is stored as `long` in the **smallest currency unit**, avoiding `double` for decimal prices.
- The product `quantity × unitPriceCents` must be computed **without silent overflow**.
- Currency, tax, discount, and max order size rules, if any, must be checked **separately**, rather than handled automatically by the record.

One implementation:

~~~java
import java.util.Objects;

// Illustrative snippet: place inside an appropriate Java source file.
record Line(String sku, int quantity, long unitPriceCents) {
    Line {
        sku = Objects.requireNonNull(sku, "sku").strip();

        if (sku.isEmpty() || quantity <= 0 || unitPriceCents < 0) {
            throw new IllegalArgumentException("invalid line");
        }
    }

    long subtotalCents() {
        return Math.multiplyExact((long) quantity, unitPriceCents);
    }
}
~~~

`Objects.requireNonNull` produces a clear error when `sku` is `null`. `strip()` normalizes leading and trailing whitespace (Java 11+) but does not automatically normalize case, Unicode, or item code structure. `IllegalArgumentException` is used for **business validation**.

`Math.multiplyExact((long) quantity, unitPriceCents)` rejects results exceeding `long` with `ArithmeticException`. **Do not simply assign an `int` multiplication to a `long` after multiplying**, because overflow may have already occurred. In this example `unitPriceCents` is already `long`, so casting `(long) quantity` makes the intent explicit; the mathematical result must still be checked.

**Important:** A record valid in primitive types can still be invalid in business logic. Java does not automatically know that `quantity == 0` must be forbidden; the **compact constructor** is where invariants are expressed.

## 3. Canonical Constructor and Compact Canonical Constructor

A record has exactly one **canonical constructor** corresponding to its component list. There are two clear ways to declare it.

### 3.1. Full constructor

~~~java
record UserId(String value) {
    public UserId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("blank id");
        }
        this.value = value.strip();
    }
}
~~~

Here `UserId` is a **package-private record**, and the `public` canonical constructor has access no narrower than the record, so it is valid. For a `public` record, the canonical constructor must have matching visibility, typically `public`.

The full constructor **must explicitly assign** every component field according to definite assignment rules. It is useful for complex logic, though it repeats parameter names and is error-prone when components are added.

### 3.2. Compact constructor

~~~java
record UserId(String value) {
    UserId {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("blank id");
        }
    }
}
~~~

Inside `UserId { ... }`:

1. The parameter `value` is **implicitly declared** from the record header.
2. You can **validate and reassign the parameter** `value` to normalize it.
3. When the compact constructor body completes normally, Java **automatically assigns the normalized parameter** to the corresponding private final component field.
4. **You must not directly assign `this.value`** inside a compact constructor; the JLS treats that as a compile-time error.
5. A compact constructor also **cannot contain `return;`** to skip an assignment step.

**Intentionally invalid example:**

~~~java
// DOES NOT COMPILE: directly assigning a component field in a compact constructor.
record BadId(String value) {
    BadId {
        this.value = value.strip(); // Invalid.
    }
}
~~~

**Fix:** reassign the parameter `value = value.strip();`, and let the compiler generate the final field assignment.

### 3.3. Invariants are more than just `if` conditions

A solid invariant set can include:

- **Not-null:** parameters/reference components must not be null.
- **Range:** `quantity > 0`, `price >= 0`, `from <= to`.
- **Normalization:** `strip()`, code standardization, unifying timezone/units per policy.
- **Cross-component:** total quantity does not exceed quota, start date is not after end date.
- **Safe representation:** defensive copying before final components are assigned.
- **Consistency:** methods like `subtotalCents()` handle overflow rather than silently wrapping.

**Do not overuse:** Throwing exceptions in a constructor is appropriate when data has no valid interpretation. If user input frequently fails validation, validate at the API/UI boundary and return structured errors; do not rely on stack traces as UX.

## 4. Defensive Copying of `List` and `Map`

For record components that are collections:

~~~java
record Order(String id, List<Line> lines, Map<String, String> tags) {
    Order {
        id = Objects.requireNonNull(id, "id").strip();

        if (id.isEmpty()) {
            throw new IllegalArgumentException("blank order id");
        }

        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("empty order");
        }

        tags = Map.copyOf(tags);
    }
}
~~~

`List.copyOf` and `Map.copyOf` return **unmodifiable** collections representing a **snapshot of membership/entries** at creation time. When the caller later alters the source list or map, the contents of the returned collection **do not change with it**.

Example:

~~~java
List<Line> sourceLines = new ArrayList<>();
sourceLines.add(new Line("PEN", 2, 150));

Map<String, String> sourceTags = new HashMap<>();
sourceTags.put("source", "web");

Order order = new Order("ORD-7", sourceLines, sourceTags);
sourceLines.clear();
sourceTags.put("source", "mobile");

// order still contains the captured line and sourceTag "web".
~~~

### 4.1. Exact guarantees of `copyOf`

| Criterion | `List.copyOf` | `Map.copyOf` |
|---|---|---|
| Can the result be mutated with `add`/`remove`/`put`? | No, `UnsupportedOperationException` | No, `UnsupportedOperationException` |
| Does later structural mutation of the source alter the snapshot? | No | No |
| Does it accept a `null` input collection? | No, `NullPointerException` | No, `NullPointerException` |
| Does it accept `null` elements? | No | Rejects `null` keys and values |
| Does it preserve order? | Follows iteration order of input collection | **Does not guarantee a fixed iteration order** |
| Does it automatically deep-copy contained objects? | **No** | **No** |
| Does it guarantee allocating a new instance every time? | **No**; may reuse an unmodifiable collection | **No**; may reuse an unmodifiable map |

**Subtle point:** `copyOf` is named "copy" because it guarantees a content snapshot, **not because it always creates a List/Map object with a different identity**. If the source is already a suitable unmodifiable implementation, the JDK may return that same object. Therefore, do not use `source != copy` as a QA criterion.

### 4.2. Why not just `Collections.unmodifiableList`?

~~~java
List<String> backing = new ArrayList<>();
backing.add("PEN");

List<String> view = Collections.unmodifiableList(backing);
backing.add("PAPER");

System.out.println(view.size()); // 2
~~~

`Collections.unmodifiableList(backing)` creates an **unmodifiable view**, which still sees mutations made to the **backing list**. It is **not a snapshot**.

To take a snapshot, use:

~~~java
List<String> safe = List.copyOf(backing);
~~~

After creation, changes to the membership of `backing` do not alter `safe`. If the elements inside are mutable, handle them separately as shown in Section 5.

### 4.3. `List.of`, `Arrays.asList`, unmodifiable, and immutable differ

- `List.of(...)` creates an unmodifiable list from the provided elements and rejects null.
- `List.copyOf(collection)` creates a membership snapshot of an existing collection.
- `Arrays.asList(array)` creates a **fixed-size list backed by an array**; `set` can modify elements, and changes to the backing array are reflected in the list.
- `Collections.unmodifiableList(list)` returns an unmodifiable **view**, not a snapshot guarantee over the backing list.
- Neither `List.of` nor `List.copyOf` **freezes individual element objects**.

Distinguish an **unmodifiable collection** (whose element/entry count cannot be changed via collection APIs) from a **deeply immutable object graph** (no internal node can be mutated through external references).

## 5. Shallow Copies Still Allow Element Mutation

Suppose a data source provides a mutable DTO:

~~~java
static final class MutableLine {
    String sku;
    int quantity;

    MutableLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}
~~~

And a record only snapshots the list:

~~~java
record ShallowGroup(List<MutableLine> items) {
    ShallowGroup {
        items = List.copyOf(items);
    }
}
~~~

After creating the record, execute:

~~~java
MutableLine line = new MutableLine("PEN", 2);
List<MutableLine> source = new ArrayList<>();
source.add(line);

ShallowGroup group = new ShallowGroup(source);
source.clear();          // Record still holds 1 element.
line.quantity = 99;      // But that element itself is still mutable!

System.out.println(group.items().get(0).quantity); // 99
~~~

**Why?** `List.copyOf` copies membership, **not cloning `MutableLine`**. Even though you cannot call `group.items().add(...)`, you can still mutate the object held in the list if you have a reference to it.

### 5.1. Converting DTOs into immutable record values

Use a record for the snapshot element:

~~~java
record FrozenLine(String sku, int quantity) {}
record FrozenGroup(List<FrozenLine> items) {
    FrozenGroup {
        items = List.copyOf(items);
    }

    static FrozenGroup fromMutable(List<MutableLine> source) {
        Objects.requireNonNull(source, "source");
        List<FrozenLine> result = new ArrayList<>();

        for (MutableLine line : source) {
            Objects.requireNonNull(line, "line");
            result.add(new FrozenLine(line.sku, line.quantity));
        }
        return new FrozenGroup(result);
    }
}
~~~

Here the `FrozenLine(String, int)` constructor receives components—**both `String` and `int` are immutable in this example's usage**; copying creates **new child objects** instead of retaining `MutableLine`. When `line.quantity` in the source changes, `FrozenLine.quantity()` retains its original value.

**Additional work needed in production:** The `FrozenLine` pattern only illustrates copying. For a genuinely safe domain model, add validation in the constructor (`sku` non-blank, `quantity > 0`), avoid directly copying nested mutable references, and define clear null/duplicate handling policies.

### 5.2. How deep should a deep copy go?

There is no universal `clone()` recipe for every object graph. When a record has:

~~~java
record Report(Map<String, List<MutableLine>> groups) {}
~~~

`Map.copyOf(groups)` **only fixes the map's entries**. The list values and each `MutableLine` remain mutable. To create a stable snapshot:

1. Create a new destination map.
2. For each entry, create a new destination list.
3. For each element, convert it into an immutable value record and validate it.
4. Freeze each list with `List.copyOf`.
5. Freeze the map with `Map.copyOf`.
6. Do not retain any mutable references pointing to state that must remain immutable.

**You do not always need to deep-copy everything:** If leaf values are already immutable—such as `String`, `Integer`, `BigDecimal`, `LocalDate`, or a record designed to be deeply immutable—recreating every object may be unnecessary. Choose copy depth based on **paths that can be mutated externally** and the domain contract.

## 6. For Arrays: Copy Both on Input and on Output

Primitive arrays such as `byte[]` or `int[]` can be mutated even when the field holding them is `final`.

A broken record:

~~~java
record RawPayload(byte[] bytes) {}
~~~

Two exposure paths:

- **At the constructor:** the caller retains `byte[] source`; if assigned directly into the record, mutating `source[0]` mutates the data seen by the record.
- **At the accessor:** the auto-generated `bytes()` accessor returns **the backing field array itself**; the caller can write `payload.bytes()[0] = 99`.

Standard pattern:

~~~java
import java.util.Arrays;
import java.util.Objects;

record Blob(byte[] bytes) {
    Blob {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Blob that
                && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }

    @Override
    public String toString() {
        return "Blob[length=" + bytes.length + "]";
    }
}
~~~

**Explanation:**

1. `bytes = bytes.clone();` in the **compact constructor** copies on input.
2. The compiler then assigns the cloned array to the `final` component field.
3. The `bytes()` accessor returns **a new clone** when the caller reads it.
4. `equals`/`hashCode` use `Arrays.equals`/`Arrays.hashCode` because `byte[]` objects **do not have value equality** by default.
5. `toString()` prints only the length, avoiding dumping the entire binary payload or a meaningless array identity string.

### 6.1. Why are both clones necessary?

If you clone only in the **constructor**, the accessor still exposes the private array. If you clone only in the **accessor**, the caller still retains the array passed to the constructor and can mutate state before any read.

For arrays holding secrets, `clone()` only supports **encapsulation**, not encryption or memory zeroing; security designs must consider allocation and lifetimes of copies.

### 6.2. `Arrays.equals` vs. record equality

Given:

~~~java
record BareBlob(byte[] bytes) {}

BareBlob a = new BareBlob(new byte[]{1, 2, 3});
BareBlob b = new BareBlob(new byte[]{1, 2, 3});

System.out.println(a.equals(b)); // false
~~~

The two arrays have identical contents but **two distinct references**, so the record's auto-generated `equals` compares the reference-type component using `Objects.equals`-equivalent semantics, and `byte[]` defaults to reference equality.

If you want **semantic equality by byte content**, you must **override both `equals` and `hashCode`** as in `Blob`. Overriding `equals` without overriding `hashCode` violates Java's contract when using the record as a key in `HashMap`/`HashSet`.

**Another design option:** represent payloads using an immutable value abstraction with clear semantics instead of placing a raw array in the record header. However, if using `ByteBuffer`, check whether it has a writable view or exposed backing array; `asReadOnlyBuffer()` does not equate to a deeply immutable copy of the backing bytes.

### 6.3. Record copy-equals invariant

The `java.lang.Record` Javadoc requires: if you construct a new record using the results of the old record's accessors, the new record must be **equal** to the old record.

Concept:

~~~java
// General illustrative snippet.
R copy = new R(r.component1(), r.component2());
assert r.equals(copy);
~~~

This is **pseudo-code describing the invariant**; it will not compile with type `R` without declaring a real record. For a record containing an array, if the accessor clones the array while default `equals` compares array identity, the invariant can be broken. That is why `Blob` needs matching `Arrays.equals` and `Arrays.hashCode`.

For a record consisting of `List<Line>` and `Map<String,String>` copied into immutable values, the standard auto-generated `equals`/`hashCode` provide reasonable value semantics.

## 7. Complete, Runnable Java 17 Program

This exercise combines **4 concerns** in one program:

- `Line`: validates each component and checks overflow when computing subtotal.
- `Order`: normalizes ID, snapshots `List`/`Map`, and sums totals safely.
- `Blob`: copies the array in constructor/accessor; equality/hash by content.
- `ShallowGroup` and `FrozenGroup`: demonstrates shallow collection copying and snapshotting mutable elements.

### 7.1. File `RecordDefensiveCopyDemo.java`

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class RecordDefensiveCopyDemo {
    record Line(String sku, int quantity, long unitPriceCents) {
        Line {
            sku = Objects.requireNonNull(sku, "sku").strip();
            if (sku.isEmpty() || quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("invalid line");
            }
        }

        long subtotalCents() {
            return Math.multiplyExact((long) quantity, unitPriceCents);
        }
    }

    record Order(String id, List<Line> lines, Map<String, String> tags) {
        Order {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("blank order id");
            }
            lines = List.copyOf(lines);
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("empty order");
            }
            tags = Map.copyOf(tags);
        }

        long totalCents() {
            long total = 0;
            for (Line line : lines) {
                total = Math.addExact(total, line.subtotalCents());
            }
            return total;
        }
    }

    record Blob(byte[] bytes) {
        Blob {
            bytes = Objects.requireNonNull(bytes, "bytes").clone();
        }

        @Override
        public byte[] bytes() {
            return bytes.clone();
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Blob that
                    && Arrays.equals(bytes, that.bytes);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(bytes);
        }

        @Override
        public String toString() {
            return "Blob[length=" + bytes.length + "]";
        }
    }

    record BareBlob(byte[] bytes) {}

    static final class MutableLine {
        String sku;
        int quantity;

        MutableLine(String sku, int quantity) {
            this.sku = sku;
            this.quantity = quantity;
        }
    }

    record ShallowGroup(List<MutableLine> items) {
        ShallowGroup {
            items = List.copyOf(items);
        }
    }

    record FrozenLine(String sku, int quantity) {}

    record FrozenGroup(List<FrozenLine> items) {
        FrozenGroup {
            items = List.copyOf(items);
        }

        static FrozenGroup fromMutable(List<MutableLine> source) {
            Objects.requireNonNull(source, "source");
            List<FrozenLine> result = new ArrayList<>();
            for (MutableLine line : source) {
                Objects.requireNonNull(line, "line");
                result.add(new FrozenLine(line.sku, line.quantity));
            }
            return new FrozenGroup(result);
        }
    }

    static void check(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=NO_EXCEPTION");
        } catch (IllegalArgumentException | NullPointerException
                 | UnsupportedOperationException ex) {
            System.out.println(
                    label + "=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        List<Line> inputs = new ArrayList<>();
        inputs.add(new Line("  PEN ", 2, 150));

        Map<String, String> tags = new HashMap<>();
        tags.put("source", "web");

        Order order = new Order("  ORD-7  ", inputs, tags);
        inputs.add(new Line("PAPER", 1, 100));
        tags.put("source", "changed");

        System.out.println("orderId=" + order.id());
        System.out.println("lineCount=" + order.lines().size());
        System.out.println("sourceTag=" + order.tags().get("source"));
        System.out.println("totalCents=" + order.totalCents());
        System.out.println("equalOrders=" + order.equals(
                new Order("ORD-7", List.of(new Line("PEN", 2, 150)),
                        Map.of("source", "web"))));

        check("mutateList",
                () -> order.lines().add(new Line("X", 1, 1)));
        check("mutateMap",
                () -> order.tags().put("source", "mobile"));
        check("blankId",
                () -> new Order(" ",
                        List.of(new Line("PEN", 1, 1)), Map.of()));
        check("zeroQuantity",
                () -> new Line("PEN", 0, 100));
        check("nullElement",
                () -> new Order("ok",
                        Arrays.asList((Line) null), Map.of()));

        byte[] original = {1, 2, 3};
        Blob blob = new Blob(original);
        original[0] = 99;
        byte[] leaked = blob.bytes();
        leaked[1] = 88;

        System.out.println("blobBytes=" + Arrays.toString(blob.bytes()));
        System.out.println("blobEqual=" +
                blob.equals(new Blob(new byte[]{1, 2, 3})));
        System.out.println("blobHashEqual=" + (blob.hashCode()
                == new Blob(new byte[]{1, 2, 3}).hashCode()));
        System.out.println("bareBlobEqual=" +
                new BareBlob(new byte[]{1, 2, 3})
                        .equals(new BareBlob(new byte[]{1, 2, 3})));
        System.out.println("blobToString=" + blob);

        MutableLine shared = new MutableLine("PEN", 2);
        List<MutableLine> mutableInput = new ArrayList<>();
        mutableInput.add(shared);

        ShallowGroup shallow = new ShallowGroup(mutableInput);
        FrozenGroup frozen = FrozenGroup.fromMutable(mutableInput);

        mutableInput.clear();
        shared.quantity = 99;

        System.out.println("shallowQuantity=" +
                shallow.items().get(0).quantity);
        System.out.println("frozenQuantity=" +
                frozen.items().get(0).quantity());
    }
}
~~~

### 7.2. Compile and Run

JDK 17+ (Bash or a terminal with `javac`/`java` on `PATH`):

~~~bash
javac --release 17 -encoding UTF-8 RecordDefensiveCopyDemo.java
java RecordDefensiveCopyDemo
~~~

**Verified output at Java 17 source level:**

~~~text
orderId=ORD-7
lineCount=1
sourceTag=web
totalCents=300
equalOrders=true
mutateList=UnsupportedOperationException
mutateMap=UnsupportedOperationException
blankId=IllegalArgumentException
zeroQuantity=IllegalArgumentException
nullElement=NullPointerException
blobBytes=[1, 2, 3]
blobEqual=true
blobHashEqual=true
bareBlobEqual=false
blobToString=Blob[length=3]
shallowQuantity=99
frozenQuantity=2
~~~

### 7.3. Reading the Output as an Invariant Test Suite

**Order group:**

- `orderId=ORD-7`: the constructor normalizes whitespace in `id`.
- `lineCount=1`: after creating the record, a new line was added to the input list, yet `Order.lines` keeps the **creation-time snapshot**.
- `sourceTag=web`: the source map was updated to `changed`, while the record retains the old value.
- `totalCents=300`: `2 × 150`, computed using checked arithmetic.
- `equalOrders=true`: two records have equal components by value; both `List<Line>` and `Map<String,String>` components have the desired equality semantics.

**Disallowed mutation group:**

- `mutateList` and `mutateMap` both throw `UnsupportedOperationException` because accessors return unmodifiable collections.
- `blankId` and `zeroQuantity` throw `IllegalArgumentException` for violating domain rules.
- `nullElement` throws `NullPointerException` from `List.copyOf` because the list contains a null element.

**Blob group:**

- `blobBytes=[1, 2, 3]`: mutating the source array and mutating a copy returned by the accessor **do not alter internal state**.
- `blobEqual=true` and `blobHashEqual=true`: equality/hashing are based on byte content.
- `bareBlobEqual=false`: auto-generated record equality does not compare the contents of two distinct array references.
- `blobToString=Blob[length=3]`: overriding avoids printing raw payload/array identity.

**Deep copy group:**

- `shallowQuantity=99`: the list copied membership but kept the same `MutableLine`; mutating the element changes observed state.
- `frozenQuantity=2`: the factory created a new `FrozenLine` record from snapshot-time values; mutating the input DTO afterward does not affect the frozen value.

**Verification boundary:** This test demonstrates the semantics of records, collections, and arrays. It **does not prove an application is safe against arbitrary concurrent writes or untrusted network data**. A production model still requires domain-specific validation and testing under appropriate conditions.

## 8. Error Design and Input Validation Ordering

### 8.1. Separating invariants across two levels

`Line` is responsible for ensuring **a single line** is valid: SKU, quantity, price. `Order` is responsible for ensuring **an order** is valid: ID, non-empty list, defensive copies of collections.

Avoid duplicating all internal `Line` validation inside `Order` when every element is genuinely an immutable `Line`. However, if `Order` has aggregate rules (maximum line count, total not exceeding a limit, unique SKU codes), those are **Order-level invariants** and should be checked at the appropriate boundary.

Example rule ensuring total does not overflow `long`:

~~~java
// Illustrative snippet inside an Order method.
long total = 0;
for (Line line : lines) {
    total = Math.addExact(total, line.subtotalCents());
}
~~~

If multiplication or addition overflows `long`, the program throws `ArithmeticException`. In a public API, you can translate this error into an appropriate domain message, but **never silently use the wrapped value**.

### 8.2. Should null be checked before or after copying?

Some copying APIs already validate null:

~~~java
lines = List.copyOf(lines);  // NPE if list or element is null.
tags = Map.copyOf(tags);     // NPE if map or key/value is null.
~~~

You can call `Objects.requireNonNull(lines, "lines")` before copying for a clearer error message, though that **does not replace** checking for null **elements inside the collection**. If business rules represent missing data with a different exception, handle it explicitly at the boundary.

**Do not swallow NPEs indiscriminately:** An NPE from API data may need to be converted into an HTTP 400 with a message/field path, but catching every `NullPointerException` in code can mask programming bugs. Design error handling to match the data source.

### 8.3. Normalization must not surprise callers

`strip()` turns `"  PEN "` into `"PEN"`. For product codes, if business rules require preserving whitespace or case sensitivity, do not strip or uppercase without a specification.

With `String`, immutability prevents aliasing, but **normalization is still a business decision**. With `BigDecimal`, comparison, scale, and rounding also require explicit policies when representing money.

## 9. Alternative Modeling Choices

### 9.1. Choose immutable types for record components

Prefer:

~~~java
record Period(java.time.LocalDate from, java.time.LocalDate to) {
    Period {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (from.isAfter(to)) {
            throw new IllegalArgumentException("from > to");
        }
    }
}
~~~

`LocalDate` is immutable; no cloning is needed as with `java.util.Date`. If you use `Date`/`Calendar` or legacy mutable types in a record, you will need defensive copying in both constructor and accessor, or early conversion to Java Time types.

### 9.2. Records with other collections

- `Set.copyOf` provides an unmodifiable set snapshot, but if the input has **duplicates**, set semantics silently discard them; check beforehand if duplicates are forbidden.
- `Map.copyOf` does not guarantee preserving the source's iteration order; if order is part of the contract (e.g., CSV export), choose a representation with deterministic ordering.
- `List.copyOf` preserves iteration order; well suited for ordered order lines.
- If the input is `Map<String, List<Line>>`, copying the map **does not deep-copy the list values**; copy each list before freezing the outer map.

### 9.3. Record with a mutable object component

~~~java
// INTENTIONALLY MISSING DEFENSIVE COPY:
record WrongTime(java.util.Date createdAt) {}
~~~

Even though `createdAt` is a `final` field, a caller can call `setTime(...)` on the original `Date` object or on the object returned by the accessor. To avoid this complexity, consider using `Instant` or `LocalDateTime` with explicit timezone rules.

### 9.4. Do not use a record if the goal is a stateful object with identity and a mutating lifecycle

An entity with state transitions like `DRAFT → APPROVED → SHIPPED`, independent identity, and transaction-bound invariants may not be suited to being forced into a mutable record. A record is well suited to representing a **snapshot** of an entity at a point in time, an output DTO, or value objects, while aggregate/entity logic can live in another class or service.

"Record" does not automatically mean "database row" or lazy-loaded "ORM entity". Check the compatibility of your specific serializer/ORM/framework before using records as persistence models.

## 10. `equals`, `hashCode`, and `toString`: When Are Defaults Enough, When Must You Override?

### 10.1. Cases where auto-generation is appropriate

~~~java
record Line(String sku, int quantity, long priceCents) {}
~~~

If `String` and primitives hold stable values, auto-generated `equals`/`hashCode` are suitable for content-based comparison. Two `Line("PEN",2,150)` instances have value equality.

### 10.2. Cases where arrays require explicit semantics

~~~java
record RawBytes(byte[] data) {}
~~~

Two `RawBytes` constructed from two arrays with equal bytes are not equal by value semantics. Do not assume a record will call `Arrays.equals` for you.

If you override `equals(Object)` using `Arrays.equals`, **you must override `hashCode()` over the same contents**, and perform defensive copying so the hash code remains stable after the record is used as a key in a `HashMap`. A hash code changing because an array was mutated is a very hard logic bug to debug.

### 10.3. Auto-generated `toString` can expose sensitive data

The auto-generated `toString()` may include all component values. If a record holds tokens, personal information, credentials, sensitive pricing, or payload contents, **do not log the entire record** without a redaction policy. Override `toString()` or use structured logging with an allowlist of fields.

For arrays, generated `toString` is rarely useful for reading bytes (it prints an array identity string). `Blob.toString()` demonstrates printing only the length.

### 10.4. Preserving the record copy-equals invariant

For a record whose invariants can be checked, the `java.lang.Record` Javadoc requires the property:

~~~text
If R copy = new R(r.component1(), r.component2(), ...)
then r.equals(copy) must be true.
~~~

When an accessor clones an array, default reference equality can break this condition; hence constructor, accessor, `equals`, and `hashCode` must be designed **consistently**.

## 11. Special Scenarios and Current Considerations

### 11.1. JSON binding, ORM, and frameworks

A record class has a canonical constructor and `component()` accessors, not JavaBeans setters. Some libraries officially support records and invoke the canonical constructor; older libraries or versions may not support them or may look for a no-arg constructor.

Do not assume every framework applies `List.copyOf`/validation identically if it uses reflection, serialization, or bypasses constructors. **Verify your exact framework version and test real serialization/deserialization** before relying on it.

With **Java Object Serialization** when a record implements `Serializable`, the `java.lang.Record` Javadoc states that deserialization of serializable records uses a dedicated mechanism and **the canonical constructor is invoked**; special methods of ordinary serializable classes such as `readObject`/`writeObject` are ignored for records. This is one reason not to mechanically apply the same serialization hooks to classes and records.

### 11.2. Immutability and concurrency

When all components are immutable values, a record is easier to share across threads because its state does not change after construction. However:

- If a component points to a mutable object, the record still has **shared mutable state**.
- Defensive copying at the boundary does not automatically provide transactions or locking for a source being mutated **concurrently during copying**.
- Take snapshots from a consistent source or hold appropriate locks if another thread can mutate the collection **while copying**.
- Do not use a multi-component record as a substitute for concurrency control or database transactions.

`List.copyOf` is a snapshot at the API level; it does not guarantee an atomic read of a source concurrently mutated by other threads.

### 11.3. Serialization and untrusted data

Even though a canonical constructor validates inputs, do not equate a record with a complete sanitizer. Depending on format and framework, network data needs schema validation, size limits, error handling, and security review. For native Java deserialization from untrusted sources, **avoid direct use** or apply strict filtering and limits. A record does not automatically turn an untrusted serialized byte stream into safe data.

### 11.4. Defensive copying has a cost

Cloning a long array or copying a large graph consumes CPU and memory. Do not remove defenses merely because of a microbenchmark when the record acts as a security boundary or critical value object. Instead:

- Choose immutable component types from the start of the design.
- Snapshot once when converting from mutable DTOs into the domain layer.
- Avoid repeated copies when data is already held in an appropriate immutable value abstraction.
- Use other representations when handling large data blocks (streaming, memory-mapped, content-addressed storage).
- Measure real workloads and note whether callers need to access the data repeatedly.

## 12. Code Review Checklist

| Item | Question to answer |
|---|---|
| Record purpose | Is this truly a **value/snapshot**, or an entity needing a mutable lifecycle? |
| Java milestone | Target JDK at least 16 (this lesson uses Java 17+), with no legacy preview flags enabled? |
| Header | Does each component have an appropriate type and semantics? |
| Constructor | Does it validate null/range/cross-field rules? |
| Normalization | Is normalization intentional and consistent? |
| Collections | Is `List.copyOf`/`Map.copyOf` used at boundaries? |
| Elements | Is every element genuinely immutable? |
| Nested graph | Are there deeper mutable lists/maps/arrays? |
| Arrays | Is cloning done in both the constructor **and the accessor**? |
| Equality | If a component is an array, are content equality and hashing handled? |
| Logging | Could `toString` accidentally expose secrets? |
| Numeric safety | Is checked arithmetic used on multiplications/additions that could overflow? |
| Errors | Are invalid inputs reported clearly rather than silently swallowed? |
| Tests | Do tests mutate sources after construction and mutate values returned by getters? |
| Concurrency | Is the source stable while taking the snapshot? |
| Frameworks | Do parsers/ORMs/serializers actually invoke the canonical constructor properly? |
| Schema | Is there a policy for evolving record components when APIs or formats change? |

### Minimum test suite to include

1. Construct the record with valid data and assert components.
2. Pass null, blank, out-of-range, null collection/null element; assert expected error types.
3. Mutate the original `ArrayList`/`HashMap` after record creation; assert the record is unchanged.
4. Call `record.lines().add(...)` or `record.tags().put(...)`; assert rejection.
5. For arrays, mutate the **input** array and the array returned by the **accessor**; assert internal bytes are unchanged.
6. Compare two records with equal values; assert consistent `equals`/`hashCode`.
7. With mutable nested elements, verify shallow copying exposes mutations; fix the design to convert into immutable values.
8. Test total quantities/prices at overflow boundaries without silently allowing overflow.
9. Verify log representations do not print sensitive data.
10. Test framework/JSON/database adapters in the real environment if the application uses them.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Records are automatically deeply immutable" | Mutable components can still change | Design an immutable graph or defensive copy |
| `record R(List<T> x) {}` with `ArrayList` input | Caller can modify the list after creation | `x = List.copyOf(x)` in the compact constructor |
| Only `Collections.unmodifiableList(input)` | View still changes with the backing list | `List.copyOf(input)` when a snapshot is needed |
| `List.copyOf` on mutable DTOs | Membership is unmodifiable, but element fields still change | Convert each DTO into an immutable value record |
| `Map.copyOf` with mutable `List` values | Map cannot change, but list values still mutate | Deep-copy values before freezing the map |
| `List.copyOf` with a null element | Throws `NullPointerException` | Validate/reject null per domain before copying |
| Assuming iteration order of `Map.copyOf` | Output order may change | Use a representation with guaranteed ordering |
| Assuming `copyOf` always creates a new instance | Identity-based assumptions are unguaranteed | Test snapshot contents, not `!=` |
| Cloning arrays only in the constructor | Accessor still leaks the real array | Clone in both directions |
| Cloning arrays only in the accessor | Caller still holds the input array | Clone in the constructor too |
| Keeping auto `equals`/`hashCode` for arrays and expecting content equality | Two arrays have different identities despite identical bytes | Override both `equals` and `hashCode` or change representation |
| Overriding `equals` without `hashCode` | Contract violation, `HashMap`/`HashSet` bugs | Keep `equals` and `hashCode` consistent |
| Assigning `this.component = ...` in a compact constructor | Compile-time error | Reassign the parameter `component = ...` |
| Forgetting to validate components | Record can hold invalid business state | Place invariants in the canonical constructor |
| Computing money with `double` without rounding rules | Decimal representation errors | Use `long` smallest units or `BigDecimal` where appropriate |
| Adding/multiplying `long` without overflow checks | Results can wrap around | `Math.addExact`/`Math.multiplyExact` |
| Logging the entire record | Sensitive data may leak | Controlled `toString`, allowlisted logger fields |
| Thinking `record` runs without preview on Java 14 | Java 14 was preview only | Use Java 16+; this lesson targets Java 17 |
| Using records with unsupported ORMs/serializers | Binding/hydration failures | Check versions and test adapters |
| Using `record` as a DB transaction/concurrency guard | No automatic isolation/locking | Apply separate domain/transaction control |

## 14. Exercises and Solutions

**Question 1.** Why is the following record not deeply immutable?

~~~java
record Profile(List<String> roles) {}
~~~

**Answer:** `roles` is a `final` reference, but it can point to a mutable list. A caller holding the original list can add or remove roles, causing the record to observe changes.

**Question 2.** Write a compact constructor to reject empty/null lists and defend against callers mutating `roles`.

~~~java
record Profile(List<String> roles) {
    Profile {
        roles = List.copyOf(roles);
        if (roles.isEmpty()) {
            throw new IllegalArgumentException("no roles");
        }
    }
}
~~~

`List.copyOf` rejects null lists and null elements; the record holds an unmodifiable membership snapshot.

**Question 3.** Are `Collections.unmodifiableList(input)` and `List.copyOf(input)` identical?

**Answer:** No. The unmodifiable wrapper is only a **view** of the input; mutating the backing list is still visible through the view. `List.copyOf` captures a membership snapshot at creation time.

**Question 4.** Is `record R(byte[] data) {}` automatically safe if the input array is mutated?

**Answer:** No. The field is `final`, but the array is mutable. You need `data = data.clone();` in the constructor and an overridden `data()` returning a clone.

**Question 5.** Why must `equals`/`hashCode` be overridden when using a `byte[]` component and wanting value equality?

**Answer:** Arrays default to identity equality; auto-generated record `equals` based on component equality will not compare individual bytes. Override `Arrays.equals` and `Arrays.hashCode` over the same content to preserve the record contract.

**Question 6.** A list has been copied with `List.copyOf`, but its elements are `MutableLine`. What can still change?

**Answer:** Properties of each `MutableLine` can still be modified through other aliases. `copyOf` does not deep-copy elements. Convert them to immutable `FrozenLine` values before creating the frozen list.

**Question 7.** Is `this.lines = List.copyOf(lines);` allowed inside a compact constructor?

**Answer:** No. The JLS forbids directly assigning component fields inside a compact constructor. Use `lines = List.copyOf(lines);` and let the implicit assignment occur at the end of the constructor.

**Question 8.** When `quantity` is `int` and `priceCents` is `long`, why use `Math.multiplyExact`?

**Answer:** To detect products exceeding `long` with `ArithmeticException` instead of silent overflow. Validation for `quantity > 0` and `priceCents >= 0` must still be handled separately.

**Question 9.** Does `Map.copyOf` guarantee preserving the iteration order of an input `LinkedHashMap`?

**Answer:** No. The returned map is unmodifiable, but iteration order is unspecified. If order is part of the data contract, design a representation with explicit ordering.

**Question 10.** When is a record preferable to a mutable class?

**Answer:** When you need a transparent value/data carrier with fixed components, where constructors can enforce invariants using immutable values. For entities with complex identity/lifecycle mutations, a dedicated class or domain aggregate may fit better.

**Question 11.** If `Blob.bytes()` returns a clone and `equals` remains compiler-generated, what invariant can be violated?

**Answer:** The `Record` Javadoc requires that a copy constructed from component accessors equals the original. If the accessor returns a cloned array and auto-generated `equals` compares array identity, the new copy may not equal the original. Use content-based equality/hashing on byte contents.

**Question 12.** Does `record Order(List<Line> lines)` guarantee thread safety if another thread concurrently mutates the `ArrayList` while the constructor calls `List.copyOf`?

**Answer:** No. `copyOf` does not provide an atomic snapshot when the source is mutated asynchronously. Synchronization is required, or the constructor must receive an already-stable snapshot.

**Question 13.** Will `List.copyOf` always call `new ArrayList(...)` internally?

**Answer:** Do not assume a specific implementation or that a new copy is always allocated. The JDK may reuse a suitable unmodifiable list. The key contract is an unmodifiable membership snapshot.

**Question 14.** If a record is used to accept an API request, does validation in the compact constructor completely replace authentication/schema checks?

**Answer:** No. The constructor maintains domain invariants once the object is created; authentication, size limits, parsing/schema validation, and security policies belong to other boundaries as well.

## 15. Official References

- [OpenJDK JEP 359 — Records](https://openjdk.org/jeps/359): initial introduction of `record` in Java 14 as a preview feature.
- [OpenJDK JEP 384 — Records (Second Preview)](https://openjdk.org/jeps/384): second preview phase in Java 15.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): milestone where records became a standard feature in Java 16.
- [Oracle Java 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): record headers, generated members, canonical and compact constructors, validation.
- [Oracle Java 17 — java.lang.Record](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html): shallow immutability, canonical constructors, defensive copies, and the copy-equals invariant.
- [Oracle Java 25 — java.lang.Record](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): current record semantics, equality, hashCode, and serialization notes.
- [Java Language Specification 25 — §8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): rules for record components, constructors, and methods.
- [Java Language Specification 25 — §8.10.4.2 Compact Constructors](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2): parameter assignment and prohibition of direct component field assignment in compact constructors.
- [Oracle Java 17 — List.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable membership snapshot, null rejection, shallow copy limitations.
- [Oracle Java 17 — Map.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable map snapshot, null rejection, unspecified iteration order.
- [Oracle Java 17 — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): non-null reference validation.
- [Oracle Java 17 — Arrays.equals/hashCode](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html): value equality and content hashing for primitive arrays.
- [Oracle Java 17 — Math.addExact/multiplyExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): overflow-checked arithmetic for integer types.
- [Oracle Java 25 — Serialization of Records](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/serial-arch.html): serial form and how records differ from ordinary `Serializable` classes.

**Takeaway:** `record` provides **final component references and a convenient value-object mechanism**, not automatic **deep immutability**. Validate and normalize in the **canonical/compact constructor**, snapshot collections with `List.copyOf`/`Map.copyOf`, convert mutable elements into immutable values, and clone arrays **both on input and on output**. If a record contains an array and needs content equality, design `equals`/`hashCode` consistently. A record with clear invariants, no unintended mutable aliases, and boundary tests is far more reliable than simply replacing `class` with the `record` keyword.