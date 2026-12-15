# Assessing Source Conflicts When Custom Classes Collide with New Collection APIs

Java 21 integrates the Sequenced Collections interfaces into the Collections Framework via JEP 431. This change adds methods such as `getFirst()`, `getLast()`, `addFirst()`, `addLast()`, `removeFirst()`, `removeLast()`, and `reversed()` to collection types with a defined encounter order. `SequencedMap` also adds APIs to operate at both ends and obtain a reverse-ordered view.

Most code that merely uses `ArrayList`, `LinkedList`, `LinkedHashSet`, or `LinkedHashMap` needs no changes. Risk concentrates in custom collection implementations, subclasses of existing collections, custom interfaces combining multiple collection branches, and code relying on types inferred via `var`.

When upgrading from JDK 20 to JDK 21, inspect three conflict categories: custom methods sharing names with incompatible signatures, conflicting `reversed()` default methods whose return types cannot be unified, and altered type inference where the new interface hierarchy produces a different least upper bound (LUB).

## 1. API Changes That Can Affect Existing Code

JEP 431 introduces three interfaces:

- `SequencedCollection<E>`: a collection with a well-defined encounter order, supporting operations at both ends and a reverse-ordered view.
- `SequencedSet<E>`: combines set semantics with encounter order.
- `SequencedMap<K,V>`: a map with encounter order and operations on the first/last entries.

Several existing interfaces and classes are integrated into the new hierarchy:

| Existing Type | Change in Java 21 |
|---|---|
| `List<E>` | Extends `SequencedCollection<E>` |
| `Deque<E>` | Extends `SequencedCollection<E>` |
| `SortedSet<E>` | Extends `SequencedSet<E>` |
| `NavigableSet<E>` | Sits under `SequencedSet` via `SortedSet` |
| `LinkedHashSet<E>` | Implements `SequencedSet<E>` |
| `SortedMap<K,V>` | Extends `SequencedMap<K,V>` |
| `NavigableMap<K,V>` | Sits under `SequencedMap` via `SortedMap` |
| `LinkedHashMap<K,V>` | Implements `SequencedMap<K,V>` |

Key new APIs on `SequencedCollection`:

```java
void addFirst(E element);
void addLast(E element);
E getFirst();
E getLast();
E removeFirst();
E removeLast();
SequencedCollection<E> reversed();
```

In the actual API, the six end-access methods are default methods; `reversed()` is declared on `SequencedCollection` and overridden by subinterfaces with covariant return types.

Subinterfaces can provide covariant return types. For example, `List.reversed()` returns `List<E>`, while `Deque.reversed()` returns `Deque<E>`.

`SequencedMap` adds methods such as `reversed()`, `sequencedKeySet()`, `sequencedValues()`, `sequencedEntrySet()`, `putFirst()`, `putLast()`, `firstEntry()`, `lastEntry()`, `pollFirstEntry()`, and `pollLastEntry()`.

New methods are introduced as default methods on interfaces where compatibility with existing implementations must be maintained. Even so, adding default methods and changing inheritance relationships can still create conflicts with existing source code.

## 2. Category 1: Custom Method Names Colliding with New APIs

Previously, a class could declare its own method with the same name as a newly added collection interface method. Before Java 21, that method did not conflict because the implemented interface did not declare a method with that signature. After upgrading, the class may no longer compile.

### Example: getFirst() Returning Optional

Suppose prior to Java 21 a custom list existed:

```java
import java.util.List;
import java.util.Optional;

class MyList<E> implements List<E> {
    // Other List methods implemented here.

    /** Returns Optional.empty() if the list is empty. */
    public Optional<E> getFirst() {
        // Custom library logic.
        return Optional.empty();
    }
}
```

Before Java 21, `List` had no `getFirst()`, so the method above was a valid custom API. In Java 21, `List` inherits `getFirst()` from `SequencedCollection`, with return type `E`.

The two methods share the same name and parameter list but have incompatible return types:

```java
Optional<E> getFirst()
E getFirst()
```

Java does not allow overloading methods solely by return type. `Optional<E>` is also not a subtype of `E`, so the old method cannot override the new method. Recompiling on JDK 21 triggers a source incompatibility error.

### How to Handle When Old Semantics Must Be Preserved

If the existing method represents a potentially absent result, rename it to preserve clarity:

```java
class MyList<E> implements List<E> {
    public Optional<E> firstOptional() {
        // Return Optional.empty() if the list is empty.
        return Optional.empty();
    }

    @Override
    public E getFirst() {
        // Follow the SequencedCollection contract:
        // throw NoSuchElementException if the list is empty.
        throw new java.util.NoSuchElementException();
    }
}
```

In a real implementation, `getFirst()` should return the first element if present. `firstOptional()` preserves the old contract without colliding with the new API.

If the old method already shares the semantics of the new API, adjust its return type and visibility so it becomes a valid override:

```java
@Override
public E getFirst() {
    if (isEmpty()) {
        throw new NoSuchElementException();
    }
    return get(0);
}
```

This option applies only when semantics truly match. Do not mechanically change `Optional<E>` to `E` if doing so breaks the library's public contract.

### Access Modifier Conflicts

Interface methods are `public`. An existing method with the same signature that is package-private or `protected` cannot override an interface method:

```java
class MyList<E> implements List<E> {
    // Invalid once the new getLast() is inherited from List.
    E getLast() {
        return null;
    }
}
```

If that method was intended to implement the new API, raise its visibility to `public` and ensure matching semantics. If it is an internal detail with different semantics, rename it or move it to a separate helper.

A `static` method with the same signature also cannot implement an instance method of an interface. When auditing, check return type, visibility, static/instance status, and generic signature—not only the method name.

### Method Names to Audit

For classes implementing `List`, `Deque`, `SequencedSet`, `SortedSet`, `SequencedMap`, or `SortedMap`, search for the corresponding new API names:

| Group | Method Names to Inspect |
|---|---|
| `SequencedCollection` | `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, `removeLast`, `reversed` |
| `SequencedMap` | `reversed`, `sequencedKeySet`, `sequencedValues`, `sequencedEntrySet`, `putFirst`, `putLast`, `firstEntry`, `lastEntry`, `pollFirstEntry`, `pollLastEntry` |

Not every `Map` or `Set` inherits sequenced APIs. For example, a class implementing only a `HashMap`-style `Map` does not automatically become a `SequencedMap`. Audit only interfaces and classes residing in the API branches that were actually extended.

## 3. Category 2: Default Method Conflicts from Covariant Return Types

Java 21 adds default `reversed()` methods to both `List` and `Deque`, but each interface declares its own return type: `List<E> List.reversed()` and `Deque<E> Deque.reversed()`.

Neither `List<E>` nor `Deque<E>` is a subtype of the other. A class implementing both interfaces inherits two default methods with the same name and parameters but return types that cannot be selected automatically.

### Example: Collection That Is Both a List and a Deque

```java
class MyDoubleEndedList<E> implements List<E>, Deque<E> {
    // Implement List and Deque methods.
}
```

This declaration compiled on JDK 20, but when compiled on JDK 21, the compiler cannot pick which default `reversed()` to inherit. This is a default-method conflict.

### How to Resolve: Override with a Common Return Type

The class must declare its own `reversed()` whose return type is a subtype of both `List<E>` and `Deque<E>`. `MyDoubleEndedList<E>` itself satisfies that requirement:

```java
class MyDoubleEndedList<E> implements List<E>, Deque<E> {
    // List and Deque methods implemented here.

    @Override
    public MyDoubleEndedList<E> reversed() {
        return createReverseView();
    }

    private MyDoubleEndedList<E> createReverseView() {
        // Return a reverse-ordered view that writes changes back
        // to the original collection per the published semantics.
        // View implementation omitted for brevity.
        return new ReverseView<>(this);
    }
}
```

The example illustrates how to resolve the return type; `ReverseView` is a custom implementation subtype of `MyDoubleEndedList` that must be implemented in practice. The view must preserve collection semantics, including encounter order and mutation behavior per the implementation's contract.

If multiple classes combine `List` and `Deque`, you can define an intermediate interface:

```java
interface DoubleEndedList<E> extends List<E>, Deque<E> {
    @Override
    DoubleEndedList<E> reversed();
}
```

The intermediate interface declares a common covariant return type. Concrete classes implement this interface and provide the corresponding reverse view.

### How the JDK Handles This

The JDK's `LinkedList<E>` implements both `List<E>` and `Deque<E>`. JDK 21 adds a `LinkedList.reversed()` implementation returning a reverse-ordered view of type `LinkedList<E>`, which is a subtype of both interfaces. This is a direct example of resolving a covariant override conflict.

Do not work around this by casting or returning a plain `List<E>` if the object does not also satisfy the `Deque<E>` contract. The return type must conform to every interface whose method is overridden.

### Binary Compatibility Note

Default-method conflicts can affect both source code and precompiled binaries. A class file compiled before Java 21 may not declare a `reversed()` override. When running against the new interfaces, if the JVM must choose between unrelated default methods with the same signature, invocations can fail with `IncompatibleClassChangeError`.

Therefore, for libraries shipping custom collections as binaries, test both: recompiling sources on JDK 21 and running previously built binaries on JDK 21. Successful recompilation in one module does not prove every binary consumer is safe.

## 4. Category 3: LUB Changes Causing `var` to Infer a Different Type

JEP 431 changes the inheritance hierarchy of collection interfaces. Consequently, the least upper bound (LUB) of some expressions can differ from JDK 20.

This affects code using `var`, because the compiler infers the variable type from the initializer expression. If the rest of the method expects the old type, the code may fail to compile after upgrading.

### Example with ArrayDeque and List

```java
List<Collection<String>> createCollections() {
    var list = List.of(
            new ArrayDeque<String>(),
            List.of("foo"));

    return list;
}
```

Before Java 21, the common supertype inferred for the two elements was `Collection<String>`, giving the expression type `List<Collection<String>>`, which matched the return type.

In Java 21, `ArrayDeque<String>` belongs to the `Deque` branch and `List<String>` belongs to the `List` branch. Both now share a new superinterface, `SequencedCollection<String>`. Consequently, the inferred LUB can become `SequencedCollection<String>`, typing `list` as `List<SequencedCollection<String>>`.

Generic types in Java are invariant. `List<SequencedCollection<String>>` is not a subtype of `List<Collection<String>>`, even though `SequencedCollection<String>` is a subtype of `Collection<String>`. Thus, `return list` is no longer valid.

### How to Resolve: Specify the Target Type Explicitly

If the method contract still requires `List<Collection<String>>`, declare the variable type explicitly:

```java
List<Collection<String>> createCollections() {
    List<Collection<String>> list = List.of(
            new ArrayDeque<String>(),
            List.of("foo"));

    return list;
}
```

Or supply a type witness to `List.of`:

```java
List<Collection<String>> createCollections() {
    var list = List.<Collection<String>>of(
            new ArrayDeque<String>(),
            List.of("foo"));

    return list;
}
```

Both approaches explicitly state the desired type at the collection creation site without relying on the new LUB inferred from the interface hierarchy.

If the API genuinely intends to return a list of sequenced collections, you can update the return type to `List<SequencedCollection<String>>`. Choose this only when it is an intentional contract change; do not change public API types merely to silence the compiler.

## 5. Distinguishing Source Incompatibility and Binary Incompatibility

Not all conflicts have the same impact:

| Conflict Type | When Recompiling Source | With Pre-Java 21 Compiled Binaries |
|---|---|---|
| Existing method shares name with incompatible return type | May fail to compile | Often still invokes the old method because JVM descriptors include return types; new API calls may dispatch to default methods |
| Insufficient `public` visibility | Compilation error | Verify how legacy binaries and new call sites link; do not treat source compilation as the only evidence |
| Two incompatible `reversed()` defaults | Compilation error when a class inherits both | Can throw `IncompatibleClassChangeError` when a call resolves between unrelated default methods |
| Changed LUB due to interface hierarchy | Compilation error where expected type no longer matches | Already-compiled binaries retain old types and descriptors; check runtime behavior on the new JVM |

In the JVM, a method descriptor includes its return type. Thus, an old method such as `getFirst()Ljava/util/Optional;` has a different descriptor from the new erased API `getFirst()Ljava/lang/Object;`. This explains why some legacy binaries can still invoke the old method even though the source will not recompile.

However, binary compatibility does not imply source compatibility or behavioral compatibility. After upgrading, consumer code compiled with JDK 21 may call the new API through an interface reference and receive the new API's semantics. Check both public contracts and how consumers interact with the class.

## 6. Code Scope to Audit During Upgrade

Prioritize auditing these components:

1. **Custom collection implementations:** classes implementing `List`, `Deque`, `SortedSet`, `NavigableSet`, `SequencedSet`, `SortedMap`, `NavigableMap`, or `SequencedMap`.
2. **Collection subclasses:** classes extending `AbstractList`, `AbstractSequentialList`, `LinkedList`, `LinkedHashSet`, `LinkedHashMap`, or other collection implementations and adding custom methods.
3. **Combined interfaces:** custom interfaces extending multiple collection branches, especially combining `List` and `Deque`.
4. **Utility APIs:** helpers returning collections, overloaded methods, or public APIs using `var` and depending on inferred types.
5. **Binary dependencies:** internal or third-party libraries providing custom collections built with an older JDK.

Code that merely calls `list.add(...)`, `map.get(...)`, or uses standard implementations is rarely affected. Do not modify every collection usage site indiscriminately; focus on classes defining or extending modified APIs and expressions relying on inferred types.

## 7. Practical Migration Process

### Step 1: Establish a baseline

Record the JDK used for building and testing before upgrading. If a JDK 20 environment is still available, run the current build/tests for a baseline. Then rerun on JDK 21 with the exact dependencies and build configuration.

### Step 2: Search for potentially colliding method names

Search custom collection sources for these methods:

```text
addFirst
addLast
getFirst
getLast
removeFirst
removeLast
reversed
putFirst
putLast
firstEntry
lastEntry
pollFirstEntry
pollLastEntry
sequencedKeySet
sequencedValues
sequencedEntrySet
```

When matches are found, inspect which collection branch the class or interface actually implements or extends. Compare names, parameters, return types, generic types, visibility, and static/instance modifiers.

### Step 3: Resolve method naming conflicts

- If the old method has different semantics, rename it to keep the legacy API clear.
- If the old method genuinely matches the new API's semantics, update its return type/visibility and annotate with `@Override`.
- If the public API cannot be changed immediately, consider a major version or a separate adapter; overloading solely by return type is not possible.

### Step 4: Resolve default-method conflicts

- Identify interfaces declaring default methods with identical signatures but incompatible covariant return types.
- Override in the implementing class with a return type that is a subtype of all involved interfaces.
- If multiple classes share the same structure, create an intermediate interface with a shared covariant override.
- Ensure reverse views preserve encounter order and mutation semantics.

### Step 5: Stabilize type inference

- Locate `var` variables initialized with `List.of`, `Set.of`, `Map.of`, or expressions mixing different collection implementations.
- Check for errors in generic assignments, return types, and overload resolution.
- Use explicit local types or explicit type witnesses when the contract requires a specific type.
- Change public APIs to `SequencedCollection` or `SequencedSet` only if the API semantics intentionally require encounter order.

### Step 6: Test both source and binary compatibility

- Recompile all dependent modules on JDK 21, not just the main application module.
- Run unit and integration tests for custom collections.
- If shipping a library, test consumers compiling against the new APIs.
- Run previously built binaries on JDK 21, especially classes implementing multiple collection interfaces.
- Verify `reversed()` returns a proper view and operations on the view obey the contract.

### Step 7: Verify release configuration

If the project releases artifacts for Java 21, use the appropriate compile configuration such as `--release 21` or the build tool's equivalent. If still supporting multiple releases, compile and test against each published release; do not merely swap the JDK installed on a developer machine.

## 8. Migration Pull Request Review Checklist

- [ ] Identified all custom classes implementing or extending modified collection interfaces.
- [ ] Audited new method names and checked return types, visibility, and static/instance status.
- [ ] Old methods with differing semantics have been renamed or moved to separate APIs.
- [ ] Classes combining `List` and `Deque` override `reversed()` with a common return type.
- [ ] Reverse views are tested for encounter order and mutation behavior.
- [ ] `var` expressions affected by LUB changes have explicit types or intentional contract updates.
- [ ] All sources and internal dependencies compile with JDK 21.
- [ ] Legacy binaries and new consumers have been tested if binary compatibility is required.
- [ ] Tests pass on the target Java 21 runtime.
- [ ] Public API documentation is updated if semantics or method names changed.

## 9. Fixes to Avoid

- **Changing return types solely to silence the compiler:** can break consumer semantics and source compatibility.
- **Casting `reversed()` to `List` or `Deque`:** does not satisfy the contract if the object does not actually implement both interfaces.
- **Returning a copy instead of a reverse view without documenting it:** violates expectations regarding write-through updates and linkage with the original collection.
- **Using raw types or unchecked casts to bypass LUB:** hides type warnings and creates runtime risk.
- **Building only the main module:** conflicts may reside in internal collection libraries or separately compiled plugins.
- **Testing only newly compiled sources:** legacy binaries may fail when the JVM resolves conflicting default methods.

## 10. Summary

JDK 21 introduces `SequencedCollection`, `SequencedSet`, and `SequencedMap` into the Collections Framework. This change establishes a unified API for encounter order, but can cause older source code to stop compiling in classes that implement or combine multiple collection interfaces.

The three areas to inspect are custom methods colliding with new API names with incompatible return types/visibility, conflicting `reversed()` defaults between `List` and `Deque`, and LUB changes causing `var` to infer different types. Fix according to actual semantics: rename custom methods when needed, override with a common return type when multiple defaults conflict, and declare generic types explicitly when contracts require them. Finally, test both sources and binaries on JDK 21 to confirm the migration is complete.

## References

- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431) — design of sequenced interfaces and changes in the Collections Framework.
- [Inside Java: Quality Outreach Heads-up — JDK 21 Sequenced Collections Incompatibilities](https://inside.java/2023/05/12/quality-heads-up/) — three source/binary conflict categories: method naming, covariant default methods, and type inference.
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html) — default methods and encounter order contracts.
- [Java SE 21 API — List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html) — `List.reversed()` and first/last methods.
- [Java SE 21 API — Deque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html) — `Deque.reversed()` and covariant return types.
- [Java SE 21 API — LinkedList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedList.html) — `reversed()` implementation resolving `LinkedList` being both a `List` and a `Deque`.
