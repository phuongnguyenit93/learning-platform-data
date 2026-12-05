# Modeling Permissions and Option Flags with EnumSet

In a Java application, we often need to represent **a group of permissions granted** to a user or **a group of options enabled** for an operation. For example, a user is allowed to view orders and export reports, but not delete orders; a report is requested with a header and charts, without the details section.

When the valid values are a finite set, `enum` and `EnumSet<E>` are an appropriate choice. `EnumSet` is a `Set` implementation dedicated to a single enum type, introduced in Java 5 and still useful in modern Java. It clearly expresses **presence or absence of a value**, supports union, intersection, difference, and subset checks, and typically uses memory efficiently thanks to its internal bit-based representation.

**Lesson objectives:** create strongly typed permission or option sets; accurately express “has one permission”, “has all permissions”, and “has at least one permission” conditions; manage combined sets; prevent external code from unauthorized modification of permission sets; and understand the limitations when persisting or using `EnumSet` in security systems.

## 1. Why Are Permission Sets a Good Fit for `EnumSet`?

Suppose an application has four permissions:

```java
enum Permission {
    VIEW_ORDER,
    EDIT_ORDER,
    EXPORT_REPORT,
    DELETE_ORDER
}
```

A user can hold multiple permissions simultaneously. If you declare multiple boolean variables such as `canViewOrder`, `canEditOrder`, `canExport`..., every added permission brings additional fields, parameters, or conditional branches. Using strings such as `"EDIT_ORDER"` is prone to typos and is not checked by the compiler like an enum.

With `EnumSet`, the set semantics are expressed directly:

```java
import java.util.EnumSet;

EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

System.out.println(granted.contains(Permission.VIEW_ORDER)); // true
System.out.println(granted.contains(Permission.DELETE_ORDER)); // false
System.out.println(granted); // [VIEW_ORDER, EXPORT_REPORT]
```

Important benefits:

- **Type safety:** an `EnumSet<Permission>` only accepts `Permission` constants; you cannot accidentally add values from another enum.
- **No duplicates:** adding the same permission multiple times still results in a single element.
- **Set operations:** `containsAll`, `addAll`, `retainAll`, and `removeAll` express permission checks and combinations precisely.
- **Stable iteration order:** the iterator of `EnumSet` traverses in **declaration order of the enum**, independent of addition order.
- **Storage efficiency:** JDK implementations typically use one or more bits per enum constant. This is an implementation detail that keeps enum sets compact, not a data format for the application to persist directly.

`EnumSet` can be used through the `Set<Permission>` interface, though its specialized creation methods require knowing the enum type.

## 2. Commonly Used Ways to Create `EnumSet`

```java
import java.util.EnumSet;

// Tập rỗng: không cấp quyền nào.
EnumSet<Permission> none =
        EnumSet.noneOf(Permission.class);

// Một hoặc nhiều quyền cụ thể.
EnumSet<Permission> reader =
        EnumSet.of(Permission.VIEW_ORDER);

EnumSet<Permission> operator = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);

// Tất cả các hằng trong kiểu enum.
EnumSet<Permission> everyPermission =
        EnumSet.allOf(Permission.class);

// Một bản sao độc lập từ tập enum đã có.
EnumSet<Permission> operatorCopy =
        EnumSet.copyOf(operator);
```

| Creation method | Meaning | Applicable case |
| --- | --- | --- |
| `noneOf(Permission.class)` | Empty set, with a known enum type | Initialize a default state denying all permissions |
| `of(Permission.VIEW_ORDER)` | Set containing the listed constants | Declare a known group of permissions |
| `copyOf(enumSet)` | Create an independent copy | Avoid sharing a mutable set |
| `allOf(Permission.class)` | All currently existing constants | Admin tools or operations needing all values, after carefully reviewing requirements |
| `range(first, last)` | Constants from `first` to `last` in declaration order, inclusive of both ends | Only suitable when declaration order has genuine meaning |
| `complementOf(set)` | Constants **not in** the given set | Set analysis; must be tightly controlled when related to authorization |

### Caution with `allOf` and `complementOf` in Authorization

```java
EnumSet<Permission> all = EnumSet.allOf(Permission.class);

EnumSet<Permission> nonDeletion =
        EnumSet.complementOf(EnumSet.of(Permission.DELETE_ORDER));
```

Both approaches above automatically depend on **all currently existing constants**. If a later version adds `MANAGE_USERS` to `Permission`, `all` and `nonDeletion` will also receive that permission without editing the set-creation code. For access permissions, such automatic expansion can violate the principle of **only granting explicitly allowed permissions**.

Therefore, default permission groups should be declared explicitly with `of(...)` or loaded from a verified policy. Do not use `allOf` as a shortcut for creating an admin role unless you genuinely want that role to inherit every new permission automatically and have change controls in place.

### Caution When Copying Empty Collections

`EnumSet.copyOf(Collection<E>)` must infer the enum type from the collection's elements. If the source is an **ordinary empty collection**, the call throws `IllegalArgumentException` because the type cannot be inferred:

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;

List<Permission> selected = new ArrayList<>();

// Không dùng khi selected có thể rỗng:
// EnumSet<Permission> failed = EnumSet.copyOf(selected);

// Cách an toàn dù selected rỗng:
EnumSet<Permission> safe = EnumSet.noneOf(Permission.class);
safe.addAll(selected);
```

Conversely, `EnumSet.copyOf(otherEnumSet)` still works when `otherEnumSet` is empty, because an `EnumSet` already knows its enum type.

## 3. Checking Single Permission, All Permissions, and At Least One Permission

This is the part most prone to confusion when using permission sets.

### 3.1. Checking One Permission

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

boolean canView = granted.contains(Permission.VIEW_ORDER);   // true
boolean canDelete = granted.contains(Permission.DELETE_ORDER); // false
```

`contains` returns `true` if the exact queried constant is in the set. There is no need to iterate manually or convert permissions to strings.

### 3.2. Checking for **All** Required Permissions

For example, an operation requiring both view permission and report-export permission:

```java
EnumSet<Permission> required = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

boolean allowed = granted.containsAll(required); // true
```

`containsAll(required)` expresses the relation **the required permission set is a subset of the granted permission set**:

```text
required ⊆ granted  =>  được phép theo quy tắc "cần tất cả"
```

If `required` is the empty set, `containsAll(required)` returns `true` by mathematical definition. For sensitive operations, verify that requiring no permissions at all is genuinely intentional; a configuration bug producing an empty set could lead to unintended access.

### 3.3. Checking for **At Least One** Permission

An operation might accept either of two permissions, such as `EDIT_ORDER` **or** `DELETE_ORDER`. You must not use `containsAll` for this case.

```java
import java.util.Collections;

EnumSet<Permission> alternatives = EnumSet.of(
        Permission.EDIT_ORDER,
        Permission.DELETE_ORDER
);

boolean hasAny = !Collections.disjoint(granted, alternatives);
// false: granted không chứa cả hai quyền trên
```

`Collections.disjoint(a, b)` returns `true` if two collections have no elements in common. The negation of that result is “has at least one element in common”.

You can write an explicit loop when you need the reason for the check or logging:

```java
boolean hasAnyPermission(
        EnumSet<Permission> granted,
        EnumSet<Permission> alternatives) {
    for (Permission permission : alternatives) {
        if (granted.contains(permission)) {
            return true;
        }
    }
    return false;
}
```

If `alternatives` is empty, the “at least one” check returns `false`. Clearly define the policy for empty inputs rather than automatically treating them as valid authorization.

| Business requirement | Recommended expression | With empty requirement set |
| --- | --- | --- |
| Has a permission `P` | `granted.contains(P)` | Not applicable |
| Has all permissions in `required` | `granted.containsAll(required)` | `true` |
| Has at least one permission in `alternatives` | `!Collections.disjoint(granted, alternatives)` | `false` |
| Has none of the forbidden permissions | `Collections.disjoint(granted, forbidden)` | `true` |

## 4. Union, Intersection, and Difference in Permission Policies

`EnumSet` is a **mutable** set. The following operations modify the receiver set:

| Operation | Method | Typical meaning |
| --- | --- | --- |
| Union `A ∪ B` | `A.addAll(B)` | Combine permissions from multiple roles |
| Intersection `A ∩ B` | `A.retainAll(B)` | Keep permissions both granted and permitted by policy |
| Difference `A \ B` | `A.removeAll(B)` | Revoke permissions on a blocklist |
| Add/remove a constant | `add` / `remove` | Update a specific permission |

Example where a user is granted permissions through a role, yet the application only permits a set of permissions within the current scope:

```java
EnumSet<Permission> rolePermissions = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> scopeAllowed = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> effective = EnumSet.copyOf(rolePermissions);
effective.retainAll(scopeAllowed);

System.out.println(effective);
// [VIEW_ORDER, EXPORT_REPORT]
System.out.println(rolePermissions);
// [VIEW_ORDER, EDIT_ORDER, EXPORT_REPORT]
```

Making a copy before `retainAll` is important because we do not want the effective-permission calculation to directly mutate the role's original permission set.

An example combining two roles:

```java
EnumSet<Permission> viewer = EnumSet.of(Permission.VIEW_ORDER);
EnumSet<Permission> exporter = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> combined = EnumSet.copyOf(viewer);
combined.addAll(exporter);
// [VIEW_ORDER, EXPORT_REPORT]; không có phần tử trùng
```

In real applications, the union of roles is only **one component** of an authorization decision. You may still need to check resource ownership, tenant, resource state, operation scope, or higher-priority deny rules.

## 5. Designing a Permission-Set Class That Cannot Be Modified Externally

Because `EnumSet` is mutable, returning an internal field directly can allow callers to add permissions:

```java
// Ví dụ có lỗi thiết kế:
class UnsafePolicy {
    private final EnumSet<Permission> granted =
            EnumSet.of(Permission.VIEW_ORDER);

    public EnumSet<Permission> permissions() {
        return granted; // Lộ đối tượng mutable nội bộ
    }
}

// Mã khác có thể gọi:
// unsafePolicy.permissions().add(Permission.DELETE_ORDER);
```

The `final` keyword only prevents reassigning the field reference; it does **not** prevent adding or removing elements in the `EnumSet`.

A safer encapsulation copies on input and on return:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class PermissionPolicy {
    private final EnumSet<Permission> granted;

    public PermissionPolicy(Set<Permission> source) {
        Objects.requireNonNull(source, "source");
        this.granted = EnumSet.noneOf(Permission.class);
        this.granted.addAll(source); // copy; không giữ tham chiếu source
    }

    public boolean allows(Permission permission) {
        return permission != null && granted.contains(permission);
    }

    public boolean allowsAll(Set<Permission> required) {
        Objects.requireNonNull(required, "required");
        return granted.containsAll(required);
    }

    public Set<Permission> permissions() {
        // Snapshot độc lập và chỉ đọc; caller không sửa được chính sách.
        return Collections.unmodifiableSet(EnumSet.copyOf(granted));
    }
}
```

Note: this is illustrative code for a policy class; `Permission` is declared as the enum in section 1. `Objects.requireNonNull` has existed since Java 7, while `EnumSet` is an API from Java 5.

Usage:

```java
EnumSet<Permission> original =
        EnumSet.of(Permission.VIEW_ORDER);
PermissionPolicy policy = new PermissionPolicy(original);

original.add(Permission.DELETE_ORDER);
System.out.println(policy.allows(Permission.DELETE_ORDER)); // false

Set<Permission> snapshot = policy.permissions();
System.out.println(snapshot); // [VIEW_ORDER]

// snapshot.add(Permission.EDIT_ORDER);
// Dòng trên ném UnsupportedOperationException.
```

With this design, the class provides no method to change `granted` after creation, so the policy can be used as an immutable value from the caller's perspective. When permissions need to be updated, create a new policy from a validated permission set instead of implicitly mutating shared data.

**Distinguish two forms of protection:**

- `Collections.unmodifiableSet(granted)` only creates a **view that cannot be modified through that view**, yet still reflects changes if somewhere else holds `granted` and mutates it.
- `Collections.unmodifiableSet(EnumSet.copyOf(granted))` creates **a copy before wrapping**, keeping the result independent of subsequent changes to `granted`.

`EnumSet` does not automatically guarantee safety when multiple threads modify it concurrently; if concurrent updates are needed, use appropriate synchronization or publish an immutable snapshot and swap the entire snapshot when the policy changes.

## 6. Combining `EnumMap` to Map Roles to Permission Sets

`EnumSet` manages a single set of permissions; `EnumMap` helps map each enum role to its corresponding permission set. Both structures appeared in Java 5 and remain a sensible choice for enum-keyed data.

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Objects;

enum Role {
    READER,
    OPERATOR,
    REPORTER
}

final class RolePermissions {
    private static final EnumMap<Role, EnumSet<Permission>> DEFAULTS =
            new EnumMap<>(Role.class);

    static {
        DEFAULTS.put(Role.READER, EnumSet.of(
                Permission.VIEW_ORDER
        ));
        DEFAULTS.put(Role.OPERATOR, EnumSet.of(
                Permission.VIEW_ORDER,
                Permission.EDIT_ORDER
        ));
        DEFAULTS.put(Role.REPORTER, EnumSet.of(
                Permission.VIEW_ORDER,
                Permission.EXPORT_REPORT
        ));
    }

    private RolePermissions() {
    }

    static EnumSet<Permission> forRole(Role role) {
        Objects.requireNonNull(role, "role");
        EnumSet<Permission> permissions = DEFAULTS.get(role);
        return permissions == null
                ? EnumSet.noneOf(Permission.class) // mặc định không cấp
                : EnumSet.copyOf(permissions);      // không lộ tập nội bộ
    }
}
```

Combining permissions for a user with multiple roles:

```java
EnumSet<Role> roles = EnumSet.of(
        Role.READER,
        Role.REPORTER
);

EnumSet<Permission> granted = EnumSet.noneOf(Permission.class);
for (Role role : roles) {
    granted.addAll(RolePermissions.forRole(role));
}

System.out.println(granted);
// [VIEW_ORDER, EXPORT_REPORT]
```

Because `DEFAULTS` is `private` and `forRole` always returns a copy, calling code cannot alter the default configuration by mutating the returned result. If you store permission sets in an `EnumMap` accessible from outside, you must copy both the map and the inner `EnumSet` values; copying only the map is a **shallow copy**, which does not protect the value sets.

A backend permission-checking flow might include: obtaining authenticated roles, computing the granted permission set, applying resource and scope restrictions, and then checking the specific permission before performing the action. Merely enabling or hiding buttons in the UI based on an `EnumSet` does not replace server-side access control.

## 7. Using `EnumSet` for Option Sets

`EnumSet` is not only for security. A report-generation feature can accept multiple independent options:

```java
enum ReportOption {
    INCLUDE_HEADER,
    INCLUDE_SUMMARY,
    INCLUDE_CHARTS,
    SORT_BY_DATE
}

EnumSet<ReportOption> options = EnumSet.of(
        ReportOption.INCLUDE_HEADER,
        ReportOption.INCLUDE_CHARTS
);

if (options.contains(ReportOption.INCLUDE_HEADER)) {
    // Tạo dòng tiêu đề.
}

if (options.contains(ReportOption.INCLUDE_CHARTS)) {
    // Tạo biểu đồ.
}

// Người dùng thay đổi lựa chọn:
options.add(ReportOption.SORT_BY_DATE);
options.remove(ReportOption.INCLUDE_CHARTS);
```

This representation is useful when:

1. Each option is a named value known at compile time.
2. Multiple options can be enabled simultaneously.
3. There is no need to preserve the order in which the user selected options.
4. You want to quickly check whether an option is present and combine option groups.

If the data is a **single exclusive choice** (for example `CSV` or `PDF`), a single enum variable suffices; `EnumSet` is not needed. If you need parameters with values (such as maximum row count or page size), use a configuration object with appropriate fields rather than creating numerous constants simulating values.

If options conflict with one another, write explicit validation rules before processing. For instance, the `INCLUDE_CHARTS` option only applies when the export format supports charts. `EnumSet` permits any type-valid combination, yet **does not automatically verify whether a combination is valid in business logic**.

## 8. Data Boundaries: APIs, Databases, and Version Changes

An `EnumSet` can be converted to a list of enum names to communicate with other systems, provided the data contract is clearly agreed upon.

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;

EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

List<String> names = new ArrayList<>();
for (Permission permission : granted) {
    names.add(permission.name());
}
// names: [VIEW_ORDER, EXPORT_REPORT]

EnumSet<Permission> decoded =
        EnumSet.noneOf(Permission.class);

for (String name : names) {
    decoded.add(Permission.valueOf(name));
}
```

The snippet above works well when constant names are considered part of the contract and incoming values are validated. With external data, you must handle unknown names (`valueOf` throws `IllegalArgumentException`), `null` data, and compatibility changes across versions. When stable business codes are required, declare an **explicit code** for each permission and provide a clear mapping function, rather than depending on constant names.

**Do not store `ordinal()` or a bitmask based on `ordinal()` as a long-term data format.** Enum declaration order can change when constants are added, removed, or reordered. Storing bit numbers or enum positions as a contract can assign wrong permissions after an application upgrade, even though `EnumSet` itself may use bits internally.

When the permission catalog is expanded in a new version:

- Sets created with `of(...)` contain only the explicitly listed permissions.
- Sets created with `allOf(...)` or `complementOf(...)` may include the new permission.
- Stored data needs migration rules, validation, and decisions on how to handle unrecognized permissions. For security requirements, do not automatically grant new permissions without an allowing policy.

## 9. Common Mistakes and How to Avoid Them

| Mistake | Risk or consequence | How to handle |
| --- | --- | --- |
| Using `allOf` as default permission group | New permissions may be granted automatically after version upgrade | Explicitly list permissions |
| Returning internal `EnumSet` directly | Callers can modify permissions | Copy input and return a read-only snapshot |
| Using `containsAll` when only one permission is needed | Rejects cases that have one valid permission | Use `!Collections.disjoint` |
| Using `containsAll` with an unexpectedly empty requirement set | Result is `true` | Validate policy inputs and default rules |
| Calling `copyOf(emptyCollection)` | Throws `IllegalArgumentException` when collection is not an `EnumSet` | Use `noneOf(Type.class)` then `addAll` |
| Using `ordinal` or bit positions to persist permissions | Reordering the enum can corrupt data | Use stable permission codes |
| Using `EnumSet` for options with arbitrary numeric/string values | Enum grows unboundedly or cannot adequately describe the data | Use a configuration class with corresponding fields |
| Multiple threads modifying one `EnumSet` concurrently | Race conditions, nondeterministic results | Proper synchronization or immutable snapshots |
| Checking permissions only in the UI | Direct API callers can bypass UI checks | Authenticate and authorize on the backend |

### Note on `null` and Element Types

`EnumSet` does not allow adding `null`: `add(null)` throws `NullPointerException`. Checking `contains(null)` returns `false`. A permission set should not use `null` to represent a “no permission” constant; that state is simply the empty set. An `EnumSet<Permission>` also cannot be mixed with constants from another enum.

## 10. Practice Exercises

**Exercise 1 — Determining effective permissions.** Given:

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);
EnumSet<Permission> scopeAllowed = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);
EnumSet<Permission> required = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);
```

Create `effective` as the intersection of `granted` and `scopeAllowed` without modifying the two original sets; then check whether `effective` has enough permissions for `required`.

**Solution:**

```java
EnumSet<Permission> effective = EnumSet.copyOf(granted);
effective.retainAll(scopeAllowed);

boolean canExport = effective.containsAll(required);
System.out.println(effective); // [VIEW_ORDER, EXPORT_REPORT]
System.out.println(canExport); // true
```

**Exercise 2 — Requiring only one of two permissions.** A user is allowed to modify a record if they have `EDIT_ORDER` or `DELETE_ORDER`. Write the condition and predict the result with the `effective` set from Exercise 1.

**Solution:**

```java
EnumSet<Permission> alternatives = EnumSet.of(
        Permission.EDIT_ORDER,
        Permission.DELETE_ORDER
);

boolean canModify = !Collections.disjoint(effective, alternatives);
System.out.println(canModify); // false
```

**Exercise 3 — Analyzing version changes.** Initially the `Permission` enum only has four constants as in section 1. A permission group is created using `EnumSet.complementOf(EnumSet.of(Permission.DELETE_ORDER))`. After adding the `MANAGE_USERS` constant, how does that permission group change?

**Answer:** the permission group will automatically include `MANAGE_USERS`. If this is a default authorization policy, the result can be a security bug. Granted permission lists should be declared explicitly and new permissions reviewed.

## Summary

- `EnumSet` represents a set of constants **of the same enum type**, suitable for finite permission sets and option sets.
- `contains` checks one permission; `containsAll` checks **all**; `!Collections.disjoint` checks **at least one**.
- Use `addAll`, `retainAll`, and `removeAll` to combine sets, and **copy beforehand** when you do not want to modify the source.
- For authorization, deny by default with `noneOf` and grant only specified permissions. Be cautious with `allOf` and `complementOf` when new permissions are added.
- Wrap and copy `EnumSet` when a read-only interface is needed; you can combine `EnumMap<Role, EnumSet<Permission>>` to map roles to permissions.
- Do not use `ordinal()` as a persisted permission code, and always perform authorization checks on the backend according to resource context.
