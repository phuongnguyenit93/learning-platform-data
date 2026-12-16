# Updating Nested Data and the Limits of Manual Copying

A simple immutable object is easy to update: instead of mutating `point.x`, construct `new Point(newX, point.y())`. Application data, however, rarely consists of just two fields. An order contains a customer, an address, a list of line items, shipping attributes, discount vouchers, and many more object levels. When we want to change **the city in the shipping address** without mutating old data, we must return a **new value tree**, keep unrelated branches intact, and protect the invariants of the entire model.

The challenge here is not the `new` syntax, but **ownership, copying the exact path, omitting no fields, leaking no mutable objects, and losing no updates from others**. Writing `new Order(new Customer(new Address(...)), ...)` manually can fit tiny models; as the data tree grows or schemas evolve, this style quickly becomes hard to read and error-prone.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects function purity, immutable values, function composition, persistent data structures, and practical trade-offs when applying functional programming in Java. Main examples use Java 17+ with `record`, `List`, `Map`, and standard immutable classes; the same ideas apply across other languages.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Model nested updates as **old value → new value** transformations rather than in-place mutation.
2. Distinguish **shallow copy**, **deep copy**, **path copying**, and **structural sharing**.
3. Identify which ancestor nodes must be rebuilt when a field deep inside a tree changes.
4. Explain why `final`, `record`, `List.copyOf`, or `Map.copyOf` do not automatically freeze every child object.
5. Build `withX` methods and domain-level operations to avoid sprawling manual constructor chains across the codebase.
6. Update an element inside a `List` or a value inside a `Map` without mutating the old version.
7. Specify clear behavior for missing IDs/keys, duplicates, nulls, and domain-invariant violations.
8. Recognize bugs caused by **omitted fields**, using the wrong snapshot, updating one branch while forgetting another, and sharing mutable references.
9. Distinguish updating **an immutable snapshot** from **concurrent writes** to a DB or state holder.
10. Understand why copying an entire tree can cost \(O(n)\) and when persistent collections with structural sharing fit.
11. Explain the **lens/optic** concept at the model level without requiring external library dependencies.
12. Practice a self-contained Java 17 program, JUnit 5 tests, and data-preservation properties.

## 2. Nested Data Diagram: Updating a Leaf Is More Than Editing One Line

Suppose `Order` contains:

```text
Order
├── id
├── version
├── customer
│   ├── id
│   └── address
│       ├── street
│       ├── city
│       └── postalCode
├── lines: List<OrderLine>
│   ├── line-1 (sku, quantity, unitPriceCents)
│   └── line-2 (sku, quantity, unitPriceCents)
└── notes: Map<String, String>
```

To change `city` from "Hanoi" to "Da Nang", we cannot call `order.customer().address().setCity(...)` if all types are immutable. Instead, we must construct a result with a **new path to the leaf**:

```mermaid
flowchart TB
  O1["Old Order"] --> C1["Old Customer"]
  C1 --> A1["Old Address: Hanoi"]
  O1 --> L["Unchanged List<OrderLine>"]
  O1 --> N["Unchanged Map notes"]
  O2["New Order"] --> C2["New Customer"]
  C2 --> A2["New Address: Da Nang"]
  O2 --> L
  O2 --> N
```

Both versions can share `List<OrderLine>` and `Map notes` **if those branches are genuinely immutable by value**. They cannot share mutable objects that external callers can mutate.

### Principle One

> Updating a leaf in an immutable tree usually requires **rebuilding nodes along the path from root to leaf**, while **not necessarily copying unchanged branches**.

This is the foundational idea of **path copying** and **structural sharing**.

## 3. Three Operations Often Lumped Together as "Copy"

| Kind | Operation | What Is Protected | What Is Not Protected |
| --- | --- | --- | --- |
| **Shallow copy** | `new ArrayList<>(source)` | Independent list structure | Element objects remain shared |
| **Deep copy** | Rebuilds the entire relevant mutable graph | Can isolate deep mutable aliases | Complex with reference cycles, identity, and resources |
| **Path copy** | Rebuilds nodes along the updated path | Keeps old copy and creates new copy when nodes are immutable | Unsafe if shared nodes can be mutated |

Example:

```java
import java.util.ArrayList;
import java.util.List;

final class MutableLine {
    int quantity;

    MutableLine(int quantity) {
        this.quantity = quantity;
    }
}

MutableLine line = new MutableLine(2);
List<MutableLine> original =
    new ArrayList<>(List.of(line));

List<MutableLine> shallow =
    new ArrayList<>(original);

line.quantity = 9;

System.out.println(shallow.get(0).quantity); // 9
```

`shallow` is a new `List`, yet the `MutableLine` element is still **the exact same object**. Copying only the outer collection shell does not yield deep immutability.

### Do Not Deep-Copy by Reflex

For a tree already composed of immutable value objects, copying **every** branch just to update one leaf can be wasteful. Path copying preserves immutability without recreating every child object. Exact mechanics depend on the structure and its contract.

## 4. A Small Record Model to Visualize the Update Path

In the short examples below, assume these three records:

```java
record Address(
    String street,
    String city,
    String postalCode) {}

record Customer(
    String id,
    Address address) {}

record Order(
    String id,
    Customer customer,
    String status) {}
```

This is a **minimal model to explain syntax**. It omits validation and null checks; the complete program later adds domain invariants and collection snapshots.

### The Mutable Style We Want to Avoid

```java
// Records have no setters:
// order.customer().address().setCity("Da Nang");
```

Records generate `private final` component fields and accessors; they provide no setters for components.

### Rebuilding the Full Path

```java
static Order changeCity(Order old, String city) {
    Address oldAddress =
        old.customer().address();

    Address newAddress = new Address(
        oldAddress.street(),
        city,
        oldAddress.postalCode()
    );

    Customer newCustomer = new Customer(
        old.customer().id(),
        newAddress
    );

    return new Order(
        old.id(),
        newCustomer,
        old.status()
    );
}
```

The model is clear:

- The new `Address` holds the new `city`.
- The new `Customer` points to the new `Address`.
- The new `Order` points to the new `Customer`.
- The old `Order` **is untouched**.
- Unchanged strings can be shared safely because `String` is immutable.

### Why Not Just Construct a New `Address`?

Because `Customer` holds `final Address address`, we cannot swap the reference inside the old `Customer`. For the new `Order` to see the new `Address`, we must build a new `Customer`, and then build a new `Order`.

## 5. Weaknesses of Handwritten Nested Constructors

A compact yet hard-to-review form:

```java
static Order changeCity(Order o, String city) {
    return new Order(
        o.id(),
        new Customer(
            o.customer().id(),
            new Address(
                o.customer().address().street(),
                city,
                o.customer().address().postalCode()
            )
        ),
        o.status()
    );
}
```

With three levels, this is still readable. Once `Order` has 15 fields, `Customer` has 12 fields, and `Address` has 8 fields, the author must:

1. Read the right value for every unchanged field.
2. Pass constructor arguments in the exact right order.
3. Never skip validation or newly added schema fields.
4. Never pass a mutable source object into the value model by mistake.
5. Never alter multiple fields accidentally when intending to change one.
6. Avoid mixing up `billingAddress` and `shippingAddress` when both share the same type.
7. Maintain the nested expression every time the schema evolves.

**The limitation is not that Java cannot express it**, but that piling all those duties onto every manual update invites bugs.

### A Subtle Bug: Fields with the Same Type

Suppose a constructor takes `street, city, postalCode`, all of type `String`. Swapping argument positions:

```java
new Address(
    old.postalCode(),
    newCity,
    old.street()
);
```

still **compiles**. The compiler sees three `String`s of the right types and cannot know their business meanings were inverted. Well-named domain records, `withCity` methods, and invariant tests reduce this risk.

## 6. Building `withX` APIs to Encapsulate Copying

Rather than forcing every caller to know constructor signatures at every level, place copying logic alongside the invariants:

```java
record Address(
    String street,
    String city,
    String postalCode) {

    Address withCity(String newCity) {
        return new Address(
            street,
            newCity,
            postalCode
        );
    }
}

record Customer(String id, Address address) {
    Customer withAddress(Address next) {
        return new Customer(id, next);
    }
}

record Order(String id, Customer customer, String status) {
    Order withCustomer(Customer next) {
        return new Order(id, next, status);
    }
}
```

Now the nested update reads:

```java
static Order changeCity(Order old, String city) {
    Address address =
        old.customer().address().withCity(city);

    Customer customer =
        old.customer().withAddress(address);

    return old.withCustomer(customer);
}
```

Path nodes still must be reconstructed, yet:

- Callers no longer list every unchanged field.
- Constructors and validations on each record still execute.
- When a schema adds a field, the record owner updates its corresponding `withX` method in one place.
- The transformation sequence reads clearly: **new address → new customer → new order**.

**Note:** a manual `withCity` method still needs updating when fields are added to `Address`. We **centralize** copying responsibility rather than eliminating maintenance completely.

## 7. Verify Old and New Values Without Relying on Identity

```java
Address initialAddress =
    new Address("12 Pho A", "Hanoi", "100000");

Customer initialCustomer =
    new Customer("C-1", initialAddress);

Order initialOrder =
    new Order("O-1", initialCustomer, "DRAFT");

Order changed =
    changeCity(initialOrder, "Da Nang");

System.out.println(
    initialOrder.customer().address().city()
); // Hanoi

System.out.println(
    changed.customer().address().city()
); // Da Nang
```

What must be verified is the **value contract**: the old copy keeps Hanoi, the new copy holds Da Nang, and other fields stay unchanged. Do not rely on every pair of old/new nodes having distinct `==` identities to infer correctness: implementations may reuse instances on no-ops or share immutable nodes.

### When the New Value Equals the Old Value

If `withCity("Hanoi")` is called when `city` is already Hanoi, two valid API policies exist:

- Return a new object that `equals` the old one.
- Return the existing object itself to save allocations.

Both preserve immutability. With value objects, callers should rely on **value equality**, not object identity, to test whether "anything changed"—unless an API explicitly advertises an identity contract.

## 8. Records Are Not Deeply Immutable by Default

Converting a mutable class to a `record` locks only **component references** at the record level:

```java
import java.util.List;

record Customer(
    String id,
    List<String> tags) {}
```

If the caller passes an `ArrayList` and keeps a reference to it, the caller can still add/remove tags after constructing the record. `final List<String> tags` does not make the `List` immutable.

```java
import java.util.ArrayList;

ArrayList<String> source =
    new ArrayList<>(List.of("VIP"));

Customer customer =
    new Customer("C-1", source);

source.add("PRIORITY");

System.out.println(customer.tags());
// [VIP, PRIORITY]
```

To capture a structural snapshot:

```java
record Customer(String id, List<String> tags) {
    Customer {
        id = java.util.Objects.requireNonNull(id);
        tags = List.copyOf(
            java.util.Objects.requireNonNull(tags)
        );
    }
}
```

`List.copyOf` does not deep-copy mutable elements. Here `String` is immutable, so a structural snapshot suffices for tags. For `List<MutableTag>`, each `MutableTag` must first be converted into an immutable `TagValue`.

## 9. Mutable Aliases Turn Path Copying into an Illusion

Suppose each `Order` holds `List<MutableLine>` and we reuse that list in a new version:

```java
record OrderView(
    String id,
    List<MutableLine> lines) {}

List<MutableLine> raw =
    new java.util.ArrayList<>(
        List.of(new MutableLine(1))
    );

OrderView oldOrder =
    new OrderView("O-1", raw);

OrderView newOrder =
    new OrderView("O-1", oldOrder.lines());

raw.get(0).quantity = 99;

System.out.println(
    oldOrder.lines().get(0).quantity
); // 99

System.out.println(
    newOrder.lines().get(0).quantity
); // 99
```

Even with two record instances, the exact same mutable bean is shared. **Structural sharing is safe only for nodes that cannot be mutated within the observable boundary**.

### Establish an Immutability Boundary Before Updating

```text
[Mutable SDK / ORM data]
          |
          v
[Validate + snapshot all required fields]
          |
          v
[Immutable OrderValue graph]
          |
          v
[Path copying update]
          |
          v
[New Immutable OrderValue]
```

Inside the boundary, path copying can reuse unchanged branches without fear of external aliases mutating them. Outside the boundary, "copying a few references" is not enough if pointers lead to mutable objects.

## 10. Copying Lists: Replacing Only the Element Being Updated

Suppose an `Order` holds `List<OrderLine>`, where lines are immutable value records:

```java
record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents) {

    OrderLine withQuantity(int nextQuantity) {
        return new OrderLine(
            sku,
            nextQuantity,
            unitPriceCents
        );
    }
}
```

This snippet temporarily omits validation to focus on the algorithm; the full lab later places validation in the constructor.

### Basic Approach: Copy the List and Replace One Slot

```java
import java.util.ArrayList;
import java.util.List;

static List<OrderLine> changeQuantityAt(
        List<OrderLine> current,
        int index,
        int newQuantity) {

    ArrayList<OrderLine> copy =
        new ArrayList<>(current);

    OrderLine before = copy.get(index);
    copy.set(
        index,
        before.withQuantity(newQuantity)
    );

    return List.copyOf(copy);
}
```

Key points:

1. `new ArrayList<>(current)` copies the **structure** of the `List`.
2. `copy.set` replaces one **reference in the copy**, leaving the original `List` intact.
3. `withQuantity` creates a new `OrderLine` without mutating the old line.
4. `List.copyOf(copy)` returns a structurally unmodifiable `List`.
5. Untouched `OrderLine`s can be shared between both lists because they are immutable.

The invalid-index policy here is `List`'s `IndexOutOfBoundsException`; depending on the domain, a more descriptive error may be appropriate.

### Do Not Use This Approach If Lines Contain Mutable Beans

If `OrderLine` holds a `Date` or `List<MutableTax>` mutated via another alias, replacing one element and sharing the rest does not ensure deep immutability.

## 11. Updating by ID Instead of Index: Clearer Domain Meaning

In business APIs, callers usually identify a line by `sku` or ID rather than "position 3 in the List".

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static List<OrderLine> changeQuantity(
        List<OrderLine> current,
        String targetSku,
        int nextQuantity) {

    Objects.requireNonNull(current, "current");
    Objects.requireNonNull(targetSku, "targetSku");

    if (nextQuantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    List<OrderLine> updated =
        new ArrayList<>(current.size());

    boolean found = false;
    for (OrderLine line : current) {
        if (line.sku().equals(targetSku)) {
            if (found) {
                throw new IllegalArgumentException(
                    "Duplicate SKU in input"
                );
            }
            updated.add(line.withQuantity(nextQuantity));
            found = true;
        } else {
            updated.add(line);
        }
    }

    if (!found) {
        throw new IllegalArgumentException(
            "Unknown SKU: " + targetSku
        );
    }

    return List.copyOf(updated);
}
```

In practice, validate **SKU uniqueness** when constructing `Order` so updates do not have to guard against duplicates every time. The code above illustrates updating by ID with explicit policies for **missing** and **duplicate** keys.

### Do Not Arbitrarily Update `findFirst`

If data contains two lines with the same SKU, updating `findFirst` edits only one line and can leave business state inconsistent. Decide from domain invariants whether SKUs must be unique or may repeat per option/lot.

## 12. Updating Nested Maps by Key

A cart can store metadata as `Map<String,String>`, such as campaign source, warehouse code, or non-sensitive business notes.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

static Map<String, String> withNote(
        Map<String, String> original,
        String key,
        String value) {

    Objects.requireNonNull(original);
    Objects.requireNonNull(key);
    Objects.requireNonNull(value);

    Map<String, String> copy =
        new HashMap<>(original);

    copy.put(key, value);

    return Map.copyOf(copy);
}
```

`Map.copyOf` builds a structurally unmodifiable map and rejects null keys/values. The output map makes no guarantee about business iteration order.

### Three Distinct Cases

- **Add key:** the new copy gains a new entry.
- **Replace value of an existing key:** the new copy has the new value; the old copy keeps the old value.
- **Remove key:** create a copy, call `remove(key)`, and return `Map.copyOf(copy)`.

All three are pure value transformations based on the current map.

### What If Values Are Lists or Mutable Beans?

```java
Map<String, List<MutableLine>> nested = ...;
Map<String, List<MutableLine>> copy =
    Map.copyOf(nested);
```

This snippet illustrates **copy depth**. `Map.copyOf` does not deep-copy nested lists or `MutableLine`s. If deep immutability is required, convert values into an appropriate immutable type—such as `Map<String,List<LineValue>>` after snapshotting each list and element.

## 13. Updating a List Nested Inside a Map

Consider `Map<String, List<OrderLine>>`: lines grouped by warehouse. Changing one line's quantity in warehouse `"HN"` requires updating:

```text
WarehouseMap
  -> Map entry "HN"
      -> List<OrderLine>
          -> OrderLine with target SKU
```

A direct implementation:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

static Map<String, List<OrderLine>> updateWarehouseLine(
        Map<String, List<OrderLine>> byWarehouse,
        String warehouse,
        String sku,
        int quantity) {

    Objects.requireNonNull(byWarehouse);
    Objects.requireNonNull(warehouse);

    List<OrderLine> before =
        byWarehouse.get(warehouse);

    if (before == null) {
        throw new IllegalArgumentException(
            "Unknown warehouse: " + warehouse
        );
    }

    List<OrderLine> updated =
        changeQuantity(before, sku, quantity);

    Map<String, List<OrderLine>> copy =
        new HashMap<>(byWarehouse);

    copy.put(warehouse, updated);

    return Map.copyOf(copy);
}
```

We rebuild:

1. The changed `OrderLine`.
2. The `List` holding it.
3. The outer `Map`.

Lists for other warehouses can be shared **provided** they are immutable lists of immutable `OrderLine`s. This is a crisp illustration of **path copying across Lists and Maps**.

### Choosing the Right Structure

If the number of warehouses is large and the map is copied on every edit, structural copying cost can become significant. A persistent hash map trie or a command/transaction-based update design may fit better—once correctness and workload metrics demonstrate the need.

## 14. Manual-Copying Bug: Omitting Fields as Schemas Evolve

Suppose the initial type is:

```java
record Shipment(
    String id,
    String address,
    int priority) {

    Shipment withAddress(String next) {
        return new Shipment(id, next, priority);
    }
}
```

Months later, `insured` is added:

```java
record Shipment(
    String id,
    String address,
    int priority,
    boolean insured) {}
```

If call sites across the application call constructors directly to "copy the object and change address", every single site must be updated. Java catches constructors with the wrong **parameter count**, yet if overloads or defaulting builders exist, omitting a field can **still compile** and silently drop data.

### "Preserving Unchanged Fields" Is an Invariant

For `withAddress`, the contract must enforce:

\[
new.address = requestedAddress
\]

and for every other field:

\[
new.field = old.field.
\]

That includes fields added later as the schema evolves.

**Risk reduction:** keep update methods close to the type definition, centralize validation, write field-preservation tests, and minimize call sites manually reconstructing nested objects.

## 15. Manual-Copying Bug: Updating the Wrong Same-Typed Branch

An order has two addresses:

```java
record Checkout(
    Address billingAddress,
    Address shippingAddress) {}
```

A buggy call site uses the wrong accessor:

```java
// Business bug: meant to update shipping, copied billing instead.
Checkout changed = new Checkout(
    checkout.billingAddress(),
    checkout.billingAddress().withCity("Hue")
);
```

The code has the exact right `Address` type, yet **overwrites `shippingAddress` with a copy of `billingAddress`**, wiping out the shipping street and postal code.

Clearer API design:

```java
record Checkout(
    Address billingAddress,
    Address shippingAddress) {

    Checkout withShippingCity(String city) {
        return new Checkout(
            billingAddress,
            shippingAddress.withCity(city)
        );
    }
}
```

Takeaway: **type checkers verify types, not domain branch identity** when two fields share the same type. Tests must assert that all billing fields and all unchanged shipping fields remain intact.

## 16. Manual-Copying Bug: Breaking Cross-Field Invariants

An order model might store both `lines` and `totalCents`:

```java
record OrderSummary(
    List<OrderLine> lines,
    long totalCents) {}
```

Copying `lines` with a new quantity while keeping the old `totalCents` leaves the two fields **inconsistent**.

```java
// Hazard: total copied verbatim from old version.
OrderSummary changed = new OrderSummary(
    updatedLines,
    original.totalCents()
);
```

### Three Design Choices

1. **Do not store derived fields**: compute totals from `lines` on demand, trading CPU work for consistency.
2. **Recompute derived fields on every update**: have constructors/factories verify or derive the matching total.
3. **Cache with explicit invalidation**: use when profiling warrants it, properly managing thread safety and ownership.

For monetary data, use suitable numeric types and rounding/overflow policies. `Math.multiplyExact`/`Math.addExact` catch `long` overflow, yet do not replace currency, tax, and unit rules.

## 17. Two Different Levels of "Consistency"

When designing nested updates, distinguish:

- **Internal value-object consistency:** e.g., unique SKUs, positive quantities, totals matching line items.
- **Consistency with external systems:** whether stored data is still at the same version or stock remains sufficient at write time.

An immutable `OrderValue` can enforce internal invariants while still being a **stale snapshot** of the database.

```mermaid
flowchart LR
  A["[R] Load DB version 7"] --> B["[V] OrderSnapshot v7"]
  B --> C["[P] withQuantity / decide"]
  C --> D["[V] Proposed order v7"]
  D --> E["[W] Save if current version 7"]
  E --> F{"[C] Version match?"}
  F -->|Yes| G["Commit version 8"]
  F -->|No| H["Conflict / re-read"]
```

**Make no mistake:** updating an immutable object in RAM **is not a DB transaction**. Preventing lost updates across concurrent requests requires atomic conditional writes or proper database transactions.

## 18. Domain-Oriented Updates Instead of Arbitrary Copy Paths

A generic `withLines(List<OrderLine> lines)` lets callers pass:

- Lines with invalid quantities.
- Duplicate SKU lines.
- Lists containing nulls.
- Precomputed `totalCents` out of sync with lines.
- Unsnapshotted mutable child objects.

Instead of forcing every caller to build arbitrary state, the domain can expose named operations:

```java
Basket changeQuantity(String sku, int newQuantity);
Basket addLine(OrderLine line);
Basket removeLine(String sku);
Basket changeShippingCity(String nextCity);
```

These signatures are **API sketches**, not built-in Java SE methods. The point is:

1. Callers state **what they intend to do** instead of **assembling the whole object graph**.
2. The domain enforces invariants on every update.
3. Unchanged fields do not need manual reconstruction at every call site.
4. Copy mechanics stay encapsulated and can evolve without changing use cases.

If you do need a generic patch API, explicitly define supported paths and accompanying validation—never accept arbitrary property paths from clients and mutate fields via reflection.

## 19. Pure Updates Compose Across Multiple Steps

With immutable value types, updating two attributes can be written as a transformation chain:

```java
Order original = ...; // Initial immutable value.

Order next = original
    .withCustomer(
        original.customer().withAddress(
            original.customer().address().withCity("Hue")
        )
    )
    .withStatus("CONFIRMED");
```

This snippet is **API-illustrative**: `withStatus` was not defined on the minimal records earlier, so it is not a standalone compilable snippet.

Conceptually:

\[
update_2(update_1(x))
\]

is a chain of **value → value** transformations. Each step can be tested independently; the whole chain leaves `x` untouched.

### Yet Update Order Can Matter

If operation A decrements quantity and operation B removes a line when quantity is zero, the two transformations do not necessarily commute:

\[
A(B(x)) \ne B(A(x)).
\]

Purity supports local reasoning, **not arbitrary reordering of business updates**. Distinguish:

- **Composition:** output of one step feeds the next step.
- **Commutativity:** reordering two steps yields the same result.
- **Idempotency:** applying an operation repeatedly gives the same result as once.
- **Associativity:** regrouping steps or merges preserves the result under the relevant law.

Each property must be verified from domain rules and error handling, never inferred merely from using records or lambdas.

## 20. Keeping Old Versions Does Not Automatically Preserve All Concurrent Changes

Nested updates on immutable data in RAM can branch into two independent versions:

```text
           Snapshot S(version 7)
                  /         \
                 /           \
      Update A: city       Update B: quantity
               /             \
              v               v
           S_A                S_B
```

Both `S_A` and `S_B` preserve all other fields from `S`. However, **unconditionally overwriting** `S_A` with `S_B` loses A's city change.

### Lost Updates at the Persistence Layer

```text
Request A reads v7
Request B reads v7
A builds S_A (new address)
B builds S_B (new quantity)
A writes S_A as v8
B writes S_B unconditionally as v9
→ A's new address is overwritten by v7's old address.
```

Immutability does not solve writer contention. You still need:

- **Optimistic locking**: conditional writes checking the expected version in the DB.
- Or suitable storage locks/transactions.
- On conflict: **reject, re-read and recompute**, or merge by explicit business rules.
- On retry: handle idempotency and ambiguous outcomes.

**Never auto-merge** updates by "picking whichever field looks newer" when transformations depend on each other (such as shipping fees depending on address).

## 21. Updating `AtomicReference`: Callbacks Can Re-Run

For state in RAM within **one JVM process**, `AtomicReference` can coordinate swapping snapshots:

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Balance> balance =
    new AtomicReference<>(new Balance(1000L));

Balance updated = balance.updateAndGet(
    current -> current.deposit(500L)
);
```

Here `Balance` is an immutable record with a `deposit` method returning a new value:

```java
record Balance(long cents) {
    Balance deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Balance(Math.addExact(cents, amount));
    }
}
```

`updateAndGet` may **re-invoke the updater if compare-and-set fails** due to concurrent writes. Therefore, the updater must be **side-effect-free** and compute strictly from the snapshot it receives.

### Never Put Emails or Required Logs Inside the Updater

```java
// Risk of duplicate effects under CAS retries:
// balance.updateAndGet(current -> {
//     emailSender.send("Balance changed");
//     return current.deposit(500L);
// });
```

One logical update commit can correspond to **multiple callback executions**. An outer layer must trigger effects after success and address exactly-once/idempotency requirements with external systems.

### Scope of Guarantees

`AtomicReference` does not provide durable transactions across services, databases, or brokers. Nor does it handle business logic where two updates must inspect external state together.

## 22. Lenses: Expressing "Focus on Part and Replace Part" as Functions

In functional programming, a **lens** models a pair of operations over one part of a nested structure:

- `get : S → A` extracts subpart `A` from structure `S`.
- `set : (S,A) → S` creates a new structure `S` with `A` replaced.

Lenses help when frequently traversing nested paths like `order.customer.address.city`.

A conceptual Java 17 illustration (domain-agnostic):

```java
import java.util.function.BiFunction;
import java.util.function.Function;

record Lens<S, A>(
        Function<S, A> get,
        BiFunction<S, A, S> set) {

    S modify(S source, Function<A, A> change) {
        A before = get.apply(source);
        A after = change.apply(before);
        return set.apply(source, after);
    }

    <B> Lens<S, B> then(Lens<A, B> inner) {
        return new Lens<>(
            source -> inner.get().apply(get.apply(source)),
            (source, replacement) -> {
                A before = get.apply(source);
                A after = inner.set().apply(
                    before,
                    replacement
                );
                return set.apply(source, after);
            }
        );
    }
}
```

Given lenses `Order → Customer`, `Customer → Address`, and `Address → String city`, we can **compose lenses** to update the city without repeating constructor chains at every call site.

### Three Fundamental Lens Laws

For well-behaved lenses over domain data and appropriate equality:

1. **Get–Put:** setting back the exact value just read leaves the structure unchanged by value.
2. **Put–Get:** after setting `a`, reading back yields `a` (or its normalized form per contract).
3. **Put–Put:** setting `a` then `b` equals setting `b` alone.

Written mathematically:

\[
set(s,get(s)) = s
\]

\[
get(set(s,a)) = a
\]

\[
set(set(s,a),b) = set(s,b).
\]

### When Lens Laws Do Not Apply Verbatim

If a setter validates and rejects values or normalizes them (e.g., uppercasing city), `Put–Get` must be adapted for **valid domains and canonicalization**. If a setter also updates derived fields, `Get–Put` must be evaluated with respect to valid structure invariants.

A lens **cannot automatically ensure** external immutability, stale-write prevention, transactions, or exception-free execution. It is an abstraction for **composing value updates**, not a distributed state manager.

## 23. Choosing an API: `withX`, Lenses, Builders, or Domain Commands?

| Approach | Fits Best When | Risks / Trade-Offs |
| --- | --- | --- |
| `withCity` / `withCustomer` | Relatively small models, clear operations | Copy methods need maintenance when schema evolves |
| Domain method `changeShippingCity` | Business invariants must be guarded | Requires clear naming and invariant design |
| Generic lens / optic | Frequent deep nested updates | Generics/abstractions harder to learn, longer stack traces |
| Builder → immutable value | Setting/updating multiple fields together | Easy to omit validation or defaults in loose builders |
| Persistent collections | Frequent large updates retaining many versions | Requires suitable structures/libraries |
| Mutable aggregate in transaction | ORM or mutation-lifecycle frameworks | Must control ownership, concurrency, lazy I/O |
| Command / event | Expressing change intent, audit/replay | Must handle ordering, idempotency, versioning |

**Java code is never required to use lenses.** With only one or two levels of nesting, `withX` methods or explicit domain methods are often much easier to read and maintain.

Pick abstractions based on **schema churn frequency and invariant checking needs**, not how "functional" a library sounds.

## 24. `Optional` and Paths That May Be Absent

Not every nested update traverses nodes guaranteed to exist. Suppose `Order` holds an optional secondary address:

```java
record Preferences(
    java.util.Optional<Address> secondaryAddress) {}
```

Updating the secondary address's city first requires deciding:

- If absent, **do nothing**?
- Or **construct a new address** with defined defaults?
- Or **fail with an error** because no target exists?

A method with an explicit contract:

```java
static Preferences changeSecondaryCity(
        Preferences preferences,
        String city) {

    Address before = preferences.secondaryAddress()
        .orElseThrow(() ->
            new IllegalArgumentException(
                "Missing secondary address"
            )
        );

    return new Preferences(
        java.util.Optional.of(before.withCity(city))
    );
}
```

This snippet reuses `Address.withCity` from earlier.

### Why Avoid Inventing Arbitrary Defaults?

Synthesizing `new Address("", city, "")` just to complete a copy path injects invalid blanks into the domain. For objects requiring street and postal code, the right choice is a typed failure or requiring full input from the caller.

### `Optional.map` Does Not Enforce Purity

`preferences.secondaryAddress().map(this::updateRemoteAddress)` can still perform I/O if the callback has side effects. `Optional` models presence/absence, not callback purity.

## 25. Partial Updates and Distinguishing "Unchanged" from "Cleared"

A PATCH request might send:

```json
{
  "shippingCity": null
}
```

Yet `null` can carry multiple meanings:

1. **Field omitted**, keep current city.
2. **Explicit null**, request clearing the city.
3. **Explicit null**, invalid because city is required.

Using a single `String shippingCity` without tracking field presence makes distinguishing these impossible.

### Modeling Update Intent

A closed algebraic type helps:

```java
sealed interface FieldUpdate<T> {
    record Keep<T>() implements FieldUpdate<T> {}
    record SetTo<T>(T value) implements FieldUpdate<T> {}
    record Clear<T>() implements FieldUpdate<T> {}
}
```

In a domain requiring city, `Clear` can be rejected. For an optional secondary email, `Clear` is meaningful and valid.

**Key takeaway:** `Optional<T>` models presence/absence of a **value**, yet is insufficient alone to distinguish "omitted field" from "user requested clearing the field" when both serialize as empty/null.

### Security Boundaries

Never accept arbitrary property paths from clients and update sensitive fields such as `role`, `ownerId`, or `approved`. Update APIs need explicit field allowlists and domain authorization checks. Record immutability never replaces validation or authorization.

## 26. Derived Data: Avoid Maintaining Two Sources of Truth

A model with:

```java
record Cart(
    List<OrderLine> lines,
    long totalCents) {}
```

holds both raw lines and a derived total. Requiring every update to `lines` to remember updating `totalCents` invites drift.

An alternative model:

```java
record Cart(List<OrderLine> lines) {
    Cart {
        lines = List.copyOf(lines);
    }

    long totalCents() {
        long sum = 0L;

        for (OrderLine line : lines) {
            long amount = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            sum = Math.addExact(sum, amount);
        }

        return sum;
    }
}
```

With stable `OrderLine` values, `totalCents()` is always consistent with that version's data. The trade-off is scanning the list per call.

### If Total Must Be Cached

Compute it once in the constructor so constructor invariants guarantee consistency across both fields. If using a mutable lazy cache internally, treat it as stateful code requiring concurrency, visibility, and leak analysis.

**Trade-off:** fewer sources of truth simplify correctness; repeated recomputation costs CPU. Decide from measurements and contracts, not by assuming "copying extra fields is enough".

## 27. Cost of Nested Updates and Limits of Java SE `List`/`Map`

For an update path of depth \(d\), newly allocated nodes depend on the structures used:

- Small records: allocate objects along the path, roughly \(O(d)\).
- Copying `ArrayList`: copying an \(n\)-element list structure costs \(O(n)\).
- Copying `HashMap`: map copying scales with map size.
- Copying multiple Lists/Maps along nested levels costs roughly the sum of sizes along the path.
- Repeating updates thousands of times on growing lists scales poorly.

### An Unfavorable Example

```java
List<Integer> values = List.of();

for (int i = 0; i < 10_000; i++) {
    var next = new java.util.ArrayList<>(values);
    next.add(i);
    values = List.copyOf(next);
}
```

Every iteration copies previous elements; this is **not** a good way to build a large `List`.

### Local Mutable Builder

```java
var builder = new java.util.ArrayList<Integer>();

for (int i = 0; i < 10_000; i++) {
    builder.add(i);
}

List<Integer> result = List.copyOf(builder);
```

Using a local accumulator and freezing once avoids quadratic copying, provided `builder` never escapes while mutated and elements obey immutability rules.

### Do Not Claim \(O(d)\) Cost When Using `List.copyOf`

**Path copying on a persistent tree** allocates nodes only along the path, whereas **path copying with plain `ArrayList`/`HashMap`** copies the entire collection at each modified level. Using the same term does not grant the same time complexity.

## 28. Persistent Structures: Structural Sharing Over Full Collection Copies

Persistent vector tries and hash array mapped tries (HAMTs) arrange data in node trees so updating an element recreates only a small path of nodes while sharing the rest.

```text
Version A (old)
  Root A
    ├── Branch 1 ---- Item 1, Item 2
    ├── Branch 2 ---- Item 3, Item 4
    └── Branch 3 ---- Item 5, Item 6

Version B (new)
  Root B
    ├── Branch 1 ---- shared (unchanged)
    ├── Branch 2' --- Item 3, Item 4'
    └── Branch 3 ---- shared (unchanged)
```

**Structural sharing** cuts copying relative to full-collection copies, though exact benefits depend on structure, node size, access pattern, and implementation.

### Prerequisite

Shared nodes must uphold **immutability contracts**. If an element in a persistent structure is a `MutableBean` aliased externally, both Version A and Version B still observe mutations to that bean.

### No Single Structure Is Optimal for All Workloads

| Need | Option Worth Considering | What to Measure |
| --- | --- | --- |
| Build a dataset once | Local mutable builder → immutable snapshot | Allocations and build time |
| Rare updates, heavy reads | `List.copyOf` / plain records | Simplicity and footprint |
| Frequent updates retaining many versions | Persistent vector / map | Update cost, random access, GC |
| ID lookup updating one element | Appropriate Map / index | Lookup, consistency, memory |
| Very large DB datasets | Conditional update / projection in DB | Transactions, queries, pagination |
| Large streaming pipelines | Chunk/batch processing at boundaries | Peak RAM, resource lifecycle |

This lesson requires no external libraries; the aim is **recognizing the limits of manual copying** and knowing when specialized structures are warranted.

## 29. Complete Java 17 Program: Immutable Nested `Order`

Put this lab in `NestedImmutableUpdateLab.java` and run on Java 17+. It demonstrates:

1. `Address`, `Customer`, `OrderLine`, and `Order` each enforce value contracts.
2. `Order` snapshots `List` and `Map` directly inside its constructor.
3. `changeCustomerCity` rebuilds `Address → Customer → Order`.
4. `changeQuantity` replaces only the matching SKU line while sharing unchanged lines.
5. `withNote` builds a new `Map`.
6. The old `Order` retains its exact values after updates.
7. `version` stays **unchanged** for an in-memory proposal; only the persistence adapter verifies and increments version on commit.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class NestedImmutableUpdateLab {

    record Address(
            String street,
            String city,
            String postalCode) {

        Address {
            street = requireText(street, "street");
            city = requireText(city, "city");
            postalCode = requireText(
                postalCode, "postalCode"
            );
        }

        Address withCity(String newCity) {
            return new Address(
                street,
                newCity,
                postalCode
            );
        }
    }

    record Customer(
            String id,
            String email,
            Address address) {

        Customer {
            id = requireText(id, "customer id");
            email = requireText(email, "email");
            Objects.requireNonNull(address, "address");
        }

        Customer withAddress(Address newAddress) {
            return new Customer(id, email, newAddress);
        }

        Customer withCity(String city) {
            return withAddress(address.withCity(city));
        }
    }

    record OrderLine(
            String sku,
            int quantity,
            long unitPriceCents) {

        OrderLine {
            sku = requireText(sku, "sku");

            if (quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }

        OrderLine withQuantity(int next) {
            return new OrderLine(sku, next, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Order(
            String id,
            long version,
            Customer customer,
            List<OrderLine> lines,
            Map<String, String> notes) {

        Order {
            id = requireText(id, "order id");
            if (version < 0) {
                throw new IllegalArgumentException(
                    "Negative version"
                );
            }
            Objects.requireNonNull(customer, "customer");

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            notes = Map.copyOf(
                Objects.requireNonNull(notes, "notes")
            );

            Set<String> seen = new HashSet<>();
            for (OrderLine line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }

            for (var entry : notes.entrySet()) {
                requireText(entry.getKey(), "note key");
                Objects.requireNonNull(
                    entry.getValue(), "note value"
                );
            }
        }

        Order withCustomer(Customer next) {
            return new Order(
                id, version, next, lines, notes
            );
        }

        Order changeCustomerCity(String newCity) {
            return withCustomer(
                customer.withCity(newCity)
            );
        }

        Order changeQuantity(
                String targetSku,
                int nextQuantity) {

            targetSku = requireText(targetSku, "sku");
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }

            ArrayList<OrderLine> changed =
                new ArrayList<>(lines.size());

            boolean found = false;
            for (OrderLine line : lines) {
                if (line.sku().equals(targetSku)) {
                    changed.add(
                        line.withQuantity(nextQuantity)
                    );
                    found = true;
                } else {
                    changed.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + targetSku
                );
            }

            return new Order(
                id, version, customer, changed, notes
            );
        }

        Order withNote(String key, String value) {
            key = requireText(key, "note key");
            Objects.requireNonNull(value, "note value");

            HashMap<String, String> changed =
                new HashMap<>(notes);
            changed.put(key, value);

            return new Order(
                id, version, customer, lines, changed
            );
        }

        Order withoutNote(String key) {
            key = requireText(key, "note key");

            if (!notes.containsKey(key)) {
                // Key absent: preserve current value.
                return this;
            }

            HashMap<String, String> changed =
                new HashMap<>(notes);
            changed.remove(key);

            return new Order(
                id, version, customer, lines, changed
            );
        }

        Order addLine(OrderLine newLine) {
            Objects.requireNonNull(newLine, "newLine");

            ArrayList<OrderLine> changed =
                new ArrayList<>(lines);
            changed.add(newLine);

            // Constructor guards against duplicate SKUs.
            return new Order(
                id, version, customer, changed, notes
            );
        }

        long totalCents() {
            long total = 0L;
            for (OrderLine line : lines) {
                total = Math.addExact(
                    total,
                    line.amountCents()
                );
            }
            return total;
        }
    }

    private static String requireText(
            String text,
            String field) {
        Objects.requireNonNull(text, field);
        String result = text.strip();
        if (result.isEmpty()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return result;
    }

    public static void main(String[] args) {
        Address address = new Address(
            "12 Pho A", "Hanoi", "100000"
        );

        Customer customer = new Customer(
            "C-1", "an@example.test", address
        );

        ArrayList<OrderLine> mutableLines =
            new ArrayList<>();
        mutableLines.add(
            new OrderLine("BOOK", 2, 15_000L)
        );
        mutableLines.add(
            new OrderLine("PEN", 1, 10_000L)
        );

        HashMap<String, String> mutableNotes =
            new HashMap<>();
        mutableNotes.put("source", "web");

        Order original = new Order(
            "O-1",
            7L,
            customer,
            mutableLines,
            mutableNotes
        );

        // Mutable sources mutated after snapshot.
        mutableLines.clear();
        mutableNotes.put("source", "mobile");

        Order moved =
            original.changeCustomerCity("Da Nang");

        Order changedQuantity =
            moved.changeQuantity("BOOK", 3);

        Order finalOrder =
            changedQuantity.withNote(
                "priority", "express"
            );

        System.out.println(
            original.customer().address().city()
        ); // Hanoi

        System.out.println(
            finalOrder.customer().address().city()
        ); // Da Nang

        System.out.println(original.totalCents()); // 40000
        System.out.println(finalOrder.totalCents()); // 55000

        System.out.println(
            original.notes().get("source")
        ); // web

        System.out.println(
            finalOrder.notes().get("source")
        ); // web

        System.out.println(
            finalOrder.notes().get("priority")
        ); // express

        System.out.println(original.version());   // 7
        System.out.println(finalOrder.version()); // 7
    }
}
```

### Why Can This Program Produce Multiple Value Versions?

- `Address` holds only validated `String`s and has no setters.
- `Customer` holds an immutable `Address`.
- `OrderLine` holds only primitives/`String`s and mutates no fields.
- `Order` uses `List.copyOf`/`Map.copyOf`; line items and note values are immutable.
- `change...` and `with...` construct new `Order`s rather than modifying existing ones.
- Unchanged branches can be shared safely because they are immutable.
- `totalCents` is computed strictly from the active `Order` version's `lines`.
- Version is not incremented in pure domain methods; the persistence adapter assigns/verifies versions on commit.

### Limitations of the Example

- It handles **in-JVM values only**, without real DB transactions.
- `List.copyOf`/`Map.copyOf` may reuse immutable collections per contract; do not rely on identity.
- Because notes are `String`s, the map avoids mutable-value issues. Switching to `Map<String,MutableNote>` would require revisiting deep immutability.
- Inputs must not be concurrently mutated while the constructor snapshots them; otherwise, establish a consistent read boundary.
- `amountCents`/`totalCents` throw on `long` overflow; real financial logic needs rules for taxes, rounding, and exchange rates.
- Old and new copies both carry version 7 as **two proposals derived from snapshot v7**; neither must overwrite the other without a version check.

## 30. Before–After Comparison and Preserved Properties

From `main`:

| Attribute | `original` | `finalOrder` |
| --- | --- | --- |
| `id` | O-1 | O-1 |
| `version` | 7 | 7 (proposal, uncommitted) |
| `customer.id` | C-1 | C-1 |
| `customer.email` | an@example.test | an@example.test |
| `address.street` | 12 Pho A | 12 Pho A |
| `address.city` | Hanoi | Da Nang |
| `address.postalCode` | 100000 | 100000 |
| `BOOK.quantity` | 2 | 3 |
| `PEN.quantity` | 1 | 1 |
| `totalCents` | 40000 | 55000 |
| `notes.source` | web | web |
| `notes.priority` | absent | express |

Calling `mutableLines.clear()` after creating `Order` **does not erase** lines inside `Order`. Calling `mutableNotes.put("source","mobile")` **does not mutate** `Order`'s notes.

### Independent Copy Paths

`changeCustomerCity` rebuilds `Address → Customer → Order`, without copying each `OrderLine`.

`changeQuantity` rebuilds `OrderLine BOOK → List → Order`, without rebuilding `Customer` or `Address`.

`withNote` rebuilds `Map → Order`, without copying `List` or `Customer`.

That is the core benefit of **immutable values and valid structural sharing**: unchanged branches are preserved by value while only changed paths are rebuilt.

## 31. JUnit 5 Tests: Old Copy Unchanged, New Copy Right

JUnit 5 is an external library outside Java SE. The tests below assume `NestedImmutableUpdateLabTest.java` sits in the same package as `NestedImmutableUpdateLab`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class NestedImmutableUpdateLabTest {

    private NestedImmutableUpdateLab.Order sample() {
        var address = new NestedImmutableUpdateLab.Address(
            "12 Pho A", "Hanoi", "100000"
        );

        var customer = new NestedImmutableUpdateLab.Customer(
            "C-1", "an@example.test", address
        );

        return new NestedImmutableUpdateLab.Order(
            "O-1",
            7L,
            customer,
            List.of(
                new NestedImmutableUpdateLab.OrderLine(
                    "BOOK", 2, 15_000L
                ),
                new NestedImmutableUpdateLab.OrderLine(
                    "PEN", 1, 10_000L
                )
            ),
            Map.of("source", "web")
        );
    }

    @Test
    void changingCityPreservesOtherFieldsAndOldOrder() {
        var before = sample();
        var after = before.changeCustomerCity("Da Nang");

        assertEquals(
            "Hanoi", before.customer().address().city()
        );
        assertEquals(
            "Da Nang", after.customer().address().city()
        );

        assertEquals(before.id(), after.id());
        assertEquals(before.version(), after.version());
        assertEquals(
            before.customer().email(),
            after.customer().email()
        );
        assertEquals(
            before.customer().address().street(),
            after.customer().address().street()
        );
        assertEquals(
            before.customer().address().postalCode(),
            after.customer().address().postalCode()
        );
        assertEquals(before.lines(), after.lines());
        assertEquals(before.notes(), after.notes());
    }

    @Test
    void changingQuantityKeepsOriginalLinesAndCustomer() {
        var before = sample();
        var after = before.changeQuantity("BOOK", 3);

        assertEquals(40_000L, before.totalCents());
        assertEquals(55_000L, after.totalCents());

        assertEquals(2, before.lines().get(0).quantity());
        assertEquals(3, after.lines().get(0).quantity());
        assertEquals(before.lines().get(1), after.lines().get(1));
        assertEquals(before.customer(), after.customer());
        assertEquals(before.notes(), after.notes());
    }

    @Test
    void constructorDoesNotKeepMutableListOrMap() {
        var address = new NestedImmutableUpdateLab.Address(
            "Street", "City", "Code"
        );
        var customer = new NestedImmutableUpdateLab.Customer(
            "C", "c@example.test", address
        );

        var lines = new ArrayList<
            NestedImmutableUpdateLab.OrderLine
        >();
        lines.add(
            new NestedImmutableUpdateLab.OrderLine(
                "SKU", 1, 50L
            )
        );

        var notes = new HashMap<String, String>();
        notes.put("source", "web");

        var order = new NestedImmutableUpdateLab.Order(
            "O", 0L, customer, lines, notes
        );

        lines.clear();
        notes.put("source", "mobile");

        assertEquals(1, order.lines().size());
        assertEquals("web", order.notes().get("source"));

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.lines().clear()
        );
        assertThrows(
            UnsupportedOperationException.class,
            () -> order.notes().put("x", "y")
        );
    }

    @Test
    void unknownSkuAndDuplicateSkuAreRejected() {
        var before = sample();

        assertThrows(
            IllegalArgumentException.class,
            () -> before.changeQuantity("MISSING", 3)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> before.addLine(
                new NestedImmutableUpdateLab.OrderLine(
                    "BOOK", 1, 10L
                )
            )
        );
    }

    @Test
    void withNoteDoesNotChangePreviousNotes() {
        var before = sample();
        var after = before.withNote("priority", "express");

        assertFalse(before.notes().containsKey("priority"));
        assertEquals(
            "express", after.notes().get("priority")
        );
        assertEquals("web", after.notes().get("source"));
    }

    @Test
    void monetaryOverflowIsNotSilentlyAccepted() {
        var before = sample();

        var huge = new NestedImmutableUpdateLab.OrderLine(
            "HUGE", 2, Long.MAX_VALUE
        );

        var after = before.addLine(huge);

        assertThrows(
            ArithmeticException.class,
            after::totalCents
        );
    }
}
```

These tests verify **part of the contract**. They do not exercise real DB transactions, thread concurrency, or every schema combination.

## 32. Property-Based Testing for Updates

With deep nesting, asserting only the new value **is insufficient**. We must verify the parts that **must not change**.

### The "Old Remains Old" Law

For `update(x,a)=y`:

\[
observe(x)_{\text{after update}}=observe(x)_{\text{before update}}.
\]

For instance, updating city must not alter `customer.id`, `email`, `street`, `postalCode`, `lines`, `notes`, or `version`.

### The "Put–Get" Law for a Specific Field

\[
getCity(changeCity(order,c))=c
\]

for any valid city `c` (or normalized form if canonicalized).

### The "Put–Put" Law

\[
changeCity(changeCity(order,a),b)
\equiv changeCity(order,b).
\]

Because the last update overwrites the same field without side dependencies. Compare using value `equals`.

### Independent-Branch Commutativity Law

For `changeCity` and `withNote`, in our current model the two operations commute **by value**:

```java
var left = sample()
    .changeCustomerCity("Hue")
    .withNote("priority", "express");

var right = sample()
    .withNote("priority", "express")
    .changeCustomerCity("Hue");

assertEquals(left, right);
```

However, if a `"shippingFee"` note depends on city and must be recomputed on address change, the two operations **would no longer commute**. Properties hold only when domain invariants actually permit them.

### Generating Test Data

A property-based tool like jqwik can generate:

- Valid addresses and new city values.
- Lists with unique SKUs.
- Positive quantities and non-negative prices within non-overflowing ranges.
- Non-null map keys and values.
- Null or missing-key inputs to test error paths.

Separate the **valid domain** for law testing from the **invalid domain** for validation testing; do not confuse expected validation exceptions with law failures.

## 33. Step-by-Step Refactoring from Setter Chains to Immutable Updates

Suppose legacy code reads:

```java
order.getCustomer()
    .getAddress()
    .setCity(newCity);

order.getLines()
    .get(index)
    .setQuantity(newQuantity);
```

These operations mutate live objects, possibly ORM/SDK beans or shared state.

### Step 1 — Identify Owners and Aliases

Identify who holds `order`/`customer`/`address`/`lines`. Are other threads or requests reading/mutating them concurrently? Do getters trigger lazy I/O?

### Step 2 — Define Value Snapshots

Introduce domain records holding the fields needed for computation; snapshot collections and mutable objects at boundaries. Do not pull live ORM entities into the pure core.

### Step 3 — Place Invariants in Constructors/Factories

Enforce positive quantities, unique SKUs, and required address fields. When rules span multiple fields, constructors/factories ensure the newly built state is valid.

### Step 4 — Replace Setters with Domain Operations

```java
Order changed = oldOrder
    .changeCustomerCity(newCity)
    .changeQuantity(targetSku, newQuantity);
```

Avoid reducing APIs to `setNestedFieldByPath("customer.address.city",...)` when business operations need validation and authorization.

### Step 5 — Separate Persistence from Value Computation

A pure operation returns `changed`; the repository layer performs a conditional save with an expected version. Handle conflicts in the shell according to policy.

### Step 6 — Test Against Unintended Changes

Alongside changed fields, test all fields that must stay preserved. Test source aliases, nulls, duplicates, missing keys, and exceptions.

### Step 7 — Measure Performance

If version counts and collection sizes grow large, measure CPU, allocations/GC, latency, and evaluate persistent structures, chunking, or batch updates. **Never sacrifice domain invariants based on unrepresentative microbenchmarks.**

## 34. Review Checklist for Nested Updates

- [ ] Is source data truly immutable across all shared nodes?
- [ ] Are any mutable beans, Lists, Maps, arrays, or Dates still aliased?
- [ ] Did the update path rebuild every required ancestor node?
- [ ] Were unchanged branches preserved by value?
- [ ] Are same-typed fields (billing/shipping, old/new) protected against mix-ups?
- [ ] Are `withX` or domain operations used to centralize copying?
- [ ] Do constructors/factories validate and snapshot inputs?
- [ ] Are multi-field derived invariants recomputed when one field changes?
- [ ] Do missing IDs/keys follow a clear failure contract?
- [ ] Are duplicate IDs/SKUs rejected or allowed consistently with domain rules?
- [ ] Are nulls, empty collections, and missing keys clearly distinguished?
- [ ] Does a PATCH API distinguish "field omitted" from "clear field"?
- [ ] Could update callbacks be re-invoked (`AtomicReference`, retries)?
- [ ] Do update callbacks contain side effects requiring exactly-once semantics?
- [ ] Do DB writes enforce expected-version checks or proper transactions?
- [ ] Is object identity avoided as the indicator of value change?
- [ ] Do tests verify both new outputs and unchanged old inputs?
- [ ] If large Lists/Maps are copied frequently, have costs been measured?
- [ ] If using persistent collections, are their elements immutable?
- [ ] Are auditing, security, and authorization kept outside pure updates?

## 35. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Calling `new Order` performs a deep copy." | A new `Order` may still share mutable child objects |
| "Records copy all components deeply." | Records hold references; they do not deep-copy |
| "`List.copyOf` clones every element bean." | It only snapshots list structure, not elements |
| "Creating a new `Address` updates `Order`'s city." | You must rebuild `Customer` and `Order` along the path |
| "Deep-copying the whole graph is always safest." | Cycles, resources, identity, and cost can make it brittle |
| "Path copying an `ArrayList` costs only `O(depth)`." | Copying a list at the changed level still costs `O(n)` |
| "Persistent collections are always faster than `List`." | Depends on workload and implementation |
| "Persistent lists make element beans immutable." | Mutable child objects can still be mutated via aliases |
| "`withX` never needs maintenance when schemas evolve." | Copy methods must still propagate new fields |
| "The compiler catches all wrong-field copies." | Same-typed fields can be swapped and still compile |
| "Changing only city affects no other invariants." | Shipping fees or taxes may depend on city |
| "Keeping old `total` after changing quantity is fine." | Derived fields become stale and inconsistent |
| "An immutable snapshot is always up to date." | The DB can advance after the snapshot was taken |
| "Concurrent immutable updates cannot lose data." | Unconditional overwrites still cause lost updates |
| "`AtomicReference` updaters run strictly once." | CAS retries can invoke the function repeatedly |
| "Lenses solve transactions automatically." | Lenses only compose value get/set operations |
| "Empty `Optional` always means unchanged." | PATCH APIs must separate `Keep`/`Clear`/`Set` |
| "`==` tests immutability." | Reference identity differs from value equality |
| "Updating an immutable field updates the DB." | Infrastructure persistence is a separate side effect |
| "`ArrayList` is banned inside pure cores." | Unleaked local mutable builders can be fine |
| "Testing only the new value proves no bugs." | Always test unchanged branches and old snapshots |
| "Preserving version during copy means committed." | Persistence must check and advance proposal versions |

## 36. Practice Exercises

### Exercise 1 — Identifying the Copy Path

An `Order` holds a `Customer`, which holds an `Address`. To change `Address.city` without mutating the old `Order`, which nodes must be rebuilt?

### Exercise 2 — Checking Aliasing

`record Bag(List<StringBuilder> items) {}` uses `List.copyOf` in its constructor. The caller mutates the original `StringBuilder`. Does `Bag` change observably?

### Exercise 3 — Swapped-Field Bug

In `Address(street,city,postalCode)`, does `new Address(old.postalCode(), city, old.street())` compile? How can we reduce this hazard?

### Exercise 4 — Updating a List by Index

Write an update for `List<OrderLine>` at index 2 without mutating the original list. What failure cases should be handled?

### Exercise 5 — Updating a List by SKU

If `changeQuantity` encounters two lines with the same SKU, should it update the first one or throw? What determines the answer?

### Exercise 6 — Nested Map

With `Map<String,List<LineValue>>`, changing a line in warehouse `HN` requires updating which layers?

### Exercise 7 — Missing Keys

In `withNote(key,value)`, if `key` is absent, should it add or fail? How should the contract be expressed?

### Exercise 8 — Missing Secondary Address

If `secondaryAddress=Optional.empty`, what should `changeSecondaryCity` do? State at least two reasonable policies.

### Exercise 9 — Patch Fields

Why is `String city=null` insufficient to distinguish "city not sent" from "city=null sent to clear"?

### Exercise 10 — Derived Total

An `Order` stores both `lines` and `totalCents`. Does changing quantity without recomputing total break consistency?

### Exercise 11 — Commutativity

Do `changeCity` and `changeQuantity` commute in every domain model? Give a counterexample.

### Exercise 12 — Structural Sharing

When only changing city, can the new `Order` reuse the old `List<OrderLine>`? Under what condition?

### Exercise 13 — Large Copy-on-Write Lists

An application copies a 100,000-element `List` on every single-element edit, thousands of times per second. What should be measured and which structures should be evaluated?

### Exercise 14 — `AtomicReference`

Why must you not place `sendEmail()` inside the function passed to `updateAndGet`?

### Exercise 15 — Versioning

Two requests both read version 7 and each creates a new `Order`. Why are conditional DB writes needed?

### Exercise 16 — Lens Laws

Explain `get(set(s,a))=a`. How must it adapt if values are normalized during `set`?

### Exercise 17 — Structural Sharing

Can a persistent vector safely share a node holding a mutable bean? What happens if that bean is mutated?

### Exercise 18 — Field-Preservation Tests

Write assertions for `changeCustomerCity`: verify not only the new city, but also unchanged street, postal code, email, lines, notes, and version.

### Exercise 19 — API Choice

For a two-level model with a single update operation, must we introduce a lens library?

### Exercise 20 — I/O Boundaries

An app receives a JSON PATCH, loads an `Order` from the DB, changes city, and emits an event. What belongs in the pure core versus the effectful shell? How are conflicts handled?

## 37. Exercise Solutions Guide

**Exercise 1.** Build a new `Address`, a new `Customer` pointing to the new `Address`, and a new `Order` pointing to the new `Customer`. Unchanged branches can be shared if immutable.

**Exercise 2.** Yes. `List.copyOf` keeps the same `StringBuilder` references. When the builder is mutated, values seen through `Bag` change. Convert elements to immutable `String`/value objects.

**Exercise 3.** Yes, because all three fields have type `String`. Use `withCity`, distinct value types for different concepts, and field-preservation tests.

**Exercise 4.** Create `ArrayList<>(source)`, retrieve the old line, replace via `set` in the copy, and return `List.copyOf(copy)`. Handle negative/out-of-bounds indices, nulls, invalid quantities, and any mutable elements.

**Exercise 5.** Depends on the domain. If SKU is a unique key, the constructor should reject duplicates and updates target one line. If duplicate SKUs are meaningful (lots/options), use a more specific key; never silently edit the first match.

**Exercise 6.** Create a new `LineValue`, a new list for `HN`, and a new outer `Map`. Lists for other warehouses can be shared if immutable.

**Exercise 7.** `withNote` usually means upsert (add or replace). To "replace only an existing key", name it `replaceExistingNote` and fail when missing. Make the contract explicit.

**Exercise 8.** Either report `MissingAddress` or require full address details to construct a new `Address`. Do not synthesize blank data violating invariants.

**Exercise 9.** Track field presence explicitly, or use a three-branch ADT `Keep/SetTo/Clear`. A single `Optional.empty` is ambiguous when empty carries multiple meanings.

**Exercise 10.** Yes. The old total no longer matches the new lines. Either omit stored derived totals or recompute/validate them in one central place.

**Exercise 11.** Not universally. If shipping fees depend on city and quantities/weight, changing city affects the fee, making update and recomputation ordering significant.

**Exercise 12.** Yes, if the `List` and all its elements are immutable by contract. Unsafe if the `List` holds mutable beans with external aliases.

**Exercise 13.** Measure CPU, allocations/op, GC, latency, and peak memory; consider persistent vectors/maps, indexing, or batch updates with local builders. Never assume one algorithm wins across all workloads.

**Exercise 14.** `updateAndGet` can re-invoke the updater when CAS fails. Multiple emails could be sent even though only one state transition commits. Move side effects outside and apply idempotency where needed.

**Exercise 15.** Request B updating from an old version could overwrite A's change. The DB needs atomic expected-version checks to report conflicts or reload and recompute per policy.

**Exercise 16.** After setting subpart `a`, reading it back must return `a`. If the setter canonicalizes values, compare against the canonical form or restrict the law to already-canonical inputs.

**Exercise 17.** Unsafe under deep immutability if the bean can mutate via an alias. Both versions observe the mutation despite immutable structural nodes.

**Exercise 18.** Alongside `assertEquals(newCity, after.customer().address().city())`, assert all other fields equal the prior version, and verify the old version's city stays unchanged.

**Exercise 19.** No. `withCity`/`withAddress` or domain operations are usually sufficient and clearer. Lenses shine when frequently composing many deep update paths.

**Exercise 20.** The shell parses/validates the request, loads the snapshot and version, and invokes pure `changeCustomerCity`. The shell then executes a conditional write and publishes events per transaction/outbox rules; conflicts either inform callers or reload and recompute if safe.

## 38. Summary

**Updating nested immutable data** transforms **an old value structure into a new value structure**, rather than mutating a leaf inside an object graph and hoping nothing else notices. Changing a deep field generally requires rebuilding **ancestor nodes along the path**; unchanged branches can be **shared** when they are contractually immutable.

**Manual copying has clear limits:** long nested constructor calls, easily swapped same-typed fields, omitted fields as schemas evolve, forgotten derived fields, skipped validation, leaked mutable aliases, and tangled logic across deep Lists/Maps. `record`, `final`, `List.copyOf`, and `Map.copyOf` solve only part of the problem; true deep immutability requires governing **the entire observable graph**.

Select alternatives to fit real complexity: `withX` and domain operations for small models; lenses when composing many update paths; local builders when constructing large outputs; persistent structures when updating frequently while retaining many versions. **Path copying with `ArrayList`/`HashMap` still incurs collection-copy costs**, unlike logarithmic updates in persistent trees.

Finally, an immutable `Order` **does not prevent races or lost updates in the database**. Storage layers remain responsible for versions, transactions, retries, idempotency, and side effects. That is the pragmatic spirit of functional programming in Java: **pure value computation and updates in the core; explicit state and I/O management at the boundary**.

**Closing question when reviewing an update:** "Which path was rebuilt, which branches are shared, who can still mutate anything, which invariants must hold, and what happens if another writer commits first?" Answering all five gives your nested-update design a dependable foundation.
