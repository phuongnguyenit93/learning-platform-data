# Using `Set.copyOf` to Create Set Copies for Value Catalogs or Permissions

*Topic: Java 10 — `Set.copyOf`. This lesson focuses on APIs and rules that still apply in Java 17+ and modern JDKs. The goal is to produce a validated set of values that recipients cannot modify through the set's API, and to clearly understand the limits of a "copy" when used in configuration catalogs or authorization.*

## 1. Main Idea and Use Cases

`Set.copyOf(Collection<? extends E> source)` creates an **unmodifiable** `Set<E>` from the elements of a source collection. It is a fitting tool when you need to **publish a set of values** prepared from a mutable source, such as:

- A catalog of valid product codes or service tiers: `BASIC`, `PLUS`, `PRO`.
- The set of enabled features for a configuration.
- The list of event types a component can handle.
- The effective set of permissions for a user or role **at a specific point in time**.

Short example:

~~~java
var rawCodes = new ArrayList<>(List.of("BASIC", "PLUS"));
Set<String> allowedCodes = Set.copyOf(rawCodes);

rawCodes.add("INTERNAL");
// allowedCodes still contains only BASIC, PLUS.

// allowedCodes.add("ADMIN"); // Compiles, throws UnsupportedOperationException.
~~~

Meaning: after receiving `allowedCodes`, consuming code cannot add or remove elements via this reference. If `rawCodes` is modified **after the copy is created**, `allowedCodes` does not automatically update. This is critical to understand thoroughly, especially when the copy represents **access permissions**.

`Set.copyOf` has existed since **Java 10** and remains supported in current Java. You can use `var published = Set.copyOf(rawCodes);` for a local variable, while the variable's type remains static `Set<String>`. `var` does not alter collection behavior or modification rights.

## 2. API Contract to Remember Before Applying

`Set.copyOf` has these core characteristics:

1. **The resulting set is unmodifiable:** calling `add`, `remove`, `clear`, or other mutation paths on the result will fail (mutators are unsupported).
2. **Rejects `null`:** the source collection must not be `null`, and must not contain `null` elements; if violated, the method throws `NullPointerException`.
3. **Deduplicates under set semantics:** if the source is a `List` with multiple elements equal by `equals`, the result holds only one element per group of equal values.
4. **No guaranteed iteration order:** do not rely on input order or `toString()` print order. If ordered display is needed, sort a separate presentation copy.
5. **Does not reflect subsequent additions, removals, or element replacements on the source collection**. This distinguishes it from a *read-only view* over a backing collection.
6. **Does not deep-copy element objects:** if elements themselves are mutable, internal element state can still change even though elements cannot be added to or removed from the set.
7. **Does not guarantee allocating a new object every time:** when the source is already a suitable unmodifiable set, the implementation may reuse the source. Do not rely on `==`, identity, or memory allocation details.

Example of duplicates:

~~~java
var raw = List.of("BASIC", "BASIC", "PLUS");
var codes = Set.copyOf(raw); // size() == 2
~~~

Here, `Set.copyOf` does not raise an error because the source list has two identical strings. However:

~~~java
// The following line throws IllegalArgumentException at runtime:
var codes = Set.of("BASIC", "BASIC");
~~~

`Set.of` **differs** from `Set.copyOf` on duplicate arguments: the `Set.of` factory rejects duplicate elements, whereas `Set.copyOf` accepts a collection and produces a deduplicated set. If duplicates in input data are a business error, you must **check for duplicates before copying**, not treat `Set.copyOf` as a duplicate detector.

With distinct objects whose `equals` returns `true`, the API rule permits picking an arbitrary representative from the equal group. Do not write code assuming the "first element" is always retained when objects carry differing secondary data. For normalized immutable string identifiers, this is normally not an issue.

## 3. Comparing `Set.copyOf` with Other Set Creation Approaches

| Creation Method | Can Modify via Result? | Reflects Later Changes to Source? | Suitable Scenario |
| --- | --- | --- | --- |
| `new HashSet<>(source)` | **Yes** | No, for the new set structure | Mutable working set |
| `Set.copyOf(source)` | **No** | No, for source structure/membership changes | Publishing a stable set of values |
| `Set.of("A", "B")` | **No** | No source collection to copy | Small constant set written inline |
| `Collections.unmodifiableSet(source)` | **No through wrapper** | **Yes** if backing set changes | Intentional read-only **view** |
| `EnumSet.of(Permission.READ, Permission.WRITE)` | **Yes** | No external source | Mutable enum set, efficient for processing |
| `Set.copyOf(enumSet)` | **No** | No, for changes to `enumSet` | Publishing an enum permission snapshot |

For configuration code sets built from a mutable input set, `Set.copyOf` usually expresses intent more clearly than `Collections.unmodifiableSet(source)`. The wrapper only **stops recipients from calling mutators through the wrapper**, while still seeing changes made through surviving source references.

~~~java
var backing = new HashSet<>(Set.of("READ"));
var view = Collections.unmodifiableSet(backing);
var snapshot = Set.copyOf(backing);

backing.add("WRITE");
// view.contains("WRITE") == true
// snapshot.contains("WRITE") == false
~~~

The snippet above is an illustrative example inside a method/class with appropriate imports. Adding `"WRITE"` through `backing` changes `view`. Meanwhile, `snapshot` is the set published at the earlier point in time.

**Do not use a wrapper to "freeze configuration"** if other components still hold a mutable reference to the source. If you truly want a view that updates with the source, name it explicitly as a "view" and clearly specify update rights, synchronization, and data lifecycle.

## 4. Using `Set.copyOf` for a Catalog of Valid Values

### 4.1. Where Can Input Come From?

A catalog of valid codes might be read from a config file, database, API response, or initialization data. Before turning it into a set for other code to use, separate the stages:

1. Receive input data.
2. Validate `null`, empty values, and formatting rules.
3. Normalize codes if business rules define case-insensitivity or leading/trailing whitespace trimming.
4. Decide how to handle duplicate codes.
5. Publish with `Set.copyOf`.
6. Use `contains` for membership checks.

For example, for ASCII catalog codes designed to be case-insensitive:

~~~java
static Set<String> publishCatalog(Collection<String> raw) {
    Objects.requireNonNull(raw, "catalog source");
    var normalized = new ArrayList<String>();
    for (var code : raw) {
        var canonical = Objects.requireNonNull(code, "catalog code")
                .strip().toUpperCase(Locale.ROOT);
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException("blank catalog code");
        }
        normalized.add(canonical);
    }
    return Set.copyOf(normalized);
}
~~~

This is a **method to place inside a class**; requires importing `Collection`, `Set`, `Objects`, `ArrayList`, and `Locale`. The complete program in section 7 can be compiled and run directly.

This function establishes an explicit contract:

- Disallows a `null` source collection.
- Disallows `null` codes.
- Disallows whitespace-only codes.
- Normalizes codes using `strip()` and `toUpperCase(Locale.ROOT)` so code comparison is stable regardless of machine default locale.
- Allows duplicate codes after normalization and collapses them into a single element because the catalog has **set** semantics rather than an ordered list of records.
- Returns an unmodifiable set.

**Normalization** and **duplicate handling** policies must come from business requirements. For case-sensitive codes, do not automatically uppercase every code. For data where duplicates are configuration errors, detect duplicates instead of silently collapsing them with a set.

### 4.2. Checking Whether a Value Is in the Catalog

~~~java
var catalog = publishCatalog(List.of(" BASIC ", "PLUS", "basic"));
// catalog holds two values BASIC and PLUS.

boolean basicAllowed = catalog.contains("BASIC"); // true
boolean adminAllowed = catalog.contains("ADMIN"); // false
~~~

If user-supplied strings are not yet normalized, apply the **exact same normalization rule** at the check site. For example, when business rules define codes as case-insensitive ASCII:

~~~java
var requested = " basic ";
var normalizedRequest = requested.strip().toUpperCase(Locale.ROOT);
var accepted = catalog.contains(normalizedRequest);
~~~

Check `requested != null` or handle `null` per contract before calling `strip()`. Do not confuse a set **not containing `null`** with `contains(null)` always returning `false` across all implementations; some unmodifiable sets from factory methods throw `NullPointerException` when queried with `null`. Validate inputs beforehand.

### 4.3. Do Not Use Set Iteration Order as Display Order

~~~java
var catalog = Set.copyOf(List.of("PLUS", "BASIC"));
// Do not rely on System.out.println(catalog) for a fixed order.
var sortedForDisplay = new TreeSet<>(catalog);
System.out.println(sortedForDisplay); // [BASIC, PLUS]
~~~

`TreeSet` uses natural string ordering in this example. In a real UI with a business priority order, store a **separate display-order list** or sort with a business comparator. A `Set`'s nature is checking uniqueness/membership, **not managing item ordering**.

### 4.4. Is an Empty Catalog Valid?

~~~java
var emptyCatalog = Set.<String>of();      // empty Set<String>
var emptyCopy = Set.copyOf(List.<String>of()); // empty Set<String>
~~~

Both are valid Java. Whether an "empty catalog" is permitted in the application depends on business rules. For instance, an enabled-features set may be empty; a product-category catalog requiring at least one code should check `isEmpty()` and reject the configuration if empty.

## 5. Using `Set.copyOf` for Permission Sets

### 5.1. Permissions Are a Value Set, Not an Ordered List

With permissions declared as an enum:

~~~java
enum Permission {
    VIEW_REPORT,
    EDIT_REPORT,
    APPROVE_REPORT
}
~~~

A permission set suited for checking:

~~~java
var mutableGrants = EnumSet.of(
        Permission.VIEW_REPORT,
        Permission.EDIT_REPORT);

Set<Permission> grantedSnapshot = Set.copyOf(mutableGrants);
boolean canEdit = grantedSnapshot.contains(Permission.EDIT_REPORT);
~~~

Benefits:

- `EnumSet` is a **mutable** enum set for assembling permissions in internal logic.
- `Set.copyOf` produces an **unmodifiable** result from the finalized permission set.
- The `Permission` type avoids ambiguity from free-form strings like `"edit"`, `"EDIT"`.
- `contains` expresses permission checks clearly without depending on element order.
- Code receiving `Set<Permission>` has no way to modify the snapshot via its API.

However, **do not assume** `Set.copyOf` alone constitutes a secure authorization system. Permission sets must come from a trusted server-side source and be enforced at the point of action execution. Any permission set sent up by a client must be verified, never trusted merely because it was copied into an unmodifiable set.

### 5.2. Important Note on Permission Revocation

If the source set changes after the snapshot is created, the snapshot **does not change automatically**:

~~~java
var currentGrants = EnumSet.of(
        Permission.VIEW_REPORT,
        Permission.EDIT_REPORT);

Set<Permission> snapshot = Set.copyOf(currentGrants);
currentGrants.remove(Permission.EDIT_REPORT);

// snapshot.contains(Permission.EDIT_REPORT) is still true.
var freshSnapshot = Set.copyOf(currentGrants);
// freshSnapshot.contains(Permission.EDIT_REPORT) is false.
~~~

This is not a bug in `Set.copyOf` — it is its **snapshot characteristic**, very useful for data consistency. For security, however, an old snapshot can become **stale** when permissions are revoked.

Authorization design must explicitly specify:

- **When** permissions are fetched: start of request, session creation, per-operation check, or periodically.
- **Source of truth**: permissions database, IAM service, policy engine, or trusted server config.
- **When to refresh/invalidate** snapshots: role change, permission revocation, policy update.
- **Acceptable revocation latency** based on action sensitivity.
- Whether **re-checking permissions at execution time** is needed instead of relying on permissions attached earlier in the UI.

For sensitive operations, do not hold an indefinitely long-lived snapshot if business rules require revocations to take effect immediately. To update a permission set, **create a new snapshot and swap the published reference**, or re-evaluate permissions from the trusted source rather than trying to call `add`/`remove` on the old snapshot.

### 5.3. A Copy Does Not Replace Checking the Grant Source

An application might show an "Approve" button only when `permissions.contains(APPROVE_REPORT)`. Still, the backend must verify the permission when receiving the approval request. Hiding a UI button is not authorization enforcement.

Illustrative server-side code example:

~~~java
static void approveReport(Set<Permission> currentPermissions) {
    if (!currentPermissions.contains(Permission.APPROVE_REPORT)) {
        throw new SecurityException("Approval permission required");
    }
    // Perform processing after appropriate policy checks.
}
~~~

This is an illustrative method meant to sit in the class declaring `Permission`, not a standalone Java file. The `currentPermissions` parameter must only be supplied by a **trusted authentication/authorization component**, never taken directly from a client's request body or parameters.

### 5.4. `EnumSet.copyOf` and `Set.copyOf` Are Not the Same

~~~java
var working = EnumSet.of(Permission.VIEW_REPORT);
var anotherWorking = EnumSet.copyOf(working); // Mutable EnumSet
var published = Set.copyOf(working);         // Unmodifiable Set
~~~

`EnumSet.copyOf` fits when you need a **mutable** copy of an enum set for internal manipulation. `Set.copyOf` fits for **publishing an unmodifiable copy**.

Note: `EnumSet.copyOf(Collection)` has specific rules for inferring the enum type when the collection is empty; for a fresh empty set, you can explicitly use `EnumSet.noneOf(Permission.class)`. `Set.copyOf` accepts an empty collection and returns an empty unmodifiable set.

## 6. Boundaries for Null, Duplicates, and Element Types

### 6.1. `null` Must Be Handled Before Creating a Snapshot

~~~java
var raw = Arrays.asList("BASIC", null);
// Set.copyOf(raw); // NullPointerException
~~~

`Set.copyOf(null)` also throws `NullPointerException` because the source collection is `null`.

With enum permissions, a `null` element is usually invalid data and must be rejected. Do not silently drop `null` when doing so could hide a permission-mapping bug:

~~~java
static Set<Permission> publishGrants(Collection<Permission> trusted) {
    Objects.requireNonNull(trusted, "trusted grants");
    return Set.copyOf(trusted); // Rejects null permissions.
}
~~~

This is an illustrative method with `Permission` as an enum. It **does not verify the trustworthiness of the grant source**: if the source is untrusted, authentication/policy checks are required in another layer.

### 6.2. Duplicates in Catalogs and Permission Sets

~~~java
var repeatedCodes = List.of("BASIC", "BASIC", "PLUS");
var catalog = Set.copyOf(repeatedCodes);
System.out.println(catalog.size()); // 2
~~~

If duplicate codes are normal, collapsing into a set makes sense. If duplicates in configuration mean corrupted data, detect duplicates *before* creating the set, or compare the post-copy size against the input count (for already normalized, null-free data). Any such check must align with the **equality rule** of the element type.

### 6.3. Avoid Mutable Elements for Keys/Membership Whenever Possible

`HashSet` and many set types depend on elements' `equals`/`hashCode`. If a mutable element alters data used to compute its hash after already being placed in the set, `contains` calls can produce unexpected results. `Set.copyOf` does not turn mutable elements into immutable ones.

For catalogs, prefer **normalized code `String`s**, enums, or properly designed immutable value objects. For permission sets, **enums** usually fit well: values have stable identity, with no mutable data inside each permission constant.

~~~java
// Simple immutable catalog entry:
record FeatureCode(String value) {
    FeatureCode {
        Objects.requireNonNull(value, "value");
    }
}
~~~

This record example is only shallowly immutable; here `String` is immutable, so the `value` component is stable. Do not treat a record as a "deep immutability guarantee" if the record holds a mutable `List` or other mutable object component.

## 7. Complete Java 17+ Program

The example below directly exercises two applications of `Set.copyOf`:

- Code catalog: normalize, collapse duplicate records, sort separately for display, unaffected after new items are added to source data.
- Permission set: initial snapshot, revoking a permission in the source set, checking old and new snapshots, blocking modification through the API.
- Comparison with `Collections.unmodifiableSet`: a view that reflects changes to the backing collection.

~~~java
// File: SetCopyOfCatalogPermissionsDemo.java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public class SetCopyOfCatalogPermissionsDemo {
    enum Permission { VIEW_REPORT, EDIT_REPORT, APPROVE_REPORT }

    static Set<String> publishCatalog(Collection<String> raw) {
        Objects.requireNonNull(raw, "catalog source");
        var normalized = new ArrayList<String>();
        for (var code : raw) {
            var canonical = Objects.requireNonNull(code, "catalog code")
                    .strip().toUpperCase(Locale.ROOT);
            if (canonical.isEmpty()) {
                throw new IllegalArgumentException("blank catalog code");
            }
            normalized.add(canonical);
        }
        return Set.copyOf(normalized);
    }

    public static void main(String[] args) {
        var incoming = new ArrayList<>(List.of(" basic ", "PLUS", "basic"));
        var catalog = publishCatalog(incoming);
        System.out.println("catalog sorted = " + new TreeSet<>(catalog));
        System.out.println("catalog contains BASIC = " + catalog.contains("BASIC"));
        incoming.add("ADMIN");
        System.out.println("catalog excludes ADMIN after source change = "
                + !catalog.contains("ADMIN"));

        System.out.println("duplicates collapsed = "
                + Set.copyOf(List.of("A", "A", "B")).size());
        try {
            Set.copyOf(Arrays.asList("A", null));
            System.out.println("null rejected = false");
        } catch (NullPointerException expected) {
            System.out.println("null rejected = true");
        }

        var currentGrants = EnumSet.of(Permission.VIEW_REPORT, Permission.EDIT_REPORT);
        Set<Permission> grantedSnapshot = Set.copyOf(currentGrants);
        System.out.println("snapshot EDIT initially = "
                + grantedSnapshot.contains(Permission.EDIT_REPORT));
        currentGrants.remove(Permission.EDIT_REPORT);
        System.out.println("snapshot EDIT after source revocation = "
                + grantedSnapshot.contains(Permission.EDIT_REPORT));
        var updatedSnapshot = Set.copyOf(currentGrants);
        System.out.println("new snapshot EDIT = "
                + updatedSnapshot.contains(Permission.EDIT_REPORT));

        try {
            grantedSnapshot.remove(Permission.EDIT_REPORT);
            System.out.println("snapshot mutation blocked = false");
        } catch (UnsupportedOperationException expected) {
            System.out.println("snapshot mutation blocked = true");
        }

        var backing = new HashSet<>(Set.of("READ"));
        var readOnlyView = Collections.unmodifiableSet(backing);
        backing.add("WRITE");
        System.out.println("read-only view reflects WRITE = "
                + readOnlyView.contains("WRITE"));
    }
}
~~~

Save the file as `SetCopyOfCatalogPermissionsDemo.java`, then compile and run with JDK 17 or later:

~~~bash
javac --release 17 SetCopyOfCatalogPermissionsDemo.java
java SetCopyOfCatalogPermissionsDemo
~~~

Tested stdout result:

~~~text
catalog sorted = [BASIC, PLUS]
catalog contains BASIC = true
catalog excludes ADMIN after source change = true
duplicates collapsed = 2
null rejected = true
snapshot EDIT initially = true
snapshot EDIT after source revocation = true
new snapshot EDIT = false
snapshot mutation blocked = true
read-only view reflects WRITE = true
~~~

Explanation in order:

1. `publishCatalog` normalizes `" basic "` and `"basic"` to `"BASIC"`, so the catalog has two unique codes. `TreeSet` is used solely to print the stable order `[BASIC, PLUS]`.
2. `catalog.contains("BASIC")` returns `true`. After `incoming.add("ADMIN")`, the snapshot still does not contain `ADMIN`.
3. `Set.copyOf(List.of("A","A","B"))` has two elements, without throwing a duplicate error like `Set.of("A","A","B")`.
4. `Arrays.asList("A", null)` builds a list with a `null` element to test **`Set.copyOf`**'s policy; `NullPointerException` is intentionally caught.
5. `grantedSnapshot` includes `EDIT` at publication time. When `currentGrants.remove(EDIT_REPORT)` is called, the old snapshot **still** has that permission. `updatedSnapshot` created from the post-revocation source does not contain `EDIT`.
6. `grantedSnapshot.remove(EDIT_REPORT)` is blocked with `UnsupportedOperationException`. Holding a reference to a `Set<Permission>` does not allow the recipient to modify already-published effective permissions.
7. `Collections.unmodifiableSet(backing)` is a view: when `backing` adds `"WRITE"`, the view sees that value. That is an important difference from `Set.copyOf`.

The program intentionally prints only sizes, `contains` checks, and a **sorted** list. It does not rely on the random iteration order of an unmodifiable set.

## 8. Designing Updates and Publishing Permission Sets

### 8.1. Do Not Update a Snapshot by Mutating It

Unsuitable mindset:

~~~java
Set<Permission> currentPermissions = Set.copyOf(source);
// currentPermissions.add(Permission.APPROVE_REPORT); // Unsupported.
~~~

When permissions need to change, build a working set and publish a new snapshot:

~~~java
var mutable = EnumSet.of(Permission.VIEW_REPORT);
mutable.add(Permission.EDIT_REPORT);
Set<Permission> published = Set.copyOf(mutable);

// When policy changes:
mutable.remove(Permission.EDIT_REPORT);
Set<Permission> newer = Set.copyOf(mutable);
~~~

The `published` reference still holds the old set; `newer` is the new set. If multiple components read the permission set in a service, a mechanism to **publish the new reference** fitting the concurrency model and permission-effectivity rules is needed.

### 8.2. Safe Cross-Thread Snapshot Publication

A general way to publish an already constructed set is holding the reference in an `AtomicReference<Set<Permission>>`:

~~~java
// Illustrative code when Permission is already declared.
var current = new java.util.concurrent.atomic.AtomicReference<Set<Permission>>(
        Set.of(Permission.VIEW_REPORT));

// When computing permissions from a trusted source:
var nextPermissions = Set.copyOf(
        EnumSet.of(Permission.VIEW_REPORT, Permission.EDIT_REPORT));
current.set(nextPermissions);

// At read sites:
var snapshot = current.get();
var mayEdit = snapshot.contains(Permission.EDIT_REPORT);
~~~

`set`/`get` publish/read the snapshot through a concurrency-safe reference variable; no mutation of the collection is needed after publication. However, **this does not automatically solve data freshness, user authentication, per-object authorization, or instant permission revocation guarantees**. Re-evaluating policies, verifying sources, and controlling update timing remain separate system responsibilities.

### 8.3. Do Not Treat Long-Lived Permission State as the Source of Truth

For permissions that can be revoked at runtime, a snapshot valid **at time T1** may no longer be valid **at T2**. If the system checks permissions against the T1 snapshot at T2 without a refresh mechanism, the risk is **authorizing based on stale data**. Bind snapshots to an appropriate lifecycle: per-request, session with invalidation, policy version, or direct evaluation from the authoritative source per security requirements.

For web applications, showing/hiding buttons on the client based on a permission set is solely **UI experience**, not enforcement. The server must check authorization before executing sensitive operations using current data and policy.

## 9. Empty Values, Order, and Distinguishing Catalogs from Workflows

### 9.1. Empty Sets

An empty set can represent "no permissions" or "no values enabled":

~~~java
Set<Permission> none = Set.of();
var noCodes = Set.<String>of();
~~~

`Set.copyOf` on an empty collection is also valid. Being valid in Java does not mean the application should permit a configuration with no catalog entries; validate according to business logic. For authorization, defaulting to no permissions can be reasonable, provided it follows an explicit security policy.

### 9.2. Do Not Use a Set to Manage Precedence Levels

Suppose a catalog has a display order **BASIC → PLUS → PRO**. `Set.copyOf` is suitable for validating whether a code is valid, yet does not maintain that display order. If order is needed, additionally store a `List<String>` in the desired order or sort with an explicit comparator.

Similarly, if an approval workflow must proceed in sequence, a permission set is not a workflow engine. `Set.copyOf` only expresses **membership in a set of values**, not step sequencing or constraints like "who already approved".

### 9.3. When Changing a Catalog

If catalog configuration changes, a new set must be created:

~~~java
var oldCodes = Set.copyOf(List.of("BASIC", "PLUS"));
var newCodes = Set.copyOf(List.of("BASIC", "PLUS", "PRO"));

// oldCodes still lacks PRO.
~~~

Determine **which snapshot** consumers read, and at what moment new values take effect. With hot-reloaded configuration, a reference-swap or lifecycle-refresh workflow is needed rather than assuming old copies update automatically.

## 10. Guarantees and Limits: Do Not Confuse Unmodifiable with System-Wide Immutability

### 10.1. Unmodifiable Is Not Deeply Immutable

~~~java
var mutableName = new StringBuilder("A");
var snapshot = Set.copyOf(List.of(mutableName));
mutableName.append("B");
// The retained element is still the same mutated StringBuilder object.
~~~

This example shows that a mutable element can change state, **not a recommendation to put `StringBuilder` in a set**. If element state participates in `equals`/`hashCode`, mutating it after placing it in a set can cause `contains`/lookup calls to behave unexpectedly.

When building catalogs and permission sets, prefer immutable elements such as normalized `String`s, enums, or properly designed immutable value objects.

### 10.2. `Set.copyOf` Does Not Automatically Handle Races While Source Mutates

Copying from a collection being concurrently mutated by another thread **does not automatically form an atomic transaction**. Depending on the collection/traversal path, unexpected results or exceptions can occur. Coordinate reads/writes on the source, use a stable snapshot, or use an appropriate thread-safe data structure.

Having an unmodifiable result reduces many bugs from structural mutation after publication, yet does not replace synchronization, make mutable elements thread-safe, or replace authorization policy.

### 10.3. Do Not Rely on the Resulting Set's Identity

If the source is already a suitable unmodifiable set, `Set.copyOf` may return the source itself. Unmodifiable sets from factories are *value-based*: do not use `==` to test whether a new snapshot was allocated, and do not synchronize on the set object itself.

Test by **values and behavior**:

~~~java
var a = Set.copyOf(List.of("BASIC", "PLUS"));
var b = Set.of("PLUS", "BASIC");

System.out.println(a.equals(b)); // true; Set equality is order-independent
~~~

Other important tests: rejects `null`, unmodifiable, does not reflect source collection edits, and handles policy/catalog updates correctly.

## 11. Common Mistakes

| Misconception | Fact and Fix |
| --- | --- |
| "`Set.copyOf` just wraps a view, so when the source changes the copy changes." | No. The result does not reflect source edits after copying; `Collections.unmodifiableSet` is the read-only view wrapper. |
| "`Set.copyOf` and `Set.of` handle duplicate inputs the same way." | `Set.copyOf` merges equal elements; `Set.of` rejects duplicate arguments. |
| "`Set.copyOf` automatically drops `null` elements." | False. A `null` element triggers `NullPointerException`. |
| "A catalog built from `Set.copyOf` keeps config file order." | Not guaranteed. Use an ordered list or comparator for display. |
| "An unmodifiable permission set is always up-to-date." | False. A snapshot can be stale if source permissions were revoked. |
| "Using `var` turns elements into `Object` or makes the set mutable." | False. `var` only infers static type from the initializer; it does not change `Set.copyOf`'s contract. |
| "`EnumSet.copyOf` and `Set.copyOf` are both unmodifiable." | False. `EnumSet.copyOf` creates a mutable enum set copy; `Set.copyOf` returns an unmodifiable set. |
| "An unmodifiable set ensures element objects cannot change." | False. No deep copy by default. |
| "Client-sent permissions can be trusted once wrapped in `Set.copyOf`." | False. Copying cannot substitute for verifying grant sources or server-side checks. |
| "When a permission is revoked, old copies lose that permission too." | False. You must refresh/swap snapshots or re-evaluate from a trusted source. |
| "A copied set definitely has a new object identity." | Do not assume; the API may reuse a suitable source. |
| "A Set is suitable for representing catalog iteration order." | False if deterministic order is needed; sets are for uniqueness and membership checks. |

## 12. Self-Check Exercises and Answers

### Question 1 — After Modifying the Source

~~~java
var source = new HashSet<>(Set.of("A", "B"));
var published = Set.copyOf(source);
source.add("C");
~~~

**Question:** What is `published.contains("C")`?

**Answer:** `false`. `Set.copyOf` is an element snapshot, not a view of `source`.

### Question 2 — List with Duplicates

~~~java
var codes = Set.copyOf(List.of("BASIC", "BASIC", "PRO"));
~~~

**Question:** What is `codes.size()`, and is there an error?

**Answer:** `2`; no duplicate error. However, if duplicate codes are a business error, detect them via separate validation.

### Question 3 — Null Policy

~~~java
var source = Arrays.asList("READ", null);
var permissions = Set.copyOf(source);
~~~

**Question:** What happens?

**Answer:** Throws `NullPointerException`; it neither creates a set containing `null` nor drops `null` elements automatically.

### Question 4 — Revoked Permission

~~~java
var mutable = EnumSet.of(Permission.VIEW_REPORT, Permission.EDIT_REPORT);
var old = Set.copyOf(mutable);
mutable.remove(Permission.EDIT_REPORT);
var fresh = Set.copyOf(mutable);
~~~

**Question:** How do `EDIT_REPORT` checks differ between `old` and `fresh`?

**Answer:** `old.contains(EDIT_REPORT)` is still `true`; `fresh.contains(EDIT_REPORT)` is `false`. An authorization system must define when snapshots refresh; never keep using stale permissions when policy requires immediate revocation.

### Question 5 — View vs. Snapshot

~~~java
var backing = new HashSet<>(Set.of("A"));
var view = Collections.unmodifiableSet(backing);
var copied = Set.copyOf(backing);
backing.add("B");
~~~

**Answer:** `view.contains("B")` is `true`, whereas `copied.contains("B")` is `false`.

### Question 6 — Which Set Is Mutable?

~~~java
var enumWorking = EnumSet.of(Permission.VIEW_REPORT);
var enumCopy = EnumSet.copyOf(enumWorking);
var published = Set.copyOf(enumWorking);
~~~

**Answer:** `enumWorking` and `enumCopy` are mutable; `published` is unmodifiable. `EnumSet.copyOf` is useful for working copies; `Set.copyOf` is useful for publishing permissions.

### Question 7 — Display Order

Input source is `["PRO", "BASIC", "PLUS"]`. Should you expect `Set.copyOf` to print in this exact order?

**Answer:** No. If the UI needs a fixed order, store order separately or sort with a comparator. Set does not guarantee iteration order.

### Question 8 — Permissions from Client

A request sends `["APPROVE_REPORT"]` and the service calls `Set.copyOf(requestPermissions)` before approving. Is this secure enough?

**Answer:** No. `Set.copyOf` only creates an unmodifiable set; **it does not authenticate the user or prove grants were issued**. The server must evaluate permissions from a trusted policy source for the authenticated user.

### Question 9 — Deep Immutability

A `Set.copyOf` holds a mutable element whose `hashCode` can change. Should you mutate the element after creating the set?

**Answer:** No. Changing fields participating in `equals`/`hashCode` can make `contains`/lookups unreliable. Use immutable elements for catalogs and permissions.

## 13. Checklist for Putting `Set.copyOf` into Production

- **Data source:** Where do permissions/catalogs come from; is the source trusted and authenticated?
- **Validation:** Are `null`, empty codes, format, case, whitespace, and duplicate codes validated per contract?
- **Structure:** Is the business concept truly a set of unique values, or does it need ordering and repetition counts?
- **Elements:** Are immutable `String`/enum/value objects used to avoid hash bugs and silent mutation?
- **Publication:** Was snapshot `Set.copyOf` intentionally chosen over read-only view `Collections.unmodifiableSet`?
- **Updates:** When catalogs/roles change, which component creates and swaps the snapshot?
- **Permission revocation:** How long do old snapshots live, and is there invalidation or re-checking at execution points?
- **Concurrency:** Is taking a snapshot from a mutable source and publishing it to reader threads safely coordinated?
- **Security:** Does server-side authorization code use a trusted policy source?
- **Testing:** Are duplicates, `null`, unmodifiability, source mutation, display ordering, and stale permissions tested?

## 14. Current Authoritative Documentation

- [Java SE API — `Set.copyOf` and Unmodifiable Sets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): unmodifiability, `null`, duplicates, order, and source data.
- [Java SE API — `Set.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#of()): unmodifiable set factory, duplicate argument rules.
- [Java SE API — `Collections.unmodifiableSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)): read-only view wrapper and backing set.
- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): mutable enum sets and suitable factories/copies.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): mechanism for publishing/swapping references safely with concurrency.
- [JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): foundation of modern unmodifiable factories that remain supported.
- [Java Language Specification — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): rules for `var` used in the examples.

**Takeaway:** `Set.copyOf` is well suited to **freezing an unmodifiable snapshot** of catalog codes or permissions. Validate data before copying; do not rely on iteration order or object identity; prefer immutable elements. For **access permissions**, a snapshot is only accurate for a point in time: there must be a refresh process when policy changes and server-side enforcement from a trusted source.
