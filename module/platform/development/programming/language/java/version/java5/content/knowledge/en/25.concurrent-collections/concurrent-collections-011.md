# Thread Safety of Elements Stored Inside Concurrent Collections

## 1. A thread-safe collection does not mean thread-safe elements

A concurrent collection such as `ConcurrentHashMap`, `CopyOnWriteArrayList`, or `BlockingQueue` allows multiple threads to access the collection structure according to its thread-safety contract. However, **objects stored inside the collection can still be mutable and unsafe when multiple threads modify them concurrently**.

For example, a `ConcurrentHashMap<String, UserProfile>` can protect adding, replacing, or retrieving mappings by key. It does not automatically synchronize calls to `profile.setDisplayName(...)` on the same `UserProfile` object after it has been retrieved.

Two layers of guarantees must be distinguished:

- **Collection structural safety:** operations on the map/list/queue are coordinated so that internal structure is not corrupted under concurrent access.
- **Element thread-safety:** whether the fields and behaviors inside the shared object are protected when multiple threads read/write them.

Example:

```java
final class UserProfile {
    private final String userId;
    private String displayName;
    private int level;

    UserProfile(String userId, String displayName, int level) {
        this.userId = userId;
        this.displayName = displayName;
        this.level = level;
    }

    String getDisplayName() {
        return displayName;
    }

    void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}

ConcurrentMap<String, UserProfile> profiles =
        new ConcurrentHashMap<String, UserProfile>();

UserProfile profile = profiles.get("user-1");

// Map an toàn luồng không tự đồng bộ lời gọi này:
profile.setDisplayName("An Nguyen");
```

If another thread concurrently calls `getDisplayName()` or updates the same object, correctness depends on how `UserProfile` is designed.

**Key rule:** check the collection's contract and each element type's thread-safety contract separately. Do not infer that every object retrieved from a concurrent collection is safe for concurrent modification.

## 2. What does a collection protect?

Each implementation has its own contract, but concurrent collections typically protect structural operations and provide memory coordination rules when elements are inserted or retrieved.

For example, with `ConcurrentHashMap`:

- Multiple threads can call `get`, `put`, `remove`, and conditional operations according to the map's contract.
- The mapping for a key is updated using appropriate atomic operations such as `putIfAbsent`, `replace`, or `compute`.
- Retrieving a mapping after another thread inserts a value guarantees visibility of initialization actions that occurred before inserting the value into the map.
- The map does not automatically lock methods of the value object after returning the reference to the caller.

Example with a concurrent list:

```java
List<UserProfile> profiles =
        new CopyOnWriteArrayList<UserProfile>();

profiles.add(new UserProfile("u-1", "An", 3));
UserProfile first = profiles.get(0);
first.setDisplayName("An Nguyen");
```

`CopyOnWriteArrayList` protects the list structure via copy-on-write; its iterator observes a structural snapshot at creation time. However, `first` is still a reference to a potentially mutable `UserProfile` object. Modifying that object does not create a new copy of the element and is not automatically synchronized by the list.

Similarly, a `BlockingQueue<UserProfile>` protects the handoff of elements between producer and consumer; it does not turn mutable fields of `UserProfile` into atomic fields.

## 3. Safe publication: publishing initialized objects

Before discussing multiple threads modifying an object, it is necessary to ensure the object is **safely published (safe publication)**. Receiving threads must see the reference and initialized state according to Java Memory Model rules.

Concurrent collections provide memory consistency relationships for handing off elements. For instance, with `ConcurrentMap`, actions in one thread prior to placing an object into the map happen-before actions subsequent to accessing or removing the corresponding mapping in another thread.

Example:

```java
final class PublishedProfile {
    private final String userId;
    private final String displayName;

    PublishedProfile(String userId, String displayName) {
        this.userId = userId;
        this.displayName = displayName;
    }

    String getUserId() {
        return userId;
    }

    String getDisplayName() {
        return displayName;
    }
}

ConcurrentMap<String, PublishedProfile> profiles =
        new ConcurrentHashMap<String, PublishedProfile>();

PublishedProfile profile = new PublishedProfile("u-1", "An");
profiles.put(profile.getUserId(), profile);

// Luồng khác lấy mapping bằng profiles.get("u-1").
```

Initialization actions prior to `put` are published to reader threads that retrieve the corresponding mapping. `final` fields also help express unchanging initialized state.

However, safe publication only guarantees that the state established before the publication point is visible according to the memory contract. It **does not automatically protect modifications to the object after it has been placed into the collection**.

## 4. Designing immutable elements is the simplest choice

If data does not need to change after creation, prefer immutable objects. Immutable objects do not allow state modification after the constructor; multiple threads can read the same instance without needing locks for each getter.

```java
public final class ImmutableUserProfile {
    private final String userId;
    private final String displayName;
    private final int level;

    public ImmutableUserProfile(String userId, String displayName, int level) {
        this.userId = userId;
        this.displayName = displayName;
        this.level = level;
    }

    public String getUserId() {
        return userId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getLevel() {
        return level;
    }
}
```

Immutable instances can be stored in `ConcurrentHashMap`:

```java
ConcurrentMap<String, ImmutableUserProfile> profiles =
        new ConcurrentHashMap<String, ImmutableUserProfile>();

profiles.put("u-1", new ImmutableUserProfile("u-1", "An", 3));
```

When a profile needs to change, create a new object and replace the mapping with an appropriate operation:

```java
ImmutableUserProfile oldProfile = profiles.get("u-1");
ImmutableUserProfile newProfile =
        new ImmutableUserProfile("u-1", "An Nguyen", 4);

if (oldProfile != null) {
    profiles.replace("u-1", oldProfile, newProfile);
}
```

The three-argument overload replaces only if the mapping still holds the old object according to equality rules. If multiple threads update concurrently, callers must check the boolean result and have an appropriate retry or conflict-handling strategy.

**Immutability must be deep immutability:** if an object holds a mutable list and returns that list directly via a getter, state can still be modified from outside. Use immutable elements, defensive copies, or unmodifiable collections with controlled ownership.

## 5. If the element is mutable, synchronize inside the object itself

There are cases where an object needs to change after being placed into a collection. In those cases, make the object itself responsible for protecting its own state.

One way is to use `synchronized` methods:

```java
public final class AccountSnapshot {
    private long balance;

    public AccountSnapshot(long initialBalance) {
        this.balance = initialBalance;
    }

    public synchronized long getBalance() {
        return balance;
    }

    public synchronized void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        balance += amount;
    }

    public synchronized boolean withdraw(long amount) {
        if (amount < 0 || balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }
}
```

When the object is stored in a concurrent collection, multiple threads can retrieve the same reference:

```java
ConcurrentMap<String, AccountSnapshot> accounts =
        new ConcurrentHashMap<String, AccountSnapshot>();

accounts.put("account-1", new AccountSnapshot(1000));

// Các luồng lấy cùng object và gọi phương thức đồng bộ của nó.
AccountSnapshot account = accounts.get("account-1");
account.deposit(100);
```

The object's monitor protects operations on `balance`. This is separate from the map's mechanism for protecting mappings.

Principles:

- Every read/write path related to an invariant must use the same synchronization mechanism.
- Do not let a getter read a mutable field directly while a setter writes via a synchronized method.
- Keep synchronized regions small enough; avoid invoking callbacks or performing long I/O while holding a lock.
- If a business operation updates multiple objects, locking each object individually may not protect global invariants.

## 6. Use atomic fields for simple state

For counters or single values requiring atomic updates, classes in `java.util.concurrent.atomic` such as `AtomicInteger`, `AtomicLong`, or `AtomicReference` can be used.

Example:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestStats {
    private final AtomicInteger requestCount = new AtomicInteger();

    public int recordRequest() {
        return requestCount.incrementAndGet();
    }

    public int getRequestCount() {
        return requestCount.get();
    }
}
```

Put the stats object into a map:

```java
ConcurrentMap<String, RequestStats> stats =
        new ConcurrentHashMap<String, RequestStats>();

stats.putIfAbsent("service-A", new RequestStats());

RequestStats serviceStats = stats.get("service-A");
serviceStats.recordRequest();
```

If multiple threads retrieve the same `RequestStats`, `incrementAndGet()` updates the counter atomically.

However, an atomic field does not automatically make the entire object thread-safe. If an object has multiple fields that must change together, one `AtomicInteger` only protects operations on that integer itself; it does not create transactions across fields.

For example, if the invariant `available + reserved = total` must be maintained, updating two separate `AtomicInteger`s can still allow reader threads to observe an intermediate state. Use a shared lock, an immutable state swapped with `AtomicReference`, or an atomic design suited to the entire invariant.

## 7. ConcurrentHashMap does not synchronize value methods

A common mistake is assuming that because the map is thread-safe, value objects are also locked when accessed through the map.

```java
ConcurrentMap<String, List<String>> tags =
        new ConcurrentHashMap<String, List<String>>();

tags.put("u-1", new ArrayList<String>());

// Hai luồng cùng lấy đúng một ArrayList:
List<String> userTags = tags.get("u-1");
userTags.add("java");
```

`ConcurrentHashMap.get` is safe; however, `ArrayList.add` is unprotected when multiple threads modify the same list. Race conditions, lost updates, or inconsistent state observations can occur.

Solutions depending on requirements:

1. Use a concurrent collection inside the map, such as `CopyOnWriteArrayList` when reads are frequent and updates are rare.
2. Wrap the list with `Collections.synchronizedList` and follow locking rules during iteration.
3. Store immutable values; when updating, create a new copy and conditionally replace the mapping.
4. Assign a dedicated lock per value or per group of states requiring coordination.

Example using a thread-safe inner collection as well:

```java
ConcurrentMap<String, List<String>> tags =
        new ConcurrentHashMap<String, List<String>>();

tags.putIfAbsent(
        "u-1",
        new CopyOnWriteArrayList<String>()
);

List<String> userTags = tags.get("u-1");
userTags.add("java");
```

Here both the map and the list have their own coordination mechanisms. However, `CopyOnWriteArrayList` fits read-heavy, write-rare workloads; each structural modification creates a new array copy, so it is unsuitable for continuously updated or very large lists.

## 8. Nested collections need protection at every layer

A structure like `ConcurrentMap<String, List<Order>>` has at least two layers of state:

- Outer map: maps customer ID to a list.
- Inner list: the collection of orders for one customer.

ConcurrentMap only protects the mapping layer. It does not make the inner list thread-safe. Conversely, using a synchronized list does not automatically protect replacing the outer mapping.

Example design using a synchronized list:

```java
ConcurrentMap<String, List<String>> labels =
        new ConcurrentHashMap<String, List<String>>();

List<String> candidate =
        Collections.synchronizedList(new ArrayList<String>());

List<String> existing = labels.putIfAbsent("customer-1", candidate);
List<String> actual = existing == null ? candidate : existing;

actual.add("priority");
```

This approach protects single list operations through the wrapper. When iterating, you still must synchronize on the list itself:

```java
synchronized (actual) {
    for (String label : actual) {
        System.out.println(label);
    }
}
```

Do not iterate over a synchronized collection while omitting the external lock as instructed by the API. The iterator does not automatically hold the lock for the entire loop.

Another option is to use a concurrent collection at the inner layer if the semantics fit, or avoid sharing a mutable list by storing an immutable snapshot.

## 9. A collection snapshot is not a deep snapshot of elements

Some collections create structural snapshots. For example, the iterator of `CopyOnWriteArrayList` holds an array of references captured at the time the iterator was created.

```java
CopyOnWriteArrayList<UserProfile> profiles =
        new CopyOnWriteArrayList<UserProfile>();

UserProfile profile = new UserProfile("u-1", "An", 3);
profiles.add(profile);

Iterator<UserProfile> iterator = profiles.iterator();
```

The iterator does not reflect structural additions or removals occurring after its creation. However, it still contains **references to the same UserProfile objects**. If an object is mutable and modified, the iterator may read the same modified object.

Similarly, `new ArrayList<>(source)` creates a shallow structural copy: the new list holds the old element references. It does not clone each element.

To get a deep snapshot, you must define how to copy each element type and nested objects inside. No generic collection copy operation automatically knows how to properly copy a business object graph.

## 10. Unmodifiable views also do not make elements immutable

`Collections.unmodifiableList(source)` prevents callers from altering structure through the view. It does not make `source` immutable and does not freeze element objects.

```java
List<UserProfile> source = new ArrayList<UserProfile>();
UserProfile profile = new UserProfile("u-1", "An", 3);
source.add(profile);

List<UserProfile> readOnly =
        Collections.unmodifiableList(source);

// Không thể readOnly.add(...), nhưng vẫn có thể:
profile.setDisplayName("An Nguyen");
```

Whoever holds the `profile` reference can still modify the object. If the element's getters are unsynchronized, readers going through `readOnly` can still encounter visibility issues or races.

If read-only data needs to be exposed:

- Do not expose mutable aliases of the source collection.
- Create a defensive structural copy if a snapshot is needed.
- Use immutable element objects or return immutable DTOs/values.
- If elements must be mutable, provide synchronized update APIs instead of returning the object directly to callers.

## 11. Using ConcurrentMap to replace versioned immutable objects

An easy-to-control pattern is keeping immutable values and replacing the entire mapping when a new version arrives. Conditional replace operations help avoid overwriting a newer update.

```java
final class ProfileVersion {
    final String name;
    final long version;

    ProfileVersion(String name, long version) {
        this.name = name;
        this.version = version;
    }
}

ConcurrentMap<String, ProfileVersion> profiles =
        new ConcurrentHashMap<String, ProfileVersion>();

ProfileVersion oldValue = profiles.get("u-1");

if (oldValue != null) {
    ProfileVersion newValue = new ProfileVersion(
            "An Nguyen",
            oldValue.version + 1
    );

    boolean updated =
            profiles.replace("u-1", oldValue, newValue);

    if (!updated) {
        // Một luồng khác đã thay mapping; cần đọc lại hoặc xử lý conflict.
    }
}
```

In the example, `ProfileVersion` is immutable by design if it only holds immutable fields. Replacing the mapping is atomic per the map contract; the caller does not modify the old object but creates a new version.

If multiple threads update continuously, a bounded compare-and-set loop, conflict handling, or Java 8+ `compute` APIs may be needed. Do not retry infinitely under high load.

## 12. Locking an object and locking a collection are two different scopes

A collection may use internal mechanisms to protect its structure; an element object may use its own monitor or lock. These two locks do not automatically substitute for each other.

Example:

```java
ConcurrentMap<String, Account> accounts =
        new ConcurrentHashMap<String, Account>();

Account account = accounts.get("a-1");

synchronized (account) {
    account.applyMonthlyFee();
}
```

The synchronized block above protects state that `Account` specifies uses the same monitor. It does not lock the mapping in the map and does not prevent another thread from replacing the mapping for key `a-1`.

Conversely, `accounts.replace(...)` does not automatically lock fields inside the old or new object.

Avoid designs where one thread locks the collection and then locks an element, while another thread locks the element and then locks the collection; opposing lock orders can cause deadlock. Establish a consistent lock ordering and keep locked regions short.

## 13. Choosing a strategy by element type

| Element characteristic | Strategy to consider | Limitations to remember |
| --- | --- | --- |
| Read-only data after creation | Immutable object + safe publication | Must ensure deep immutability |
| Simple state such as counters | AtomicInteger/AtomicLong | Protects only the atomic variable, not multi-field invariants |
| Multiple fields updated together | synchronized or Lock inside the object | All access paths must adhere to the same lock |
| Value changing by version | Immutable value + conditional replace | Callers must handle conflicts when replace fails |
| Map containing frequently updated lists | Concurrent collection at the inner layer or separate lock | Protect both the outer map and inner list |
| Very read-heavy, rare list updates | CopyOnWriteArrayList | Copy cost on every modification |
| Need only a structural snapshot | Defensive copy or appropriate snapshot iterator | Mutable elements are still shared |
| Need multiple objects to change as one transaction | Shared lock or persistence-layer transaction | Atomic map operations are not multi-object transactions |

No single wrapper automatically makes an entire object graph thread-safe. Choose protection based on ownership, read/write frequency, invariants, and element lifetime.

## 14. Common mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Thinking ConcurrentHashMap makes values thread-safe | Multiple threads modifying the same value object can race | Design immutable values or synchronize internally |
| Thinking CopyOnWriteArrayList deep-copies elements | Snapshot iterators still hold the same object references | Distinguish structural snapshots from deep snapshots |
| Putting an ArrayList into ConcurrentHashMap and updating concurrently | The inner list is unprotected | Use a synchronized/concurrent list or immutable snapshots |
| Using AtomicInteger and assuming the whole object is safe | Other fields can still race; multi-field invariants are not atomic | Use a shared lock or appropriate atomic state |
| Publishing an object before the constructor finishes | Other threads may observe uninitialized state | Do not let `this` escape; publish after constructor completion |
| Treating an unmodifiable view as proof of immutability | Other aliases can still modify the collection and elements remain mutable | Manage ownership, copies, and immutable elements |
| Iterating a synchronized list without locking the list | Iterator can contend with modification operations | Synchronize on the wrapper itself throughout the loop |
| Locking only updates while reading fields outside the lock | Readers may fail to see updates per memory rules | All read/write paths must use the same mechanism |
| Replacing a value object then mutating the old one as if the map updated | Other callers may still hold the old reference | Use immutable versions and clearly define ownership |
| Locking the map and elements in inconsistent order | Risk of deadlock | Enforce a system-wide lock ordering |
| Thinking putting into a queue means processing is done | Queue only hands off the object; the consumer may fail later | Use acknowledgements/Futures/business state |

## 15. Practice exercises

**Exercise 1 — Distinguish two layers of safety.** Create a `ConcurrentHashMap<String, ArrayList<String>>`. Have two threads retrieve the list for the same key and add elements. Observe the issue and explain why the map is safe while the list is not.

**Exercise 2 — Immutable element.** Design `UserProfile` with only final fields. When updating the name, create a new object and use `replace(key, oldValue, newValue)`. Have two threads update concurrently and handle the case where one replace fails.

**Exercise 3 — Mutable element with synchronized.** Write `Account` with a balance and synchronized deposit/withdraw methods. Store multiple accounts in a ConcurrentHashMap and have multiple threads operate on the same account. Verify the non-negative balance invariant.

**Exercise 4 — Atomic field.** Create `RequestStats` with an `AtomicLong` counting requests. Share the object in a ConcurrentHashMap and increment the counter from multiple threads. Add another field to show that an atomic counter does not protect invariants between two fields.

**Exercise 5 — Nested collections.** Compare a map holding ArrayList, synchronizedList, and CopyOnWriteArrayList. Test concurrent additions/removals/iteration, and evaluate the write cost of each approach.

**Exercise 6 — Shallow vs. deep snapshot.** Create a list containing mutable objects, copy it using `new ArrayList<>(source)`, then modify an object through the original reference. Observe that the copy still sees the changed object. Design a per-element copy operation to create a deep snapshot suited to the data domain.

**Exercise 7 — Publication.** Create an object with both final and mutable fields and publish it via ConcurrentHashMap. Distinguish operations before `put` from modifications after `put`; identify which operations are guaranteed visible and which require separate synchronization.

## 16. Takeaways

- Concurrent collections protect **collection structure and operations per their contract**, and do not automatically make objects stored inside thread-safe.
- Safe publication via ConcurrentMap/BlockingQueue helps receiving threads see state initialized prior to handoff; it does not synchronize subsequent modifications.
- Prefer immutable elements and safe publication. When updates are needed, create a new version and conditionally replace the mapping.
- If elements are mutable, synchronize inside the object using a monitor/Lock or use atomic fields within the proper scope; all related read/write paths must follow the same mechanism.
- Nested collections require protection at each layer: a safe outer map does not make an inner list safe.
- Snapshot iterators, defensive copies, and unmodifiable views usually only protect structure; mutable elements can still be shared.
- Atomic fields do not create multi-field transactions; an atomic operation on one mapping does not protect invariants across multiple objects.
- Design ownership, lifecycle, and update protocols clearly; do not rely on the word "concurrent" in a collection's name to infer immutability of an entire object graph.
