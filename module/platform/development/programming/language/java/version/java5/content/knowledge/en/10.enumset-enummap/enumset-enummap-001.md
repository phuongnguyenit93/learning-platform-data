# Purpose and Bit-Vector Representation of EnumSet

## 1. Why Does Java Have `EnumSet`?

In Java, an **enum** describes a predefined set of constants, such as operation permissions, job statuses, or toggle options. When you need to store **a subset** of those constants, you need a structure that can quickly answer the question “is this constant in the set or not?”, while also supporting adding, removing, union, and intersection of sets.

`EnumSet<E extends Enum<E>>`, introduced alongside enums in **Java 5**, is a specialized `Set` implementation for this exact need. It is still used in modern Java because of its compact design, clear type expressiveness, and efficient operations over a finite set of enum constants.

Suppose an authorization system has five permissions:

```java
enum Permission {
    READ,
    WRITE,
    DELETE,
    EXPORT,
    AUDIT
}
```

Instead of storing `"READ"`, `"EXPORT"` as strings or manually managing numeric flags, we represent the permission set:

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.READ,
        Permission.EXPORT
);

System.out.println(granted.contains(Permission.READ));   // true
System.out.println(granted.contains(Permission.DELETE)); // false
```

Here, `EnumSet<Permission>` means “a set of permissions belonging to the `Permission` enum”. The compiler can reject values of the wrong type; the set also contains no duplicate elements, just like any other `Set`.

### Learning Objectives

After this lesson, you will be able to:

- Explain why `EnumSet` is suitable for representing a subset of enum constants.
- Visualize how bit positions represent individual constants, including when an enum has more than 64 constants.
- Initialize and manipulate an `EnumSet` using the standard APIs in current use.
- Understand iteration order, `null` restrictions, mutability, and thread safety.
- Choose `EnumSet` in the right place and avoid depending on implementation details or `ordinal()` in stored data.

## 2. How Does `EnumSet` Represent a Set of Constants?

The distinctive characteristic of `EnumSet` is that **whether an element is present or absent** can be represented by **a single bit**. Each constant of an enum has a position by declaration order, corresponding to `ordinal()` starting from `0`.

With the `Permission` enum above:

| Constant | `ordinal()` | Corresponding bit position |
| --- | ---: | --- |
| `READ` | 0 | Bit 0 |
| `WRITE` | 1 | Bit 1 |
| `DELETE` | 2 | Bit 2 |
| `EXPORT` | 3 | Bit 3 |
| `AUDIT` | 4 | Bit 4 |

If the set contains `READ` and `EXPORT`, you can **visualize** the bit pattern as follows:

```text
                  AUDIT EXPORT DELETE WRITE READ
Vị trí bit:          4      3      2     1     0
Có trong tập?        0      1      0     0     1

Mẫu bit minh họa:            0b01001
Tập enum:              {READ, EXPORT}
```

Interpretation:

- Bit 0 is `1`: the constant `READ` is present.
- Bit 3 is `1`: the constant `EXPORT` is present.
- Bits 1, 2, 4 are `0`: `WRITE`, `DELETE`, `AUDIT` are not in the set.
- Adding `AUDIT` corresponds to marking bit 4 as `1`, producing the pattern `0b11001` in this model.

`EnumSet` does not require users to compute integers from bits themselves. The `add`, `remove`, and `contains` operations completely hide the underlying mechanism.

**Important distinction:** The `0b01001` pattern is only used to explain the principle. This is **not a communication or storage format guaranteed by the `EnumSet` API**. Do not build long-lived permission codes yourself using `1 << permission.ordinal()`; changing the order of constants can change the meaning of those bits.

### 2.1. Enums with Up to 64 Constants

In common OpenJDK implementations, `EnumSet` uses a `long` field containing 64 bits to represent the set of constants when the enum has **at most 64 constants**. The internal implementation class is commonly called `RegularEnumSet`.

With the five `Permission` constants, only five bits are meaningful; the remaining bits do not correspond to any constant.

From this model it can be understood that:

- `contains(x)`: checks the bit at the position corresponding to `x`.
- `add(x)`: turns on the corresponding bit.
- `remove(x)`: turns off the corresponding bit.
- `addAll`, `retainAll`, `removeAll` between sets of the same enum type: can leverage bitwise operations to execute efficiently.

Do not equate `EnumSet` using bits with `EnumSet` itself being a `long` number: the object also carries enum type information and the characteristics of a Java collection.

### 2.2. Enums with More Than 64 Constants

An enum can have **more than 64 constants**. `EnumSet` still works with the same API (the example below assumes `BigEnum` has been declared with more than 64 constants):

```java
EnumSet<BigEnum> selected = EnumSet.noneOf(BigEnum.class);
// selected.add(BigEnum.SOME_CONSTANT);
```

In OpenJDK, this case is typically handled with a **`long[]` array** containing enough 64-bit words to cover the constants; the internal implementation class is commonly called `JumboEnumSet`.

Examples of bit-group requirements:

| Number of enum constants | Number of 64-bit groups needed in the model |
| ---: | ---: |
| 5 | 1 |
| 64 | 1 |
| 65 | 2 |
| 130 | 3 |

This is a **common implementation detail**, useful for understanding why `EnumSet` is memory-efficient. The usage contract of `EnumSet` is the enum-specialized `Set` interface; application code should not depend on internal class names, `long`/`long[]` fields, or the implementation of a specific JDK.

## 3. Characteristics Belonging to the API Contract

The following characteristics are what you should rely on when designing source code:

| Characteristic | Meaning in usage |
| --- | --- |
| **Enum-only** | The element type is a specific enum; you cannot create `EnumSet<String>` or mix constants from two enums. |
| **No duplicates** | Adding an already-present constant again does not create a new element. |
| **Natural enum order** | When iterated, constants appear in **declaration order** in the enum, not insertion order. |
| **No `null` elements** | `add(null)` throws `NullPointerException`; `contains(null)` returns `false`. |
| **Mutable** | Operations `add`, `remove`, `clear` modify the set, unless you additionally wrap it in a read-only wrapper. |
| **Not synchronized** | Threads concurrently modifying an `EnumSet` must have a synchronization strategy or avoid sharing a mutable set. |
| **Specialized and compact** | Designed for efficient enum set operations, typically saving overhead compared to general-purpose set structures. |

One small note: `contains(null)` is safe because it returns `false`, but that does **not** mean `EnumSet` can store `null`. If business logic needs to express “unspecified”, model the missing-information state outside the set or use an explicitly named enum constant when truly appropriate.

```java
EnumSet<Permission> allowed = EnumSet.noneOf(Permission.class);

System.out.println(allowed.contains(null)); // false
// allowed.add(null); // Ném NullPointerException
```

## 4. Creating `EnumSet` According to Each Need

`EnumSet` is an abstract class; we do not use `new EnumSet<>()`. Instead, use the **static factory methods**:

| Method | Purpose | Example |
| --- | --- | --- |
| `EnumSet.noneOf(Permission.class)` | Create an empty set that knows the exact enum type | No permissions |
| `EnumSet.of(Permission.READ)` | Create a set containing one or several specific constants | Read permission |
| `EnumSet.allOf(Permission.class)` | Create a set containing all constants of the enum | All permissions |
| `EnumSet.range(WRITE, EXPORT)` | Create a set containing constants in the range **inclusive of both endpoints**, by declaration order | `WRITE`, `DELETE`, `EXPORT` |
| `EnumSet.complementOf(set)` | Get all constants of the same enum **not present in** the passed set | Remaining permissions |
| `EnumSet.copyOf(set)` | Create an independent copy of the passed set | Copy a permission set |

Example:

```java
import java.util.EnumSet;

class EnumSetFactories {
    enum Permission {
        READ, WRITE, DELETE, EXPORT, AUDIT
    }

    public static void main(String[] args) {
        EnumSet<Permission> empty =
                EnumSet.noneOf(Permission.class);
        EnumSet<Permission> some =
                EnumSet.of(Permission.READ, Permission.EXPORT);
        EnumSet<Permission> all =
                EnumSet.allOf(Permission.class);
        EnumSet<Permission> interval =
                EnumSet.range(Permission.WRITE, Permission.EXPORT);
        EnumSet<Permission> others =
                EnumSet.complementOf(some);
        EnumSet<Permission> copy =
                EnumSet.copyOf(some);

        System.out.println(empty);    // []
        System.out.println(some);     // [READ, EXPORT]
        System.out.println(all);      // [READ, WRITE, DELETE, EXPORT, AUDIT]
        System.out.println(interval); // [WRITE, DELETE, EXPORT]
        System.out.println(others);   // [WRITE, DELETE, AUDIT]

        copy.add(Permission.AUDIT);
        System.out.println(some); // [READ, EXPORT]: tập gốc không đổi
    }
}
```

`range` depends on **enum declaration order**, not permission levels. Only use this approach when consecutive constants truly form a meaningful business group; otherwise, `of(...)` is easier to understand.

### Empty Sets and the `copyOf` Pitfall

The `EnumSet.copyOf(Collection)` method needs to know the element enum type. If the source is an **empty collection that is not an `EnumSet`**, Java cannot infer the enum type from its contents and will throw `IllegalArgumentException`, even though the generic variable has the appropriate type at compile time.

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

class EmptyCopyExample {
    enum Flag { A, B }

    static EnumSet<Flag> copyFlags(Set<Flag> source) {
        EnumSet<Flag> result = EnumSet.noneOf(Flag.class);
        result.addAll(source);
        return result;
    }

    public static void main(String[] args) {
        Set<Flag> source = Collections.emptySet();

        // EnumSet.copyOf(source); // IllegalArgumentException
        System.out.println(copyFlags(source)); // []
    }
}
```

If the input is an empty `EnumSet`, `copyOf` can still copy it because `EnumSet` itself already stores the required enum type.

Practical rule: when you want to support an empty input of any `Collection` type, start with `noneOf(EnumType.class)` and then `addAll`; this way the enum type is provided explicitly from the start.

## 5. Typical Set Operations

`EnumSet` performs the familiar operations of `Set`. With the `Permission` set:

```java
EnumSet<Permission> editors =
        EnumSet.of(Permission.READ, Permission.WRITE);
EnumSet<Permission> auditors =
        EnumSet.of(Permission.READ, Permission.AUDIT);

// Hợp tập (union): READ, WRITE, AUDIT
EnumSet<Permission> union = EnumSet.copyOf(editors);
union.addAll(auditors);

// Giao tập (intersection): READ
EnumSet<Permission> intersection = EnumSet.copyOf(editors);
intersection.retainAll(auditors);

// Hiệu tập (difference): WRITE
EnumSet<Permission> difference = EnumSet.copyOf(editors);
difference.removeAll(auditors);

// Phần bù so với toàn bộ hằng Permission
EnumSet<Permission> complement =
        EnumSet.complementOf(editors);

System.out.println(union);        // [READ, WRITE, AUDIT]
System.out.println(intersection); // [READ]
System.out.println(difference);   // [WRITE]
System.out.println(complement);   // [DELETE, EXPORT, AUDIT]
```

Here `Permission` is the enum type declared in the previous section. Each operation can be read from a bit-level perspective:

| Set operation | Meaning in the bit model |
| --- | --- |
| Union `A ∪ B` | Turn on a bit if that bit is present in `A` **or** `B`. |
| Intersection `A ∩ B` | Keep a bit if that bit is present in **both** sets. |
| Difference (A minus B) | Keep a bit from `A` when the corresponding bit is not present in `B`. |
| Complement of `A` | Take the constants of **the same enum type** not in `A`; exclude positions that do not correspond to any constant. |

Because it is modeled with bits, these operations can be implemented very compactly and quickly in `EnumSet`'s specialized implementation. When you only want to check a single element, use `contains`; when you want to check a subset, use `containsAll`.

**Note on mutability:** `addAll`, `retainAll`, and `removeAll` modify the receiver set on which the call is made. In the example, `copyOf` is used before each operation to preserve the original data.

## 6. Why Is `EnumSet` Often More Suitable Than `HashSet`?

Both implement the `Set` interface, but their representations have different goals:

| Criterion | `EnumSet<Permission>` | `HashSet<Permission>` |
| --- | --- | --- |
| Element domain | Constants of a single enum type | Various object types depending on the generic |
| Typical structure | Bits tied to constant positions | Hash table |
| Iteration order | Enum declaration order | No guaranteed order |
| `null` | Cannot contain `null` | Allows one `null` element |
| Duplicates | No | No |
| Subset of a small, finite enum | Very suitable | Usable, usually unnecessary |

**On performance:** Because it does not have to maintain a hash structure for every element, `EnumSet` generally has advantages in compactness and operations over a small enum domain. Checking/adding/removing a single constant typically has near-constant cost in standard implementations. However, do not claim specific timings or fixed speedup factors without measuring on a real workload; performance depends on the JVM and usage pattern.

There is no need to convert every `Set` to `EnumSet`. If a set holds values generated dynamically at runtime such as user code strings, `EnumSet` does not apply. If the problem requires mapping **from an enum constant to another value**, that is the role of `EnumMap`, not `EnumSet`.

## 7. Iteration Order and the Consequences of Changing an Enum

`EnumSet` has a fixed iteration order following **constant declaration order**, regardless of the sequence in which you add them:

```java
EnumSet<Permission> set = EnumSet.noneOf(Permission.class);

set.add(Permission.AUDIT);
set.add(Permission.READ);
set.add(Permission.EXPORT);

for (Permission permission : set) {
    System.out.println(permission);
}
```

Output:

```text
READ
EXPORT
AUDIT
```

This is useful for logging or displaying in a consistent order in source code, but it also introduces a risk: **changing the order of constants will change the iteration order**. Do not use positions in `EnumSet` or `ordinal()` as a stable business order if requirements may change.

If you need a display order independent of enum declaration, specify an explicit order in the presentation layer. If you must persist permissions to a database or communicate with another service, use a stable identifier such as `permission.name()` under a controlled contract, or a custom `code` field when you need the ability to rename constants without changing the communication code.

**Do not directly persist the internal bit pattern of EnumSet** and expect to interpret it identically across all versions of the enum model. Bit positions serve the current internal representation, not a business identifier key.

## 8. Designing Safe APIs with Permission Sets

`EnumSet` is a **mutable** structure. If an object receives an `EnumSet` from outside and stores that reference directly, the caller can modify the permission set after the object has been created. This is inappropriate when the permission set must be controlled by the object itself.

The simple approach is to **copy the input** and **return a read-only copy** when exposing the set.

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class Role {
    public enum Permission {
        READ, WRITE, DELETE, EXPORT, AUDIT
    }

    private final EnumSet<Permission> permissions;

    public Role(Set<Permission> requestedPermissions) {
        Objects.requireNonNull(requestedPermissions, "requestedPermissions");

        this.permissions = EnumSet.noneOf(Permission.class);
        this.permissions.addAll(requestedPermissions);
    }

    public boolean can(Permission permission) {
        return permissions.contains(permission);
    }

    public Set<Permission> getPermissions() {
        return Collections.unmodifiableSet(EnumSet.copyOf(permissions));
    }

    public static void main(String[] args) {
        EnumSet<Permission> requested =
                EnumSet.of(Permission.READ, Permission.EXPORT);
        Role role = new Role(requested);

        requested.add(Permission.DELETE);
        System.out.println(role.can(Permission.DELETE)); // false

        Set<Permission> view = role.getPermissions();
        System.out.println(view); // [READ, EXPORT]
        // view.add(Permission.DELETE); // UnsupportedOperationException
    }
}
```

Because `Role` copies the input set, modifying `requested` later does not affect `role`. Because the getter returns a copy wrapped as read-only, the caller cannot modify permissions through the returned set.

`private final` **only locks the reference** of the `permissions` field; the `EnumSet` object itself remains mutable. In this design, the class provides no method to change permissions after initialization, so the object is used as an immutable configuration.

Distinguish two implementation directions:

- When a **mutable permission set configuration** is needed, keep the `EnumSet` private inside the class and provide controlled mutation methods.
- When an **immutable permission set snapshot** is needed, copy and expose it through a read-only `Set`; if using `Set.copyOf` (Java 10+), note that this `Set` does not guarantee the same iteration order as `EnumSet`.

## 9. `EnumSet` and Concurrent Access

`EnumSet` does not automatically guarantee safety when multiple threads modify the same object concurrently. Do not assume the bit-based storage mechanism makes set updates atomic or automatically synchronized.

For example, if the same `EnumSet` is shared across multiple threads, an `add` from one thread can interleave with a `remove` from another thread. To maintain correct state, choose an appropriate strategy:

1. Do not share a mutable set across threads if each thread can process an independent copy.
2. If only reading a fixed configuration, create the set during initialization and safely publish a read-only copy.
3. If multiple threads must modify the same set, use external synchronization or another concurrent structure suitable for the design.

Example using the standard library's synchronized wrapper:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<Permission> shared = Collections.synchronizedSet(
        EnumSet.noneOf(Permission.class)
);

shared.add(Permission.READ); // Thao tác riêng lẻ được wrapper đồng bộ

synchronized (shared) {     // Cần khóa khi duyệt toàn bộ tập
    for (Permission permission : shared) {
        System.out.println(permission);
    }
}
```

For action sequences such as “check then add”, you must synchronize across the entire sequence to avoid race conditions, even when individual operations are wrapped by `synchronizedSet`.

The iterator of `EnumSet` is described as **weakly consistent**: it does not throw `ConcurrentModificationException` and may or may not reflect modifications to the set during iteration. That property is **not a thread-safety guarantee**; if results must be consistent, use synchronization or iterate over a stable copy.

## 10. Quick Distinction Between `EnumSet` and `EnumMap`

Both structures were introduced in Java 5, but they solve two different questions:

| Need | Suitable type | Example |
| --- | --- | --- |
| “Which permissions does the user **have**?” | `EnumSet<Permission>` | `READ`, `EXPORT` |
| “Which **value/attribute** does each permission have?” | `EnumMap<Permission, Integer>` | `READ -> 30`, `EXPORT -> 5` |

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<Permission> granted =
        EnumSet.of(Permission.READ, Permission.EXPORT);

EnumMap<Permission, Integer> accessCounts =
        new EnumMap<>(Permission.class);

accessCounts.put(Permission.READ, 30);
accessCounts.put(Permission.EXPORT, 5);
```

`EnumSet` only records the **membership** of each constant in the set. `EnumMap` records a **value associated with each enum key**. When the system only needs a yes/no flag, choosing `EnumSet` keeps the model simpler.

## 11. Common Mistakes and How to Handle Them

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Using `EnumSet` to store `String` | Violates generic bound, fails to compile | Define an enum for a closed value set or choose another `Set` type |
| Calling `new EnumSet<>()` | Cannot directly instantiate an abstract class | Use `noneOf`, `of`, `allOf`, `copyOf` |
| `add(null)` | `NullPointerException` | Distinguish missing data and concrete permissions before adding |
| `EnumSet.copyOf(emptyHashSet)` | `IllegalArgumentException` because enum type cannot be inferred | Use `noneOf(EnumType.class)` then `addAll` |
| Using `range` when constants do not have consecutive meaning | Set may contain unintended permissions | Use `of` to list constants explicitly |
| Sharing a mutable `EnumSet` without control | External code changes permissions unexpectedly | Copy input and return a read-only copy |
| Relying on `ordinal()` to store a bitmask in DB | Changing enum order can cause old data to be decoded incorrectly | Store a stable identifier or define an independent encoding protocol |
| Sharing a mutable `EnumSet` across multiple threads | Data races may occur | Use copies, synchronization, or an immutable design |

Especially for authorization, avoid confusing `EnumSet.complementOf(granted)` with “user's default permissions”: the complement returns **all constants not in the set**, without understanding business rules. If a new permission is added to the enum, the complement set may change after the application is updated.

## 12. Practice Exercises

**Exercise 1 — Reading the bit model.** Given the enum:

```java
enum Feature {
    SEARCH, EXPORT, PRINT, SHARE, ARCHIVE
}
```

Which bits will `EnumSet.of(Feature.SEARCH, Feature.SHARE)` correspond to in the diagram from bit 4 down to bit 0? Suggested answer: `0b01001`; this is only a bit model, not a public data storage format.

**Exercise 2 — State set.** Create an `EnumSet<Feature>` containing `SEARCH` and `PRINT`. Add `SHARE`, remove `PRINT`, then print the set. Next, take the complement using `complementOf`. Explain why the elements are printed in enum order even though they were added in a different order.

**Exercise 3 — API design.** Write the method:

```java
static EnumSet<Feature> copyFeatures(Set<Feature> input) {
    EnumSet<Feature> result = EnumSet.noneOf(Feature.class);
    result.addAll(input);
    return result;
}
```

Explain why the method handles an empty input set, and why modifying the returned set does not alter the input set.

**Exercise 4 — Finding risks.** A system stores the value `1 << feature.ordinal()` in a database. After a developer inserts a new constant at the beginning of the enum, how will previously stored values be interpreted? Propose a format with stable identifiers.

## 13. Key Takeaways

- **`EnumSet` is a `Set` specialized for constants of a single enum**, suitable for representing permissions, feature flags, and finite state subsets.
- **The bit-based representation model** explains its compactness and operation speed: each position corresponds to a constant; OpenJDK commonly uses `long` for up to 64 constants and `long[]` for more. This is an implementation detail, not a data contract.
- `noneOf`, `of`, `allOf`, `range`, `complementOf`, and `copyOf` cover common ways of creating sets. Be careful with `copyOf` when the input is an empty collection that is not an `EnumSet`.
- `EnumSet` does not contain `null`, does not contain duplicates, iterates in constant declaration order, and is mutable after creation.
- **Copy the set** when data ownership control is needed; synchronize or use an immutable snapshot when accessed from multiple threads.
- Do not use `ordinal()` or the internal bitmask of `EnumSet` as a long-term business code. Choose `EnumMap` when the requirement is to map enum constants to a value, not merely presence/absence in a set.
