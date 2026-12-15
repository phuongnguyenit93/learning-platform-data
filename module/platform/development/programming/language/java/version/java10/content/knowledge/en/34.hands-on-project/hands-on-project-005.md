# Canonicalizing a Value Set Using `Set.copyOf` in Java

## 1. Hands-on Problem: From Heterogeneous Data to a Canonical Value Set

Suppose a system receives a list of tags from a form input, configuration file, API, or multiple sources:

~~~text
" Java "
"JAVA"
" api "
"API"
" Streams "
"streams"
~~~

With a business policy that treats tags as case-insensitive and trimmed of leading/trailing whitespace, the six input strings correspond to only **three meaningful values**:

~~~text
api
java
streams
~~~

The goal of this hands-on project is to build a pipeline that:

1. **Validates inputs**: rejects a null collection, null elements, or whitespace-only tags if policy forbids them.
2. **Canonicalizes values**: converts equivalent meanings into a single uniform representation—such as stripping surrounding whitespace, lowercasing, and applying Unicode NFC normalization where appropriate.
3. **Eliminates duplicates by equality**: tags sharing the same canonical form appear only once.
4. **Freezes the result set structure**: prevents callers from adding or removing elements.
5. **Returns a result independent of iteration order**: when deterministic output/logging/JSON is needed, sorts separately.
6. **Verifies semantics**: source mutations after creation do not change the result set; nulls and set mutations are rejected per contract.

Primary API:

~~~java
Set<String> result = Set.copyOf(normalizedValues);
~~~

`Set.copyOf(Collection<? extends E>)` was introduced in **Java 10** and continues to be supported in **Java 17/21/25** and modern JDKs. It creates an **unmodifiable `Set`** from an existing `Collection`.

**Key takeaway:** `Set.copyOf` **does not automatically trim, lowercase, or normalize Unicode**. It simply builds a set using the `equals` contract of the supplied elements. If business rules state that `"Java"`, `"JAVA"`, and `" Java "` are the same tag, the code must **canonicalize first**, and only then call `Set.copyOf`.

## 2. Official Contract of `Set.copyOf`

### 2.1. Method Declaration

Per the Oracle Java SE 17/25 Javadoc for `java.util.Set`:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

Explanation:

- `E` is the element type of the resulting set.
- `Collection<? extends E>` allows passing a `List<E>`, `Set<E>`, or collection whose elements belong to an appropriate subtype.
- The result is a `Set<E>` that **cannot be modified via mutator methods**.
- Neither `coll` nor any element of `coll` **may be null**.
- If the collection contains duplicate elements per `equals`, the resulting set retains only **one representative element** per duplicate group; it does not throw solely because of duplicates.
- If the source collection is modified afterward, **the resulting set does not reflect structural changes to the source**.
- Iteration order of elements in the set is **not guaranteed**.
- If the source is already an unmodifiable set, the implementation may **reuse that instance** instead of allocating a new one.

Brief example:

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("red", "blue", "red"));
var snapshot = java.util.Set.copyOf(source);

System.out.println(snapshot.size());          // 2
System.out.println(snapshot.contains("red")); // true
~~~

Do not print `snapshot` directly and assert against a string like `"[red, blue]"`, because iteration order is not part of the contract.

### 2.2. Invariants Worth Testing

For any `Set<String> result` properly constructed from a valid collection:

~~~text
result != null
result.size() >= 0
result does not contain two elements equal under equals
result contains no nulls
result forbids add/remove/clear
subsequent structural edits to source do not change membership of result
~~~

However, there is **no** invariant that:

~~~text
result.iterator() has the same order as source
result is always a distinct new object instance
result has deeply immutable elements
result automatically normalizes letter case or Unicode
result retains the first element among duplicates
~~~

Assuming those non-existent guarantees will cause bugs in code and tests unless corrected.

### 2.3. Nulls: Rejected Directly, Never Silently Skipped

~~~java
var values = java.util.Arrays.asList("a", null, "b");
var result = java.util.Set.copyOf(values);
~~~

`Set.copyOf(values)` throws `NullPointerException` because the collection contains `null`.

Similarly:

~~~java
java.util.Collection<String> values = null;
java.util.Set.copyOf(values); // NullPointerException
~~~

Do not write `List.of("a", null)` to demonstrate `Set.copyOf`'s own null rejection: `List.of` itself rejects `null` before `Set.copyOf` is ever called. To test `copyOf` directly with a collection containing `null`, use a null-permitting collection like `Arrays.asList` or `ArrayList`.

If application policy wants to **skip nulls**, make that explicit with an intentional filtering step prior to `copyOf`. Never assume the API filters silently.

### 2.4. Duplicates: Collapsed, Not Throwing `IllegalArgumentException`

~~~java
Set<String> values = Set.copyOf(
        List.of("a", "a", "b"));
System.out.println(values.size()); // 2
~~~

With `Set.copyOf`, duplicates in the input are **valid** and collapsed.

Contrast:

~~~java
Set.of("a", "a"); // IllegalArgumentException
~~~

`Set.of` (Java 9) is designed for a directly passed list of elements and **rejects duplicates** at creation; `Set.copyOf` (Java 10) accepts a `Collection` and **collapses duplicates**. Do not conflate the two contracts just because both return an unmodifiable set.

### 2.5. When Two Objects Are Equal Without Same Identity

Per the `Set.copyOf` contract, when a collection has multiple objects with `a.equals(b) == true` but `a != b`, **any representative object** in the group may be retained.

Example:

~~~java
record Tag(String key, String display) {
    @Override
    public boolean equals(Object other) {
        return other instanceof Tag tag
                && key.equals(tag.key);
    }

    @Override
    public int hashCode() {
        return key.hashCode();
    }
}
~~~

Two instances `new Tag("java", "Java")` and `new Tag("java", "JAVA")` are equal by `key`, while `display` differs. If you pass both to `Set.copyOf` and later read `display` from the retained element, **do not expect to deterministically get `"Java"` or `"JAVA"`**.

This snippet only illustrates behavior; when overriding `equals`/`hashCode` on a record, ensure consistency between the two methods and do not rely on which instance the JVM retains.

If the business domain requires picking a representative by an explicit rule (such as first-seen display name, canonical name, or newest version), **choose the representative with your own algorithm before calling `Set.copyOf`**. The set does not infer business priority policies.

## 3. Value Canonicalization Differs from Deduplication

### 3.1. Why Direct `Set.copyOf` Is Insufficient

~~~java
Set<String> raw = Set.copyOf(
        List.of(" Java ", "JAVA", "java"));
~~~

The three strings in this example are **not equal under `String.equals`**:

- `" Java "` has whitespace.
- `"JAVA"` is uppercase.
- `"java"` is lowercase.

Hence `raw.size()` will be 3, not 1.

**`Set` does not know the business definition of "same."** It only applies the element type's `equals` rule.

### 3.2. Canonicalization Policy Used in This Lesson

A sensible pipeline for **case-insensitive search/filter tags**:

~~~text
raw value
  |
  +-- require non-null
  |
  +-- strip() leading/trailing whitespace
  |
  +-- toLowerCase(Locale.ROOT)
  |
  +-- Normalizer.normalize(..., NFC)
  |
  +-- reject empty/blank strings
  |
  v
canonical string
  |
  +-- collect canonical strings
  |
  v
Set.copyOf(...)
~~~

Each step must align with business rules:

- `String.strip()` (Java 11) uses Unicode whitespace per `Character.isWhitespace`, differing from `String.trim()` on certain code points. The Java 17+ runnable example uses `strip()` to highlight modern text processing.
- `toLowerCase(Locale.ROOT)` avoids dependence on the machine's **default locale**. Not every identifier should be lowercased; emails, usernames, access keys, or case-sensitive codes have different policies.
- `Normalizer.Form.NFC` converts **canonically equivalent** Unicode representations into canonical composed form. It **does not strip Vietnamese diacritics**, does not by itself protect against homoglyph spoofing, and is not a universal linguistic equivalence rule across all products.
- Checking `isBlank()` after normalization rejects contentless tags when business policy requires it.
- `Set.copyOf` is called **after** these steps to collapse equal canonical values.

**Do not blindly apply `NFKC`, strip all diacritics, remove punctuation, or lowercase security identifiers** without an explicit requirement: such transformations can merge two genuinely distinct values into one.

### 3.3. Distinguishing Normalization and Validation

Normalization converts an acceptable value into a canonical form. Validation decides whether a value is allowed.

Examples:

~~~text
" API "       -> "api"     (normalized)
"Java"        -> "java"    (normalized)
"java"        -> "java"    (duplicates previous value)
"   "         -> error     (policy rejects blank)
null          -> error     (not a valid tag)
"admin;DROP"  -> check per policy
~~~

`Set.copyOf` **does not perform security validation** on inputs. It does not strip injection payloads, enforce string lengths or element-count limits, check allowlists, or replace authorization.

If tags are emitted into SQL, HTML, command lines, or URLs, apply **context-appropriate parameterized queries, escaping, or encoding** at the output boundary, separate from canonicalization and deduplication.

### 3.4. Unicode: Two Visually Identical Strings with Different Code Units

~~~java
String composed = "Caf\u00e9";
String decomposed = "Cafe\u0301";

System.out.println(composed.equals(decomposed)); // false
~~~

The character `é` can be a single precomposed code point or `e` followed by a combining acute accent. `String.equals` compares internal code units, so the two representations **are not always equal before NFC**.

If policy treats them as the same tag, apply `Normalizer.normalize(text, Normalizer.Form.NFC)` before building the set:

~~~java
String a = java.text.Normalizer.normalize(
        composed, java.text.Normalizer.Form.NFC);
String b = java.text.Normalizer.normalize(
        decomposed, java.text.Normalizer.Form.NFC);
System.out.println(a.equals(b)); // true
~~~

This shows why a canonicalization pipeline can involve more than just `strip` and `toLowerCase`.

## 4. An Unmodifiable Set Differs from a Deeply Immutable Set

### 4.1. Unmodifiable Collection

~~~java
Set<String> tags = Set.copyOf(
        List.of("api", "java"));

tags.add("streams"); // UnsupportedOperationException
~~~

All structural mutators such as `add`, `remove`, and `clear` are unsupported on the result of `Set.copyOf`. It is an **unmodifiable set**.

That does not mean all **contained objects** are immutable. If an element is a mutable object, code holding a reference to that element can still mutate its internal contents.

### 4.2. `Set.copyOf` Performs Only a Shallow Copy

Suppose:

~~~java
final class Box {
    int value;
    Box(int value) {
        this.value = value;
    }
}
~~~

And:

~~~java
Box box = new Box(1);
Set<Box> frozen = Set.copyOf(List.of(box));

box.value = 2;
System.out.println(
        frozen.iterator().next().value); // 2
~~~

Elements cannot be added to or removed from the set, yet the `box` instance inside remains the same object with a mutable field.

In this example, `Box` uses default identity-based equality; changing `value` does not alter `equals`/`hashCode`. **If a mutable element has fields used in `equals`/`hashCode` and you mutate those fields while it sits in a `Set`, set behavior can become undefined**, including `contains` lookups. Never use mutable hash keys as elements in long-lived sets.

### 4.3. When Elements Are `String`

`String` is immutable, so a `Set<String>` of canonical strings is a straightforward choice: the set structure cannot change, and no element's contents can be mutated in place.

However, if elements are records containing a mutable `List<String>`, merely using a record is **not enough** for deep immutability:

~~~java
record Group(String name, List<String> members) {
}
~~~

Records do not copy `members` automatically. For a safe snapshot:

~~~java
record Group(String name, List<String> members) {
    Group {
        java.util.Objects.requireNonNull(name);
        members = List.copyOf(members);
    }
}
~~~

Here `List.copyOf` protects the member list structure; since `String` elements are also immutable, the protection depth fits the example. If members themselves contain mutable objects, protect or clone deeper according to the data model.

### 4.4. Source Mutated After Creating the Set

~~~java
var source = new ArrayList<>(
        List.of("java", "api"));
var frozen = Set.copyOf(source);

source.add("streams");
System.out.println(
        frozen.contains("streams")); // false
~~~

This is a **structural snapshot**: mutating `source` after copying does not alter `frozen`'s membership. Do not confuse it with an **unmodifiable view** backed by the old collection.

### 4.5. Cases Where `Set.copyOf` May Reuse an Object

If passed an already-unmodifiable `Set`:

~~~java
Set<String> first = Set.of("api", "java");
Set<String> second = Set.copyOf(first);
~~~

The implementation may skip allocating another instance. **Do not assert `first == second` or `first != second`**: neither is part of the contract.

Unmodifiable sets created by factory methods are **value-based**; do not use result identity as a logic key, and do not use the instance as a `synchronized` lock monitor. Rely on `equals` and the actual contents of the set.

## 5. No Iteration Order: Stable Meaning, Unstable Printing

### 5.1. Do Not Compare `Set.toString()` Against a Fixed String

~~~java
Set<String> tags = Set.copyOf(
        List.of("z", "a", "m"));

System.out.println(tags); // Order is not guaranteed
~~~

Different JDK versions or runs may print `[a, m, z]`, `[z, m, a]`, or another order. For modern factory sets, Oracle's documentation notes that iteration order can change or be randomized to expose order-dependent code.

**A set of values has no logical order.** Any output order must be established explicitly by your code in a separate step.

### 5.2. Wanting Fixed Alphabetical Order

~~~java
Set<String> tags = Set.copyOf(
        List.of("z", "a", "m"));

System.out.println(new TreeSet<>(tags));
// [a, m, z]
~~~

`TreeSet` iterates according to `String`'s natural ordering, giving deterministic character-based display output. The output above holds for the ASCII characters in the example.

Or return a sorted list:

~~~java
List<String> ordered = tags.stream()
        .sorted()
        .toList();
~~~

`Stream.toList()` appeared in Java 16 and returns an unmodifiable list; this lesson's runnable demo targets Java 17+, so it works there. If targeting Java 10, sort an `ArrayList` after copying instead; **do not confuse features added after Java 10 with the `Set.copyOf` API introduced in Java 10**.

### 5.3. Wanting to Preserve First-Appearance Order

If the data contract is "preserve the order in which valid tags first appeared," `Set.copyOf` **is not the tool that guarantees that order**. You can use:

~~~java
LinkedHashSet<String> ordered = new LinkedHashSet<>();
for (String raw : inputs) {
    ordered.add(normalizeToken(raw));
}

Set<String> view = Collections.unmodifiableSet(
        new LinkedHashSet<>(ordered));
~~~

`LinkedHashSet` preserves insertion order. `Collections.unmodifiableSet` wraps a private copy so, without leaking a reference to that copy, callers cannot mutate its structure through the view.

Do not write `Set.copyOf(ordered)` expecting insertion order to be preserved: `Set.copyOf` makes no such guarantee.

**When a JSON array needs deterministic order:** convert to a sorted `List` or preserve insertion order as required; do not rely on an unordered `Set` as a canonical output format.

## 6. Comparing Common Modern `Set` APIs

| API | Input source | On duplicate | Mutable structure? | Order |
| --- | --- | --- | --- | --- |
| `Set.of("a", "b")` | Directly supplied elements | Throws `IllegalArgumentException` if equal | No | Not guaranteed |
| `Set.copyOf(collection)` | Existing `Collection` | Collapses, keeps arbitrary representative | No | Not guaranteed |
| `new HashSet<>(collection)` | Existing `Collection` | Collapses | Yes | Not guaranteed |
| `new LinkedHashSet<>(collection)` | Existing `Collection` | Collapses | Yes | Insertion order |
| `new TreeSet<>(collection)` | Existing `Collection` | Collapses per comparator/natural order | Yes | Per comparator |
| `Collections.unmodifiableSet(existing)` | Existing `Set` | Determined by backing `Set` | Not via view | Per backing `Set` |
| `Collectors.toUnmodifiableSet()` | `Stream` | Collapses, keeps arbitrary representative | No | Not guaranteed |
| `List.copyOf(collection)` | Existing `Collection` | **Does not collapse** | No | Per source positions |

### 6.1. `Set.of` Is for Known Constants

~~~java
Set<String> valid = Set.of("draft", "active", "closed");
~~~

Appropriate when hardcoding a duplicate-free, null-free constant set. Useful when a duplicate is a programming mistake that should fail immediately.

### 6.2. `Set.copyOf` Is for Freezing Processed Data

~~~java
var normalized = new ArrayList<String>();
// A validation/normalization pipeline populates the data.
Set<String> result = Set.copyOf(normalized);
~~~

Appropriate when the input is a list that may contain duplicates and you want a **structurally unmodifiable result set**.

### 6.3. `Collections.unmodifiableSet` May Be Just a View

~~~java
var mutable = new HashSet<String>();
mutable.add("java");

Set<String> view =
        Collections.unmodifiableSet(mutable);

mutable.add("api");
System.out.println(view.contains("api")); // true
~~~

The view rejects `view.add`, yet still reflects edits made to `mutable`. This is the key difference from the structural snapshot `Set.copyOf` creates from a mutable collection.

If you need insertion order plus a defensive copy, create a **new** `LinkedHashSet` and wrap it in an unmodifiable view without exposing the backing reference.

### 6.4. `Set.copyOf` Needs No Stream Collector

If you already have a final collection:

~~~java
Set<String> immutable =
        Set.copyOf(normalizedValues);
~~~

you do not need `stream().collect(Collectors.toSet())` before copying just to use the Stream API. Conversely, if the entire workflow is already a stream pipeline, you can terminate with `Collectors.toUnmodifiableSet()` (Java 10), with the same null/equality rules and unguaranteed order.

### 6.5. `TreeSet` Does Not Replace `Set.copyOf` Equality

`TreeSet` uses a comparator or natural ordering to decide whether two elements occupy the same logical slot. If the comparator is **inconsistent with `equals`**, the way it collapses elements can differ from `Set.copyOf`.

Therefore, do not collapse items with a `TreeSet<>(caseInsensitiveComparator)` and expect `Set.copyOf` to restore values dropped by the comparator. Explicitly choose a **canonicalization policy** or a comparator/equality pair aligned with the business contract beforehand.

## 7. Complete Java 17+ Program: Canonicalization, Snapshot, and Verification Pipeline

This is a standalone runnable example suited to the hands-on project. The program demonstrates:

- Normalization via `strip`, `toLowerCase(Locale.ROOT)`, and Unicode NFC.
- `Set.copyOf` collapsing duplicates per `String.equals`.
- Source `ArrayList` modifications after copying not affecting membership.
- The set rejecting element additions.
- A collection containing `null` being rejected.
- Blank/empty tags being rejected by validation.
- `Set.of` differing from `Set.copyOf` on duplicates.
- Display order created with `TreeSet`, without relying on iteration order.
- Unmodifiable set not equating to deep immutability when holding mutable objects.

Save **`CanonicalTagsDemo.java`** as UTF-8:

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class CanonicalTagsDemo {

    private CanonicalTagsDemo() {
    }

    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    static String normalizeToken(String raw) {
        Objects.requireNonNull(raw, "tag");

        String result = raw.strip()
                .toLowerCase(Locale.ROOT);
        result = Normalizer.normalize(
                result, Normalizer.Form.NFC);

        if (result.isBlank()) {
            throw new IllegalArgumentException("blank tag");
        }
        return result;
    }

    static Set<String> normalizeTags(
            Collection<String> rawTags) {

        Objects.requireNonNull(rawTags, "rawTags");

        List<String> normalized = new ArrayList<>();
        for (String raw : rawTags) {
            normalized.add(normalizeToken(raw));
        }
        return Set.copyOf(normalized);
    }

    static String stableOutput(Set<String> tags) {
        return new TreeSet<>(tags).toString();
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>(
                List.of(
                        " Java ",
                        "JAVA",
                        " API ",
                        "api",
                        " Streams ",
                        "streams"));

        Set<String> tags = normalizeTags(input);

        System.out.println(
                "canonical=" + stableOutput(tags));
        System.out.println("count=" + tags.size());
        System.out.println(
                "containsJava="
                + tags.contains(normalizeToken("  JAVA  ")));
        System.out.println(
                "equalsSet="
                + tags.equals(Set.of("api", "java", "streams")));

        input.add("added-later");
        System.out.println("sourceSize=" + input.size());
        System.out.println(
                "snapshotUnaffected="
                + !tags.contains("added-later"));

        boolean mutationRejected = false;
        try {
            tags.add("extra");
        } catch (UnsupportedOperationException ex) {
            mutationRejected = true;
        }
        System.out.println(
                "mutationRejected=" + mutationRejected);

        Set<String> duplicateCopy = Set.copyOf(
                List.of("a", "a", "b"));
        System.out.println(
                "copyOfDuplicatesCollapsed="
                + (duplicateCopy.size() == 2));

        boolean ofDuplicateRejected = false;
        try {
            Set.of("a", "a");
        } catch (IllegalArgumentException ex) {
            ofDuplicateRejected = true;
        }
        System.out.println(
                "setOfDuplicateRejected="
                + ofDuplicateRejected);

        boolean nullRejected = false;
        try {
            Set.copyOf(Arrays.asList("a", null));
        } catch (NullPointerException ex) {
            nullRejected = true;
        }
        System.out.println("nullRejected=" + nullRejected);

        boolean blankRejected = false;
        try {
            normalizeTags(List.of("   "));
        } catch (IllegalArgumentException ex) {
            blankRejected = true;
        }
        System.out.println(
                "blankRejected=" + blankRejected);

        String composed = "Caf\u00e9";
        String decomposed = "Cafe\u0301";
        Set<String> accents = normalizeTags(
                List.of(composed, decomposed));
        System.out.println(
                "unicodeMerged=" + (accents.size() == 1));

        Box box = new Box(1);
        Set<Box> shallow = Set.copyOf(List.of(box));
        box.value = 2;
        System.out.println(
                "mutableElementVisible="
                + (shallow.iterator().next().value == 2));
    }
}
~~~

### 7.1. Compile and Run on JDK 17+

~~~bash
javac --release 17 -encoding UTF-8 CanonicalTagsDemo.java
java CanonicalTagsDemo
~~~

**Exact stdout:**

~~~text
canonical=[api, java, streams]
count=3
containsJava=true
equalsSet=true
sourceSize=7
snapshotUnaffected=true
mutationRejected=true
copyOfDuplicatesCollapsed=true
setOfDuplicateRejected=true
nullRejected=true
blankRejected=true
unicodeMerged=true
mutableElementVisible=true
~~~

Because the program prints the set only after sorting with `new TreeSet<>(tags)` and never prints `Set.copyOf` directly, the stdout above **does not depend on `Set` iteration order**.

### 7.2. Step-by-Step Result Explanation

**canonical=[api, java, streams]**: the six input values normalized into three canonical strings. `TreeSet` only serves stable display; the primary dataset remains the unmodifiable `Set.copyOf`.

**count=3**: after normalization, duplicate strings with `equals == true` are collapsed.

**containsJava=true**: the lookup `"  JAVA  "` also goes through `normalizeToken` before calling `contains`; without normalizing the lookup key, it could return `false`, violating business meaning.

**equalsSet=true**: `Set.equals` is independent of iteration order; two sets with identical elements are equal.

**sourceSize=7 / snapshotUnaffected=true**: mutating the source list after snapshot creation does not add the value to `tags`.

**mutationRejected=true**: `tags.add("extra")` throws `UnsupportedOperationException`, which is caught and converted into a verification flag.

**copyOfDuplicatesCollapsed=true**: the two `"a"` strings collapse into one; `Set.copyOf` does not treat duplicates as an error.

**setOfDuplicateRejected=true**: `Set.of("a", "a")` is a factory call with literal duplicates and throws `IllegalArgumentException`.

**nullRejected=true**: `Arrays.asList("a", null)` is a valid collection containing `null`; `Set.copyOf` rejects it.

**blankRejected=true**: this is **`normalizeToken`'s policy**, not an automatic feature of `Set.copyOf`. A `""` or `"   "` string is non-null and can still be a `Set` element unless your code rejects it.

**unicodeMerged=true**: both representations of `é` before NFC are converted to the same canonical form, so the `Set` merges them.

**mutableElementVisible=true**: the set forbids adding/removing `Box`, yet does not freeze `box.value`. This demonstrates the shallow-immutability limit.

### 7.3. What This Example Intentionally Omits

- Does not measure timing/performance because there is no single threshold valid across all JVMs.
- Does not rely on internal set implementation classes (such as `ImmutableCollections.SetN`).
- Does not inspect object identity of the copied result.
- Does not infer ordering from `hashCode` or JDK version.
- Does not use non-public APIs or legacy JVM flags.
- Does not treat normalization as security input validation.
- Does not use random data, network calls, or the system clock, making stdout verifiable by inspection and in CI.

## 8. Integrating the Pipeline into Applications: Value Objects and Defensive Copies

### 8.1. Enforcing Rules at the Boundary

A clean design lets application layers obtain a **canonical `Set<String>`** only through a factory or service:

~~~java
static Set<String> canonicalize(
        Collection<String> source) {
    // Validate input and normalize each element.
    List<String> normalized = new ArrayList<>();
    for (String item : Objects.requireNonNull(source)) {
        normalized.add(normalizeToken(item));
    }
    return Set.copyOf(normalized);
}
~~~

**This is an illustrative snippet inside a class defining imports and `normalizeToken` as in the full program in Section 7.** It is not a standalone runnable example.

Boundary separation lets the rest of the application trust these invariants:

~~~text
tags != null
no null members
no blank members
every member is a canonical string
no duplicates per equals
cannot add or remove members from outside
~~~

Ensure every input creating the entity passes through that boundary. If another path calls `Set.copyOf(raw)` directly and skips normalization, the system can store "unmodifiable yet uncanonicalized" sets.

### 8.2. Record Constructors Can Defensively Copy

Example of structurally immutable data design:

~~~java
record SearchOptions(Set<String> tags) {
    SearchOptions {
        tags = Set.copyOf(
                Objects.requireNonNull(tags));
    }
}
~~~

The compact constructor reassigns the `tags` parameter; the record stores the defensively copied value without retaining a reference to a mutable set the caller could modify structurally. However:

- This constructor **only copies**; it does not perform lowercasing, stripping, or Unicode normalization.
- If canonical strings are required, pass an already-canonicalized set from an explicit factory.
- An unmodifiable `Set` holding mutable objects still has shallow-immutability concerns.
- The record may hold a reference to a value-based `Set` reused by the JVM; do not use its identity as a business key.

### 8.3. Copy-on-Write Style Set Updates

Once a `Set` is unmodifiable, you cannot call `tags.add("new")` to mutate it.

A safe approach is creating a **new set**:

~~~java
Set<String> current =
        Set.of("api", "java");

Set<String> nextMutable = new HashSet<>(current);
nextMutable.add("streams");

Set<String> next = Set.copyOf(nextMutable);
~~~

`current` is unchanged; `next` holds three elements. This update style fits when state changes infrequently or distinct snapshots are desired.

For workloads with continuous updates and very large sets, copying the whole set every time can be expensive. In those cases, use a mutable set guarded by appropriate synchronization, or a specialized persistent data structure, and create immutable snapshots only at necessary boundaries.

### 8.4. Why Avoid Calling `Set.copyOf` Inside Every Loop Iteration?

Inefficient when a per-step snapshot is unnecessary:

~~~java
Set<String> current = Set.of();
for (String value : incoming) {
    Set<String> changed = new HashSet<>(current);
    changed.add(normalizeToken(value));
    current = Set.copyOf(changed);
}
~~~

With many elements, this allocates unnecessary intermediate sets on every iteration. Better:

~~~java
Set<String> working = new HashSet<>();
for (String value : incoming) {
    working.add(normalizeToken(value));
}
Set<String> frozen = Set.copyOf(working);
~~~

This freezes **once when construction is complete**. Code uses `Set.copyOf` to establish ownership and mutability boundaries, not as repetitive syntactic polish.

## 9. When Duplicates Are Errors, Do Not Collapse Silently

### 9.1. Collapsing Search Tags vs. Validating Unique IDs

Search tags:

~~~text
" Java ", "java", "JAVA"
=> "java" is the desired result.
~~~

A list of **identifiers required to be unique**:

~~~text
"acct-001", "acct-001"
=> may need to report an error "duplicate account ID".
~~~

When business rules require **detecting** duplicates, `Set.copyOf` still produces a deduplicated `Set` and **reports no error**. Therefore, check before creating the set or compare against an explicit cardinality rule.

Example checking for duplicates after normalization:

~~~java
List<String> normalized = raw.stream()
        .map(CanonicalTagsDemo::normalizeToken)
        .toList();

Set<String> unique = Set.copyOf(normalized);

if (unique.size() != normalized.size()) {
    throw new IllegalArgumentException(
            "duplicate normalized values");
}
~~~

This snippet sits within a class defining `normalizeToken` and proper imports. For large datasets, if you need to report **which elements collided**, use a `Map<String, ...>` to record positions or sources for each canonical key.

**A size mismatch** after `Set.copyOf` reveals that duplicates existed per equality. To report conflicts precisely, preserve input metadata before collapsing.

### 9.2. Selecting a Meaningful Representative

Suppose the same `id` has multiple display labels. To prefer the first-seen label, use logic like:

~~~java
Map<String, String> firstDisplay = new LinkedHashMap<>();
for (String original : rawLabels) {
    String key = normalizeToken(original);
    firstDisplay.putIfAbsent(key, original);
}
Set<String> keys = Set.copyOf(firstDisplay.keySet());
~~~

`putIfAbsent` explicitly keeps the first value for each canonical key. The final `Set.copyOf` only freezes the **key set**; it does not choose the display label itself.

Define handling for null/blank cases and mutable value ownership before production use. And if key order must match the source, do not rely on `Set.copyOf` for ordering; expose an ordered list separately.

### 9.3. Case Folding Is Not a General Security Solution

`toLowerCase(Locale.ROOT)` is reasonable for case-insensitive tags, but does not guarantee linguistic equivalence of usernames or prevent Unicode confusables.

For credentials, internationalized domain names, file paths, or case-sensitive IDs, define domain-specific policies and validate against domain standards. Do not copy the tag pipeline blindly to every kind of data.

## 10. Synchronization, Thread Safety, and Data Sharing

### 10.1. Using `Set.copyOf` to Publish Read-Only Configuration

A structurally immutable set containing immutable `String` elements works well as shared read-only data once safely published across threads.

~~~java
final class ServiceSettings {
    private final Set<String> enabledFeatures;

    ServiceSettings(Collection<String> raw) {
        enabledFeatures = Set.copyOf(raw);
    }

    Set<String> enabledFeatures() {
        return enabledFeatures;
    }
}
~~~

This snippet illustrates structure without imports or validation. Callers cannot alter the `Set` structure through the returned reference.

However, **safe publication** of the containing object must still follow Java Memory Model rules. `Set.copyOf` does not replace `volatile`, `final` publication, synchronization, or concurrent update coordination when settings objects are replaced across threads.

### 10.2. If Configuration Changes at Runtime

You can build a new snapshot and swap the reference safely:

~~~java
private volatile Set<String> activeTags = Set.of();

void replaceTags(Collection<String> newRaw) {
    Set<String> next = normalizeTags(newRaw);
    activeTags = next;
}
~~~

This snippet sits in a class with an appropriate `normalizeTags` method. A thread reading `activeTags` sees **a complete `Set` snapshot**, rather than a collection being mutated mid-traversal.

If updates depend on prior state and must prevent lost updates from multiple writers, `volatile` alone does not provide atomic read-modify-write: you may need `AtomicReference`/CAS, locks, or transactions.

### 10.3. Do Not Mutate the Source Collection Concurrently While Copying

`Set.copyOf` is not an atomic snapshot mechanism for a collection being modified concurrently by another thread without synchronization. If a source `ArrayList` is mutated during iteration/copying, concurrency errors or inconsistent data can occur depending on the implementation.

Take a properly synchronized snapshot, lock the source, or use a collection/concurrency contract suited to the task. Once an unmodifiable set of immutable elements is built, many readers can use it conveniently.

### 10.4. Avoid Synchronizing on a Factory Set

Factory collections are **value-based**; do not rely on identity or `synchronized(set)` on a `Set.copyOf` instance as a shared application monitor. Use a lock object with stable identity or an explicit synchronization primitive.

## 11. Testing Canonicalized Sets: Invariants Instead of Order

### 11.1. Testing Important Cases

| Input | Expected result |
| --- | --- |
| `List.of()` | Empty, unmodifiable `Set` |
| `["a", "a", "b"]` | Two values `a`, `b` |
| `[" Java ", "JAVA"]` with normalization | Single `java` |
| `["Café", "Cafe\\u0301"]` with NFC | Single canonical `café` |
| Collection containing `null` | `NullPointerException` or defined domain error |
| Whitespace-only tag | `IllegalArgumentException` if policy forbids |
| Element added to source after copy | Snapshot membership unchanged |
| Attempt calling `result.add(...)` | `UnsupportedOperationException` |
| Result printed in order | Deterministic only after sorting |
| Mutable element mutated | Element contents can change; not deeply immutable |

### 11.2. Writing Order-Independent Assertions

Do:

~~~java
Set<String> actual = Set.copyOf(
        List.of("b", "a", "b"));

assert actual.equals(Set.of("a", "b"));
assert actual.size() == 2;
~~~

Do not:

~~~java
assert actual.toString().equals("[a, b]");
~~~

Another JVM may iterate in a different order. **Especially in CI**, never ship tests that pass on a developer's machine solely by coincidence of hash seeds or iteration order.

### 11.3. Testing Normalization Idempotence

A well-behaved canonicalization function should generally satisfy:

~~~text
normalize(normalize(x)) == normalize(x)
~~~

under equality, for valid values in the defined domain. You can test:

~~~java
String first = normalizeToken("  Java ");
String second = normalizeToken(first);
System.out.println(first.equals(second)); // true
~~~

`Set.copyOf` is also stable in **set value** when re-applied to an unmodifiable set:

~~~java
Set<String> first = Set.copyOf(values);
Set<String> again = Set.copyOf(first);
System.out.println(first.equals(again)); // true
~~~

Yet do not assert reference equality `first == again`. The implementation may reuse or allocate a different instance.

### 11.4. Testing Representative Selection When Elements Differ in Identity

If two objects have `equals == true` while other fields differ, `Set.copyOf` may pick any representative. Do not write tests expecting it to keep the first or the last instance.

For deterministic behavior, first apply `LinkedHashMap`, a comparator with full tie-breakers, or another defined policy. Then test **that policy**, not incidental behavior of the `Set` factory.

### 11.5. Performance Tests Must Be Realistic

Never claim "`Set.copyOf` is always 2x faster than `HashSet`." JVM optimizations, data size, load factor, allocation patterns, and value types all affect benchmarks.

To compare performance, use an appropriate benchmarking tool (such as JMH) with warmup, multiple forks, and representative workloads. When calling `copyOf` once at a boundary, premature optimization rarely matters more than **correct data semantics and ownership**.

## 12. Common Pitfalls When Using `Set.copyOf`

| Pitfall | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking `Set.copyOf` trims/lowercases automatically | Only builds a `Set` per `equals` | Normalize beforehand |
| Using `Set.copyOf(raw)` for case-insensitive IDs | `String.equals` is case-sensitive | Define a canonical key |
| Thinking duplicates throw `IllegalArgumentException` | That is the difference from `Set.of` | Check duplicates explicitly if needed |
| Passing a list with `null` expecting it to be skipped | `null` is rejected | Validate or filter intentionally |
| Using `List.of("a", null)` to test `copyOf` | `List.of` throws first | Use a null-permitting collection |
| Printing the `Set` directly and asserting ordered strings | Iteration order is not guaranteed | Sort or use an ordered list separately |
| Expecting `LinkedHashSet` order to be preserved | `copyOf` preserves no ordering contract | Keep another ordered structure |
| Thinking unmodifiable equals deeply immutable | Elements can still be mutable | Use immutable elements or deep copy |
| Mutating fields used in `hashCode` while inside the `Set` | Breaks `Set` invariants | Do not mutate keys |
| Assuming `copyOf` always creates a new instance | May reuse an unmodifiable `Set` | Do not compare reference identity |
| Using a factory `Set` as a lock monitor | Value-based identity is unstable | Use a dedicated lock object |
| Wrapping a mutable source with `unmodifiableSet` as a snapshot | Wrapper is a live view | Defensively copy the backing set |
| Calling `Set.copyOf` on every loop iteration | Unnecessary allocations | Build mutable, freeze once |
| Checking membership via `contains(rawInput)` | Lookup key is unnormalized | Normalize query first |
| Using NFKC/lowercase for all IDs | Can change semantics | Apply domain-specific policy |
| Using normalization as anti-injection protection | Does not replace validation/escaping | Apply context-specific security |
| Collapsing duplicates when errors should be reported | Loses conflict info | Validate before collapsing |
| Reading a display label from an arbitrary representative | `Set` guarantees no specific representative | Separate key and display policy |
| Mutating source concurrently while copying | No atomic snapshot guarantee | Synchronize/control concurrency |
| Claiming Java 10 has `String.strip` | `strip` is from Java 11 | Target Java 17+ or pick target-compatible APIs |
| Claiming `Set.copyOf` is from Java 9 | `Set.copyOf` was added in Java 10 | Check Javadoc `@since` |
| Depending on internal factory `Set` classes | Not a stable API | Program to the `Set` interface |

## 13. Production Implementation Workflow

### Step 1 — Define Identity and Policy

A set of **search tag names** may be case-insensitive, while a set of **product codes** may be case-sensitive. Specify clearly:

- Are nulls permitted?
- Are blank strings valid?
- `trim` or `strip`, and is internal whitespace preserved?
- Case-sensitive or case-insensitive?
- Unicode NFC/NFKC or unchanged?
- Are there limits on element count or string length?
- Are duplicates valid or a data error?
- Must display order be preserved?

### Step 2 — Canonicalize Each Value

Write a **pure**, easily testable normalization function independent of default locale, clock, or network. Transform only what the contract permits. You may use `String.strip()`, `Locale.ROOT`, and `Normalizer.Form.NFC` as in the demo, but do not copy them blindly to unrelated domains.

### Step 3 — Validate After Normalization

Check emptiness, length, allowed characters, allowlists, permissions, or relevant syntax. Do not equate a lowercased string with a business-valid value.

### Step 4 — Decide Duplicate Policy

- If duplicates are permitted: create the set with `Set.copyOf`.
- If duplicates are errors: detect and report them before losing trace information.
- If duplicates must be merged: write explicit merge and canonical-representative rules using `Map.merge` or an equivalent algorithm.
- If first-seen order must be preserved: maintain an ordered list or ordered collection contract separately.

### Step 5 — Freeze and Publish the Result

Once data is valid, use:

~~~java
Set<String> canonical = Set.copyOf(normalized);
~~~

With immutable strings, this is read-only data suited for configuration, filter options, or cache keys. Safely publish across threads when shared.

### Step 6 — Emit Ordered Output When Needed

~~~java
List<String> sorted = canonical.stream()
        .sorted()
        .toList();
~~~

Use a sorted list for array serialization, snapshot tests, or reports. Never rely directly on `Set.toString()`.

### Step 7 — Test and Monitor in Production

Check element counts before/after normalization, duplicate rates, invalid value counts, and input sizes, while avoiding logging sensitive information. Test for regressions whenever normalization policies change, especially around Unicode, case sensitivity, and identifiers stored under older formats.

## 14. Review Questions

**Q1.** Which Java version introduced `Set.copyOf`?

**Answer:** Java 10; still supported by modern JDKs.

**Q2.** Does `Set.copyOf(List.of("a","a"))` throw a duplicate error?

**Answer:** No. The result contains a single `"a"` element.

**Q3.** What about `Set.of("a","a")`?

**Answer:** Throws `IllegalArgumentException` because duplicate elements were passed directly.

**Q4.** Does `Set.copyOf` automatically skip `null`?

**Answer:** No. A `null` collection or a collection containing a `null` element throws `NullPointerException`.

**Q5.** Why aren't `" Java "` and `"JAVA"` merged automatically by `Set`?

**Answer:** Because `String.equals` distinguishes whitespace and letter case. You must canonicalize per policy first.

**Q6.** Why use `Locale.ROOT`?

**Answer:** So lowercasing does not depend on the machine's default locale for locale-neutral policies like tags; it does not replace domain-specific policies.

**Q7.** What does NFC do?

**Answer:** Normalizes canonically equivalent Unicode forms, such as precomposed `é` and `e` + combining acute; it does not strip diacritics or prevent homoglyph spoofing.

**Q8.** If an element is added to the mutable source after copying, does the result change?

**Answer:** It does not change the **structural membership** of the resulting set.

**Q9.** What if a mutable field inside a `Set` element is modified?

**Answer:** The object's contents can still change; the set is shallowly unmodifiable, not deeply immutable. Do not mutate fields participating in `equals`/`hashCode` while the element is in the `Set`.

**Q10.** Should you assert `result.toString().equals("[a, b]")`?

**Answer:** No, because factory `Set` iteration order is unguaranteed; compare via `equals` or sort before printing.

**Q11.** Does `Set.copyOf` always allocate a new `Set` object?

**Answer:** No. The implementation may reuse an unmodifiable set; do not rely on `==`.

**Q12.** Is `Collections.unmodifiableSet(mutable)` the same as a `Set.copyOf(mutable)` snapshot?

**Answer:** No. The first wrapper is a view over a mutable backing set; source edits show through the view. `Set.copyOf` creates a structural snapshot.

**Q13.** If duplicates are a business error, can you just call `copyOf` silently?

**Answer:** No. Validate duplicates per business rules before collapsing, or detect and report conflicts.

**Q14.** When insertion order must be preserved, should you pick `Set.copyOf`?

**Answer:** Not to guarantee order. Use `LinkedHashSet` / an ordered list with proper ownership, or emit a sorted list.

**Q15.** Does `String.strip()` belong to Java 10?

**Answer:** No. It was added in Java 11. That is why the demo program targets Java 17+ even though the core API `Set.copyOf` is from Java 10.

**Q16.** How do you update an unmodifiable `Set`?

**Answer:** Create a mutable copy, apply updates, then call `Set.copyOf` again to produce the next snapshot; weigh the cost if updates are frequent.

## 15. End-of-Lab Checklist

### Data Correctness

- [ ] Clearly defined what "two values are duplicates" means.
- [ ] Normalized before `Set.copyOf` when needed.
- [ ] Avoided relying on default locale for neutral tags.
- [ ] Applied only Unicode normalization permitted by business policy.
- [ ] Validated nulls, blanks, and element count/size limits.
- [ ] Distinguished duplicates to collapse from duplicates that must fail.
- [ ] Did not substitute normalization for input security controls.

### Collection Semantics Correctness

- [ ] Know `Set.copyOf` is from Java 10 and `Set.of` is from Java 9.
- [ ] Know `copyOf` collapses duplicates while `of` rejects duplicates.
- [ ] Know `Set.copyOf` rejects `null`.
- [ ] Made no assumptions about iteration order.
- [ ] Did not confuse unmodifiable with deeply immutable.
- [ ] Did not assume output is always a distinct instance.
- [ ] Did not mutate fields used in element `hashCode`/`equals`.
- [ ] Did not use a factory `Set` as a lock monitor.
- [ ] Understood snapshot vs. unmodifiable view.

### Verification and Implementation Correctness

- [ ] Java filename matches the public class name.
- [ ] Compiled with `javac --release 17` in the example.
- [ ] Stdout uses only sorted sets or booleans, independent of iteration order.
- [ ] Directly tested duplicates, nulls, blanks, source mutations, and mutator exceptions.
- [ ] Tested Unicode canonical equivalence if policy requires it.
- [ ] Lookup inputs also pass through normalization.
- [ ] Planned handling for business-meaningful duplicate collisions.
- [ ] Safely published new snapshots if configuration changes at runtime.
- [ ] Used representative data/benchmarks instead of performance assumptions.
- [ ] Excluded internal or legacy APIs from the implementation.

## 16. Official Documentation and Current References

- [Oracle Java SE 25 — Set.copyOf(Collection)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): API contract, duplicate representatives, nulls, unmodifiability, source independence, and `Since: 10`.
- [Oracle Java SE 17 — Set](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html): `Set` equality, value-based unmodifiable sets, and unguaranteed iteration order.
- [Oracle Java SE 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): differences among `copyOf`, factory collections, unmodifiable views, mutable elements, and randomized iteration.
- [Dev.java — Creating and Processing Data with Collections Factory Methods](https://dev.java/learn/api/collections-and-streams/collections-framework/factory-methods/): overview of `Set.copyOf` and `List.copyOf` since Java 10.
- [Oracle Java SE 17 — java.text.Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD and Unicode normalization.
- [Oracle Java SE 17 — String.strip()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#strip()): whitespace handling and `Since: 11`.
- [Oracle Java SE 17 — String.toLowerCase(Locale)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#toLowerCase(java.util.Locale)): locale-aware case mapping.
- [Oracle Java SE 17 — Locale.ROOT](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html#ROOT): root locale for culture-neutral processing.
- [Oracle Java SE 17 — LinkedHashSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashSet.html): guarantees insertion-order iteration.
- [Oracle Java SE 17 — Collections.unmodifiableSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)): unmodifiable view versus structural snapshot.
- [Oracle Java SE 17 — Collectors.toUnmodifiableSet()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()): collector producing an unmodifiable set and handling duplicates.
- [Oracle Java SE 17 — Stream.toList()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()): produces an unmodifiable list, available since Java 16.
- [OpenJDK JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): foundation for unmodifiable collection factories from Java 9.

**Summary:** `Set.copyOf` is the Java 10 tool for **freezing a prepared value set**. It takes a `Collection`, collapses duplicates per `equals`, rejects `null`, forbids structural modification, and **makes no iteration-order guarantee**. It **does not automatically produce canonical representations**, does not turn mutable elements into immutable ones, and does not guarantee which duplicate representative is kept. The right workflow is **define policy → validate/normalize each value → choose duplicate strategy → `Set.copyOf` → sort separately when ordered output is required → test invariants**.
