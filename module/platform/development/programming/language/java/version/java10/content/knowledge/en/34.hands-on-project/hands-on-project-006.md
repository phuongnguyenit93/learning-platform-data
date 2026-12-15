# Building Lookup Tables with `Collectors.toUnmodifiableMap` and Duplicate-Key Policies

*Parent topic: Hands-on Project — Java 10. This Knowledge article guides turning a stream of records into an **unmodifiable `Map<K,V>` lookup table** via `Collectors.toUnmodifiableMap`, while **defining a duplicate-key resolution policy upfront**. This API was introduced in Java 10 and still applies in Java 17/21+; standalone examples compile with `javac --release 17`. The content does not rely on legacy behavior or unguaranteed internal implementation details.*

## 1. Practical Problem

Suppose an application receives a product list from a configuration file, API, or database:

| Input SKU | Display name | Version | Price (minor units) |
| --- | --- | ---: | ---: |
| `" a-1 "` | `"Ban cu"` | 1 | 9900 |
| `"A-1"` | `"Ban moi"` | 2 | 12500 |
| `"b-2"` | `"San pham B"` | 1 | 5000 |

You want to look up a product by SKU:

```java
Offer offer = lookup.get("A-1");
```

There is a catch: `" a-1 "` and `"A-1"` **collide after key canonicalization**. You cannot assign two distinct values to the same key in a `Map<String,Offer>` simultaneously without making a decision. The application needs an explicit policy:

- **Reject duplicates** and report an error instead of silently losing records.
- **Keep the first record** if source ordering is trustworthy.
- **Keep the last record** when the source is defined as a sequential update log.
- **Pick the latest version** using business criteria independent of read order.
- **Aggregate values** via an appropriate operation, such as summing quantities.
- **Keep all records per key** using `Map<K,List<V>>` when duplicates are not errors.

`Collectors.toUnmodifiableMap` is a tool for implementing the final reduction of a `Stream` into a `Map`. It **does not know on its own** which record is best or why duplicate keys are allowed. **A duplicate-key policy is a business contract you design**, not an "optimal parameter" inferred by the JVM.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Understand the origin and two Java 10 overloads of `Collectors.toUnmodifiableMap`.
2. Write `keyMapper` and `valueMapper` with proper generic types.
3. Recognize duplicate keys by `Object.equals` after mapping, rather than reference identity or line number.
4. Use the two-argument overload to **fail fast** with `IllegalStateException` on duplicates.
5. Use the three-argument overload and `BinaryOperator<U> mergeFunction` to select first/last/newest/aggregated values.
6. Design consistent SKU canonicalization with `strip()` and `Locale.ROOT`, while knowing when not to fold case.
7. Know that `null` keys/values are forbidden and distinguish `null` from a mapper vs. `null` returned by a merge function.
8. Understand that `Map.merge` can **remove a mapping when the merge function returns `null`** — a subtle trap.
9. Build a complete Java 17+ program covering records, duplicates, policies, and the final lookup table.
10. Verify the `Map` forbids `put`/`remove`/`clear`, while mutable value objects can still be mutated externally.
11. Know that `toUnmodifiableMap` **does not guarantee key/entry iteration order**.
12. Avoid non-associative or non-commutative merge policies on parallel/unordered streams.
13. Know when to use `groupingBy` or `LinkedHashMap` instead of forcing `toUnmodifiableMap` to solve every problem.
14. Test source data errors, version conflicts, ordering, nulls, equality, and suitability for multithreaded use.
15. Write unit tests by contract rather than `Map.toString()` snapshots or implementation class names.

## 3. Java 10 API and the Two Key Overloads

In `java.util.stream.Collectors`, two overloads were introduced in **Java 10**:

```java
public static <T, K, U>
Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper);

public static <T, K, U>
Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction);
```

*The two declarations above are solely for reading generic signatures; they are not methods you redefine inside an application class.*

Parameter roles:

| Component | Role | Example |
| --- | --- | --- |
| `T` | Stream input element type | `Offer` |
| `K` | Resulting key type | Canonical SKU `String` |
| `U` | Resulting value type | `Offer` or `Integer` |
| `keyMapper` | Maps element `T` to key `K` | `Offer::sku` or `LookupPolicyDemo::canonicalSku` |
| `valueMapper` | Maps element `T` to value `U` | `Function.identity()` |
| `mergeFunction` | Combines **two `U` values** on key collision | `(oldValue,newValue)->newValue` |
| Result | Structurally unmodifiable `Map<K,U>` | `Map<String,Offer>` |

Reading the processing flow accurately:

```text
  Source List<Offer>
         |
         v
  stream()
         |
         +--> keyMapper: Offer -> canonical SKU
         |
         +--> valueMapper: Offer -> value
         |
         v
  Collector accumulates each mapping
         |
         +--> new key: insert mapping
         |
         +--> duplicate key: FAIL or invoke mergeFunction
         |
         v
  Finisher / Resulting Map
         |
         v
  unmodifiable lookup Map<K,V>
```

**There is no `toUnmodifiableMap` overload accepting a `mapSupplier` as a fourth argument.** When you need to control the `Map` implementation or ordering, see the `Collectors.toMap(..., mapFactory)` approach combined with freezing in Section 14.

### 3.1. Unmodifiable Result Is an API Contract

The collector returns an `unmodifiable Map`: mutator operations such as `put`, `remove`, `clear`, and `Map.Entry.setValue` are invalid for updating it; they throw `UnsupportedOperationException` per the unmodifiable `Map` contract.

However, **unmodifiable does not automatically equal deeply immutable**: if a value is a mutable object and another reference exists elsewhere, external code can mutate the contents of the value the `Map` points to. This hands-on project uses a Java `record` with `String` and primitive fields to reduce that risk.

### 3.2. Do Not Infer Map Order from the Source Stream

The final `Map` produced by `toUnmodifiableMap` **does not guarantee iteration order**. If inputs arrive as `A-1` then `B-2`, never write tests like:

```java
assertEquals("{A-1=..., B-2=...}", lookup.toString());
```

That test is fragile because `Map` order is not guaranteed. Look up keys directly, compare against an expected `Map` with `equals`, or **sort keys before printing**.

## 4. Duplicate Keys Are Defined by `equals`

Two keys are considered duplicates when they are equal under `Object.equals` per the `Map` contract. For example:

```java
String a = new String("A-1");
String b = new String("A-1");

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
```

This is a snippet inside a method; the second line outputs `false` because the two `String`s were allocated by separate `new` expressions. A collector resolves duplicates by the **equality contract**, not `==`.

If keys are custom classes, maintain the `equals/hashCode` contract. With mutable keys, modifying fields involved in `equals/hashCode` after inserting into a `Map` can break lookup consistency. An unmodifiable `Map` **does not "freeze" mutable key objects**.

### 4.1. Duplicates After Canonicalization

In the sample table, the raw keys differ:

```text
" a-1 " != "A-1"
```

yet after `strip()` and `toUpperCase(Locale.ROOT)`:

```text
" a-1 " -> "A-1"
"A-1"   -> "A-1"
```

producing a real collision in the **keys supplied to the collector**.

Importantly, when normalizing keys, you are **redefining the business identity domain**. For case-insensitive ASCII SKUs, this may fit. For access tokens, case-sensitive identifiers, Unicode strings with locale-specific rules, or handles with different specifications, **do not blindly uppercase**, as doing so can cause unintended collisions.

### 4.2. Use `Locale.ROOT` When Rules Are Culture-Neutral

`String.toUpperCase()` without a locale depends on the JVM's default locale. For SKUs or machine identifiers specifying culture-neutral case folding, `Locale.ROOT` avoids dependence on machine locale settings.

**Yet `Locale.ROOT` does not handle all Unicode normalization on its own.** If the domain involves NFC/NFKC or custom identifier rules, design and test so all systems generate consistent keys. Never treat "uppercase and trim" as a universal solution for human names, international codes, or security strings.

## 5. Default Policy: Duplicate Keys Are Data Errors

The two-argument overload:

```java
Map<String, Offer> lookup = offers.stream()
        .collect(Collectors.toUnmodifiableMap(
                Offer::sku, Function.identity()));
```

This is a **snippet** requiring declared `offers` and record `Offer`. If two elements yield the same key, the collector throws **`IllegalStateException`** during `collect`.

Many business scenarios should **never silently overwrite**:

- Product IDs declared unique.
- Country codes, currency codes, or permission IDs governed as unique.
- Routing configuration keys, event type names, or feature flag names.
- A duplicate key may indicate corrupted source data or a broken integration.

**Fail-fast** catches problems before publishing the lookup table. It prevents silent "last write wins" data loss.

### 5.1. Exception Differences from `Map.of`

Note:

| API | On duplicate key |
| --- | --- |
| `Collectors.toUnmodifiableMap(k,v)` | `IllegalStateException` |
| `Collectors.toUnmodifiableMap(k,v,merge)` | Invokes `mergeFunction`; may return a result or throw its own error |
| `Collectors.toMap(k,v)` | `IllegalStateException` |
| `Map.of(...)` / `Map.ofEntries(...)` | `IllegalArgumentException` due to duplicates when building factory `Map` |
| `Map.copyOf(existingMap)` | Input `Map` already has unique keys per `Map` structure, so "two entries with the same key" cannot occur in a valid `Map` |

Do not lump all cases into a single exception type, and do not assert exact exception message text, since error wording can change across JDK releases.

### 5.2. Does Not Mean the Stream "Fixes Duplicate Records"

When the collector throws, **there is no successful result `Map` for the caller to use**. It neither deduplicates automatically, keeps all values, nor reports a complete list of all duplicate keys.

If you want a **report of all duplicate keys**, add a separate validation or `groupingBy` pass before building the lookup, rather than relying solely on catching the first exception.

## 6. Intentional Policy: `mergeFunction`

The three-argument overload:

```java
Map<K, V> result = source.stream().collect(
        Collectors.toUnmodifiableMap(
                keyMapper,
                valueMapper,
                (oldValue, nextValue) -> choose(oldValue, nextValue)));
```

This is a schematic snippet: `source`, `choose`, and types must be declared by the application; do not copy as a standalone Java file.

Whenever the collector encounters a key that already has a mapping, the corresponding values are combined using `BinaryOperator<V>`. **The function receives only the two values**, not the key directly. If you need to log the exact key, retain the key inside the value object or run a validation pass beforehand.

### 6.1. Table of Common Policies

| Policy | Merge function | When appropriate | Caveat |
| --- | --- | --- | --- |
| **Fail on duplicate** | No merge, 2-arg overload | Unique key is an invariant | Aborts `collect` with `IllegalStateException` |
| **First wins** | `(oldV,newV) -> oldV` | First row takes priority in an encounter-ordered source | No guaranteed "first" on unordered streams |
| **Last wins** | `(oldV,newV) -> newV` | Data is a clearly ordered update feed | Do not rely on "last" when input order is untrusted |
| **Highest version** | `BinaryOperator.maxBy(comparator)` | Defined version/timestamp/priority exists | Must handle ties and data conflicts |
| **Sum** | `Math::addExact` when `V=Integer` | Counting/summing quantities | Can throw `ArithmeticException` on overflow |
| **Combine list** | Prefer `groupingBy` + freeze lists | Need to retain all records | Do not drop records and call it "dedup" |
| **Strict equality** | Keep one if values match; throw if different | Identical duplicates allowed, conflicts blocked | Must define "identical" criteria |
| **Domain-specific priority** | Comparator from business rules | Values carry priority status/source | Do not treat as "newer" if timestamps are unreliable |

A merge function should be **pure**: mutating no external state, independent of scheduling order, and behaving consistently across any permutations/partitions if parallel reduction is used.

### 6.2. First Wins

```java
var first = ordered.stream().collect(
        Collectors.toUnmodifiableMap(
                keyMapper, valueMapper,
                (left, right) -> left));
```

This is an illustrative snippet. It keeps the value passed as **left** in the merge call. With a **sequential, ordered stream** where the collector processes in source order, this is commonly called first-wins.

**Do not equate "first-wins" with preferring lower versions, newer data, or higher-priority records.** If source ordering carries no business meaning, first-wins merely drops a value based on input order. On an unordered stream, which item is kept "first" may not be deterministic as expected.

### 6.3. Last Wins

```java
var last = ordered.stream().collect(
        Collectors.toUnmodifiableMap(
                keyMapper, valueMapper,
                (left, right) -> right));
```

It selects the value passed as **right** in the merge call. To interpret this as "the latest record in the feed," the feed must have a consistent **encounter order** that genuinely reflects update order.

If data comes from a database query without `ORDER BY`, or from a `HashSet`, you cannot call the last processed element "latest" just because it ran later in one execution.

### 6.4. Selecting the Highest Version

```java
Comparator<Offer> ranking =
        Comparator.comparingInt(Offer::version)
                .thenComparing(Offer::label)
                .thenComparingLong(Offer::priceCents)
                .thenComparing(Offer::sku);

BinaryOperator<Offer> newest =
        BinaryOperator.maxBy(ranking);
```

This snippet uses the `Offer` record defined in Section 8. It takes the maximum by `version`, and on equal versions compares `label`, `priceCents`, and raw `sku` to establish an ordered **tie-breaker** across the record's fields.

In real systems, using **lexicographical label order as a tie-breaker** is purely a deterministic illustrative rule, **not automatically the best business rule**. You may need source priority or a stable ID instead. If two records have the same version but different prices and that represents a conflict, throw an error instead of silently picking the lexicographically "larger" name.

### 6.5. Aggregating Quantities by Addition

```java
Map<String, Integer> counts = Stream.of("a", "a", "b")
        .collect(Collectors.toUnmodifiableMap(
                Function.identity(),
                s -> 1,
                Math::addExact));
```

This is a snippet inside a method requiring imports for `java.util.Map`, `java.util.function.Function`, `java.util.stream.Stream`, and `Collectors`.

Lookup results:

```text
counts.get("a") == 2
counts.get("b") == 1
```

`Math.addExact` does not silently wrap around if the sum overflows `int`. If counts can be very large, consider `Long` / `Math::addExact` for `long`, `BigInteger`, or an appropriate streaming aggregation.

## 7. Policies Must Be Decided **Before** Collecting

A practical design process:

1. **Are duplicate keys allowed?** If not: use the 2-argument overload to fail with an error.
2. **May identical duplicates be collapsed?** If so: define value equality.
3. **Is there a genuine "latest" criterion?** Compare version, timestamp, or business priority with tie rules.
4. **Must full history be kept?** Switch to `Map<K,List<V>>` rather than picking a single `V`.
5. **Is a fixed display order required?** Sort keys when rendering or use a `Map` structure with an explicit ordering contract.
6. **Are continuous updates required?** An unmodifiable snapshot is a read structure; update by building a new snapshot, not calling `put` directly.
7. **Should duplicate conflicts raise errors?** Record metrics/validation instead of silent last-wins.
8. **Might it run parallel/unordered?** Use an associative—and ideally commutative—merge, or establish explicit ordering before selecting.

**This is business design, not something the JVM will "auto-optimize" into the right policy.**

## 8. Standalone Java 17+ Program: `LookupPolicyDemo.java`

The main example uses an `Offer` record holding simple `String`, `int`, and `long` fields, keeping values close to immutable snapshots. Input includes the same SKU appearing twice with different versions.

Create **`LookupPolicyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class LookupPolicyDemo {
    record Offer(String sku, String label,
                 int version, long priceCents) {}

    static String canonicalSku(Offer offer) {
        String key = offer.sku().strip()
                .toUpperCase(Locale.ROOT);
        if (key.isBlank()) {
            throw new IllegalArgumentException("blank sku");
        }
        return key;
    }

    public static void main(String[] args) {
        var input = new ArrayList<>(List.of(
                new Offer(" a-1 ", "Ban cu", 1, 9900),
                new Offer("A-1", "Ban moi", 2, 12500),
                new Offer("b-2", "San pham B", 1, 5000)));

        // 1. Strict mode: collision after normalization.
        try {
            input.stream().collect(
                    Collectors.toUnmodifiableMap(
                            LookupPolicyDemo::canonicalSku,
                            Function.identity()));
        } catch (IllegalStateException ex) {
            System.out.println("strictDuplicate="
                    + ex.getClass().getSimpleName());
        }

        // 2. Policy selecting version/value by ranking.
        Comparator<Offer> ranking =
                Comparator.comparingInt(Offer::version)
                        .thenComparing(Offer::label)
                        .thenComparingLong(Offer::priceCents)
                        .thenComparing(Offer::sku);
        BinaryOperator<Offer> newest =
                BinaryOperator.maxBy(ranking);

        Map<String, Offer> index = input.stream()
                .collect(Collectors.toUnmodifiableMap(
                        LookupPolicyDemo::canonicalSku,
                        Function.identity(), newest));

        // Always sort keys before printing: Map promises no order.
        System.out.println("keys="
                + index.keySet().stream().sorted().toList());
        System.out.println("A-1=" + index.get("A-1").label());
        System.out.println("B-2=" + index.get("B-2").label());

        try {
            index.put("C-3",
                    new Offer("C-3", "Khac", 1, 100));
        } catch (UnsupportedOperationException ex) {
            System.out.println("writeBlocked="
                    + ex.getClass().getSimpleName());
        }

        // Adding a record to the source does not mutate the snapshot.
        input.add(new Offer("C-3", "Them sau", 1, 100));
        System.out.println("snapshotHasC3="
                + index.containsKey("C-3"));

        // 3. First/last are meaningful only when source is ordered.
        var ordered = List.of("a:1", "a:2", "b:3");
        Map<String, String> first = ordered.stream()
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.split(":")[0],
                        s -> s.split(":")[1],
                        (left, right) -> left));
        Map<String, String> last = ordered.stream()
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.split(":")[0],
                        s -> s.split(":")[1],
                        (left, right) -> right));

        System.out.println("firstA=" + first.get("a"));
        System.out.println("lastA=" + last.get("a"));

        // 4. Aggregating integer values.
        var sum = Stream.of("a", "a", "b")
                .collect(Collectors.toUnmodifiableMap(
                        Function.identity(), s -> 1,
                        Math::addExact));
        System.out.println("countA=" + sum.get("a"));

        // 5. Null mapper outputs are rejected.
        try {
            Stream.of("a").collect(
                    Collectors.toUnmodifiableMap(
                            s -> null,
                            Function.identity()));
        } catch (NullPointerException ex) {
            System.out.println("nullKey="
                    + ex.getClass().getSimpleName());
        }
        try {
            Stream.of("a").collect(
                    Collectors.toUnmodifiableMap(
                            Function.identity(),
                            s -> null));
        } catch (NullPointerException ex) {
            System.out.println("nullValue="
                    + ex.getClass().getSimpleName());
        }

        // 6. Returning null from merge: deletes existing mapping.
        var removed = Stream.of("a", "a", "a")
                .collect(Collectors.toUnmodifiableMap(
                        Function.identity(), s -> 1,
                        (left, right) -> null));
        System.out.println("nullMergeThird="
                + removed.get("a"));

        System.out.println("parallelStable="
                + input.parallelStream().collect(
                        Collectors.toUnmodifiableMap(
                                LookupPolicyDemo::canonicalSku,
                                Function.identity(), newest))
                        .get("A-1").label());
    }
}
```

**Requirements:** Java 17+ (`record` and `Stream.toList()` are stable APIs). No Maven/Gradle or external libraries needed.

Compile and run:

```bash
javac --release 17 LookupPolicyDemo.java
java LookupPolicyDemo
```

Verified stdout on OpenJDK 24 with the source above:

```text
strictDuplicate=IllegalStateException
keys=[A-1, B-2]
A-1=Ban moi
B-2=San pham B
writeBlocked=UnsupportedOperationException
snapshotHasC3=false
firstA=1
lastA=2
countA=2
nullKey=NullPointerException
nullValue=NullPointerException
nullMergeThird=1
parallelStable=Ban moi
```

**Why is the output reliable?** Queries use specific keys or a `sorted()` key list, without depending on `Map.toString()` or iteration order. Data for `A-1` has versions 1 and 2, so `maxBy` selects version 2. `parallelStable` is consistent on this dataset because `ranking` has a deterministic total order and does not depend on arrival order to select a version.

### 8.1. Detailed Analysis of Strict Collision

`canonicalSku` transforms `" a-1 "` and `"A-1"` into the same key `"A-1"`. The two-argument overload has no merge function, so it detects the duplicate and throws `IllegalStateException` when the terminal `collect` operation executes.

This does not mean the first record was kept or excluded from a result. **There is no successful `Map` result** in this strict branch. The exception is caught for demonstration; production code may escalate the error to an import/validation step instead of only printing the exception name.

### 8.2. Why Does Version 2 Win?

`BinaryOperator.maxBy(ranking)` retains the value with the highest ranking. Version 2 is greater than version 1, so `index.get("A-1")` is the `"Ban moi"` record. The final key is canonical `"A-1"`, not the raw SKU with spaces.

For records with equal versions, `ranking` falls through to label/price/sku. That makes selection reproducible in a defined order, though real products must decide **whether differing metadata at the same version is accepted or reported as a conflict**. Never use lexicographical name comparison as a tie-breaker if the domain requires rejection.

### 8.3. Result After Mutating the Source

After `index` is built, the code adds `"C-3"` to `input`. `index.containsKey("C-3")` remains `false`. This is the snapshot behavior of stream reduction; the `Map` is not a live view of the source list.

However, the collector uses `Function.identity()`, so the original value objects retain the same references as the source objects. In the demo, `Offer` is a record with `String`/primitive fields and thus no mutable nested state; with a value holding a mutable `List`, inner contents could still change even though the `Map` forbids `put`.

### 8.4. Why Is `firstA` 1 and `lastA` 2?

The source `List.of("a:1","a:2","b:3")` has a clear encounter order. With a **sequential stream**, the two `a` items arrive in order 1 then 2. Merge-first returns left (`1`); merge-last returns right (`2`).

If switched to an unordered source or a database query lacking an ordering contract, policy names like first/last may no longer match "earliest"/"latest" in business terms. Store a timestamp or version and select via a comparator when that is the true meaning.

### 8.5. Why Is `countA=2`?

Each element produces value `1`. With key `a` appearing twice, `Math.addExact(1,1)` returns `2`. This reduces to `Map<String,Integer>`; the map has no duplicate keys, only key `a` mapped to total `2`.

### 8.6. Why Is `nullMergeThird=1`?

This is an intentional trap:

- The first `"a"` creates mapping `a -> 1`.
- The second `"a"` invokes the merge function, which returns `null`, **removing key `a`'s mapping** per `Map.merge` semantics.
- The third `"a"` sees the key currently **absent**, so it inserts value `1` as a fresh mapping.
- Result: `removed.get("a") == 1`.

**Do not** interpret returning `null` from a merge function as "ignore the new element and keep the old value." That is different behavior requiring `(old,next) -> old`.

## 9. Null Policy: `null` Keys and Values Are Forbidden

Both `Collectors.toUnmodifiableMap` overloads **reject `null` keys and `null` values** from mapping functions. If `keyMapper` or `valueMapper` returns `null`, `collect` throws `NullPointerException`.

Distinguish three kinds of `null`:

1. **`null` mapper function object**: passing `null` instead of a `Function` or `mergeFunction` in the 3-arg overload throws `NullPointerException` per the collector creation contract.
2. **Mapped key/value is `null`**: rejected during collection by `Collectors.toUnmodifiableMap`.
3. **`mergeFunction` returns `null`**: per `Map.merge` semantics, this can **remove an existing mapping**, as seen in the three-`"a"` example; it does not store a `null` value in the result.

Point (3) is especially easy to misread. The resulting unmodifiable `Map` still stores no `null` values. Yet a merge callback returning `null` can make a key vanish from the table.

### 9.1. Validating Data Before Collecting

For source records:

```java
static String requireSku(Offer offer) {
    Objects.requireNonNull(offer, "offer");
    String raw = Objects.requireNonNull(
            offer.sku(), "sku");
    String key = raw.strip().toUpperCase(Locale.ROOT);
    if (key.isBlank()) {
        throw new IllegalArgumentException("blank sku");
    }
    return key;
}
```

This snippet needs `import java.util.Objects;` and record `Offer`. It produces clearer errors for rows missing an SKU or having a blank SKU.

**Do not** call `Objects.toString(value)` to turn `null` into the string `"null"` as a key: doing so can create a shared bucket key and hide data errors. If the source has genuinely optional fields, design a policy to **skip ineligible records** using `filter`/validation with reporting, rather than silently grouping them under key `"null"`.

### 9.2. Stream Containing `null` Elements

If `Stream<Offer>` contains a `null` element itself, `Offer::sku` or `canonicalSku` can throw `NullPointerException` before the collector finishes. `toUnmodifiableMap` is not a universal "null sanitizer." Define the input contract: are null elements allowed, where are they skipped or rejected, and do you need a count of invalid rows?

### 9.3. `Map.get` and Missing Keys

Because `toUnmodifiableMap` stores no `null` values, `lookup.get("MISSING") == null` unambiguously means **no mapping exists**. If you want a clearer API expression:

```java
Optional<Offer> found =
        Optional.ofNullable(lookup.get("MISSING"));
```

This snippet requires `java.util.Optional`. It does not alter the `Map`; it simply represents a potentially absent lookup result. Never claim `getOrDefault` or `Optional` resolves duplicates during build—those are two separate stages.

## 10. `Map.merge` Is the Semantic Foundation of the Three-Argument Overload

The documentation for `Collectors.toUnmodifiableMap(k,v,mergeFunction)` specifies that the merge function resolves values for the same key according to the `Map.merge` contract.

Conceptually:

```text
If key has no mapping yet:
  map[key] = newValue

If key already has oldValue:
  merged = mergeFunction(oldValue, newValue)
  if merged != null:
      map[key] = merged
  if merged == null:
      remove key mapping
```

This is explanatory pseudocode, **not** the internal source code of `Collectors` or how it must split partitions.

### 10.1. Consequence for Three or More Duplicates

With `(old,next) -> null`, an even number of occurrences can make the mapping disappear, while an odd number leaves one value. When parallel reduction changes grouping/partitioning, behavior gets even trickier. That is rarely an intended business policy.

**Never return `null` as a "do not overwrite" policy.** To keep the old value, return `old`. If deletion is genuinely a business requirement, design explicit cancellation/tombstone semantics, distinguish "absent mapping" from "value in deleted state," and test parallel/ordering behavior.

### 10.2. Merge Functions Do Not Receive the Key Directly

`BinaryOperator<U>` only accepts `U` and `U`. If you need a conflict message like "SKU A-1 duplicated on lines 4 and 9," do not expect a key parameter inside the merge lambda.

Appropriate approaches:

- Carry the canonical key, line number, or source metadata inside `U` (the value record).
- Run a pre-validation pass with grouping/counting by key before building the `Map`.
- Use an imperative index-building loop that has access to the key when line-level error details are required.
- Collect into `Map<K,List<U>>` to audit sources before selecting.

Do not use side-effecting global counters or logs inside a merge function while assuming invocation count or callback order is a fixed contract, especially with parallel streams.

## 11. Designing the Latest Policy Properly: Versions, Ties, and Consistency

A good comparator reflects **business rules**:

```java
Comparator<Offer> priority =
        Comparator.comparingInt(Offer::version)
                .thenComparingLong(Offer::priceCents)
                .thenComparing(Offer::label)
                .thenComparing(Offer::sku);

BinaryOperator<Offer> choose =
        BinaryOperator.maxBy(priority);
```

This snippet uses the `Offer` record defined earlier. Version is the primary criterion; the remaining fields in the example merely provide a deterministic tie-break order. In production, if a higher price does **not** mean a better record, do not use price as a business priority rule.

### 11.1. Failing When the Same Version Has Conflicting Payloads

Suppose two records share the same canonical SKU and version, yet have different values:

```text
(A-1, "Ban moi", version=2, price=12500)
(A-1, "Ban moi", version=2, price=13000)
```

If the domain specifies that each version has a **unique payload**, reject the conflict instead of picking the higher price. Schematic merge logic example:

```java
(oldValue, nextValue) -> {
    if (oldValue.version() == nextValue.version()) {
        if (!oldValue.equals(nextValue)) {
            throw new IllegalArgumentException(
                    "conflicting records at same version");
        }
        return oldValue;
    }
    return oldValue.version() > nextValue.version()
            ? oldValue : nextValue;
}
```

This lambda snippet assumes value type `Offer`. It is safe only when you have defined what "identical" means and when values for the same canonical key have comparable version fields. If a higher version is selected and a conflict at an earlier version is dropped, historical errors can go unnoticed; audit policies may require checking **all** duplicates before reduction.

### 11.2. What If Timestamps Are Equal?

Do not treat `Instant.now()` at collection time as "when the record was created," and do not rely on network arrival order when source clocks can skew. Event streams generally need an event ID, logical sequence number, source priority, or timestamp with a clear contract. Tie-breaking rules belong in the API design and tests.

### 11.3. "Newest" Does Not Mean "Last in the Stream"

- **Latest version**: picks the record with the greatest version field per comparator.
- **Last encountered**: picks the element arriving later in encounter order.
- **Most recent timestamp**: picks by a timestamp inside the data.
- **Highest source priority**: picks by source ranking (e.g., admin overrides automation).

These four policies can produce **four different results**. Never name a lambda `lastWins` and document it as "always takes the latest version."

## 12. Merge Algebra and Parallel Stream Results

During stream reduction, `mergeFunction` may be called during accumulation or when combining partial results. If the combining operation lacks **associativity**, results can drift depending on how data is partitioned.

### 12.1. Associativity

A merge function `f` is associative when:

```text
f(f(a, b), c) == f(a, f(b, c))
```

in value semantics. Commonly suitable examples:

- Picking the maximum under a **consistent total ordering**.
- Integer addition within a non-overflowing range, or addition with explicit overflow handling.
- Concatenating lists under a defined ordering contract (with concurrency/order care).
- First-wins and last-wins are associative selection operators with respect to operand order, **but not commutative**.

**Non-associative** example: `(a,b) -> a - b`. With `a=10, b=3, c=1`:

```text
(10 - 3) - 1 = 6
10 - (3 - 1) = 8
```

Never use subtraction as a merge aggregator and expect parallel results to match sequential results across arbitrary partitions.

### 12.2. Commutativity

`f(a,b) == f(b,a)` is commutativity. To eliminate order dependence on unordered streams, choose a merge function that is **both associative and commutative** whenever possible.

For example, `maxBy` with a comparator imposing a clear total order on distinct values typically satisfies both properties for the **selected value**. If the comparator returns `0` for two **different records**, `maxBy` may pick either depending on order; design your tie policy so ties occur only for truly equivalent values, or raise a conflict error.

**First/last wins are not commutative.** If the source lacks encounter order, never treat the output as deterministically "first" or "last."

### 12.3. Side Effects Inside Merge Are Dangerous

Avoid using:

```java
(oldValue, nextValue) -> {
    System.out.println("duplicate happened");
    globalCounter++;
    return nextValue;
}
```

as a unique counter inside a parallel collector while expecting identical call counts or print order across JDKs; this illustrates an anti-pattern, not production code. In particular, `globalCounter++` is unsafe under concurrent updates from multiple threads.

Use a pre-validation/grouping pass or a separate metrics pipeline with independent semantics; keep merge functions **pure and stateless**.

### 12.4. Parallel Is Not Automatically Faster

`toUnmodifiableMap` is a non-concurrent reduction. Under parallel execution, workers build partial maps and the **combiner** must merge keys—which can be costly with many keys. Never assume `parallelStream()` is faster than `stream()`.

If throughput genuinely demands parallelism, benchmark on your actual workload and compare with `toConcurrentMap`, keeping in mind `toConcurrentMap` has a **different map mutability contract** and does not automatically return an unmodifiable result. Afterward you can call `Map.copyOf` if an unmodifiable, null-free snapshot is needed. Always check merge semantics and function thread safety.

### 12.5. Sort Unordered Input When Needed

If the domain truly requires "the record with the greatest timestamp," a timestamp comparator is far more reliable than encounter order. If it requires "the first record by ascending sequence number," sort by the **data-provided** sequence number or validate uniqueness/sequence before processing sequentially per policy. Never use `HashMap`/`Set` iteration as business order.

## 13. An Unmodifiable `Map` Is Not a Deeply Immutable Object Graph

`toUnmodifiableMap` guarantees the **Map structure** cannot be mutated. Yet values can be mutable:

```java
record Folder(String id, List<String> files) {}

List<String> mutableFiles = new ArrayList<>();
mutableFiles.add("a.txt");
Folder value = new Folder("folder-1", mutableFiles);
```

This is a snippet requiring `List`/`ArrayList` imports. The record prevents reassigning the `files` field, yet the **inner `List` remains mutable** if stored directly.

To build a safer value snapshot:

```java
Folder safe = new Folder(
        value.id(), List.copyOf(value.files()));
```

`List.copyOf` returns an unmodifiable list and rejects null elements; if elements themselves are mutable objects, only shallow immutability is achieved. Depending on the domain, immutable records and nested snapshots may be needed.

### 13.1. Map Snapshot and Source Aliasing

The collector creates a new result `Map`, yet `Function.identity()` **does not clone value objects**. Adding an element to the source array/list after collecting does not update the result. If the source retains a reference to a mutable value object put into the `Map`, calling mutator methods on that object can still alter state.

**Do not call `Map.copyOf` or `toUnmodifiableMap` a deep copy of an entire object graph.** Only classes with genuine immutable value semantics make the lookup table close to an immutable snapshot.

### 13.2. Thread Safety

An unmodifiable `Map` with immutable keys/values that is **safely published** is generally very convenient to share as a read-only lookup across threads. Yet the collector **does not provide a thread-safe hot-reload protocol on its own**. To reload the lookup table, build a **new snapshot** and publish it via a `volatile` reference, `AtomicReference<Map<K,V>>`, or synchronization per contract, rather than trying to mutate the old `Map`.

Never use the returned `Map` instance itself as a lock or rely on implementation-class identity; unmodifiable `Map`s can be value-based, so do not assume stable object identity across constructions.

## 14. When Order Must Be Preserved: `LinkedHashMap` and an Unmodifiable View

`Collectors.toUnmodifiableMap` takes no map supplier and does not promise encounter-order iteration. If business rules want to display **keys in order of appearance**, one clear approach is:

```java
Map<String, Item> ordered = input.stream()
        .collect(Collectors.toMap(
                GroupAndAuditDemo::key,
                Function.identity(),
                (oldValue, next) -> oldValue,
                LinkedHashMap::new));

Map<String, Item> index =
        Collections.unmodifiableMap(
                new LinkedHashMap<>(ordered));
```

This snippet uses the class/record from Section 16. With **sequential, ordered input**, `LinkedHashMap` preserves insertion order here; the result is an unmodifiable view of a **private copy**, so callers retain no alias to the mutable backing map.

**Do not confuse `Collections.unmodifiableMap(original)` with a snapshot if the caller still holds `original`**: an unmodifiable view reflects edits made by others on the backing map. Copying with `new LinkedHashMap<>(original)` in a scope that never leaks the backing reference avoids that risk.

If the desired order is **natural key order**, `LinkedHashMap` is unnecessary; you can use `index.keySet().stream().sorted()` when rendering, or a sorted `Map` structure with its own contract. The fact that `Map.copyOf`/`toUnmodifiableMap` make no ordering guarantees still holds.

### 14.1. Why Not Use `Map.copyOf` to Preserve Order?

`Map.copyOf` produces an unmodifiable `Map`, but iteration order **is not specified to be preserved** like `LinkedHashMap`. Thus the pipeline:

```java
Map.copyOf(ordered)
```

is not a reliable way to keep `ordered`'s iteration order. When order carries business meaning, pick an API with an explicit ordering contract at the consuming layer or an appropriate wrapper.

## 15. When Duplicates Must Be Retained: `groupingBy`

Another scenario: multiple records sharing the same SKU are all valid and the full history must remain visible. A `Map<String,Offer>` with first/last/newest will **drop the other records** from the result. To retain everything, design:

```java
Map<String, List<Offer>> bySku = source.stream()
        .collect(Collectors.groupingBy(
                thisOrStaticKeyMapper));
```

This is a pseudocode snippet; `thisOrStaticKeyMapper` must be replaced with a real `Function`. By default, `Collectors.groupingBy` returns a map and lists that **are not guaranteed unmodifiable**, so freeze both the lists and the map when exposing them as a read-only lookup.

## 16. Second Java 17+ Program: Auditing Duplicates and Retaining Data

Create **`GroupAndAuditDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class GroupAndAuditDemo {
    record Item(String sku, String name, int version) {}

    static String key(Item x) {
        return x.sku().strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        List<Item> input = List.of(
                new Item(" a-1 ", "Old", 1),
                new Item("B-2", "Second", 1),
                new Item("A-1", "New", 2));

        // Retain all rows per canonical key.
        Map<String, List<Item>> groups = input.stream()
                .collect(Collectors.groupingBy(
                        GroupAndAuditDemo::key));

        // Freeze both nested lists and the outer Map.
        Map<String, List<Item>> frozen =
                groups.entrySet().stream().collect(
                        Collectors.toUnmodifiableMap(
                                Map.Entry::getKey,
                                entry -> List.copyOf(
                                        entry.getValue())));

        System.out.println("duplicateKeys="
                + groups.entrySet().stream()
                        .filter(e -> e.getValue().size() > 1)
                        .map(Map.Entry::getKey)
                        .sorted().toList());
        System.out.println("groupA="
                + frozen.get("A-1").size());
        try {
            frozen.get("A-1").add(
                    new Item("A-1", "Third", 3));
        } catch (UnsupportedOperationException ex) {
            System.out.println("nestedWriteBlocked="
                    + ex.getClass().getSimpleName());
        }

        // When encounter-order iteration is genuinely required:
        Map<String, Item> ordered = input.stream()
                .collect(Collectors.toMap(
                        GroupAndAuditDemo::key,
                        Function.identity(),
                        (oldValue, next) -> oldValue,
                        LinkedHashMap::new));

        Map<String, Item> index =
                Collections.unmodifiableMap(
                        new LinkedHashMap<>(ordered));

        System.out.println("orderedKeys="
                + new ArrayList<>(index.keySet()));
    }
}
```

Compile and run:

```bash
javac --release 17 GroupAndAuditDemo.java
java GroupAndAuditDemo
```

Verified output on OpenJDK 24:

```text
duplicateKeys=[A-1]
groupA=2
nestedWriteBlocked=UnsupportedOperationException
orderedKeys=[A-1, B-2]
```

### 16.1. Why Is the Second Example Useful?

- `groupingBy` preserves both `A-1` records in a list rather than picking just one.
- `duplicateKeys` lists the exact keys whose group size exceeds 1, sorted for stable output.
- `List.copyOf` prevents adding or removing from nested lists.
- `toUnmodifiableMap` freezes the outer map (group keys are already unique from `groupingBy`).
- `LinkedHashMap` is the explicit choice when key iteration order must match first appearance in an ordered source.
- `Collections.unmodifiableMap(new LinkedHashMap<>(ordered))` prevents callers from retaining a direct alias to the wrapper's backing map.

**Do not call `groupingBy` an immutable collector automatically.** It becomes frozen only after the copy steps in the example. If `Item` held nested mutable state, deeper copying would still be needed per business contract.

## 17. Comparing `toUnmodifiableMap` with Related Tools

| Tool | Duplicate policy | Mutable result? | Order | When to use |
| --- | --- | --- | --- | --- |
| `toUnmodifiableMap(k,v)` | Fails with `IllegalStateException` | Unmodifiable | Not guaranteed | Building strict lookups |
| `toUnmodifiableMap(k,v,merge)` | Determined by merge function | Unmodifiable | Not guaranteed | Selecting/merging duplicates |
| `toMap(k,v)` | Fails with `IllegalStateException` | No specific mutability guarantee | Not guaranteed | General reduction, processed further |
| `toMap(k,v,merge,supplier)` | Determined by merge function | Depends on `mapFactory` and contract | Can use `LinkedHashMap` | Need custom map type/order |
| `groupingBy(key)` | Groups into `List` | Not guaranteed unmodifiable by default | Map iteration unguaranteed | Retaining all duplicates |
| `Map.ofEntries(...)` | Fails with `IllegalArgumentException` | Unmodifiable | Not guaranteed | Manually constructing `Map` from entries |
| `Map.copyOf(map)` | Input `Map` already has unique keys | Unmodifiable copy/snapshot of mappings | Not guaranteed | Freezing an already-built `Map` |
| `Collections.unmodifiableMap(map)` | Input `Map` already has unique keys | Unmodifiable **view** | Per backing `Map` | Wrapping a view; beware aliases to original map |

Note that `Collectors.toMap` states "no guarantees on type, mutability, serializability, or thread safety" in the API docs; many HotSpot builds use `HashMap`, yet **never rely on that detail as a contract** when code requires a specific `Map` type.

### 17.1. Can `Map.copyOf` Be Used After `toMap`?

Yes:

```java
Map<String, Offer> tmp = source.stream()
        .collect(Collectors.toMap(
                keyMapper, valueMapper,
                mergeFunction));

Map<String, Offer> readOnly = Map.copyOf(tmp);
```

This is a schematic snippet needing corresponding variables. Is `Map.copyOf` from Java 10? **Yes** — `Map.copyOf` was also introduced in Java 10, and here it is useful when you need an intermediate mutable `Map` build/transform step before freezing. If no separate intermediate `Map` is needed, `toUnmodifiableMap` is more concise.

**Important:** `Map.copyOf` does not deep-copy values, nor does it guarantee iteration order. And if `tmp` contains a null key or value (when allowed by its implementation), `copyOf` will reject it.

### 17.2. Can the Map Be Modified After Collecting?

Not with `toUnmodifiableMap`. If the application needs incremental updates, pick a mutable structure with proper synchronization, or build a fresh snapshot and publish it. Do not attempt to cast the resulting `Map` to `HashMap` to call mutators: the implementation type is unguaranteed and remains unmodifiable.

## 18. Efficient and Safe Lookups in Applications

After building the index:

```java
Offer selected = index.get("A-1");
```

This statement is a snippet within a scope having `index` and `Offer`.

### 18.1. Lookups Must Use the Same Canonicalization

If the index was built with uppercasing and stripping, queries must apply the exact same logic:

```java
String queryKey = rawSku.strip()
        .toUpperCase(Locale.ROOT);
Offer selected = index.get(queryKey);
```

If the build stored canonical `"A-1"` while queries pass `" a-1 "`, `Map.get` does not normalize automatically and returns `null`. Prefer **a single shared utility/service method** to canonicalize both inserts and lookups, rather than copy-pasting two functions that can drift apart later.

### 18.2. Missing Keys Are Not Duplicates

A key absent during `get` is different from a duplicate key during `collect`. You can use:

```java
Offer selected = index.getOrDefault(
        key, defaultOffer);
```

or:

```java
Optional<Offer> selected =
        Optional.ofNullable(index.get(key));
```

These are snippets; define default/`Optional` semantics explicitly. Do not use `getOrDefault` to "resolve duplicates," because duplicates were already handled **when building the `Map`**.

### 18.3. Keys Should Not Contain Mutable State

If a key is `record CompositeKey(String tenant, String sku)` with immutable fields, `equals/hashCode` lookups remain stable. If a POJO with a mutable ID field is used as a key and that ID is later mutated, the `Map` may fail to locate the entry even though the `Map` itself is unmodifiable.

### 18.4. Is the Index Truly "Constant Time"?

`Map.get` is typically very fast with hash-based implementations, yet **the API does not guarantee** strict O(1) lookup time under every condition or structure; performance depends on implementation, key size, hashing/collisions, CPU/cache, and target workload. Benchmark on realistic data when lookups sit on a hot path.

## 19. Input Error Handling and Duplicate-Reporting Responsibility

A reliable import pipeline might look like:

```text
  Source records (CSV/API/DB)
          |
          v
  Validate required fields & domain invariants
          |
          v
  Canonicalize key consistently
          |
          v
  Group/audit duplicates (if details are needed)
          |
          v
  Apply explicit business duplicate policy
          |
          v
  Collect toUnmodifiableMap
          |
          v
  Validate size/expected keys and publish snapshot
```

**Pre-production questions:**

- If there are 5 duplicates of a key, do you want 1 error, 5 warnings, or all 5 kept?
- If duplicates share the same version but have different prices, by what rule do you choose or reject?
- If keys are case-sensitive strings, are you sure uppercasing is safe?
- If the source has a blank SKU, do you drop, reject, or use an approved fallback key?
- If the policy is last-wins, does the source system guarantee encounter order?
- If the stream runs in parallel, is the merge function deterministic and thread-safe?
- If a value is mutable, who is permitted to mutate it after the index is published?
- If the lookup must reload, do you have snapshot versioning and atomic publication?

### 19.1. Do Not Swallow Errors Just "So the Program Doesn't Crash"

For data required to be unique, catching `IllegalStateException` and returning an empty `Map` in production can cause the system to return silently wrong results. Convert the failure into a **validation failure** with source context, metrics, and controlled handling. Any fallback must be an explicitly approved policy (such as retaining the previous valid snapshot).

### 19.2. Counting Duplicates Properly Without Merge Side Effects

You can use `groupingBy` and filter `group.size() > 1`, as in `GroupAndAuditDemo`. Note that on very large data volumes, grouping and retaining all values can consume significant RAM; if you only need counts, use a `counting` collector or a controlled pass. Do not choose a structure that retains every value when the service only needs duplicate counts.

### 19.3. Validate Before Publishing a Snapshot

Build the resulting `Map` in a local variable, verify output conditions such as `size` and required keys, and only then publish it to other threads. If collection or validation fails, keep the old snapshot; never publish a partially constructed `Map` and mutate entries incrementally, because the unmodifiable API is not designed for that.

## 20. Testing: Happy Path, Duplicates, Nulls, Mutability, Order, and Parallelism

For `LookupPolicyDemo`, the following test cases can be checked:

| Test case | Input | Expectation |
| --- | --- | --- |
| Unique keys | `A-1`, `B-2` | Map size 2, each key lookup correct |
| Strict duplicate | `A-1`, `A-1` | `IllegalStateException` at `collect` |
| Normalization collision | `" a-1 "`, `"A-1"` | Same canonical key, handled per policy |
| First wins | `a:1` then `a:2` | `a -> 1` on ordered sequential source |
| Last wins | `a:1` then `a:2` | `a -> 2` on ordered sequential source |
| Higher version | Version 1 then 2 | Version 2 selected |
| Same version conflicting payload | Two non-equivalent values | Error or approved tie policy |
| Sum | Two values of 1 | `a -> 2` |
| Mapper returns null key | `kMapper -> null` | `NullPointerException` |
| Mapper returns null value | `vMapper -> null` | `NullPointerException` |
| Merge function returns null | Same key twice | Mapping removed per `Map.merge` |
| Unmodifiable | `put/remove/clear` | `UnsupportedOperationException` |
| Source list mutated | Add element after `collect` | Snapshot does not gain new entry |
| Mutable value | Mutate nested `List` via alias | Outer map does not block deep mutation |
| Iteration order | Multiple keys | Do not assert order when using `toUnmodifiableMap` |
| Parallel | With duplicates | Choose associative/deterministic policy, compare result |
| Empty input | `Stream.empty()` | Empty unmodifiable `Map` |
| Source has null element | `null Offer` | Domain validation or clear mapper exception |
| Invalid SKU | Blank/missing key | Reject or apply explicit input policy |
| Huge data / collisions | Many long/dup keys | Measure memory/throughput, protect data sources |

### 20.1. JUnit 5 Unit Test Example (Illustrative, Not Standalone)

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class LookupTest {
    @Test
    void duplicateWithoutMergeThrows() {
        var input = List.of("x", "x");
        assertThrows(IllegalStateException.class,
            () -> input.stream().collect(
                Collectors.toUnmodifiableMap(
                    Function.identity(), s -> 1)));
    }

    @Test
    void mergeAndImmutability() {
        Map<String, Integer> map =
                List.of("x", "x").stream().collect(
                        Collectors.toUnmodifiableMap(
                                Function.identity(), s -> 1,
                                Integer::sum));
        assertEquals(2, map.get("x"));
        assertThrows(UnsupportedOperationException.class,
                () -> map.put("y", 3));
    }
}
```

**This is a test class for a project with a JUnit Jupiter dependency**, and cannot compile with the JDK alone unless JUnit 5 is on the classpath/module path. The `LookupPolicyDemo` and `GroupAndAuditDemo` programs above are the standalone dependency-free Java 17+ files.

### 20.2. Do Not Assert Exact Exception Messages

Rather than matching the full text of `IllegalStateException`, test the **exception type**, the offending input key, or your own diagnostic payload. JDK message wording can change across releases while the duplicate-failure semantics stay the same.

### 20.3. Do Not Assert `Map.toString()` Order

Use:

```java
assertEquals(Map.of("A-1", 1, "B-2", 2), result);
```

when `result` has type `Map<String,Integer>` and the goal is equality. `Map.equals` compares mappings independently of iteration order. Do not write string snapshot tests like `"{A-1=1, B-2=2}"` unless you intentionally sorted before formatting.

### 20.4. Test Records with Same-Version Ties

If a policy uses `maxBy` solely by version, two values with the same version can compare as equal under the comparator even when their payloads differ. Write a test with two records having the same version and different labels/prices, and verify the system **rejects** or tie-breaks intentionally. Never label an order-dependent outcome as "guaranteed latest."

## 21. Performance and Operations

### 21.1. Data Footprint

A lookup `Map` has memory footprint for keys, values, map structure, and metadata; the pipeline also uses an intermediate accumulator. Do not assume `toUnmodifiableMap` allocates exactly one object and nothing else. Implementations can vary across JDKs.

For millions of records, consider:

- Available RAM and rebuild frequency.
- Whether input is streamed or loaded entirely into a `List`.
- Key length and canonicalization cost.
- Duplicate ratio and value object size.
- Whether full histories or only the latest entries are needed.
- Concurrency during updates and publication.
- Container/heap limits when old and new snapshots coexist.
- Whether fast-changing data belongs in an external database/index rather than in-process memory.

### 21.2. Snapshot Maps Are Not for Concurrent In-Place Updates

An unmodifiable `Map` is well suited for **read-mostly configuration/reference data**. If sources change every second, rebuilding the whole `Map` can be expensive; depending on the case, use mutable/concurrent state with an explicit contract or publish batched snapshots.

Never take a `ConcurrentHashMap` and call it "immutable" just because the application does not currently call `put`. A concurrent map is a different structure with different semantics.

### 21.3. When Using Parallel Streams

Do not add `parallel()` simply because input is large. Combining partial maps and invoking merges can add overhead; source ordering can affect first/last policies and side effects. Benchmark with your real workload, JDK, and CPU/memory configuration, and verify output equality across multiple runs.

### 21.4. When Keys Come from Untrusted External Sources

Enforce length limits and allowed charsets for SKUs; validate canonical forms; never assume any arbitrary string can serve as an authorization key. Post-normalization collisions can let one tenant or user overwrite another tenant's record if the key omits tenant identity. When isolation is needed, use an immutable composite key `record Key(String tenantId, String sku)` with each component normalized per policy.

A merge policy must **never accidentally grant precedence to lower-trust source data**. When data comes from two systems with different trust levels, list/arrival order is not an access-control mechanism.

## 22. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`toUnmodifiableMap` drops duplicates automatically." | The 2-argument overload throws `IllegalStateException` |
| "The 3-argument overload automatically picks the latest version." | It simply runs the `mergeFunction` **you provide** |
| "Duplicate means `keyA == keyB`." | Duplicates are determined by `equals`/`hashCode` of the `Map` key |
| "Different raw SKUs guarantee distinct keys." | Canonicalization can create collisions |
| "All SKUs should be uppercased." | Depends on domain; case-sensitive IDs must not be folded arbitrarily |
| "`Locale.ROOT` handles all Unicode identity." | Other normalization and domain rules may still apply |
| "`oldValue` is always the element with the earliest timestamp." | Not guaranteed when input is unordered |
| "`(left,right)->left` is always business-first." | Depends on merge order and appropriate encounter semantics |
| "`(left,right)->right` always picks the newest version." | No; it picks the right value without inspecting versions |
| "`maxBy` on version handles ties automatically." | Equal versions need explicit tie-breaking or rejection |
| "`null` keys/values will be stored in the `Map`." | Throws `NullPointerException` |
| "Merge lambda returning `null` means skip the new value." | `Map.merge` can **remove the mapping** |
| "The final `Map` is a `HashMap` with fixed iteration order." | Implementation and order are not guaranteed |
| "Unmodifiable `Map` means immutable values." | An unmodifiable `Map` does not deep-freeze value objects |
| "`Function.identity()` deep-copies each value." | Retains the exact references |
| "`Map.copyOf` preserves `LinkedHashMap` insertion order." | Not guaranteed |
| "`Collections.unmodifiableMap` is always a snapshot." | It is a view; the backing `Map` can still change |
| "`toUnmodifiableMap` has an overload accepting a `mapSupplier`." | No; use 4-arg `toMap` then wrap/copy |
| "`groupingBy` automatically returns immutable nested lists." | No; freeze them if needed |
| "`Collectors.toMap` always returns a mutable `HashMap` per API." | The API makes no guarantee on concrete type or mutability |
| "`Map.of` duplicates throw `IllegalStateException`." | Factory `Map.of` duplicates throw `IllegalArgumentException` |
| "Parallel streams always give deterministic merge order." | Merge policy must satisfy reduction and ordering requirements |
| "Subtraction is a valid merge because the code runs." | Non-associative; different groupings can yield different results |
| "Adding an element to the source list adds it to the lookup." | Collector produces a result `Map`, not a live view of the `List` |
| "An unmodifiable `Map` is a live thread-safe dynamic database." | It is a read-only snapshot; dynamic updates need a different lifecycle |
| "Catching the duplicate exception and returning an empty `Map` is safe." | Can mask data corruption and produce wrong lookups |
| "All duplicates should be dropped to save RAM." | History may need to be preserved via `groupingBy` |
| "One microbenchmark proves parallel is always faster." | Requires real data, overhead analysis, and multiple runs |

## 23. Exercises with Solutions

### Exercise 1 — Strict Overload

A stream has two records yielding the same key `"X"`; using `Collectors.toUnmodifiableMap(k,v)`. What is the outcome?

**Answer:** terminal `collect` throws `IllegalStateException`; no result `Map` is produced.

### Exercise 2 — Null Key

`keyMapper` returns `null` for one record. Does the collector store `null -> value`?

**Answer:** no; `toUnmodifiableMap` rejects null keys and throws `NullPointerException`.

### Exercise 3 — Null Value

`valueMapper` returns `null`. Can this represent a "deleted record"?

**Answer:** not directly; mapped null values are rejected. If the domain has tombstones, model a value with a deleted status or use a separate pipeline.

### Exercise 4 — Merge Function Returning `null`

Stream `["a","a","a"]`, `valueMapper` returns `1`, merge lambda always returns `null`. What is `get("a")` in the sequential demo?

**Answer:** `1`; the second item deletes the mapping, and the third inserts it again. **Not** a "keep old value" policy.

### Exercise 5 — First Wins

Ordered stream `["a:1","a:2"]`, merge `(old,next) -> old`, value for key `"a"`?

**Answer:** `"1"` under sequential ordered reduction.

### Exercise 6 — Last Wins

Same stream, merge `(old,next) -> next`, value?

**Answer:** `"2"`. It does not inspect version or timestamp.

### Exercise 7 — Latest Version

Records `X,v=3` and `X,v=5`, merge picks max version. Result?

**Answer:** the version-5 value, assuming `keyMapper` yields the same canonical key and no other ties/conflicts exist.

### Exercise 8 — Same Version, Different Payload

Two values both have version 5 yet different prices; business policy requires each version to be consistent. What should you do?

**Answer:** report a conflict/validation failure instead of silently choosing the higher price or later item.

### Exercise 9 — Canonicalization

Do `" a-1 "` and `"A-1"` become the same key after `strip().toUpperCase(Locale.ROOT)`?

**Answer:** yes, both become `"A-1"`. Duplicates must be handled after the mapper.

### Exercise 10 — Key Comparison

Two `new String("X")` instances have identical content; `==` is `false` while `equals` is `true`. Does the collector treat them as duplicates?

**Answer:** yes, because `Map` key equality uses `equals`.

### Exercise 11 — Unmodifiable

Once the result `Map` is built, call `put("C-3", offer)`. Result?

**Answer:** `UnsupportedOperationException`. Build a new snapshot when mappings need updating.

### Exercise 12 — Mutable Value

A value object holds a mutable `List<String>`; does `toUnmodifiableMap` automatically make that list immutable?

**Answer:** no. Create nested immutable snapshots such as `List.copyOf` and use immutable value semantics.

### Exercise 13 — Ordering

A stream has encounter order `A`, `B`, `C`. Can you assert `map.keySet().toString()` returns `[A,B,C]` with `toUnmodifiableMap`?

**Answer:** no. The API does not guarantee iteration order; sort for display or use `LinkedHashMap` under an explicit contract.

### Exercise 14 — Ordered Map

You want to preserve insertion order with first-wins on duplicate keys. What is a reasonable approach?

**Answer:** `Collectors.toMap(k,v,merge,LinkedHashMap::new)` on an ordered stream, then wrap a private copy with `Collections.unmodifiableMap` if read-only is required.

### Exercise 15 — Parallelism

Is merge `(a,b) -> a - b` suitable for parallel reduction?

**Answer:** no; subtraction is non-associative, so different groupings can yield different results.

### Exercise 16 — Aggregation

Two rows share the same SKU with quantities 2 and 3; merge sums them. Final value?

**Answer:** 5, provided values stay within numeric bounds and do not overflow when using `Math.addExact`.

### Exercise 17 — Auditing All Duplicates

You need to know all duplicate keys and every colliding record. Should you use first-wins and discard the rest?

**Answer:** no. Use `groupingBy` to retain `List` values per key, or run a separate audit/validation pass before building the lookup.

### Exercise 18 — Mutable View

`Collections.unmodifiableMap(backing)` was created; other code still holds mutable `backing` and calls `put` on it. Can the view change?

**Answer:** yes, the view reads through to the backing `Map`. Copy to a private backing map before wrapping if a snapshot is needed.

### Exercise 19 — Map Factory

You want to control the map type in `toUnmodifiableMap`. Is there a four-argument overload taking a supplier?

**Answer:** no. Use the `toMap` overload with a `mapFactory`, then freeze or wrap according to the desired contract.

### Exercise 20 — Thread Safety

An unmodifiable `Map` is published to multiple threads, but values contain a mutable nested list. Are all readers guaranteed to see an immutable snapshot?

**Answer:** no. Freeze nested state and safely publish the snapshot; the outer `Map` does not block mutations inside values.

### Exercise 21 — Empty Stream

What does `Stream.<String>empty().collect(Collectors.toUnmodifiableMap(Function.identity(),Function.identity()))` return?

**Answer:** an empty unmodifiable `Map`. No duplicates, no null mappings.

### Exercise 22 — Different Exceptions

`Map.of("x",1,"x",2)` and `Stream.of("x","x").collect(toUnmodifiableMap(...))` both have duplicates. Do they throw the same exception class?

**Answer:** no. Factory `Map.of` throws `IllegalArgumentException`; the two-argument collector overload throws `IllegalStateException`.

### Exercise 23 — Query Normalization

The index stores key `"A-1"`, yet a user looks up `" a-1 "`. Why can `get` return `null`?

**Answer:** `Map.get` does not invoke the key mapper; the same canonicalization logic must be applied at both build and lookup time.

### Exercise 24 — Safe Policy

A dataset contains the same SKU across two different tenants. Using SKU alone as the key with last-wins can cause what bug?

**Answer:** one tenant overwriting another tenant's data. Include tenant identity in a composite key and validate ownership/policy.

## 24. Pre-Production Checklist for Lookup Tables

1. **Have you defined what the key is and the scope in which it is unique?**
2. Do import and lookup share the exact same canonicalization logic?
3. Are case-sensitive vs. case-insensitive rules explicitly defined?
4. Are whitespace, blank strings, and null source fields handled?
5. Are you aware canonicalization can introduce new duplicates?
6. Are `equals`/`hashCode` verified on custom key types?
7. Are mutable keys or mutating fields used in `hashCode` avoided?
8. Is `toUnmodifiableMap(k,v)` used whenever duplicates are truly errors?
9. Is a clear `mergeFunction` defined whenever duplicates are permitted?
10. Is first/last distinguished from newest version/timestamp?
11. Is tie-breaking or conflict detection in place when versions are equal?
12. Are merge callbacks free of side effects and shared mutable state?
13. Do you avoid returning `null` from `mergeFunction` when intending only to skip a value?
14. Is it understood that null returns from `keyMapper`/`valueMapper` trigger NPE?
15. Are null source elements validated before collecting?
16. Are duplicate counts/issues recorded when auditing is required?
17. Is a failed `collect` distinguished from a valid empty `Map`?
18. Do tests avoid asserting `Map` iteration order on `toUnmodifiableMap`?
19. Are keys sorted or is `LinkedHashMap` used when order matters?
20. Is it clear `Collections.unmodifiableMap` is a view rather than an automatic copy?
21. Are nested values/lists frozen when an immutable graph is needed?
22. Are records or immutable key/value objects used appropriately?
23. Is the snapshot safely published to reader threads?
24. Is atomic replacement in place when reloading the lookup?
25. Is business identity protected against cross-tenant collisions?
26. Are memory footprint and build latency checked on real data?
27. Were sequential vs. parallel benchmarked rather than assuming parallel is faster?
28. Is the merge operator associative and deterministic per domain rules?
29. Do tests/code avoid relying on `HashMap` implementation or class identity?
30. Are happy path, strict dup, valid merge, conflict, null, order, immutability, and parallel tested?
31. Is it tested with JDK 17+ using APIs introduced in Java 10?
32. Is the duplicate policy documented so readers do not assume "last wins"?
33. Is lookup missing-key policy separated from build duplicate policy?
34. Are source, revision, and checksum recorded if the index is critical config/reference data?

## 25. Summary

**`Collectors.toUnmodifiableMap` (Java 10+)** is a direct way to convert a `Stream<T>` into an unmodifiable `Map<K,V>` lookup table. With the **two-argument** overload, duplicate keys per `equals` throw **`IllegalStateException`** — appropriate when unique keys are an invariant to enforce. With the **three-argument** overload, `mergeFunction` defines duplicate resolution: first/last, max version, sum, or another controlled decision.

Three critical caveats: **(1)** key canonicalization can create collisions; **(2)** mapped null keys/values are rejected, while a merge callback returning `null` can delete a mapping per `Map.merge`; **(3)** an unmodifiable `Map` does not guarantee iteration order, does not deep-freeze mutable values, and is not a live mutable index.

To build reliable lookup tables in real applications: define canonical keys, establish a business duplicate policy, use comparators with tie/conflict handling, keep merge functions pure and associative, audit with `groupingBy` when all records must be retained, verify results by key independently of `Map` order, and safely publish an appropriate immutable snapshot. When **all** duplicates must be preserved, use `groupingBy` plus freezing lists/maps; when **insertion order** is required, use `LinkedHashMap` under an explicit contract.

### Official Current References

- [Java SE 21 — Collectors.toUnmodifiableMap, both overloads](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html)
- [Java SE 21 — Map and Map.merge](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html)
- [Java SE 21 — Oracle guide: Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html)
- [Java SE 21 — Collections.unmodifiableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html)
- [Java SE 21 — Map.copyOf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map))
- [Java SE 21 — Collector contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collector.html)
- [Java SE 21 — BinaryOperator.maxBy](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/BinaryOperator.html)
- [Java SE 21 — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Java SE 17 — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html)
- [Java SE 17 — List.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
