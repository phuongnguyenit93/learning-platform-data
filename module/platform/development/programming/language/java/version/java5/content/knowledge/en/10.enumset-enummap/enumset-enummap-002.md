# Creating EnumSets with noneOf, allOf, of, and range

`EnumSet` is a way to represent **a set of values of the same `enum` type** using the standard Java API. It has existed since Java 5 and remains very useful in modern Java, especially when applications work with permission sets, enabled features, selected statuses, or groups of steps in a workflow.

This lesson is part of the **EnumSet and EnumMap** chapter in the `JAVA_VERSION_JAVA5` module on Java 5 foundations that still apply today. The focus is on **four `EnumSet` creation methods**: `noneOf`, `allOf`, `of`, and `range`. The examples use Java 5 syntax so that the knowledge can also be applied in modern Java code without relying on deprecated APIs.

## 1. What Is EnumSet and When Should You Use It?

Suppose a system declares the operations a user can perform:

~~~java
enum Permission {
    READ,
    WRITE,
    EXPORT,
    DELETE
}
~~~

A user may be granted `READ` and `EXPORT` but not `WRITE` or `DELETE`. This is a **subset** of the `Permission` value set. Instead of concatenating strings or designing integer flags manually, we use:

~~~java
import java.util.EnumSet;

EnumSet<Permission> permissions =
    EnumSet.of(Permission.READ, Permission.EXPORT);

System.out.println(permissions.contains(Permission.READ));  // true
System.out.println(permissions.contains(Permission.DELETE)); // false
~~~

`EnumSet<E>` is a specialized implementation of `Set<E>`, where `E` must be an enum type. That brings useful properties:

- **Type safety:** `EnumSet<Permission>` only holds `Permission` constants, not arbitrary `String`, `Integer`, or other enum types.
- **No duplicate elements:** adding `READ` multiple times still leaves only one `READ`.
- **Does not accept `null`:** adding `null` to the set throws `NullPointerException`.
- **Consistent iteration order:** elements are iterated in **the declaration order of constants in the enum**, not the order in which they were added to the set.
- **Efficiency:** `EnumSet` implementations use a compact set representation, suited for finite sets of enum values.
- **Mutable:** `EnumSet.of(...)` and the other factories create sets to which elements can be added or removed; the method name `of` does not mean the set is immutable.

`EnumSet` is still a `Set`: you can call `add`, `remove`, `contains`, `addAll`, `retainAll`, `removeAll`, and the familiar set methods.

> Distinction from `EnumMap`: `EnumSet<Permission>` answers “which permissions are selected?”, whereas `EnumMap<Permission, Boolean>` or `EnumMap<Permission, Integer>` stores **a value associated with each permission**. If you only need to know whether a constant belongs to the set, `EnumSet` usually expresses the intent more directly.

## 2. Quick Comparison of the Four Creation Methods

| Method | Common usage signature | Resulting set | Suitable case |
|---|---|---|---|
| `noneOf` | `EnumSet.noneOf(Permission.class)` | Empty, but already knows the enum type | Starting from an empty set and adding conditionally |
| `allOf` | `EnumSet.allOf(Permission.class)` | All constants belonging to `Permission` | Processing every option of an enum |
| `of` | `EnumSet.of(Permission.READ, Permission.WRITE)` | Exactly the listed constants | Declaring an explicit, fixed subset |
| `range` | `EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED)` | Consecutive constants, **inclusive of both endpoints** | Selecting a segment by enum declaration order |

Commonality: these methods are **static factories** of `java.util.EnumSet`, returning a new, strongly typed set that is mutable after creation. The difference lies in how **the initially present elements** are determined.

Below are each method and the mistakes that commonly occur when applying them.

## 3. `noneOf(Class<E>)`: Creating a Typed Empty Set

Syntax:

~~~java
EnumSet<Permission> permissions = EnumSet.noneOf(Permission.class);
~~~

The initial result is an empty set, yet `EnumSet` knows that future elements must belong to `Permission`:

~~~java
EnumSet<Permission> permissions = EnumSet.noneOf(Permission.class);

System.out.println(permissions.isEmpty()); // true
System.out.println(permissions.size());    // 0

permissions.add(Permission.READ);
permissions.add(Permission.EXPORT);
permissions.add(Permission.READ); // Không nhân đôi phần tử

System.out.println(permissions);        // [READ, EXPORT]
System.out.println(permissions.size()); // 2
~~~

### When to Choose noneOf?

Choose `noneOf` when the resulting set is **built incrementally from conditions**. For example, an API receiving toggle configuration flags for each permission:

~~~java
static EnumSet<Permission> resolvePermissions(
        boolean canRead,
        boolean canWrite,
        boolean canExport) {

    EnumSet<Permission> result = EnumSet.noneOf(Permission.class);

    if (canRead) {
        result.add(Permission.READ);
    }
    if (canWrite) {
        result.add(Permission.WRITE);
    }
    if (canExport) {
        result.add(Permission.EXPORT);
    }

    return result;
}
~~~

Call:

~~~java
EnumSet<Permission> granted =
    resolvePermissions(true, false, true);

System.out.println(granted); // [READ, EXPORT]
~~~

Here `allOf` is not used because the system must start with **no permissions at all**, and then grant the confirmed ones. This expression also makes the **deny-by-default** policy clear.

### Why Must `Permission.class` Be Passed?

An empty set has no elements from which to infer the enum type at initialization time. `noneOf` takes a `Class<Permission>` object to know what kind of constants the set will hold. Correct syntax:

~~~java
EnumSet<Permission> empty = EnumSet.noneOf(Permission.class);
~~~

Do not pass `Permission.READ` into `noneOf` because the method needs **an enum type**, not **an enum constant**. If the type is not yet known at compile time, you can work with `Class<E>` via generics, though a valid enum type must still be determined at call time.

## 4. `allOf(Class<E>)`: Creating a Set Containing All Constants

Syntax:

~~~java
EnumSet<Permission> all = EnumSet.allOf(Permission.class);
~~~

With `Permission` declared above:

~~~java
System.out.println(all);
// [READ, WRITE, EXPORT, DELETE]

System.out.println(all.size()); // 4

all.remove(Permission.DELETE);
System.out.println(all);
// [READ, WRITE, EXPORT]
~~~

`allOf` creates **a new set** containing all constants at the time of the call. Removing `DELETE` from the `all` variable only modifies that set; it does not remove the constant from the enum definition or affect other sets.

### When to Choose allOf?

`allOf` is useful when the requirement is genuinely “all valid options”:

- Building a set to test all constants of an enum.
- Starting from the full set and excluding inapplicable options.
- Generating a list of possibilities defined by the enum type, rather than manually copying constants into a list.

Example of filtering out a permission in a case that is **merely a UI selection**:

~~~java
EnumSet<Permission> visibleOptions =
    EnumSet.allOf(Permission.class);

visibleOptions.remove(Permission.DELETE);

System.out.println(visibleOptions);
// [READ, WRITE, EXPORT]
~~~

**Caution when using for permissions:** if you later add a `MANAGE_USERS` constant to `Permission`, an `EnumSet.allOf(Permission.class)` expression will automatically include the new constant. This can accidentally widen permissions if `allOf` is treated as “default permissions”. For default permission grants, use `noneOf` or `of` to state the allowed permissions explicitly.

### Distinction from `values()`

~~~java
Permission[] array = Permission.values();
EnumSet<Permission> set = EnumSet.allOf(Permission.class);
~~~

`values()` returns an **array** of constants; `allOf` returns a **Set** with set operations, no duplicate elements, and `contains`. Both start from all constants, but they have different data types and purposes.

## 5. `of(E...)`: Creating a Set from Specific Constants

`EnumSet.of` is usually the most readable way when you know the exact constants needed:

~~~java
EnumSet<Permission> reader =
    EnumSet.of(Permission.READ);

EnumSet<Permission> editor =
    EnumSet.of(Permission.READ, Permission.WRITE);

EnumSet<Permission> auditor =
    EnumSet.of(Permission.READ, Permission.EXPORT);

System.out.println(reader);  // [READ]
System.out.println(editor);  // [READ, WRITE]
System.out.println(auditor); // [READ, EXPORT]
~~~

Java provides overloads `of(e1)`, `of(e1, e2)`, ... for small numbers of elements, along with the `of(first, rest...)` form to accept more elements. These overloads have existed since Java 5 and remain usable in new code.

### of Does Not Preserve Argument Order

~~~java
EnumSet<Permission> selection =
    EnumSet.of(Permission.EXPORT, Permission.READ);

System.out.println(selection); // [READ, EXPORT]
~~~

Even though `EXPORT` comes first in the call, iterating over the set still follows the declaration order `READ, WRITE, EXPORT, DELETE`. You cannot use argument position in `of` to express priority order.

### of Automatically Eliminates Duplicates

~~~java
EnumSet<Permission> repeated =
    EnumSet.of(Permission.READ, Permission.READ);

System.out.println(repeated.size()); // 1
~~~

`of` returns a mutable set:

~~~java
EnumSet<Permission> selection = EnumSet.of(Permission.READ);
selection.add(Permission.WRITE);
selection.remove(Permission.READ);

System.out.println(selection); // [WRITE]
~~~

If you want to create an empty set, use `noneOf`; there is no zero-argument `EnumSet.of()` call to create an empty set.

### Suitable Use Cases

- A business role with a fixed, explicitly declared permission set.
- A minimal set of features to enable by default.
- A specific set of statuses that are not necessarily consecutive in the enum.

Example:

~~~java
EnumSet<Permission> reportingRole =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Listing each permission explicitly lets code readers know the exact policy, even if new constants are added to the enum in the future.

## 6. `range(E from, E to)`: Creating a Consecutive Segment by Declaration Order

`range` uses **the declaration order of constants in the enum** to select every value between the two endpoints, including both endpoints.

Example of a workflow with stages:

~~~java
enum Phase {
    RECEIVED,
    VALIDATING,
    TESTING,
    DEPLOYED,
    ARCHIVED
}
~~~

Create a set of consecutive stages:

~~~java
EnumSet<Phase> activePhases =
    EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED);

System.out.println(activePhases);
// [VALIDATING, TESTING, DEPLOYED]
~~~

`TESTING` is automatically included even though it does not appear in the arguments, because it is declared between `VALIDATING` and `DEPLOYED`.

### Both Endpoints Are Included

~~~java
EnumSet<Phase> onlyTesting =
    EnumSet.range(Phase.TESTING, Phase.TESTING);

System.out.println(onlyTesting); // [TESTING]
~~~

When both endpoints are the same, the result is a set with exactly one constant.

### Endpoints Must Follow Declaration Order

~~~java
// Sai: ARCHIVED được khai báo sau VALIDATING.
// EnumSet.range(Phase.ARCHIVED, Phase.VALIDATING);
// => IllegalArgumentException
~~~

If `from` appears **after** `to` in enum order, `range` throws `IllegalArgumentException`. Both endpoints must belong to the same enum type. Passing `null` as an endpoint is invalid.

If endpoints are chosen dynamically, you can validate them:

~~~java
static EnumSet<Phase> inclusiveRange(Phase from, Phase to) {
    if (from == null || to == null) {
        throw new IllegalArgumentException("Đầu mút không được null");
    }
    if (from.compareTo(to) > 0) {
        throw new IllegalArgumentException(
            "Giai đoạn bắt đầu phải đứng trước hoặc trùng giai đoạn kết thúc"
        );
    }
    return EnumSet.range(from, to);
}
~~~

### Do Not Confuse range with a Business Value Interval

`range` only understands **the order of constants in source code**. It does not infer dates, priority levels, permissions, or valid state transitions.

Example with `Permission`:

~~~java
EnumSet<Permission> interval =
    EnumSet.range(Permission.READ, Permission.EXPORT);

// [READ, WRITE, EXPORT] vì WRITE nằm giữa hai đầu mút.
~~~

If the intent is to grant only `READ` and `EXPORT`, you must use:

~~~java
EnumSet<Permission> exact =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Using `range` for permissions can grant extra unintended permissions. If a new constant is inserted between the two endpoints in source code, the `range` result also changes. Therefore, only choose `range` when **declaration order is truly part of the rule being modeled** and enum changes are reviewed accordingly.

## 7. Complete Runnable Example

The program below uses **all four methods** and shows which elements are created initially. The syntax is compatible with Java 5 and later.

~~~java
import java.util.EnumSet;

public class EnumSetFactoryDemo {

    enum Permission {
        READ,
        WRITE,
        EXPORT,
        DELETE
    }

    enum Phase {
        RECEIVED,
        VALIDATING,
        TESTING,
        DEPLOYED,
        ARCHIVED
    }

    public static void main(String[] args) {
        // 1. Rỗng: thêm từng phần tử sau.
        EnumSet<Permission> granted =
            EnumSet.noneOf(Permission.class);

        granted.add(Permission.READ);
        System.out.println("noneOf: " + granted);

        // 2. Toàn bộ hằng của một enum.
        EnumSet<Permission> everyPermission =
            EnumSet.allOf(Permission.class);
        System.out.println("allOf: " + everyPermission);

        // 3. Một tập con ghi rõ các phần tử.
        EnumSet<Permission> selected =
            EnumSet.of(Permission.EXPORT, Permission.READ);
        System.out.println("of: " + selected);

        // 4. Tập các hằng đứng liên tiếp theo khai báo.
        EnumSet<Phase> middlePhases =
            EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED);
        System.out.println("range: " + middlePhases);

        // Mỗi lần gọi tạo tập mới, có thể thay đổi riêng.
        everyPermission.remove(Permission.DELETE);
        System.out.println("allOf after remove: " + everyPermission);
    }
}
~~~

Output:

~~~text
noneOf: [READ]
allOf: [READ, WRITE, EXPORT, DELETE]
of: [READ, EXPORT]
range: [VALIDATING, TESTING, DEPLOYED]
allOf after remove: [READ, WRITE, EXPORT]
~~~

Save the code in a file named `EnumSetFactoryDemo.java` to try it in a Java environment. No external libraries are needed: `EnumSet` belongs to `java.util`. Each variable has its own constant type, such as `EnumSet<Permission>` and `EnumSet<Phase>`, so the compiler helps detect using the wrong enum type.

## 8. Choosing the Right Method by Purpose

Determine the meaning of the set before choosing a factory:

| Requirement | Choose | Example |
|---|---|---|
| Grant no permissions yet, only add when conditions are valid | `noneOf` | `EnumSet.noneOf(Permission.class)` |
| Check all cases of the enum | `allOf` | `EnumSet.allOf(Phase.class)` |
| Grant only `READ` and `EXPORT` permissions | `of` | `EnumSet.of(Permission.READ, Permission.EXPORT)` |
| Select consecutive stages from `VALIDATING` to `DEPLOYED` | `range` | `EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED)` |
| Build a set from multiple conditional configuration flags | `noneOf`, then `add` | `resolvePermissions(...)` |
| Declare an explicit set of allowed constants, avoiding expansion when the enum changes | `of` | `EnumSet.of(Permission.READ)` |

A way to remember by question:

- **No elements yet?** `noneOf`.
- **Every constant needed?** `allOf`.
- **Know the exact names of the constants?** `of`.
- **Need all constants in an ordered consecutive segment?** `range`.

These are choices about **set semantics**, not merely about the number of elements.

## 9. Next Operations After Creating an EnumSet

All four factories above return a mutable set. After initialization, `EnumSet` supports common set operations.

### Union, Intersection, and Difference

~~~java
EnumSet<Permission> roleA =
    EnumSet.of(Permission.READ, Permission.WRITE);

EnumSet<Permission> roleB =
    EnumSet.of(Permission.READ, Permission.EXPORT);

// Hợp: những quyền xuất hiện trong ít nhất một tập.
EnumSet<Permission> union = EnumSet.copyOf(roleA);
union.addAll(roleB);
System.out.println(union); // [READ, WRITE, EXPORT]

// Giao: những quyền có trong cả hai tập.
EnumSet<Permission> intersection = EnumSet.copyOf(roleA);
intersection.retainAll(roleB);
System.out.println(intersection); // [READ]

// Hiệu: quyền của A không xuất hiện trong B.
EnumSet<Permission> difference = EnumSet.copyOf(roleA);
difference.removeAll(roleB);
System.out.println(difference); // [WRITE]
~~~

`copyOf` creates a copy before modifying, because `addAll`, `retainAll`, and `removeAll` operate directly on the receiver set. With `EnumSet`, copy first if you need to keep the input data unchanged.

### Complement Set

~~~java
EnumSet<Permission> limited =
    EnumSet.of(Permission.READ, Permission.EXPORT);

EnumSet<Permission> missing =
    EnumSet.complementOf(limited);

System.out.println(missing); // [WRITE, DELETE]
~~~

`complementOf` returns the `Permission` constants not in the `limited` set. This is a useful API when you want to process the remaining set, though care is also needed when using it for permissions: adding a new enum constant can change the complement set.

### Note on Empty Sets and copyOf

~~~java
EnumSet<Permission> empty =
    EnumSet.noneOf(Permission.class);

EnumSet<Permission> copied = EnumSet.copyOf(empty);
// Hợp lệ: nguồn là EnumSet, nên biết kiểu phần tử ngay cả khi rỗng.
~~~

`EnumSet.copyOf(Collection<E>)` cannot determine the enum type if the input is an empty `Collection` **that is not an `EnumSet`**, so it throws `IllegalArgumentException`. When you need to create an empty set, use `noneOf(Permission.class)` to state the type and intent clearly.

## 10. Immutability, Data Sharing, and Multithreading

The name `of` easily reminds learners of immutable collection factories in newer Java versions, but:

~~~java
EnumSet<Permission> set = EnumSet.of(Permission.READ);

set.add(Permission.WRITE); // Hợp lệ
set.remove(Permission.READ); // Hợp lệ
~~~

If a method provides an internal set and does not want callers to modify it, it can make a defensive copy:

~~~java
import java.util.EnumSet;

class PermissionPolicy {
    private final EnumSet<Permission> defaults =
        EnumSet.of(Permission.READ, Permission.EXPORT);

    public EnumSet<Permission> getDefaults() {
        return EnumSet.copyOf(defaults);
    }
}
~~~

Callers can modify the copy they receive, without changing the `defaults` set inside the object.

If you want the API to return a read-only `Set`, you can combine `Collections.unmodifiableSet` with a set created privately and kept under control:

~~~java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<Permission> readonly =
    Collections.unmodifiableSet(
        EnumSet.of(Permission.READ, Permission.EXPORT)
    );

// readonly.add(Permission.WRITE); // UnsupportedOperationException
~~~

`unmodifiableSet` creates a wrapper that disallows modification **through that wrapper**; if other code still holds a reference to the original set and modifies the original set, the contents observed through the wrapper still change. Therefore, when sharing data, control references to the original set.

`EnumSet` **is not automatically synchronized when multiple threads modify it concurrently**. If a set is shared and written to from multiple threads, appropriate synchronization or a design where each thread owns its own copy is needed. Do not rely on iteration order or `contains` calls to guarantee thread safety.

## 11. Common Mistakes

### 11.1. Using `allOf` as Default User Permissions

~~~java
// Không phù hợp nếu mặc định chỉ nên cấp một số quyền.
EnumSet<Permission> defaultPermissions =
    EnumSet.allOf(Permission.class);

// Diễn đạt chính xác chính sách:
EnumSet<Permission> defaultPermissionsSafe =
    EnumSet.of(Permission.READ);
~~~

When a `DELETE` constant or new admin permission is added, the `allOf` expression will include that permission. Do not base permission logic on the assumption “the enum currently only has these constants”.

### 11.2. Using `range` to Express Non-Consecutive Constants

~~~java
// Kết quả bao gồm WRITE, không chỉ READ và EXPORT:
EnumSet<Permission> accidental =
    EnumSet.range(Permission.READ, Permission.EXPORT);

// Tập quyền mong muốn:
EnumSet<Permission> intended =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Choose `of` if the exact list of constants is the business contract.

### 11.3. Assuming `of` Returns an Immutable Collection

~~~java
EnumSet<Permission> selected =
    EnumSet.of(Permission.READ);

selected.add(Permission.WRITE); // Thay đổi tập bình thường.
~~~

If callers must not modify the source data, return a copy or a read-only `Set` according to the API design.

### 11.4. Adding `null` or Mixing Enum Types

~~~java
EnumSet<Permission> selected =
    EnumSet.noneOf(Permission.class);

// selected.add(null); // Ném NullPointerException

// Không thể thêm Phase.TESTING vào EnumSet<Permission>:
// selected.add(Phase.TESTING); // Lỗi biên dịch
~~~

Generic types prevent mixing enums. Do not use a raw type like `EnumSet` without type parameters to bypass compile-time checks.

### 11.5. Treating Iteration Order as Insertion Order

~~~java
EnumSet<Permission> selected =
    EnumSet.of(Permission.EXPORT, Permission.READ);

// Duyệt theo thứ tự khai báo enum: READ trước EXPORT.
for (Permission permission : selected) {
    System.out.println(permission);
}
~~~

If you need the history of the order in which a user selected items, use an order-preserving structure (such as a list); do not use `EnumSet` to infer that history.

## 12. Practice Exercises

### Exercise 1: Predict the Output

Given the enum:

~~~java
enum JobState {
    NEW,
    QUEUED,
    RUNNING,
    SUCCESS,
    FAILED
}
~~~

Given the code:

~~~java
EnumSet<JobState> a = EnumSet.noneOf(JobState.class);
EnumSet<JobState> b = EnumSet.allOf(JobState.class);
EnumSet<JobState> c = EnumSet.of(JobState.FAILED, JobState.NEW);
EnumSet<JobState> d = EnumSet.range(JobState.QUEUED, JobState.SUCCESS);

System.out.println(a);
System.out.println(b);
System.out.println(c);
System.out.println(d);
~~~

**Answer:**

~~~text
[]
[NEW, QUEUED, RUNNING, SUCCESS, FAILED]
[NEW, FAILED]
[QUEUED, RUNNING, SUCCESS]
~~~

`c` is iterated in enum declaration order, even though `FAILED` was passed before `NEW`. `d` also includes `RUNNING` because `range` includes all constants in between.

### Exercise 2: Create an Active-State Set

Requirement: select the states `QUEUED` and `RUNNING`, excluding `NEW`, `SUCCESS`, `FAILED`. Write two ways and comment on when they might differ.

**Suggested solution:**

~~~java
EnumSet<JobState> explicit =
    EnumSet.of(JobState.QUEUED, JobState.RUNNING);

EnumSet<JobState> byRange =
    EnumSet.range(JobState.QUEUED, JobState.RUNNING);
~~~

Currently the two sets have the same elements. If a new constant is added between `QUEUED` and `RUNNING`, `byRange` will automatically contain the new constant while `explicit` will still contain only the two listed constants. Which way to choose depends on whether you want to pick up new intermediate states.

### Exercise 3: Build Permissions Conditionally

Requirement: create a method `buildPermissionSet(boolean reader, boolean writer, boolean exporter)`; by default the set is empty, and each `true` variable adds the corresponding permission. Use the appropriate factory.

**Suggested solution:**

~~~java
static EnumSet<Permission> buildPermissionSet(
        boolean reader, boolean writer, boolean exporter) {

    EnumSet<Permission> result =
        EnumSet.noneOf(Permission.class);

    if (reader) {
        result.add(Permission.READ);
    }
    if (writer) {
        result.add(Permission.WRITE);
    }
    if (exporter) {
        result.add(Permission.EXPORT);
    }

    return result;
}
~~~

Choose `noneOf` because permissions are only added after checking conditions. This is also an example of the principle of starting from minimal permissions in authorization configuration.

### Exercise 4: Spot the Bug

Consider:

~~~java
EnumSet<JobState> stages =
    EnumSet.range(JobState.SUCCESS, JobState.QUEUED);
~~~

**Bug explanation:** `SUCCESS` is declared after `QUEUED`, so the lower bound is greater than the upper bound in enum order; the call throws `IllegalArgumentException`. Reverse the two endpoints if the intent is to get all constants from `QUEUED` to `SUCCESS`, or use `of` if only the two constants `SUCCESS` and `QUEUED` are needed.

## 13. Summary of Choosing a Factory

`noneOf` represents **starting empty**, `allOf` represents **all constants of the enum**, `of` represents **a set of explicitly specified constants**, and `range` represents **a consecutive segment in declaration order, including both endpoints**. All of them create a new `EnumSet` that is mutable and contains only one enum type.

In modern Java, prefer `of` when the requirement is an exact list of values, `noneOf` when building incrementally from conditions, `allOf` when the intent is genuinely every constant, and `range` when enum order itself is part of the rule. When working with permissions or long-lived stable data, be especially cautious of enum definition changes that can expand the results of `allOf` and `range`.
