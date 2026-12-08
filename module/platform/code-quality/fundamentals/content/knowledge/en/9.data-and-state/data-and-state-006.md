# Defensive Copying, Snapshots, and Read-Only Wrappers

A Java service returns a list of items in a shopping cart. The caller takes the list, adds an item, and accidentally modifies the cart managed by the service. In another situation, the service returns an "unmodifiable" list, yet when the cart changes, the list held by the caller changes too. Both phenomena involve **shared references**, but they call for different solutions.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. Part of the **Data and State** chapter, this lesson focuses on three techniques: **defensive copying**, **snapshots**, and **read-only wrappers**. They help define who can modify data, when readers see changes, and which boundaries are responsible for protecting state.

## Learning Objectives

After this lesson, you can:

- Explain why two variables referencing the same object can cause unintended side effects.
- Distinguish a **mutable copy**, a **structurally unmodifiable snapshot**, and a **read-only wrapper reflecting the data source**.
- Use `List.copyOf`, `Collections.unmodifiableList`, and array copying in the right Java contexts.
- Recognize the difference between **shallow copy** and **deep copy**, especially with mutable elements.
- Design APIs that preserve invariants, write tests guarding against state leaks, and understand limits under concurrent access.

## 1. The Root Problem: Multiple References to the Same Object

In Java, a variable referencing an object does not hold an automatic copy of that object. When you assign one reference to another variable, both variables can point to **the exact same object**.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>();
original.add("PEN");

List<String> alias = original;
alias.add("BOOK");

System.out.println(original); // [PEN, BOOK]
~~~

Calling `alias.add("BOOK")` mutates the very list named `original`. If that list is internal data of an object, exposing its reference allows callers to **bypass the update rules** the object must enforce.

Unsafe example:

~~~java
public final class Cart {
    private final List<String> productIds = new ArrayList<>();

    public List<String> getProductIds() {
        return productIds; // Leaks a mutable reference.
    }
}
~~~

Callers can write `cart.getProductIds().clear()` or `add(...)` without going through any business validation method on `Cart`. A `private` field is not enough to protect state if a public method returns that mutable reference.

A similar bug can appear **on input**:

~~~java
public final class UnsafeCart {
    private final List<String> productIds;

    public UnsafeCart(List<String> productIds) {
        this.productIds = productIds; // Retains the caller's list directly.
    }
}
~~~

If after creating `UnsafeCart`, the caller keeps modifying the input list, the cart's internal state changes too. Therefore, you must examine **both input boundaries and output boundaries**, not just getters.

## 2. Three Options for a List

Suppose:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("PEN"));

List<String> mutableCopy = new ArrayList<>(source);
List<String> snapshot = List.copyOf(source);
List<String> readOnlyView = Collections.unmodifiableList(source);

source.add("BOOK");

System.out.println(mutableCopy);  // [PEN]
System.out.println(snapshot);     // [PEN]
System.out.println(readOnlyView); // [PEN, BOOK]
~~~

All three variables can be read like lists, yet **mutation rights** and **whether changes to the source are reflected** differ.

| Creation method | Can the holder call `add`/`remove`? | When `source` changes, does the result change? | Primary purpose |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | **Yes** | **No**, for structural changes to the original list | Create a copy for callers to edit independently |
| `List.copyOf(source)` | **No** | **No**, for list structure/element references at copy time | A snapshot whose structure cannot be mutated via API |
| `Collections.unmodifiableList(source)` | **No**, through the wrapper | **Yes**, when the backing list changes | Provide a read-only window onto the backing list |
| `source` or a direct alias | **Yes**, if backing list permits | **Yes** | Full object sharing; requires clear ownership contract |

With `snapshot.add("ERASER")` or `readOnlyView.clear()`, the API throws `UnsupportedOperationException`. However, a read-only wrapper **does not lock** the source list: `source.add("BOOK")` still succeeds and alters what `readOnlyView` observes.

### Easily Confused Terms

A **copy** only says that we created a separate representation to some degree. A copy can still be **mutable** or unmodifiable.

A **snapshot** speaks to the **time of observation**: the result represents the source's state at the moment the snapshot was taken, within the scope of copied data. A snapshot may be provided as mutable or unmodifiable.

A **read-only wrapper** speaks to **operation permissions through an interface**. It can continue reflecting every change made through another reference to the source.

**Immutable** is a property of data or an object within the considered scope: the object's observable state cannot be changed after creation. An API without setters or a `final` field is **not enough** to prove the whole object graph is immutable.

## 3. When to Use a Read-Only Wrapper?

Suppose the UI needs to display current students enrolled in a course. Viewers must not add/remove directly, yet when the system enrolls another student, the UI is allowed to see the new data.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class EnrollmentStore {
    private final List<String> studentIds = new ArrayList<>();

    public void enroll(String id) {
        studentIds.add(id); // Minimal example; duplicate check omitted.
    }

    public List<String> enrolledStudentsView() {
        return Collections.unmodifiableList(studentIds);
    }
}
~~~

~~~java
EnrollmentStore store = new EnrollmentStore();
store.enroll("ST-001");

List<String> view = store.enrolledStudentsView();
store.enroll("ST-002");

System.out.println(view); // [ST-001, ST-002]
// view.add("ST-003");   // UnsupportedOperationException
~~~

This is a **live view**: callers cannot mutate through `view`, yet still see additions from `EnrollmentStore`. This can be intentional if the API documents it clearly.

However, a live view carries risks that must be accepted or controlled:

- Callers might assume they hold a stable list for calculations while the list changes on a later read.
- If the backing list is mutated during iteration, some iterators may throw `ConcurrentModificationException`; not throwing an exception also **does not prove** concurrent reads are safe.
- For structures holding mutable elements, the wrapper only blocks changing the list, **not mutating individual elements**.
- Changing the internal implementation from an ordered list to another data source could alter the semantics of the live view.

If callers need a dataset that stays **stable throughout processing**, consider returning a snapshot instead of a live view.

## 4. When to Use a Snapshot?

An invoice export feature may need a **fixed list of order lines for that export**. If the cart continues changing while generating a PDF or sending a message, reading a live view across multiple steps can produce inconsistent results.

~~~java
List<String> productIdsAtExportTime =
    List.copyOf(cartProductIds);
~~~

After creating `productIdsAtExportTime`, adding or removing items in `cartProductIds` does not change the snapshot's **list structure**.

In Java 10 and later, `List.copyOf(collection)` produces a list that cannot be modified through mutator methods. If the input is already an appropriate unmodifiable list, the implementation **may reuse the input object**; do not rely on every call creating a fresh reference. What matters is **immutability semantics**, not reference identity.

Limitations to note:

- `List.copyOf` **does not accept `null` elements**; it throws `NullPointerException` if the source contains `null`.
- The result is **unmodifiable via the list API**, yet does not automatically deep-copy element objects.
- Creating a snapshot requires iterating and storing references to elements (barring reuse optimization), so for large data or high call frequency the cost is worth weighing.
- A snapshot reflects data **at one sampling point**; it can become stale after the source updates. That may be the right behavior if callers need stability.

**A snapshot is not a promise that data remains up to date.** The API should clarify whether callers receive "current state" or "state frozen at a point in time."

## 5. Defensive Copying on Both Input and Output

Consider a simple shopping cart model with immutable order lines. Examples use Java 17.

~~~java
public record CartLine(String sku, int quantity) {
    public CartLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

`CartLine` contains `String` (immutable) and `int`, so a line cannot be mutated after creation. We can design `ShoppingCart`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class ShoppingCart {
    private final List<CartLine> lines;

    public ShoppingCart(List<CartLine> initialLines) {
        Objects.requireNonNull(initialLines, "initialLines");
        this.lines = new ArrayList<>();

        for (CartLine line : initialLines) {
            this.lines.add(Objects.requireNonNull(line, "line"));
        }
    }

    public void add(CartLine line) {
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public List<CartLine> itemsSnapshot() {
        return List.copyOf(lines);
    }

    public List<CartLine> itemsReadOnlyView() {
        return Collections.unmodifiableList(lines);
    }
}
~~~

In the constructor, `ShoppingCart` **does not keep the direct reference** to `initialLines`. It copies the input lines into a list owned by the cart. The caller can `clear()` the original list without wiping data inside the cart.

On output, the two methods express two different contracts:

- `itemsSnapshot()`: list at call time; does not gain new elements when the cart changes later.
- `itemsReadOnlyView()`: list unmodifiable through the wrapper, yet continues reflecting additions to the cart.

~~~java
List<CartLine> input = new ArrayList<>();
input.add(new CartLine("PEN", 1));

ShoppingCart cart = new ShoppingCart(input);
input.clear(); // Does not delete lines in cart.

List<CartLine> snapshot = cart.itemsSnapshot();
List<CartLine> view = cart.itemsReadOnlyView();

cart.add(new CartLine("BOOK", 2));

System.out.println(snapshot.size()); // 1
System.out.println(view.size());     // 2
~~~

This snippet clarifies **ownership**: the cart controls adding lines, while callers receive data per the named contract. This design assumes calls are not concurrent; multithreading is addressed later.

### Why Not Just Return `new ArrayList<>(lines)`?

That is also a **valid defensive copy** on output: callers can add or remove on the copy without mutating `lines`. Yet that copy is **mutable**, so if the API wants consumers to treat the result as finalized data, `List.copyOf(lines)` states the intent more clearly.

In some cases like a draft editor, returning a **mutable copy** is right. What matters is matching mutability rights to the contract rather than forcing "every list must be immutable."

## 6. Shallow Copy vs. Deep Copy

The examples above are safe at the element level because `CartLine` is an immutable value type. However, if elements are **mutable**, copying the list provides only one layer of protection.

~~~java
import java.util.ArrayList;
import java.util.List;

StringBuilder mutableName = new StringBuilder("PEN");
List<StringBuilder> source = new ArrayList<>();
source.add(mutableName);

List<StringBuilder> snapshot = List.copyOf(source);
mutableName.append("-BLUE");

System.out.println(snapshot.get(0)); // PEN-BLUE
~~~

`List.copyOf(source)` prevented editing **the list structure**, yet the list still holds a reference to the same `StringBuilder`. This is a **shallow copy**: referenced elements have not been cloned.

| Level | What is protected? | What can still change? |
| --- | --- | --- |
| `unmodifiableList` wrapper | Cannot change structure through wrapper | Original list and elements can change |
| `List.copyOf` | List structure does not change over time after snapshot | Internal state of elements can change |
| Copying mutable elements | Can isolate both list and copied element state | Uncopied deeply nested objects may still be shared |
| Immutable value graph | Observable state does not change within model scope | Data in external systems can still change |

**Deep copy** generally refers to copying nested objects too so no mutable state requiring protection remains shared. Yet what counts as "deep enough" must be defined by the **object graph and ownership boundaries**, especially when I/O resources, shared singletons, or cyclic relationships exist.

Another option is **converting elements into immutable value types**; this is often simpler than repeatedly deep-copying an entire structure.

## 7. Arrays and `record`s Can Also Leak Data

Java arrays allow mutating individual elements. A `private final byte[]` field fixes only **the array reference**; it does not prevent altering the array's contents.

Unprotected example:

~~~java
public final class UnsafeAttachment {
    private final byte[] content;

    public UnsafeAttachment(byte[] content) {
        this.content = content;
    }

    public byte[] content() {
        return content;
    }
}
~~~

Callers can alter bytes in the array passed to the constructor **after object creation**, or directly mutate the array returned by the getter. Both paths modify internal state.

Protecting both ends:

~~~java
import java.util.Objects;

public final class Attachment {
    private final byte[] content;

    public Attachment(byte[] content) {
        this.content = Objects.requireNonNull(content, "content").clone();
    }

    public byte[] content() {
        return content.clone();
    }
}
~~~

~~~java
byte[] bytes = {1, 2, 3};
Attachment attachment = new Attachment(bytes);

bytes[0] = 99;
byte[] returned = attachment.content();
returned[1] = 88;

System.out.println(attachment.content()[0]); // 1
System.out.println(attachment.content()[1]); // 2
~~~

Here `clone()` on a byte array produces a new array holding **primitive values**, which suffices to isolate state because bytes do not reference mutable objects. For an object array, `clone()` copies only **element references**, so it remains a shallow copy.

Java `record`s do not automatically ensure deep immutability. For example:

~~~java
public record Picture(byte[] pixels) {
}
~~~

The record field is `final`, yet `pixels` is still a mutable array; the generated accessor returns that exact array. If data needs protection, control copying in the constructor and accessor, or choose a genuinely immutable type.

## 8. Testing Data Ownership Boundaries

JUnit 5 can test the exact paths that leak state. Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShoppingCartTest {

    @Test
    void constructorDoesNotRetainMutableInputList() {
        List<CartLine> input = new ArrayList<>();
        input.add(new CartLine("PEN", 1));

        ShoppingCart cart = new ShoppingCart(input);
        input.clear();

        assertEquals(1, cart.itemsSnapshot().size());
    }

    @Test
    void snapshotKeepsMembershipAtCaptureTime() {
        ShoppingCart cart = new ShoppingCart(
            List.of(new CartLine("PEN", 1))
        );

        List<CartLine> captured = cart.itemsSnapshot();
        cart.add(new CartLine("BOOK", 2));

        assertEquals(1, captured.size());
        assertEquals(2, cart.itemsSnapshot().size());
        assertThrows(UnsupportedOperationException.class,
            () -> captured.add(new CartLine("ERASER", 1)));
    }

    @Test
    void readOnlyViewReflectsLaterUpdatesButCannotWrite() {
        ShoppingCart cart = new ShoppingCart(
            List.of(new CartLine("PEN", 1))
        );

        List<CartLine> view = cart.itemsReadOnlyView();
        cart.add(new CartLine("BOOK", 2));

        assertEquals(2, view.size());
        assertThrows(UnsupportedOperationException.class, view::clear);
    }

    @Test
    void byteArrayIsCopiedOnEntryAndExit() {
        byte[] original = {1, 2};
        Attachment attachment = new Attachment(original);

        original[0] = 99;
        attachment.content()[1] = 88;

        assertEquals(1, attachment.content()[0]);
        assertEquals(2, attachment.content()[1]);
    }
}
~~~

These tests verify the **state-protection contract**, not merely how many items are in a list at one instant. When refactoring getters or constructors, they can catch accidentally returning the original reference.

If elements have mutable state, add tests that mutate an element **via the initial source** and **via the returned data**. Tests should prove the exact level of isolation promised by the API: structure isolation, element isolation, or full graph isolation.

## 9. What Conditions Does a "Snapshot" Need in Multithreaded Programs?

A common mistake is thinking:

~~~java
List<CartLine> snapshot = List.copyOf(sharedList);
~~~

automatically produces an **atomic snapshot** while another thread modifies `sharedList`. This is **not guaranteed**. With ordinary lists like `ArrayList`, copying concurrently with add/remove can yield inconsistent results or exceptions; using a read-only wrapper by itself does not make a list thread-safe either.

If the requirement is a consistent snapshot of a list used by multiple threads, all related reads and writes must follow **the same synchronization protocol**. Sketch example:

~~~java
private final Object lock = new Object();
private final List<CartLine> lines = new ArrayList<>();

public void add(CartLine line) {
    synchronized (lock) {
        lines.add(java.util.Objects.requireNonNull(line));
    }
}

public List<CartLine> snapshot() {
    synchronized (lock) {
        return List.copyOf(lines);
    }
}
~~~

These are illustrative members of a cart-management class, **not standalone code to paste outside a class**. When **every operation mutating the same list uses that `lock`**, copying and mutating do not interleave. If another component holds a reference and mutates the list directly, this guarantee breaks.

If inner elements can also change, locking the list alone does not ensure consistency of **element state**. Ensure elements are immutable, or synchronize and copy element state under the same contract.

Depending on the problem, you might use immutable data structures, versioning, `CopyOnWriteArrayList` for read-heavy/write-rare workloads, or storage-layer transactions. Each choice has different costs and semantics; "copying" does not automatically solve every concurrency problem.

## 10. Choosing a Solution Based on the API Contract

You do not always need a snapshot. Before selecting a technique, answer:

1. **Who owns the data?** The current component or the caller? Is sharing references allowed?
2. **Does the recipient need to edit the data?** If editing an independent draft, return a mutable copy. If read-only, choose a read-only API.
3. **Does the recipient need to see new updates?** If yes, a live view may suit; if data frozen at a point in time is needed, use a snapshot.
4. **Are elements mutable?** If yes, decide whether to copy elements or switch to immutable types.
5. **Is there concurrent access?** You need a mechanism guaranteeing consistency at read time.
6. **Is the copy cost acceptable?** Large data, high frequency, or deep object graphs may demand a different organization.
7. **How should the API handle `null`?** `List.copyOf` rejects `null` elements; switching from a list that previously allowed `null` to `List.copyOf` can change behavior.

| Need | Usually appropriate choice | Condition to remember |
| --- | --- | --- |
| Caller wants to edit a draft independently without affecting original data | `new ArrayList<>(source)` | Elements remain shared if mutable |
| Return a read-only and structurally stable list | `List.copyOf(source)` | Shallow copy; source must be stable during copy |
| Return a read-only list always reflecting backing data | `Collections.unmodifiableList(source)` | Only blocks edits via wrapper; not automatically thread-safe |
| Store an input byte array, disallowing edits after creation | `clone()` on input and output | Suits primitive arrays; object arrays require deeper inspection |
| Create an unmodifiable value object | Immutable components + needed defensive copies | Check nested reference levels too |
| Maintain consistency in concurrent environments | Synchronization, immutable data, versioning, or transactions | Snapshot must have clear scope and timestamp |

A good API organization habit is **semantic naming**: `snapshot()` suggests data frozen at call time; `view()` suggests a window into data managed elsewhere. Yet names only help readers; actual behavior must be documented and tested.

## 11. Common Mistakes

| Misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| "The field is `final`, so the object is definitely immutable." | `final` fixes the reference, not list/array contents | Use immutable value types and defensive copying |
| "`unmodifiableList` is a snapshot." | The wrapper still sees updates to the backing list | Use `List.copyOf` or copy + wrapper when a snapshot is needed |
| "`List.copyOf` makes every element immutable." | Elements can still be mutable objects | Copy elements or use immutable types |
| "The getter is read-only, so returning the original collection is safe." | Callers can mutate the original collection via the getter | Return a snapshot or read-only view per contract |
| "Copying the collection is enough for thread safety." | The source can be modified during the copy | Synchronize and define a consistent point in time |
| "Deep copy is always best." | Expensive and hard to define for resources/complex graphs | Copy only state that must be isolated across ownership boundaries |
| "A snapshot is always the latest data." | The source can change immediately afterward | Publish capture time, version, or refresh mechanism when needed |

## 12. Self-Check Exercises

Consider the code:

~~~java
List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("A"));

List<StringBuilder> view =
    Collections.unmodifiableList(source);
List<StringBuilder> snapshot = List.copyOf(source);

source.add(new StringBuilder("B"));
source.get(0).append("1");
~~~

**Question A.** After the final operations, what are `view.size()` and `snapshot.size()`?

**Question B.** What is the value of `snapshot.get(0).toString()`? Why?

**Question C.** If the application requires "neither the list nor the contents of any element change after capture," how should the model be revised?

**Question D.** If another thread adds an element to `source` during `List.copyOf(source)`, can you claim it is an atomic snapshot?

### Answer Hints

**A.** `view.size()` is **2** because the wrapper reflects structural changes to the original list; `snapshot.size()` is **1** because the snapshot holds only references to elements present at copy time.

**B.** The value is **"A1"**. Both `source` and `snapshot` hold references to the same initial `StringBuilder` object; `List.copyOf` does not copy elements.

**C.** Switch contents to an immutable type like `String` and use `List.copyOf`. If mutable objects are strictly required, copy each element's contents and ensure outsiders cannot mutate the captured elements afterward.

**D.** No. A consistent concurrency-control mechanism or a data source with explicit snapshot semantics is required. Calling `List.copyOf` on its own does not turn a shared `ArrayList` into a thread-safe structure.

## Key Takeaways

**Defensive copying protects ownership boundaries; snapshots protect observable state at a point in time; read-only wrappers restrict mutation through a single reference.** These three techniques solve different problems and can be combined when needed.

To keep code reliable, understandable, and easy to change, clarify **who owns the data, who may mutate it, which parts must be immutable, whether readers need live state or a snapshot**, and **which concurrency conditions must hold**. Choose solutions according to the data contract rather than looking only at Java API names.
