# Testing `equals`, `hashCode`, and Using Records as Keys in Java

> **Context:** Java 14 → *Hands-On Practice* → **Testing `equals`, `hashCode`, and Using Records as Keys**. Records were first introduced in **Java 14 as a preview**, and became **standard in Java 16 (JEP 395)**. This lesson uses **currently supported Java 17+ syntax**, requiring no `--enable-preview` or legacy APIs. The focus is on **self-verifying equality/hashing contracts**, testing `HashMap`/`HashSet`, and handling pitfalls when components have mutable state.

## 1. Practice Objectives and Expected Outcomes

After this lesson, you should be able to write and run checks proving that:

1. Two records of the **same record class** with equivalent components return `true` for `equals` and produce the same value for `hashCode`.
2. Using an equivalent record that is a **different object instance** as a `HashMap` key still retrieves the value; `HashSet` recognizes the duplicate.
3. Records **do not automatically guarantee deep immutability**: mutable arrays and collections can break assumptions about stable keys.
4. For array components, a record's default `equals` performs **array reference comparison**, not element-by-element comparison.
5. Proper key design uses **validation/normalization in the canonical constructor**, defensive copying when necessary, and synchronized overrides of **`equals` + `hashCode`** if non-default semantics are needed.
6. Edge cases easily overlooked—such as `null`, `double` `NaN`, `+0.0`/`-0.0`, and limitations of `HashMap` and `TreeMap`—are properly tested.
7. You can distinguish when a test is **guaranteed true** by the Java contract versus when output is merely accidental behavior of a particular JVM/`HashMap` instance.

**The main exercise** is `RecordKeyChecks.java`, runnable with `javac --release 17`. The check suite uses `check(...)`, which explicitly throws `AssertionError` if a condition fails—**without** depending on the `-ea` JVM flag.

## 2. What Members Does a Record Actually Generate?

Short example:

~~~java
record UserKey(String tenant, long id) { }
~~~

According to the Java Language Specification (JLS) §8.10, a record carries a **fixed component list**. Unless you declare replacements explicitly:

- Corresponding component fields are `private final`.
- Accessors `tenant()` and `id()` are generated.
- A canonical constructor initializes the components.
- `equals(Object)`, `hashCode()`, and `toString()` are derived from **component values**.
- The record class is `final` and cannot be subclassed via `extends`; it can still `implements` interfaces.

`final` fields ensure **component references or primitive values cannot be reassigned after initialization**, but **do not** automatically make referenced objects *deeply immutable*.

### Comparison with an ordinary class

~~~java
// Roughly equivalent illustration of the basic value API,
// NOT a byte-for-byte representation of compiler-generated code.
final class UserKeyClass {
    private final String tenant;
    private final long id;

    UserKeyClass(String tenant, long id) {
        this.tenant = tenant;
        this.id = id;
    }

    String tenant() { return tenant; }
    long id() { return id; }

    @Override
    public boolean equals(Object other) {
        return other instanceof UserKeyClass k
                && java.util.Objects.equals(tenant, k.tenant)
                && id == k.id;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(tenant, id);
    }
}
~~~

This class illustrates the **boilerplate reduction records provide**; it does not claim the record compiler emits this exact code. The JLS does not guarantee a specific hashing algorithm or comparison order in the auto-generated implementation. If you need durable keys, rely on the **contract**, rather than copying a hash number from a previous JDK run.

## 3. The `equals` and `hashCode` Contract

### 3.1. `equals`: equal values do not mean the same object

~~~java
record Point(int x, int y) { }

// Inside a method:
Point a = new Point(2, 3);
Point b = new Point(2, 3);
Point c = new Point(2, 4);

System.out.println(a == b);      // false: different objects
System.out.println(a.equals(b)); // true: same record class and components
System.out.println(a.equals(c)); // false: different y
~~~

This is an illustrative snippet with `record Point` and statements inside a method; the complete standalone program is in Section 5.

Standard properties of `Object.equals` that must hold:

| Property | What to verify |
| --- | --- |
| Reflexive | `a.equals(a) == true` |
| Symmetric | `a.equals(b) == b.equals(a)` |
| Transitive | If `a.equals(b)` and `b.equals(c)`, then `a.equals(c)` |
| Consistent | When relevant values do not change, the result stays the same |
| Non-null | `a.equals(null) == false` |

Record-generated `equals` checks **same record class** and equality of **all component fields**. Two records of different classes are not automatically equal merely because their field names and component values match.

**Notable detail:** default `equals`/`hashCode` read **component fields directly**, rather than calling accessors that you might override. If you customize an accessor to return a value different from the field, you can break the natural invariant: constructing a new record from the old record's accessors yet having it not `equals` the old record. Therefore, avoid accessors that "distort" displayed values unless there is a very clear reason.

### 3.2. `hashCode`: equal objects must have the same hash, but the converse does not hold

Required invariant:

~~~text
a.equals(b) == true
           =>
a.hashCode() == b.hashCode()
~~~

**The converse does not hold.** Two unequal objects can still **have the same `hashCode`** (*hash collision*). The contract does not require hashes to be unique or formatted as strings to serve as identifiers.

Do not test by asserting a **hardcoded hash number** such as `key.hashCode() == 123456`, because how a record combines component hashes can differ across implementations and JDK versions. Assert the **relationship** between hashes of equivalent objects.

If you override `equals` yourself and forget to override `hashCode` consistently, `HashMap`/`HashSet` can misbehave even though the program still compiles.

### 3.3. How `HashMap` and `HashSet` use both

`HashMap` uses hash information to organize entries and uses equality to identify matching keys. A record generating proper `equals`/`hashCode` is a **very convenient choice** for keys with stable state.

~~~java
record OrderKey(String region, long orderId) { }

// Inside a method:
java.util.Map<OrderKey, String> cache = new java.util.HashMap<>();
cache.put(new OrderKey("VN", 7), "FOUND");

String result = cache.get(new OrderKey("VN", 7));
// result is "FOUND" because the new key is equivalent to the original key.
~~~

You do not have to pass the **exact original key instance** to look up a value. However, if a key contains mutable state that changes its equality/hash after insertion into the map, behavior under the `Map` contract **is no longer guaranteed**.

`HashSet` behaves similarly: two records with equal values are treated as duplicates; size increases only when a value not yet present according to the equality contract is added. `HashMap` does not guarantee iteration order, and `HashSet` does not use order to evaluate equality.

## 4. Important JLS Details When Testing Records

According to Java 25 JLS §8.10.3:

- For a **reference component**, equality is derived from the component value's `equals` (handling `null` appropriately). For example, `String` and `List` use equality defined by their classes.
- For a **primitive component**, equality corresponds to `compare(...) == 0` on the respective wrapper class; this is especially important for `float`/`double`.
- `hashCode` from component hashes: reference components use the hash of the referenced object (or zero for `null`); primitive components use the appropriate wrapper hash.
- Default `equals`/`hashCode` **read component fields directly**, not developer-customized accessors.
- The JLS mandates consistency of the generated methods, but **does not require a specific hash-combining algorithm**; do not assume hash values follow a hardcoded formula.

### 4.1. Arrays: reference equality, not deep equality

~~~java
record ArrayKey(int[] values) { }

// Inside a method:
ArrayKey first = new ArrayKey(new int[] {1, 2});
ArrayKey second = new ArrayKey(new int[] {1, 2});

System.out.println(first.equals(second)); // false
~~~

Both arrays contain the same two numbers but are **different objects**, because `int[]` does not override `Object.equals` by content. Generated record `equals` therefore does not call `Arrays.equals`. An array's hash is also based on identity/inherited object behavior, not `Arrays.hashCode(int[])`.

**Do not try to fix this with `Objects.equals(first.values(), second.values())`**: for `int[]`, `Objects.equals` still delegates to the array's reference-based `equals`. To compare contents, use `Arrays.equals` and corresponding hashing, along with defensive copies.

### 4.2. `double` and `float`: `NaN` and signed zero

Given record:

~~~java
record Measurement(double value) { }
~~~

`new Measurement(Double.NaN).equals(new Measurement(Double.NaN))` returns **true**; `new Measurement(+0.0).equals(new Measurement(-0.0))` returns **false**. This follows record wrapper-comparison semantics, not primitive `double` `==` comparison (where `NaN == NaN` is false and `+0.0 == -0.0` is true).

Especially when using a measurement containing `double` as a key, understand how equality distinguishes **±0** and treats **NaN** as equal under record rules. If your business logic wants `-0.0` and `+0.0` normalized, decide that in the constructor or use another value type as the identifier.

### 4.3. `null` and component types

An ordinary record **does not automatically forbid null** for reference components. If you want non-null keys, add `Objects.requireNonNull(...)` in the canonical constructor. Do not assume the `record` keyword validates data automatically.

Two records having `null` in the same component can still be equal if the remaining components are equivalent; that does not resolve whether `null` is acceptable **from a business standpoint**.

## 5. Complete Practice Exercise: `RecordKeyChecks.java`

The entire example below compiles with **`javac --release 17`** on JDK 17+. It tests both normal cases and cases that easily make keys unstable.

**File: `RecordKeyChecks.java`**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RecordKeyChecks {
    record UserKey(String tenant, long id) {
        UserKey {
            tenant = Objects.requireNonNull(tenant, "tenant")
                    .strip().toLowerCase(Locale.ROOT);
            if (id <= 0) {
                throw new IllegalArgumentException("id must be positive");
            }
        }
    }

    record ScoresKey(int[] scores) { }

    record SafeScoresKey(int[] scores) {
        SafeScoresKey {
            scores = Objects.requireNonNull(scores, "scores").clone();
        }

        @Override
        public int[] scores() {
            return scores.clone();
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof SafeScoresKey other
                    && Arrays.equals(scores, other.scores);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(scores);
        }
    }

    record MutableTagsKey(List<String> tags) { }

    record FrozenTagsKey(List<String> tags) {
        FrozenTagsKey {
            tags = List.copyOf(tags);
        }
    }

    record Measurement(double value) { }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        UserKey a = new UserKey(" Tenant-A ", 7);
        UserKey b = new UserKey("tenant-a", 7);
        UserKey c = new UserKey("TENANT-A", 7);
        UserKey different = new UserKey("tenant-a", 8);

        check(a != b, "different object references");
        check(a.equals(a), "reflexivity");
        check(a.equals(b) && b.equals(a), "symmetry");
        check(a.equals(b) && b.equals(c) && a.equals(c),
                "transitivity");
        check(!a.equals(different), "different id");
        check(a.hashCode() == b.hashCode(), "equal hashes");

        Map<UserKey, String> users = new HashMap<>();
        users.put(a, "ACTIVE");
        check("ACTIVE".equals(users.get(b)), "HashMap lookup");

        Set<UserKey> unique = new HashSet<>();
        unique.add(a);
        unique.add(b);
        unique.add(c);
        check(unique.size() == 1, "HashSet dedup");
        System.out.println("recordEquals=" + a.equals(b));
        System.out.println("equalHash=" + (a.hashCode() == b.hashCode()));
        System.out.println("mapLookup=" + users.get(b));
        System.out.println("setSize=" + unique.size());

        ScoresKey rawA = new ScoresKey(new int[]{4, 5});
        ScoresKey rawB = new ScoresKey(new int[]{4, 5});
        check(!rawA.equals(rawB), "array uses reference equality");
        System.out.println("arrayRecordEquals=" + rawA.equals(rawB));

        int[] input = {4, 5};
        SafeScoresKey safeA = new SafeScoresKey(input);
        SafeScoresKey safeB = new SafeScoresKey(new int[]{4, 5});
        Map<SafeScoresKey, String> scores = new HashMap<>();
        scores.put(safeA, "SAVED");
        check(safeA.equals(safeB), "content equality");
        check(safeA.hashCode() == safeB.hashCode(), "content hash");
        input[0] = 99;
        safeA.scores()[0] = 77;
        check(safeA.scores()[0] == 4, "defensive copying");
        check("SAVED".equals(scores.get(safeB)), "stable array key");
        System.out.println("safeArrayEquals=" + safeA.equals(safeB));
        System.out.println("safeArrayLookup=" + scores.get(safeB));

        List<String> inputTags = new ArrayList<>(List.of("x"));
        MutableTagsKey mutable = new MutableTagsKey(inputTags);
        int hashBefore = mutable.hashCode();
        Map<MutableTagsKey, String> risky = new HashMap<>();
        risky.put(mutable, "RISK");
        inputTags.add("y");
        check(hashBefore != mutable.hashCode(), "hash changed");
        System.out.println("mutableHashChanged=" +
                (hashBefore != mutable.hashCode()));

        FrozenTagsKey frozen = new FrozenTagsKey(inputTags);
        Map<FrozenTagsKey, String> stable = new HashMap<>();
        stable.put(frozen, "STABLE");
        inputTags.add("z");
        check(frozen.tags().equals(List.of("x", "y")),
                "snapshot not altered");
        check("STABLE".equals(
                stable.get(new FrozenTagsKey(List.of("x", "y")))),
                "frozen lookup");
        System.out.println("frozenTags=" + frozen.tags());
        System.out.println("frozenLookup=" +
                stable.get(new FrozenTagsKey(List.of("x", "y"))));

        check(new Measurement(Double.NaN).equals(
                new Measurement(Double.NaN)), "NaN equality");
        check(!new Measurement(+0.0).equals(
                new Measurement(-0.0)), "signed zeros differ");
        System.out.println("nanEquals=" +
                new Measurement(Double.NaN).equals(
                        new Measurement(Double.NaN)));
        System.out.println("signedZerosEqual=" +
                new Measurement(+0.0).equals(new Measurement(-0.0)));
        System.out.println("allChecksPassed");
    }
}
~~~

### 5.1. Compile and Run

Place the file in a separate practice directory and run:

~~~bash
javac --release 17 -encoding UTF-8 RecordKeyChecks.java
java RecordKeyChecks
~~~

**Exact stdout verified on JDK 24 targeting Java 17:**

~~~text
recordEquals=true
equalHash=true
mapLookup=ACTIVE
setSize=1
arrayRecordEquals=false
safeArrayEquals=true
safeArrayLookup=SAVED
mutableHashChanged=true
frozenTags=[x, y]
frozenLookup=STABLE
nanEquals=true
signedZerosEqual=false
allChecksPassed
~~~

Both compile and run steps exited with **exit code 0** in the test environment. `--enable-preview` is not required for Java 17+ because records are a standard feature.

If you alter an invariant in the code and a `check(...)` condition fails, the program throws **`AssertionError`** with the check description; this is an active check, not merely printing results for manual inspection.

### 5.2. What do the test groups prove?

| Group | Assertion | Meaning |
| --- | --- | --- |
| Basic equality | `a.equals(a)`, symmetry/transitivity, different id | Equality contract |
| Matching hash | `a.hashCode() == b.hashCode()` | Equal records must share the same hash |
| HashMap | `users.get(b) == "ACTIVE"` by content check | Equivalent key retrieves mapping |
| HashSet | `unique.size() == 1` | a, b, c after normalization collapse to one key |
| Array default | `!rawA.equals(rawB)` | Array components do not compare content by default |
| Safe array | `safeA.equals(safeB)`, matching hash, lookup | Properly overridden `equals`/`hashCode` and cloning |
| Mutable list | `hashBefore != mutable.hashCode()` | Mutable component can alter the hash |
| Immutable snapshot | `frozen.tags()` and lookup after mutating original list | `List.copyOf` keeps snapshot and hash stable in the example |
| Floating-point | NaN equals NaN, +0 differs from -0 | Record wrapper `compare` semantics |

**Important note:** the program **does not** assert `risky.get(mutable) == null` after mutation. When a key's hash changes, the Map contract no longer guarantees the lookup outcome; for certain hash buckets or collisions, the lookup might accidentally still find the entry. A general test should only assert that **the hash changed** and that **using a mutable key violates the contract**.

## 6. Normalizing Keys in the Canonical Constructor

In the code, `UserKey` has a compact canonical constructor:

~~~java
record UserKey(String tenant, long id) {
    UserKey {
        tenant = java.util.Objects.requireNonNull(tenant, "tenant")
                .strip().toLowerCase(java.util.Locale.ROOT);
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
    }
}
~~~

This is **valid Java 17+**, with no need to directly assign `this.tenant`/`this.id` inside the compact constructor. After the compact constructor body runs, the normalized parameter values are used to initialize the component fields per record rules.

**Why is this useful for Map keys?**

- `new UserKey(" Tenant-A ", 7)` and `new UserKey("tenant-a", 7)` have the exact same internal representation.
- `new UserKey("TENANT-A", 7)` also has the same representation thanks to `Locale.ROOT`.
- `tenant` cannot be null; `id` must be positive per the example's requirements.
- Generated `equals`/`hashCode` suffice; no manual equality logic is needed.

**Business warning:** normalization should only be applied when your project's **identifier definition** genuinely permits it. A case-sensitive account code must not be automatically lowercased, as doing so could erroneously merge distinct entities. `strip()` removes Unicode whitespace per Java rules, not every invisible character; establish a clear policy.

### 6.1. Why not normalize in the accessor?

Example of a style you should avoid for keys:

~~~java
// ILLUSTRATION OF BAD STYLE: do not use for key design.
record BadView(String code) {
    @Override
    public String code() {
        return code.toLowerCase(java.util.Locale.ROOT);
    }
}
~~~

Generated `equals`/`hashCode` still use the **original `code` field**, not the lowercased `code()`. If the internal field stores `"ABC"`, a copy created via `new BadView(original.code())` stores `"abc"`; the two records are then unequal by field even though the accessor shows the same value.

**Solution:** normalize in the canonical constructor before storing the field, so the accessor returns the exact state used for equality. In a value object, getter behavior and equality should honor the copy invariant stated in the JLS.

## 7. Two Most Dangerous Traps with Map Keys: Mutable Arrays and Collections

### 7.1. Record holding a reference to a mutable array

~~~java
record ScoresKey(int[] scores) { }
~~~

The record has a `final` component field, yet **the array's contents can still change**:

~~~java
int[] raw = {10, 20};
ScoresKey key = new ScoresKey(raw);
raw[0] = 99;           // Mutates the array inside the record!
key.scores()[1] = 88;  // Default accessor returns the original reference.
~~~

The snippet above must be placed inside a method where `ScoresKey` is in scope. `final` keeps only the **`scores` reference** constant, not the array contents. With default identity-based `equals`/`hashCode`, **mutating array elements does not necessarily change the key's hash**, yet it allows internal state to change and makes **content-based** key semantics unattainable. Do not say that **every** array mutation changes a record's default hash: for arrays, the default hash is tied to identity.

**If you need content-based array equality**, you must actively replace both `equals` and `hashCode` with synchronized `Arrays.equals`/`Arrays.hashCode`.

### 7.2. Defensive copying on **both input and output**

The `SafeScoresKey` code in the example does three things:

1. **Constructor clone:** `scores = scores.clone();` prevents callers from mutating the stored array via the old reference.
2. **Accessor clone:** `public int[] scores() { return scores.clone(); }` prevents callers from using the getter to mutate the internal array.
3. **Override both methods:** `Arrays.equals(scores, other.scores)` and `Arrays.hashCode(scores)` base equality and hashing on array **contents**.

**Cloning only in the constructor while the accessor returns the array directly is insufficient**, because clients can still mutate via `key.scores()[i]`. **Overriding only `equals` while keeping the default hash is also insufficient**, because two records with distinct array instances of identical contents would compare equal in custom `equals` while having different default hashes.

**Limitation:** cloning a one-dimensional primitive array gives a proper content snapshot. For multidimensional arrays or arrays containing mutable objects, `clone()` is only a **shallow copy**; design appropriate deep copying or immutable elements.

### 7.3. Collections: record field is `final`, yet `List` can mutate

~~~java
record MutableTagsKey(java.util.List<String> tags) { }
~~~

An `ArrayList` computes `equals` and `hashCode` from its **element contents**. Therefore, if a caller adds an element after the record is already used as a `HashMap` key, **the record's hash code can change**.

Example from Section 5:

~~~java
List<String> inputTags = new ArrayList<>(List.of("x"));
MutableTagsKey key = new MutableTagsKey(inputTags);
int before = key.hashCode();

inputTags.add("y");
boolean changed = before != key.hashCode(); // true in the demo
~~~

**Note:** these lines are illustrative inside a method with appropriate imports; in the main program, `changed` is verified with `check`. Do not rely on `HashMap.get` specifically returning `null` after mutation: per the `Map` specification, behavior is undefined when a key is mutated in a manner that affects equality while it remains inside the Map.

### 7.4. Immutable snapshot with `List.copyOf`

~~~java
record FrozenTagsKey(java.util.List<String> tags) {
    FrozenTagsKey {
        tags = java.util.List.copyOf(tags);
    }
}
~~~

`List.copyOf` creates (or reuses) an **unmodifiable** list representing a snapshot of current contents. If the input is an `ArrayList<String>` and you subsequently mutate the input, the record keeps the original list. Because `String` is also immutable, the example key's structure remains stable and `HashMap` lookups using an equivalent `FrozenTagsKey` continue to work.

**Do not claim `List.copyOf` deep-copies everything.** It does not deep-clone individual elements; a `List<MutablePerson>` can still hold objects whose `equals`/`hashCode` change over time. It also **forbids null elements**, so nullable data must be validated or given an appropriate representation.

### 7.5. Principles for safe key design

- Prefer components of type `String`, `long`, `UUID`, `enum`, and immutable value objects with consistent equality/hashing.
- For collections, take an immutable snapshot of the container and **ensure elements are also stable**.
- For arrays, consider converting to an immutable list when semantically appropriate, or explicitly write `equals`/`hashCode` with defensive copying.
- Do not place time-dependent components, mutable counters, unstable caches, or shared mutable data structures inside keys.
- If an object changes from a business standpoint, **create a new key** and update the Map through controlled operations rather than mutating an existing key's state.

## 8. When Overriding `equals`, Think About `hashCode` at the Same Time

Records permit explicit `equals`, `hashCode`, and `toString` implementations, but you must preserve the contract. An easy-to-make bug:

~~~java
// ILLUSTRATION OF BROKEN DESIGN: overriding only equals.
record BrokenCodeKey(String code) {
    @Override
    public boolean equals(Object obj) {
        return obj instanceof BrokenCodeKey other
                && code.equalsIgnoreCase(other.code);
    }
}
~~~

This compiles; however, generated `hashCode` still uses the raw `code` value and does not know you wanted case-insensitive comparison. Two objects with `code` `"A"` and `"a"` are treated as equal by custom `equals` while having different hashes, **violating the contract**.

**Recommended fix**: normalize in the compact canonical constructor and **do not override** `equals`/`hashCode` if that matches the business definition. If you truly want custom equality, define **both**:

~~~java
record CaseInsensitiveCodeKey(String code) {
    CaseInsensitiveCodeKey {
        java.util.Objects.requireNonNull(code, "code");
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof CaseInsensitiveCodeKey other
                && code.equalsIgnoreCase(other.code);
    }

    @Override
    public int hashCode() {
        return code.toLowerCase(java.util.Locale.ROOT).hashCode();
    }
}
~~~

**This illustrates a policy for code strings only**; `String.equalsIgnoreCase` and `toLowerCase(Locale.ROOT)` have Unicode edge-case differences. Do not take this formula as **universal proof** that every pair deemed equal by `equalsIgnoreCase` has the exact same lowercased representation across all Unicode characters. For a truly airtight contract, **choose one consistent canonical normalization policy**, use the same canonical form in `equals` and `hashCode`, or restrict input character sets per business rules (such as ASCII codes).

Therefore, **for important keys**, prefer `UserKey` normalized **once in the constructor**. That is the simplest way to guarantee `equals` and `hashCode` see the exact same stable state.

**Reviewer rule:** never approve an `equals` override without carefully inspecting `hashCode`; never use a hash function inconsistent with the equality semantics.

## 9. Structured Testing: What to Assert and What Not to Assert

### 9.1. Sound tests

| Scenario | Assertion to use |
| --- | --- |
| Reflexivity | `a.equals(a)` |
| Symmetry | `a.equals(b) == b.equals(a)` |
| Transitivity | If `a≈b` and `b≈c`, then `a≈c` |
| Different component | `!a.equals(different)` |
| Equal hash | `a.equals(b)` and `a.hashCode() == b.hashCode()` |
| Equivalent lookup | `map.put(a,"v"); map.get(b).equals("v")` |
| Dedup | `HashSet.add(a)` then `HashSet.add(b)` leaves size unchanged |
| Array content | With custom equality: `Arrays.equals(...)` and matching hash |
| Mutable component | Prove hash changes or equality changes when input is mutated |
| Defensive copy | Mutating input/getter output does not change stored key contents |
| Floating-point | NaN == NaN per record; +0 differs from -0 |
| Validation | Constructor rejects null/invalid id per contract |
| Data-based copy | `r.equals(new R(r.c1(), ..., r.cn()))` if accessors are consistent |

### 9.2. Unreliable tests

- Asserting a **fixed `hashCode` integer** across JDKs or JVM executions.
- Asserting that **two unequal keys must have different `hashCode`s**: hash collisions are legal.
- Asserting **`HashMap` iterates in insertion order**: there is no ordering guarantee.
- Asserting **`HashMap.get` must return `null`** after a key is mutated: behavior is outside the contract and can accidentally vary by bucket.
- Asserting records are always **deeply immutable** merely because fields are `final`.
- Asserting keys with the same `toString()` are necessarily equal; `toString` is for description, not equality.
- Asserting every `TreeMap<Record,...>` works out of the box: records **do not automatically implement `Comparable`**.
- Using Java `assert` and forgetting `-ea`, causing tests to be skipped at runtime; `check`/JUnit assertions are explicit choices.

### 9.3. How to organize tests if using JUnit

Test suites should generally split test methods cleanly:

1. `equalRecordsHaveEqualHashes`: a, b, c with identical canonical values.
2. `equalKeyRetrievesHashMapValue`: put and get using distinct object instances.
3. `duplicateValueIsOneHashSetEntry`: insert multiple equal values.
4. `defaultArrayRecordIsReferenceBased`: distinct array references are not equal.
5. `safeArrayDefensiveCopy`: mutating input and accessor clones does not affect key.
6. `mutableListIsUnsuitableAsKey`: mutation changes hash/equality.
7. `canonicalConstructorRejectsInvalidKey`: null, non-positive id.
8. `floatingPointEdgeCases`: NaN, signed zeros.
9. `caseInsensitivePolicyConsistent`: canonicalization uniquely determines key meaning.
10. `mutationOfExternalSourceDoesNotChangeFrozenKey`: snapshot stays intact.

Here, the program uses `check(...)` to provide a **self-contained runnable test suite with zero dependencies**. For a JUnit project, convert these cases into `@Test` methods and **JUnit Jupiter** assertions matching your build's dependency version, but **do not** copy the standalone compile commands above to a JUnit file without adding JUnit dependencies.

### 9.4. Property-based and multi-value testing

Some equality bugs only surface with Unicode data, nulls, boundary numbers, or normalized inputs. Worthwhile extended checks include:

- Generating varied strings differing in case and whitespace within the application's allowed character range.
- Generating positive IDs and invalid IDs to exercise the constructor.
- For a collection of records, asserting that whenever `a.equals(b)`, their hashes are equal.
- Testing large numbers of record keys in a `HashMap` to detect unexpected duplicate collisions from the key definition; do not rely on iteration order.
- Testing collection snapshots after mutating source data.
- Testing null constraints and special `double` values.
- Testing concurrency with appropriate tools if maps are shared across multiple threads.

## 10. Other Limitations When Using Records as Keys

### 10.1. `HashMap` vs. `TreeMap`

`HashMap` uses `hashCode` and `equals`. `TreeMap` uses **comparison ordering** via `Comparator` or `Comparable`; records **do not automatically implement `Comparable`**.

Example:

~~~java
record CustomerKey(long id, String region) { }

// Inside a method:
java.util.Map<CustomerKey, String> map = new java.util.TreeMap<>(
        java.util.Comparator.comparingLong(CustomerKey::id)
                .thenComparing(CustomerKey::region));

map.put(new CustomerKey(3, "VN"), "ok");
~~~

**Important:** with `TreeMap`, the comparator must be consistent with equality if you want `Map` semantics compatible with the key's `equals`. If the comparator only compares `id` and omits `region`, `new CustomerKey(3,"VN")` and `new CustomerKey(3,"US")` can be treated as the same key slot even though generated `equals` says they differ.

### 10.2. `ConcurrentHashMap` does not fix mutable keys

`ConcurrentHashMap` is appropriate when multiple threads share a map under concurrent collection semantics; it **does not** stabilize a key containing a mutable list. Key hashing and equality must still remain consistent.

Note that `HashMap` is not synchronized by default; if multiple threads perform structural updates, synchronization or a concurrent map is required. Using a record as a key **does not automatically make `HashMap` thread-safe**.

### 10.3. Do not use hash codes as persistent identifiers

`hashCode()` is not a unique ID, and has no numeric-value immutability guarantee across JDK versions or separate processes. Do not use it as a database primary key, checksum, cryptographic content hash, or data exchanged between services.

If you need a stable external ID, use **normalized components** or a dedicated identifier/schema. For example, `UserKey(tenant,id)` can be serialized as two versioned fields instead of storing `UserKey.hashCode()` as a customer code.

### 10.4. `toString` and security

Generated `toString` includes representations of **all components**. Using a record with secrets, access tokens, or sensitive data and logging the key can accidentally leak information. Do not design keys carrying secrets merely for convenience, and do not log `key.toString()` in uncontrolled production environments.

### 10.5. Records are not mandatory all-purpose DTOs

A record is an excellent **value carrier** when state is genuinely described by its components. If a business entity has identity independent of frequently changing fields, complex lifecycle/authorization rules, or requires class inheritance, do not force everything into a record key full of mutable fields. Distinguish **entity identity** from a snapshot of current data.

## 11. Code Review Scenarios: What Is Wrong and How to Fix It?

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Two records have the same text yet `equals=false` | Different record classes, unnormalized, different null/whitespace | Clarify identity and canonicalization policy |
| `map.get(new Key(...))` returns `null` | Wrong components, mutable key, mismatched equals/hash semantics | Test with contract-equal keys, check state and hash stability |
| Two arrays have identical content yet keys are unequal | Arrays use identity equality | `Arrays.equals`/`hashCode` + defensive copies, or immutable representation |
| Changing array element via accessor doesn't change default hash | Default array hash uses identity; state is still mutable | Do not mistake this for a content-based key; clone input/output |
| Mutating List element changes hash | List is mutable and hash is content-based | `List.copyOf`/immutable snapshot, control elements |
| Overrode `equals` yet Map lookup fails | `hashCode` inconsistent with equality | Sync both methods or canonicalize once |
| Unexpected NaN/signed zero comparison | Record primitives use wrapper comparison semantics | Test NaN and ±0.0, choose normalization |
| `TreeMap` throws class cast error | Record is not comparable | Provide consistent `Comparator` or implement `Comparable` |
| Tests pass when assertions are disabled | `assert` is off by default | Use `check`/JUnit or pass `java -ea` intentionally |
| Depending on fixed hash value | JLS guarantees no specific hash algorithm | Assert equal => same hash, never literal numbers |
| Record holds unmodifiable `List` yet nested objects mutate | `List.copyOf` is shallow | Snapshot elements or choose immutable element types |
| Logging key leaks data | `toString` generated from components | Avoid secrets in keys, restrict logging, consider custom safe representation |

**Preferred debugging approach:** print (in a safe environment) the record class name and **component values**, compare `equals`, check hash relationships, and inspect mutations and the map container itself. Do not guess the cause from a single hash number.

## 12. Pre-Release Checklist for a Record Key

- [ ] Clearly defined **key identity** and which components participate in equality.
- [ ] Record uses stable Java 17+ syntax, requiring no Java 14 preview flags.
- [ ] Generated `equals`/`hashCode` match the semantics of every component.
- [ ] Tested **reflexive, symmetric, transitive, null, and equal hashes**.
- [ ] Tested `HashMap.put/get` with **two distinct instances that are equal**.
- [ ] Tested `HashSet` duplicate behavior.
- [ ] Component values and hashes remain **stable** throughout the key's lifetime.
- [ ] If normalization is needed, performed it in the canonical constructor with an explicit policy.
- [ ] If using arrays, decided between **identity or content equality** and handled defensive copies.
- [ ] If using collections, ensured data is an immutable snapshot with stable elements.
- [ ] If overriding `equals`, overrode `hashCode` consistently per semantics.
- [ ] Tested floating-point NaN and signed zeros if `float`/`double` components exist.
- [ ] Did not assert exact hash integers, `HashMap` iteration order, or Map behavior after mutation.
- [ ] If using `TreeMap`, provided a `Comparator`/`Comparable` consistent with equality.
- [ ] If using concurrent maps, selected appropriate structure/synchronization.
- [ ] Did not persist `hashCode` as a long-term ID or log record keys containing secrets.

## 13. Self-Practice Exercises

1. Create `record Point(int x,int y)` and verify `==` differs from `equals`; write reflexive/symmetric/transitive checks.
2. Create `Map<UserKey,String>`, put with `new UserKey(" Vn ", 1)`, and get with `new UserKey("vn",1)`. Why does the lookup succeed under the constructor design in Section 5?
3. Add three `UserKey` instances with identical canonical values into a `HashSet`. Predict `size` and verify.
4. Given `record BytesKey(byte[] data)`, are two keys holding two separate arrays with identical bytes equal? Why?
5. Write a defensive-copy constructor and accessor for `byte[]`, override `equals`/`hashCode` with `Arrays.equals`/`hashCode`; test that mutating the original array does not affect the key.
6. Use `record TagsKey(List<String> tags)` holding an `ArrayList`, put it into a `HashMap`, and mutate the list. Why shouldn't you rigidly assert `get(key) == null`?
7. Use `List.copyOf` to snapshot the input list. If elements in the list are mutable objects, what risk remains?
8. Change `UserKey` to skip normalization and observe equality between `"Tenant-A"` and `"tenant-a"`. Which policy is right for your business domain?
9. Given `record Measurement(double value)`, predict the results of comparing two `NaN`s and comparing `+0.0` with `-0.0`.
10. Create a record overriding `equals` case-insensitively while keeping default `hashCode`; verify why it violates the contract and how to fix it via normalization.
11. Use a `TreeMap` with a `Comparator` comparing only `id` and a record `CustomerKey(id,region)`. How are two keys with the same `id` but different `region` treated?
12. Run the full `RecordKeyChecks.java` and then alter an expectation inside `check(...)` to see the test fail automatically without `-ea`.
13. If a record key is logged and has a `secretToken` component, what risks arise from auto-generated `toString`?
14. Write property tests: for every pair of keys where `equals=true`, hashes are equal; for a set with three equal keys `a`, `b`, `c`, `HashSet` size equals 1.

## 14. Authoritative and Current Documentation

- [Oracle Java SE 25 – Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): canonical constructors, accessors, equality/hashCode, and record limitations.
- [JLS Java SE 25 – §8.10.3 Record Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3): rules for generated equals/hash, reference/primitive comparisons, direct field access, and the copy invariant.
- [Oracle Java SE 25 – `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): shallowly immutable value carrier, equality/hash contract.
- [Oracle Java SE 25 – `java.util.Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): warning when mutable keys change in ways affecting `equals`.
- [Oracle Java SE 25 – `java.util.HashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): hash lookup, unguaranteed iteration order, and concurrency constraints.
- [Oracle Java SE 25 – `java.util.Arrays`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): `Arrays.equals`/`Arrays.hashCode` for arrays.
- [Oracle Java SE 25 – `java.util.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.copyOf`, shallow unmodifiable snapshots, and null rules.
- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395): records standardized in Java 16 following Java 14–15 previews.

**Takeaway:** records are a concise way to describe **value-based keys**, not a magic box that makes every component immutable. Tests must prove **equal values ⇒ `equals=true` and equal `hashCode`**, `HashMap`/`HashSet` recognize equivalent keys, and no mutable state silently alters hashes. For arrays, choose content equality and defensive copying explicitly; for collections, take immutable snapshots. **Keeping the equality/hashing contract intact and designing stable keys** matters far more than the lines of code saved by records.