# Union, Intersection, and Difference Operations on EnumSet

`EnumSet<E>` is a specialized set for values belonging to **the same `enum` type**. When combining groups of statuses, operation permissions, features, or fixed options, `EnumSet` lets you perform the familiar set operations: **union**, **intersection**, and **difference**. These operations are performed using standard `Set` methods, without having to write loops checking each enum constant yourself.

This lesson belongs to the **EnumSet and EnumMap** chapter in the `JAVA_VERSION_JAVA5` module, which systematizes Java 5 features still used in modern Java. `EnumSet` was introduced in Java 5 and remains appropriate for representing a group of enum values. The focus of the lesson is the mathematical meaning, the corresponding Java method, the effect on original data, and how to apply them safely in real code.

## 1. Reviewing How Sets Are Represented with `EnumSet`

Suppose an application has fixed operation permissions:

```java
enum Permission {
    READ, WRITE, DELETE, EXPORT, ADMIN
}
```

We construct two permission sets:

```java
import java.util.EnumSet;

EnumSet<Permission> teamA = EnumSet.of(
    Permission.READ, Permission.WRITE, Permission.EXPORT
);

EnumSet<Permission> teamB = EnumSet.of(
    Permission.READ, Permission.DELETE, Permission.EXPORT
);
```

When written mathematically:

- `A = {READ, WRITE, EXPORT}`.
- `B = {READ, DELETE, EXPORT}`.

`EnumSet` stores **each constant at most once**, so adding `READ` multiple times does not create duplicates. Elements when iterated or printed follow **the declaration order of constants in the enum**, independent of the order in which they were added to the set.

Every element of an `EnumSet<Permission>` must belong to the `Permission` enum; for example, `EnumSet<DayOfWeek>` is a different set type. Compile-time type enforcement helps avoid mixing unrelated constant groups.

## 2. Three Core Operations and Corresponding Java Methods

| Operation | Mathematical notation | Result with A and B | `EnumSet` method used |
| --- | --- | --- | --- |
| Union | `A ∪ B` | `{READ, WRITE, DELETE, EXPORT}` | `addAll(B)` |
| Intersection | `A ∩ B` | `{READ, EXPORT}` | `retainAll(B)` |
| Difference | `A \ B` | `{WRITE}` | `removeAll(B)` |

The three methods `addAll`, `retainAll`, and `removeAll` are inherited from the Java Collections contract. **They directly modify the receiver set**, so care must be taken to preserve the original data when computing multiple independent results.

### 2.1. Union Operation: `addAll`

**Union** contains all constants appearing in `A` or `B` (even if a constant appears in both sets).

```java
EnumSet<Permission> union = EnumSet.copyOf(teamA);
union.addAll(teamB);

System.out.println(union);
// [READ, WRITE, DELETE, EXPORT]
```

`EnumSet.copyOf(teamA)` creates a new set initially containing the elements of `teamA`; `union.addAll(teamB)` adds the missing elements from `teamB` into the copy. `teamA` and `teamB` remain unchanged.

### 2.2. Intersection Operation: `retainAll`

**Intersection** keeps only constants appearing **simultaneously** in both sets.

```java
EnumSet<Permission> intersection = EnumSet.copyOf(teamA);
intersection.retainAll(teamB);

System.out.println(intersection);
// [READ, EXPORT]
```

`retainAll(teamB)` removes from `intersection` the constants not present in `teamB`. Intersection is often used to find options that **simultaneously satisfy two conditions**, such as features supported by a device and features a user is allowed to use.

### 2.3. Difference Operation: `removeAll`

**Difference** `A \ B` keeps constants in `A` that are **not in** `B`.

```java
EnumSet<Permission> difference = EnumSet.copyOf(teamA);
difference.removeAll(teamB);

System.out.println(difference);
// [WRITE]
```

Difference is **order-dependent**: `A \ B` usually differs from `B \ A`.

```java
EnumSet<Permission> reverseDifference = EnumSet.copyOf(teamB);
reverseDifference.removeAll(teamA);

System.out.println(reverseDifference);
// [DELETE]
```

Here `WRITE` is only in A; `DELETE` is only in B. You must clearly identify which set is **the source set** and which set is **the exclusion set** when writing business logic.

## 3. Complete Runnable Example: Computing Union, Intersection, and Difference Without Modifying Inputs

The program below uses one enum and two permission groups, performs all operations, and verifies that the original sets remain intact:

```java
import java.util.EnumSet;

public class EnumSetOperationsDemo {
    enum Permission {
        READ, WRITE, DELETE, EXPORT, ADMIN
    }

    public static void main(String[] args) {
        EnumSet<Permission> teamA = EnumSet.of(
            Permission.READ, Permission.WRITE, Permission.EXPORT
        );
        EnumSet<Permission> teamB = EnumSet.of(
            Permission.READ, Permission.DELETE, Permission.EXPORT
        );

        EnumSet<Permission> union = EnumSet.copyOf(teamA);
        union.addAll(teamB);

        EnumSet<Permission> intersection = EnumSet.copyOf(teamA);
        intersection.retainAll(teamB);

        EnumSet<Permission> differenceAB = EnumSet.copyOf(teamA);
        differenceAB.removeAll(teamB);

        EnumSet<Permission> differenceBA = EnumSet.copyOf(teamB);
        differenceBA.removeAll(teamA);

        System.out.println("A: " + teamA);
        System.out.println("B: " + teamB);
        System.out.println("A union B: " + union);
        System.out.println("A intersect B: " + intersection);
        System.out.println("A minus B: " + differenceAB);
        System.out.println("B minus A: " + differenceBA);
    }
}
```

Output:

```text
A: [READ, WRITE, EXPORT]
B: [READ, DELETE, EXPORT]
A union B: [READ, WRITE, DELETE, EXPORT]
A intersect B: [READ, EXPORT]
A minus B: [WRITE]
B minus A: [DELETE]
```

The printed order reflects the declaration order `READ, WRITE, DELETE, EXPORT, ADMIN`. The constant `ADMIN` is in neither A nor B, so it does not appear in the union, intersection, or difference of these two sets.

## 4. Why Should You Copy an `EnumSet` Before Performing Operations?

The operations are **mutating operations**. For example:

```java
EnumSet<Permission> result = teamA; // Chỉ sao chép tham chiếu!
result.removeAll(teamB);            // teamA cũng bị thay đổi
```

After the assignment `result = teamA`, both variables point to **the same object**. The `removeAll` call modifies `teamA` to `[WRITE]`. If the system needs to reuse `teamA` to compute intersection or union, subsequent calculations may produce wrong results because the input was modified.

Safe way to keep the input intact:

```java
EnumSet<Permission> result = EnumSet.copyOf(teamA);
result.removeAll(teamB);
```

`EnumSet.copyOf(teamA)` creates **an independent set**; adding or removing elements in `result` does not change `teamA`. Enum constants are objects with fixed identity and `EnumSet` itself only needs to copy the set of elements; there is no need to deep-copy individual constants.

The methods `addAll`, `retainAll`, and `removeAll` return `boolean`, indicating **whether the receiver set actually changed**, rather than returning the resulting set:

```java
EnumSet<Permission> copy = EnumSet.copyOf(teamA);
boolean changed = copy.addAll(teamB); // true: có thêm DELETE
boolean changedAgain = copy.addAll(teamB); // false: không có gì mới
```

Therefore, you cannot write `EnumSet<Permission> union = teamA.addAll(teamB)` because the return type is `boolean`. You need to create a copy and invoke the operation on the copy as in the examples above.

## 5. Writing Reusable Functions for Set Operations

When an application frequently computes union, intersection, or difference, you can encapsulate the logic in generic functions accepting `EnumSet<E>`. Each function returns a new set without modifying the inputs:

```java
import java.util.EnumSet;

public final class EnumSetAlgebra {
    private EnumSetAlgebra() {
    }

    public static <E extends Enum<E>> EnumSet<E> union(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.addAll(right);
        return result;
    }

    public static <E extends Enum<E>> EnumSet<E> intersection(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.retainAll(right);
        return result;
    }

    public static <E extends Enum<E>> EnumSet<E> difference(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.removeAll(right);
        return result;
    }
}
```

Usage in a program with the `Permission` enum:

```java
EnumSet<Permission> allVisible = EnumSetAlgebra.union(teamA, teamB);
EnumSet<Permission> common = EnumSetAlgebra.intersection(teamA, teamB);
EnumSet<Permission> onlyA = EnumSetAlgebra.difference(teamA, teamB);
```

The generic bound `<E extends Enum<E>>` ensures the element type is an enum. Because the functions accept `EnumSet<E>` directly, `EnumSet.copyOf(left)` works **even when `left` is empty**, since the enum type is already known from the input set. This approach fits APIs that use `EnumSet` as their primary data type.

## 6. Edge Cases and Common Pitfalls

### 6.1. Empty Sets and Creating an `EnumSet` with the Right Type

An empty set still needs to know which enum's values it holds:

```java
EnumSet<Permission> empty = EnumSet.noneOf(Permission.class);
EnumSet<Permission> copy = EnumSet.copyOf(empty);

System.out.println(copy); // []
```

Distinguish **two cases of `copyOf`**:

- `EnumSet.copyOf(EnumSet<E>)` can copy even an empty `EnumSet` because the source set knows its enum type.
- `EnumSet.copyOf(Collection<E>)` cannot infer the enum type from an ordinary empty collection and will throw `IllegalArgumentException`.

Example to avoid:

```java
// Ném IllegalArgumentException vì collection rỗng không cung cấp kiểu enum:
// EnumSet<Permission> invalid = EnumSet.copyOf(
//     java.util.Collections.<Permission>emptySet()
// );
```

When `Permission.class` is known, use `EnumSet.noneOf(Permission.class)` to initialize an empty set and then `addAll` if you need to bring data in from another collection.

Basic properties of the empty set:

| Expression | Result |
| --- | --- |
| `A ∪ ∅` | `A` |
| `A ∩ ∅` | `∅` |
| `A \ ∅` | `A` |
| `∅ \ A` | `∅` |
| `A \ A` | `∅` |

### 6.2. Do Not Confuse Difference with Complement

The difference `A \ B` uses **B as the exclusion set**. The complement of A uses **all constants of the enum** as the reference universe:

```java
EnumSet<Permission> complement = EnumSet.complementOf(teamA);
System.out.println(complement); // [DELETE, ADMIN]
```

`complementOf(teamA)` includes every constant in `Permission` not present in `teamA`, so it differs from `teamA \ teamB` (whose result is only `[WRITE]`). If you only want the complement within **a restricted set** `scope`, compute `scope \ A`:

```java
EnumSet<Permission> scope = EnumSet.of(
    Permission.READ, Permission.WRITE, Permission.DELETE
);
EnumSet<Permission> outsideAWithinScope = EnumSet.copyOf(scope);
outsideAWithinScope.removeAll(teamA);

System.out.println(outsideAWithinScope); // [DELETE]
```

When representing access permissions, consider `EnumSet.allOf(...)` and `EnumSet.complementOf(...)` carefully: if new permission constants are added later, sets computed from **the whole enum** may also include those new permissions. Do not automatically treat every new permission as granted.

### 6.3. `EnumSet` Only Holds Constants of One Enum Type and Does Not Hold `null`

```java
EnumSet<Permission> selected = EnumSet.noneOf(Permission.class);
selected.add(Permission.READ); // Hợp lệ
// selected.add(null);         // NullPointerException
```

This specialized set does not allow adding `null` elements. When representing an unselected state, use an empty set or a separate data model, depending on business meaning.

### 6.4. Distinguish Set-Mutating Operations from Set-Checking Operations

When you only want to **check** set relationships, you do not need to create a copy and run a mutating operation:

```java
boolean hasAll = teamA.containsAll(EnumSet.of(Permission.READ));
boolean hasWrite = teamA.contains(Permission.WRITE);

System.out.println(hasAll);   // true
System.out.println(hasWrite); // true
```

`containsAll` checks subset inclusion; `contains` checks whether a single element belongs to the set. If you need to determine whether two sets have no elements in common at all, you can use `java.util.Collections.disjoint(teamA, teamB)` without modifying either set.

### 6.5. Sharing a Mutable Set Across Multiple Places

`EnumSet` can have elements modified and **is not automatically synchronized** across threads. When using it as shared configuration or returning it from an API, consider returning a copy or a read-only view:

```java
import java.util.Collections;
import java.util.Set;

Set<Permission> exposed = Collections.unmodifiableSet(
    EnumSet.copyOf(teamA)
);

// exposed.add(Permission.ADMIN); // UnsupportedOperationException
```

In this example, the copy prevents `exposed` from being changed if `teamA` is later modified. If multiple threads modify an `EnumSet` concurrently, appropriate coordination is needed or sharing mutable objects should be avoided.

## 7. Application: Actually Permitted Features

A system can have **the set of features supported by the device** and **the set of features allowed by the service plan**. The actually available feature set is the intersection of the two sets:

```java
import java.util.EnumSet;

public class FeatureDemo {
    enum Feature {
        SEARCH, DOWNLOAD, OFFLINE, SHARE
    }

    public static void main(String[] args) {
        EnumSet<Feature> deviceSupported = EnumSet.of(
            Feature.SEARCH, Feature.DOWNLOAD, Feature.OFFLINE
        );
        EnumSet<Feature> planAllowed = EnumSet.of(
            Feature.SEARCH, Feature.DOWNLOAD, Feature.SHARE
        );

        EnumSet<Feature> available = EnumSet.copyOf(deviceSupported);
        available.retainAll(planAllowed);

        EnumSet<Feature> unsupportedByPlan = EnumSet.copyOf(deviceSupported);
        unsupportedByPlan.removeAll(planAllowed);

        System.out.println("Khả dụng: " + available);
        System.out.println("Thiết bị có nhưng gói không cho phép: "
            + unsupportedByPlan);
    }
}
```

Output:

```text
Khả dụng: [SEARCH, DOWNLOAD]
Thiết bị có nhưng gói không cho phép: [OFFLINE]
```

**Intersection** is appropriate for computing features that satisfy both conditions simultaneously. **Difference** identifies features that the device supports but the service plan does not yet permit. **Union** would gather every feature appearing in either set, and cannot replace intersection when business rules require meeting **both** conditions.

## 8. Self-Practice Exercises and Answers

Given the enum and two sets below:

```java
enum Color {
    RED, GREEN, BLUE, YELLOW
}

EnumSet<Color> x = EnumSet.of(Color.RED, Color.BLUE);
EnumSet<Color> y = EnumSet.of(Color.GREEN, Color.BLUE);
```

Predict the results of the following operations:

1. `x ∪ y`.
2. `x ∩ y`.
3. `x \ y`.
4. `y \ x`.
5. `EnumSet.complementOf(x)`.

**Answers:**

| Expression | Result in enum declaration order |
| --- | --- |
| `x ∪ y` | `[RED, GREEN, BLUE]` |
| `x ∩ y` | `[BLUE]` |
| `x \ y` | `[RED]` |
| `y \ x` | `[GREEN]` |
| `complementOf(x)` | `[GREEN, YELLOW]` |

Try writing the `EnumSet.copyOf(...)`, `addAll(...)`, `retainAll(...)`, and `removeAll(...)` calls yourself to verify each result. After each calculation, print `x` and `y` again to check whether you accidentally modified the inputs.

## 9. Takeaways When Using `EnumSet` in Modern Java

- **Union:** copy A then `addAll(B)` — takes all elements belonging to A or B.
- **Intersection:** copy A then `retainAll(B)` — keeps only common elements.
- **Difference:** copy A then `removeAll(B)` — keeps elements in A that are not in B; the order of the two sets matters.
- All three methods **directly modify the receiver object** and return `boolean`, not a new `EnumSet`.
- Use `EnumSet.copyOf(existingEnumSet)` to preserve inputs, `EnumSet.noneOf(MyEnum.class)` to create an empty set, and `EnumSet.complementOf(set)` when you genuinely want to consider all enum constants.
- Choose the operation according to **business rules**: in particular, intersection is usually appropriate when multiple conditions must be satisfied simultaneously, whereas union merely represents presence in at least one set.

Because its element domain is bounded by an enum and it provides standard set operations, `EnumSet` expresses rules for combining options concisely, clearly, and efficiently. It remains a practical tool in Java applications today, from state handling to feature configuration and business policies.
