# Unmodifiability and immutability of elements

Lazily initialized collections in Java 26/27 prevent calling code from adding, removing, or replacing elements, while computing values only when an element is first accessed. However, **unmodifiable collections do not imply deep immutability**. If an inner element is a mutable object, that object's state can still change even though the List, Map, or Set structure prohibits updates.

The key takeaway when using Lazy Collections is separating two layers of guarantees: the collection keeps the count, keys, and element positions stable, whereas the immutability of individual objects depends on the element type and how that object is designed. This lesson focuses on that distinction, how to verify it in Java 27, and the limits to understand before sharing data across components or threads.

## 1. API status by version

Lazy Collections were introduced alongside the Lazy Constants effort. The lazy collection factories are **preview APIs**, not yet stable Java SE APIs.

| Release | Lazy collection API | Status |
|---|---|---|
| Java 26 | `List.ofLazy(int, IntFunction)` | Preview |
| Java 26 | `Map.ofLazy(Set, Function)` | Preview |
| Java 26 | `Set.ofLazy(...)` | Not yet available |
| Java 27 | `List.ofLazy(int, IntFunction)` | Preview, retained |
| Java 27 | `Map.ofLazy(Set, Function)` | Preview, retained |
| Java 27 | `Set.ofLazy(Set, Predicate)` | Preview, added |

Java 27 continues Lazy Constants in its third preview under **JEP 531**. In this release, `Set.ofLazy` extends the lazy collection model to Set. Accordingly, examples in this lesson using all three factories must be compiled and run with JDK 27.

Do not run code calling `Set.ofLazy` with JDK 26. Also note the error-handling change: Java 26 forwards exceptions from the computing function to the caller without recording a value; Java 27 places a failed element or membership status into a permanent error state. This difference is explained in section 8.

## 2. Distinguishing unmodifiable, immutable, and unmodifiable views

Three concepts are often confused:

| Concept | Meaning | Examples |
|---|---|---|
| Modifiable | Structure can be changed via mutating methods | `ArrayList`, `HashMap`, `HashSet` |
| Unmodifiable | Mutating methods are blocked; such operations throw `UnsupportedOperationException` | `List.of`, `List.copyOf`, lazy collections |
| Immutable | Observable state cannot change after creation | An unmodifiable collection containing exclusively immutable elements, or a properly designed immutable structure |

An unmodifiable collection is not necessarily immutable. For instance, a List forbids calling `set`, yet if an element is an object with a `rename` method, callers can still rename that object. When reading the List again, the element's contents have changed.

Also distinguish an **unmodifiable view** from an unmodifiable collection created by a factory. `Collections.unmodifiableList(backingList)` is a view over the original list. If other code still holds `backingList` and modifies it, changes appear through the view. By contrast, `List.copyOf(source)` creates an unmodifiable collection independent of future structural changes to the source; however, it is still a shallow copy and does not deep-copy individual element objects.

The lazy factories `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` return unmodifiable collections. They manage on-demand computation of values or membership status. They do not automatically turn returned objects into immutable ones.

## 3. Three lazy collection forms in Java 27

| Factory | How elements are defined | Computation timing |
|---|---|---|
| `List.ofLazy(size, function)` | Size and element positions defined up front | When an index is first accessed via `get(index)` |
| `Map.ofLazy(keys, function)` | Key set defined up front | When a value is first accessed via `get(key)` or a value-needing view |
| `Set.ofLazy(candidates, predicate)` | Candidate set defined up front; predicate decides whether a candidate belongs to the Set | When membership must be checked, e.g., `contains(candidate)` |

All three factories create unmodifiable structures. The computing function is guaranteed to execute successfully at most once per position, key, or candidate respectively in a multi-threaded environment. If multiple threads concurrently access an element currently being computed, competing threads wait until that element's computation finishes or fails.

### Lazy List

`List.ofLazy` creates a fixed-size List. The value at each index is computed individually on access. The element at index 0 may already be initialized while other indexes remain uncomputed.

    List<String> names = List.ofLazy(
            4,
            index -> "user-" + index
    );

    System.out.println(names.size()); // 4
    System.out.println(names.get(2)); // Computes element at index 2
    System.out.println(names.get(2)); // Reuses computed result

Structural modification operations such as `add`, `remove`, `clear`, or replacing elements with `set` are unsupported. `subList()` and `reversed()` continue to be views whose elements are lazily computed.

### Lazy Map

`Map.ofLazy` accepts a known key set and a Function computing values by key. The key set does not change after creating the Map; each value is computed on first access to that key.

    Set<String> currencies = Set.of("USD", "EUR", "JPY");

    Map<String, String> currencyNames = Map.ofLazy(
            currencies,
            code -> switch (code) {
                case "USD" -> "US Dollar";
                case "EUR" -> "Euro";
                case "JPY" -> "Japanese Yen";
                default -> throw new IllegalArgumentException(code);
            }
    );

    System.out.println(currencyNames.get("EUR"));

The Map forbids adding, removing, or updating mappings; keys and values cannot be `null`. The `values()` and `entrySet()` views also retrieve values lazily. Iterating the entire Map or calling methods such as `equals`, `hashCode`, or `toString` can initialize many or all values.

The input key set must use `equals()` as its equivalence relation, or its comparator must be consistent with `equals()`; otherwise, behavior is undefined. If the original key set is modified after creating the Map, the created Map does not reflect that change.

### Lazy Set

`Set.ofLazy` was added in Java 27. Instead of creating a value for each element, the factory accepts a candidate set and a Predicate determining which candidates are actual members.

    enum Feature {
        AUDIT, EXPORT, BETA
    }

    static boolean isEnabled(Feature feature) {
        return switch (feature) {
            case AUDIT, EXPORT -> true;
            case BETA -> false;
        };
    }

    static final Set<Feature> ENABLED_FEATURES =
            Set.ofLazy(
                    EnumSet.allOf(Feature.class),
                    LazyFeatureDemo::isEnabled
            );

    // Predicate is invoked only when membership needs to be determined.
    boolean auditEnabled = ENABLED_FEATURES.contains(Feature.AUDIT);

Each candidate's membership result is computed lazily and stored, whether the candidate belongs to the Set or not. The resulting Set forbids adding or removing elements. Modifying the input candidate set after creating the Set does not alter the resulting Set.

The candidate set must also have consistent equivalence rules: use `equals()` or a comparator consistent with `equals()`. Do not use objects as candidates if fields participating in `equals`/`hashCode` can mutate while they are members of the Set.

## 4. Unmodifiable does not lock internal element state

The following example shows a Lazy List that forbids replacing elements, yet the element objects themselves can still change:

    import java.util.List;

    public class MutableElementDemo {

        static final class Profile {
            private String displayName;

            Profile(String displayName) {
                this.displayName = displayName;
            }

            void rename(String newName) {
                this.displayName = newName;
            }

            String displayName() {
                return displayName;
            }
        }

        public static void main(String[] args) {
            List<Profile> profiles = List.ofLazy(
                    2,
                    index -> new Profile("user-" + index)
            );

            Profile first = profiles.get(0);
            first.rename("administrator");

            System.out.println(profiles.get(0).displayName());

            try {
                profiles.set(0, new Profile("replacement"));
            } catch (UnsupportedOperationException expected) {
                System.out.println("Cannot replace element in List");
            }
        }
    }

Compile and run on JDK 27:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/MutableElementDemo.java
    java --enable-preview -cp out MutableElementDemo

Output:

    administrator
    Cannot replace element in List

Calling `rename` mutates the `Profile` object held by the List. It does not change the slot or the reference stored in the List. Conversely, `set` attempts to replace the reference at slot 0 and is rejected.

The same applies to Map and Set. Map does not allow `put` or `replace` on a value, yet the value object may expose state-mutating methods. Set does not allow `add` or `remove`, yet stored objects may still be mutable. Consequently, you cannot conclude that data is safe to share merely because a factory returns an unmodifiable collection.

## 5. Making elements immutable

To make an unmodifiable collection effectively immutable, design elements so their observable state cannot change after creation.

Suitable options:

- Use immutable value types such as `String`, primitive wrappers, enums, or records containing only immutable components.
- Use `private final` fields, providing no setters or state-mutating methods.
- For nested collections, create unmodifiable copies in the constructor or factory.
- Do not expose internal arrays, collections, or mutable objects via accessors.
- For Map keys or Set candidates, keep `equals()`, `hashCode()`, and comparison rules stable throughout their usage lifetime.

Example using a record and copying the role list:

    import java.util.List;

    record UserProfile(String name, List<String> roles) {
        UserProfile {
            roles = List.copyOf(roles);
        }
    }

    static final List<UserProfile> USERS = List.ofLazy(
            2,
            index -> index == 0
                    ? new UserProfile("An", List.of("ADMIN", "AUDIT"))
                    : new UserProfile("Binh", List.of("READER"))
    );

The record creates final components. The constructor assigns an unmodifiable List to `roles`, and the String elements are also immutable. In this example, both the structure and observable data of each UserProfile cannot change after initialization.

Remember that `List.copyOf` only copies the collection structure; it does not deep-copy objects inside. If the input list contains mutable objects, those objects can still be modified through another reference. When deep immutability is needed, convert each element to an immutable form or make defensive copies tailored to the data model.

## 6. Protecting Map keys and Set candidates

Map and Set rely on `equals()` and `hashCode()` to identify keys or elements. If an object mutates a field participating in these two methods after being used as a Map key or Set element, lookups may no longer behave as expected.

Unsafe example:

    final class MutableKey {
        private String code;

        MutableKey(String code) {
            this.code = code;
        }

        void changeCode(String code) {
            this.code = code;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof MutableKey key
                    && code.equals(key.code);
        }

        @Override
        public int hashCode() {
            return code.hashCode();
        }
    }

If `MutableKey` is used as a key for `Map.ofLazy` and `changeCode` is later called, `hashCode` may differ from its value when the Map was created. Similarly, mutating comparison fields of a Set candidate can break membership and lookup assumptions.

Prefer enums, Strings, or records with immutable components as keys/candidates:

    record RegionCode(String value) {
    }

    Set<RegionCode> candidates = Set.of(
            new RegionCode("APAC"),
            new RegionCode("EMEA")
    );

    Map<RegionCode, String> regionNames = Map.ofLazy(
            candidates,
            key -> key.value().equals("APAC")
                    ? "Asia Pacific"
                    : "Europe, Middle East and Africa"
    );

A record does not guarantee deep immutability if a component is a mutable object. In this example, the component is a String, so `RegionCode` has a stable value.

## 7. When can an unmodifiable collection change its observable contents?

An unmodifiable collection can change its observable contents in several cases:

1. **Mutable elements:** a returned object can have its fields or internal data mutated.
2. **Unmodifiable view:** the underlying collection can still be modified through another reference; the view reflects those changes.
3. **Lazy computation:** before access, an element or membership status has not yet been computed. The first read causes the computed value to appear. This is completing the value defined by the computing function, not mutating the collection structure.
4. **Computing function based on external data:** the value is computed from external state at first access. Once computed, the result is stored; later changes to external configuration do not automatically recompute existing elements.

With a Lazy List, `size()` is fixed at creation even though values are not yet computed. With a Lazy Map, the key set is fixed at creation even though values are absent. With a Lazy Set, the candidate set is fixed, while whether a candidate belongs to the Set is determined on demand.

Do not use lazy collections if data must automatically update as configuration or data sources change continuously. When refresh, eviction, or updates are required, use a mutable structure with synchronization and an explicit lifecycle policy.

## 8. Error handling and differences between JDK 26 and JDK 27

In JDK 27, if the computing function of a List or Map throws an unchecked exception, the corresponding element transitions to an error state. The first access throws `NoSuchElementException` with the original exception as its cause. Subsequent accesses also throw `NoSuchElementException`, without re-invoking the computing function and without the original cause on the new exception.

If a List computing function or Map computing function returns `null`, access throws `NoSuchElementException` with `NullPointerException` as its cause. Lazy List does not hold null; Lazy Map does not hold null values. To represent a potentially absent result, use `Optional` as the element or value type.

For Set, if the Predicate throws an unchecked exception while determining membership of a candidate, that membership status transitions to an error state. The first `contains` throws `NoSuchElementException` with a cause; subsequent calls for the same candidate continue to throw `NoSuchElementException` without re-invoking the Predicate. Set membership is boolean, so there is no case where the Predicate returns null.

| Scenario | JDK 26 | JDK 27 |
|---|---|---|
| List/Map computing function throws exception | Propagates exception to caller; no value recorded, later access can retry | Element transitions to error state; first call throws NoSuchElementException with cause, later calls do not recompute |
| List/Map computing function returns null | Throws NullPointerException | Throws NoSuchElementException with NullPointerException as cause |
| Set.ofLazy | Factory does not exist yet | Available; Predicate failure puts membership in error state |
| Lazy collections still preview | Yes | Yes |

Recursion in the computing function for the same index or key causes an error. In JDK 27, recursion errors are surfaced via `NoSuchElementException` with `IllegalStateException` as the cause. For Set, the same rule applies when the Predicate recursively checks the exact candidate currently being computed.

Do not assume lazy collections auto-retry on transient failures in JDK 27. If an operation can fail transiently and needs retries, place the retry policy in the application layer or use an appropriate updatable mechanism instead of expecting the lazy factory to re-run.

## 9. Operations that can trigger unexpected computation

Lazy collection does not mean every operation reads only metadata without computing elements. Several operations need the actual contents and can therefore trigger the computing function:

- `List.get(index)` computes the element at that index.
- `Map.get(key)` computes the value corresponding to a valid key.
- `Set.contains(candidate)` computes the membership status of the candidate.
- Iterating through the whole List, Map, or Set can cause many or all elements to be computed.
- `equals()`, `hashCode()`, and `toString()` can trigger initialization of one or more elements.

Therefore, avoid directly logging a large lazy collection if you do not want unexpected element initialization. In particular, calling `toString()` for debugging can trigger computations that were not yet needed on the business path.

Lazy List, Lazy Map, and Lazy Set are not Serializable under the current API contract. The computing function is held via a strong reference while uncomputed elements remain; the function's closure can retain other objects. Avoid capturing bulky objects or short-lived resources unnecessarily.

## 10. Thread safety does not mean immutable elements

A lazy collection guarantees computing each element or membership status at most once in a multi-threaded environment. If two threads concurrently access an index, key, or candidate currently being computed, one thread runs the computing function and the competing thread waits for the result.

This guarantee protects lazy initialization. It does not automatically synchronize subsequent state mutations of an object after it has been returned. For example, if a lazy List holds an `ArrayList` and multiple threads mutate that ArrayList, the application must still synchronize separately or switch to an appropriate concurrent collection.

A safer model is for the computing function to build a complete object using final fields, records, unmodifiable nested collections, and no state mutations after return. When data needs updates, separate the mutable data from the lazy structure and apply appropriate concurrency mechanisms.

## 11. Compiling and running preview with JDK 27

The `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` factories are preview APIs. Use JDK 27 for both compiler and runtime, and enable preview in both steps.

Check versions:

    java --version
    javac --version

Compile:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/LazyCollectionDemo.java

Run:

    java --enable-preview -cp out LazyCollectionDemo

The APIs are in the `java.base` module, so `--add-modules` is not required. If using Gradle or an IDE, configure JDK 27 for the compiler toolchain, test JVM, and application runner; pass `--enable-preview` to both the compiler and any JVM executing preview code.

JDK 26 only has List.ofLazy and Map.ofLazy in preview; do not compile Set.ofLazy examples with JDK 26. When switching releases, recompile and re-verify error-handling semantics rather than reusing preview class files from a previous release.

## 12. Choosing collection creation methods by data requirements

| Need | Choice |
|---|---|
| Small collection, values known and immutable | `List.of`, `Set.of`, `Map.of` |
| Create an unmodifiable snapshot from an existing collection | `List.copyOf`, `Set.copyOf`, `Map.copyOf` |
| Expose a read-only view of an internal collection | `Collections.unmodifiableList/Set/Map`, while controlling backing collection references |
| Fixed-size list, elements computed on demand | `List.ofLazy` |
| Fixed key set, values computed on demand | `Map.ofLazy` |
| Fixed candidate set, membership computed on demand | `Set.ofLazy` |
| Data requiring frequent additions/removals/updates | Modifiable collection or appropriate concurrent structure |

Do not use Lazy Collections solely to get an unmodifiable collection. When all elements are already known and ready, `List.of`, `Map.of`, `Set.of`, or `copyOf` are simpler and do not require enabling preview. Choose a lazy factory when element creation cost is high, only a subset of elements is used, or per-element on-demand initialization is needed.

## 13. Immutability design checklist

1. Decide whether the collection only needs to be unmodifiable or needs to be effectively immutable.
2. Check whether every element, value, and key is mutable.
3. For Map/Set, ensure `equals()`, `hashCode()`, and comparators do not change over time.
4. Use records, enums, Strings, or immutable types for elements whenever possible.
5. For nested collections, make defensive copies and inspect inner elements as well.
6. Do not let a mutable object escape the computing function before initialization completes.
7. Do not assume List.ofLazy, Map.ofLazy, and Set.ofLazy deep-copy or freeze returned objects.
8. Audit operations that can trigger computation such as iteration, `toString()`, `equals()`, and `hashCode()`.
9. Define failure handling: JDK 27 transitions failed elements into an error state and does not auto-retry.
10. Enable preview in both compiler and runtime on the same JDK 27; verify the release before upgrading.

## Official documentation

- [Java SE 27 API — Collection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html): distinguishing unmodifiable, immutable, and unmodifiable views.
- [Java SE 27 API — List.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): lazy list contract, unmodifiability, compute-once, error state, views, and operations that can trigger initialization.
- [Java SE 27 API — Map.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): fixed key set, lazy values, key rules, and error state.
- [Java SE 27 API — Set.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): lazy membership over a candidate set and Predicate.
- [Oracle — Lazy Constants, Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): Lazy List, Lazy Map, Lazy Set examples, thread safety, and constant folding.
- [Java SE 26 API — List.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): reference for Lazy List failure behavior in the Java 26 preview.
- [Java SE 26 API — Map.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): reference for Lazy Map and exception propagation in the Java 26 preview.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Lazy Constants as Third Preview under JEP 531.

As of November 27, 2026, Lazy Collections in JDK 27 remain preview APIs. Unmodifiable structure is guaranteed by the factories, while element immutability must be designed and verified separately. Use only for controlled experimentation until the APIs become final and the project re-confirms compatibility.
