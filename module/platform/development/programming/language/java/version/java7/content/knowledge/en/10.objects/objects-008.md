# Testing the Consistency of `equals`, `hashCode`, and Input Data with `java.util.Objects`

## 1. Context and learning objectives

When an object represents a **value** such as an order code, user key, coordinates, or product details, the question "are two objects equal?" usually cannot be answered using reference comparison `==` alone. Java provides two `Object` methods to define equality and hash codes:

- `boolean equals(Object other)`: determines whether two objects are **equal according to the class's contract**.
- `int hashCode()`: provides a hash code compatible with `equals`, especially important for `HashSet`, `HashMap`, and hash-based structures.

Since **Java 7**, the **`java.util.Objects`** utility class helps express contracts more clearly through `Objects.equals`, `Objects.hash`, `Objects.hashCode`, and `Objects.requireNonNull`. These APIs remain current. This lesson focuses on **how to test correctness**, not only how to write the methods.

A reliable test suite should answer at least five questions:

1. Does `equals` satisfy **reflexivity, symmetry, transitivity, consistency, and non-`null`**?
2. If two objects are equal, are their `hashCode` values guaranteed to be **equal**?
3. Do `HashSet` and `HashMap` handle value-equal objects as expected?
4. Are inputs such as `null`, empty strings, business-rule violations, and valid values handled according to the **defined contract**?
5. Do fields used by `equals`/`hashCode` remain stable while the object resides in a hash-based collection?

**No single `Objects` method automatically proves the entire contract.** You must design diverse test data, run checks, inspect failure cases, and update tests whenever the definition of object identity changes.

## 2. Two levels of equality: reference and value

`==` between two reference variables checks whether they point to **the same object**. `equals` can be overridden by a class to check for **the same logical value**:

```java
String a = new String("same");
String b = new String("same");

System.out.println(a == b);               // false
System.out.println(a.equals(b));          // true
System.out.println(Objects.equals(a, b)); // true
```

This is an **illustrative snippet inside a method** with `import java.util.Objects;`. Calling `new String` twice is done intentionally solely to demonstrate the difference, not as normal string construction to apply in real code.

`Objects.equals(a, b)` handles `null` as follows: if both references are identical (including both `null`), the result is `true`; if the left reference is `null` and the right is non-`null`, it returns `false`; otherwise it uses `a.equals(b)`.

**Important distinction when writing tests:**

```java
Objects.equals(null, null); // true
```

does not mean `null` is an object or that `x.equals(null)` is allowed to return `true`. The `Object.equals` contract specifies that for any non-`null` object `x`, `x.equals(null)` must return `false`.

For an object that has not overridden `equals`, the default `Object.equals` implementation has reference-identity semantics. Merely using `Objects.equals` **does not turn that object into a value-compared object**.

## 3. Five properties that must be tested for `equals`

### 3.1. Reflexive

For a non-`null` reference `x`:

```java
x.equals(x) == true
```

A typical test reads:

```java
check(a.equals(a), "reflexive");
```

In this example, `check` is a custom helper that throws `AssertionError` if the expression is false; its full definition is in section 9. The reflexivity test must use **the object `a` itself**, not a newly created object with equivalent value.

### 3.2. Symmetric

For two non-`null` references, the results of `x.equals(y)` and `y.equals(x)` must be identical:

```java
check(a.equals(b) == b.equals(a), "symmetric");
```

It is especially important to test cases involving **a superclass and a subclass** or two types with a special relationship, because inconsistent use of `instanceof` can make `a.equals(b)` return `true` while `b.equals(a)` returns `false`. Making a value object class `final` is one way to reduce inheritance-related risks when the domain does not require subtyping.

### 3.3. Transitive

If `a.equals(b)` and `b.equals(c)` are `true`, then `a.equals(c)` must be `true`:

```java
check(a.equals(b) && b.equals(c) && a.equals(c),
      "transitive");
```

You need to create **at least three value-equivalent instances**. A common mistake is putting "approximate equality" with pairwise tolerance inside `equals`, causing three close values to violate transitivity. When approximate numeric comparison is needed for calculations, it is usually better to use a separate comparison function rather than making a hash key's `equals` distance-dependent.

### 3.4. Consistent

Multiple calls to `x.equals(y)` with the same relevant data state must return the same result. A minimal test calls it multiple times:

```java
for (int i = 0; i < 3; i++) {
    check(a.equals(b), "consistent");
}
```

Implicit condition: **do not modify fields participating in comparison** during the test. `equals` should not depend on a clock, random numbers, call counters, or changing environmental data not reflected in the contract.

Repeating three times is only a sample check; **it does not prove consistency across every execution path**. Combine scenario tests, implementation reviews, and *property-based testing* when the system has suitable infrastructure.

### 3.5. Non-`null`

For `a != null`:

```java
check(!a.equals(null), "not equal to null");
```

You should also test **unrelated types**:

```java
check(!a.equals("A-1"), "not equal to other type");
```

Do not write `equals` so that it throws `ClassCastException` upon encountering an unfamiliar type; normal implementations should check the type and return `false`. Even though `Objects.equals` avoids invoking methods on a `null` reference, this test is still necessary for **the class's override**.

## 4. The `hashCode` contract: testing what is required and what is not

Core contract:

> If `a.equals(b)` returns `true`, then `a.hashCode() == b.hashCode()` **must** return `true`.

An appropriate test:

```java
check(a.equals(b), "equal values");
check(a.hashCode() == b.hashCode(), "equal objects same hash");
```

Two objects that are unequal under `equals` **are allowed** to have the same `hashCode`. Therefore, the following test is **wrong with respect to contract requirements**:

```java
// Wrong expectation: Java does NOT require hashes to be distinct.
// check(!a.equals(different)
//       && a.hashCode() != different.hashCode(), "different hashes");
```

A hash code is a finite `int`; multiple distinct values can share a hash code (*collision*). A good hashing algorithm aims for reasonably even distribution, yet the Java contract **does not guarantee collision freedom**.

Additionally, `hashCode` must remain consistent across multiple invocations **when relevant data does not change**. A test can verify:

```java
int initialHash = a.hashCode();
check(initialHash == a.hashCode(), "stable hash");
```

### `Objects.hash` and `Objects.hashCode` are not synonymous

- `Objects.hashCode(value)`: if `value` is `null`, returns `0`; if non-`null`, uses `value.hashCode()`.
- `Objects.hash(field1, field2, ...)`: generates a composite hash code from the values, often useful for overriding `hashCode` on value objects.

```java
@Override
public int hashCode() {
    return Objects.hash(id, region);
}
```

**Important condition:** fields used by `equals` must be reflected **consistently** in the hash code. `hashCode` **does not necessarily** have to use every field of `equals` (using fewer fields can increase collisions yet remains valid if it does not break the rule), but it must never rely on a field that can differ between two objects that `equals` treats as equal.

For array fields, do not assume `Objects.hashCode(array)` hashes by array contents; you need `Arrays.hashCode` or `Arrays.deepHashCode` accordingly if `equals` compares array contents.

## 5. Designing a simple value object to test

Suppose `AccountKey` identifies an account using two components:

- `id`: required value, must not be `null` and must not be all whitespace.
- `region`: may be `null` per the business contract.
- Two `AccountKey`s are equal **only when both `id` and `region` are equal**.
- When two keys are equal, their hash codes must be equal.
- After construction, fields participating in comparison **are never reassigned**.

Suitable design:

```java
private static final class AccountKey {
    private final String id;
    private final String region;

    private AccountKey(String id, String region) {
        this.id = Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.region = region;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof AccountKey key)) return false;
        return id.equals(key.id)
                && Objects.equals(region, key.region);
    }

    @Override
    public int hashCode() {
        return Objects.hash(id, region);
    }
}
```

The snippet above is a **nested class inside an outer class**; it is not a standalone file. The complete program is in section 9.

Analysis:

1. `Objects.requireNonNull(id,"id")` from Java 7 rejects `null` directly in the constructor.
2. `String.isBlank()` is from **Java 11** and works on the **Java 17+** baseline; it rejects strings consisting solely of whitespace characters per `isBlank` rules. If the application still runs on older JDKs, use version-compatible validation accordingly.
3. `region` permits `null`, so `Objects.equals(region,key.region)` or an equivalent check must be used.
4. The `instanceof AccountKey key` syntax is **pattern matching** finalized in Java 16+, so the example runs on Java 17+. The fundamental `equals`/`hashCode` rules have long existed and remain valid.
5. Making the class `final` prevents inheritance, avoiding a class of symmetry issues caused by overriding `equals` across subtypes.
6. Both fields are immutable `String`s with `final` references, so values participating in comparison cannot change after construction.
7. `hashCode` uses the exact two components compared by `equals`.

**Why specify the input data contract upfront?** If business rules want `id` to be case-insensitive, or `region` to belong to a valid set of codes, normalization/validation must be defined **before** creating the key and corresponding tests written. Do not assume every `String` should use `trim`/`toLowerCase` or that every `null` is invalid.

## 6. Testing input data: right error type, right time

### 6.1. Testing `null` for required fields

When `id` is required to be non-`null`:

```java
expectFailure(NullPointerException.class,
        () -> new AccountKey(null, "VN"),
        "null id");
```

`expectFailure` is a test helper defined in the program in section 9. `Objects.requireNonNull(id,"id")` catches the error right in the constructor, rather than creating an object in an invalid state that only fails later when `hashCode`/`equals` is called.

**Not every `null` is wrong.** For the `region` field which is allowed to be `null`, the right test is instead:

```java
AccountKey a = new AccountKey("B-2", null);
AccountKey b = new AccountKey("B-2", null);
check(Objects.equals(a, b), "nullable region");
```

Test both the case where one side is `null` and the other has a value to verify the equality relation expresses the contract accurately.

### 6.2. Testing empty or whitespace-only data

If `id` must not be blank:

```java
expectFailure(IllegalArgumentException.class,
        () -> new AccountKey("  ", "VN"),
        "blank id");
```

Here `NullPointerException` expresses a violation of the non-`null` constraint, whereas `IllegalArgumentException` expresses a present parameter that **fails a business rule**. The two exception types serve different purposes. Do not use `Objects.requireNonNull` to replace every kind of validation.

Depending on needs, add tests for `""`, `"  "`, values with tabs/newlines, unusually long strings, Unicode characters, malformed data, and valid boundary values. Do not assume these limits if the API has not defined them.

### 6.3. Fallback values and the risk of masking bad data

`Objects.requireNonNullElse(value,fallback)` was added in **Java 9**:

```java
String name = Objects.requireNonNullElse(null, "guest");
```

This is a way to pick a **non-`null`** value when the contract allows a default. However, **you should not automatically use a default value for a required identifier**: turning every `id == null` into `"unknown"` can cause objects lacking identifiers to be treated as **equal** and deduplicated in a `HashSet` or overwritten in a `HashMap`.

`Objects.requireNonNullElseGet(value,supplier)` (Java 9+) is used when the default value should be computed **only when the input value is `null`**. For data that is `null` by design, you can also keep `null` and handle it with `Objects.equals`; there is no requirement to turn every null into a synthetic string.

### 6.4. Validation does not necessarily belong in `equals`

Place key validation in **constructors, factories, or API boundaries**, rather than waiting for `equals` to detect invalid state. `equals` should be an equality check, not a data-normalization routine causing side effects.

An intentional normalization pattern:

```java
// Illustrative placement in a constructor when the contract specifies
// case-insensitive IDs using locale-independent rules.
String normalized = Objects.requireNonNull(id, "id")
        .toLowerCase(java.util.Locale.ROOT);
```

If normalization is applied, test that `"ABC"` and `"abc"` are handled consistently in **both `equals` and `hashCode`**. At the same time, do not apply this normalization to case-sensitive codes; the business contract decides.

## 7. Testing real behavior with `HashSet` and `HashMap`

Direct checks on `equals` and `hashCode` are not enough to uncover every integration issue. Test an actual usage sequence:

```java
AccountKey a = new AccountKey("A-1", "VN");
AccountKey b = new AccountKey("A-1", "VN");

Set<AccountKey> unique = new HashSet<>();
unique.add(a);
unique.add(b);

check(unique.size() == 1, "set deduplicates");

Map<AccountKey, Integer> index = new HashMap<>();
index.put(a, 42);

check(Objects.equals(index.get(b), 42), "map lookup");
```

These statements sit in the test class in section 9 with matching `import`s. If `a.equals(b)` is true and hashes are compatible, `HashSet` does not retain two separate elements under the equality relation; `HashMap` can retrieve the value using **a new yet value-equal key**.

Why is this test useful?

- It directly tests how the contract is used in practice.
- It catches classes that forgot to override `hashCode` while overriding `equals` (a specific test is not guaranteed to expose every bug, yet is very helpful).
- It demonstrates that two keys with different references can be used interchangeably when the contract permits.

**Do not** test `new HashSet<>(...)` and assert that element order matches insertion order. `HashSet` makes no iteration-order guarantee. Nor should you require two distinct keys to have distinct hash codes.

### Mutating key state

An **intentionally risky** example:

```java
// Illustrative code; supporting classes/methods must be defined by the application.
MutableKey key = new MutableKey("A");
Map<MutableKey, Integer> map = new HashMap<>();

map.put(key, 1);
key.setId("B"); // Mutates data used in equals/hashCode.
// map.get(key) may fail to find the value as expected.
```

If a key's hash code changes after `put`, the key may still reside in the slot computed from its old hash code. Then `get`, `containsKey`, or `remove` may fail to work as intended. No fixed stdout is shown here because behavior depends on the specific `MutableKey` and hash implementation.

**Best practice:** for keys used in hash structures, prefer **immutable** value objects. If mutation must be permitted, do not modify fields participating in `equals`/`hashCode` while the object serves as a key; or construct a new key and intentionally update the map/set.

## 8. Contract bugs worth verifying with negative tests

### 8.1. Overriding `equals` without overriding `hashCode`

```java
final class BadKey {
    private final String id;

    BadKey(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BadKey b
                && Objects.equals(id, b.id);
    }

    // Intentionally does NOT override hashCode().
}
```

This class **intentionally violates** the `equals`/`hashCode` contract when two value-equal instances have different identities. Default `Object.hashCode()` is not guaranteed to be compatible with `BadKey`'s new equality relation. Do not rely on two hash codes matching by coincidence to consider the class correct.

**Fix:** override `hashCode` based on `id`:

```java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

This is the **fix method** to add to `BadKey`. When `id` can be `null`, `Objects.hashCode(id)` returns `0` instead of throwing an error.

### 8.2. Using different field sets in the dangerous direction

Suppose `equals` compares **only `id`**, while `hashCode` hashes both `id` and `region`:

```java
// Violates contract if equals only checks id.
@Override
public int hashCode() {
    return Objects.hash(id, region);
}
```

Two objects with the same `id` and different `region`s are considered equal by `equals`; yet their hash codes can differ. This is a direct violation. A test should construct **two objects equal by definition** that differ in a field outside `equals`, then compare their hash codes.

Conversely, if `equals` compares both fields while `hashCode` only hashes `id`, that does **not necessarily** violate the contract: two equal objects still have the same `id` and the same hash. However, it can cause more collisions. Tests should not enforce the wrong rule that hash must list **every exact field of `equals`**; the mandatory rule is **two equal objects must have the same hash**.

### 8.3. Asymmetry caused by inheritance

A superclass that treats two objects as equal when they share `id`, paired with a subclass requiring `department` to match as well, can make `parent.equals(child)` and `child.equals(parent)` yield different results. Tests must check **both directions**, not just a single call.

When a class represents a value and does not need inheritance, declaring it `final` eliminates one category of risk. If inheritance is required, carefully design the `equals` relation and test across **all interacting object types**.

### 8.4. Comparing arrays by reference when content equality is intended

`Objects.equals(arrayA,arrayB)` for two different arrays still relies on the array's `Object.equals` and typically returns `false`, even when elements are identical:

```java
int[] a = {1, 2};
int[] b = {1, 2};

boolean shallow = Objects.equals(a, b);     // false
boolean deep = Objects.deepEquals(a, b);    // true
```

If a value object holds an array and wants **content** comparison, pair:

```java
java.util.Arrays.equals(data, other.data)
java.util.Arrays.hashCode(data)
```

These two expressions illustrate comparing and hashing **1D array contents** together. For nested object arrays, appropriate `Arrays.deepEquals` and `Arrays.deepHashCode` can be used. `Objects.deepEquals` is a useful utility for comparing two objects that may be arrays, but **one cannot conclude that `Objects.hash(array)` always deep-hashes consistently with `deepEquals`**.

## 9. Complete Java 17+ program: 18 contract checks

The program below is self-contained with the class under test, `check` helper, and `expectFailure` helper. It requires no external test library. When a condition fails, the program throws `AssertionError` and exits with an error, rather than merely printing "failed" and continuing.

Create the file **`ObjectContractTests.java`**:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ObjectContractTests {
    private static int checks;

    private static final class AccountKey {
        private final String id;
        private final String region;

        private AccountKey(String id, String region) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("id must not be blank");
            }
            this.region = region; // region may be null by design.
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof AccountKey key)) return false;
            return id.equals(key.id)
                    && Objects.equals(region, key.region);
        }

        @Override
        public int hashCode() {
            return Objects.hash(id, region);
        }

        @Override
        public String toString() {
            return "AccountKey[id=" + id + ", region="
                    + Objects.toString(region, "(none)") + "]";
        }
    }

    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
        checks++;
    }

    private static void expectFailure(Class<? extends Throwable> type,
                                      Runnable action, String label) {
        try {
            action.run();
        } catch (Throwable failure) {
            if (type.isInstance(failure)) {
                checks++;
                return;
            }
            throw new AssertionError(label + ": wrong exception", failure);
        }
        throw new AssertionError(label + ": no exception");
    }

    public static void main(String[] args) {
        AccountKey a = new AccountKey("A-1", "VN");
        AccountKey b = new AccountKey("A-1", "VN");
        AccountKey c = new AccountKey("A-1", "VN");
        AccountKey different = new AccountKey("A-1", "SG");

        check(a.equals(a), "reflexive");
        check(a.equals(b) && b.equals(a), "symmetric");
        check(a.equals(b) && b.equals(c) && a.equals(c), "transitive");
        for (int i = 0; i < 3; i++) {
            check(a.equals(b), "consistent");
        }
        check(!a.equals(null), "not equal to null");
        check(!a.equals("A-1"), "not equal to other type");
        check(!a.equals(different), "distinct values");
        System.out.println("equals contract: PASS");

        check(a.hashCode() == b.hashCode(), "equal objects same hash");
        check(a.hashCode() == a.hashCode(), "stable hash");
        Set<AccountKey> unique = new HashSet<>();
        unique.add(a);
        unique.add(b);
        check(unique.size() == 1, "set deduplicates");
        Map<AccountKey, Integer> index = new HashMap<>();
        index.put(a, 42);
        check(Objects.equals(index.get(b), 42), "map lookup");
        System.out.println("hash collections: PASS");

        check(Objects.equals(
                new AccountKey("B-2", null),
                new AccountKey("B-2", null)), "nullable region");
        check(!Objects.equals(
                new AccountKey("B-2", null),
                new AccountKey("B-2", "VN")), "null vs value");
        expectFailure(NullPointerException.class,
                () -> new AccountKey(null, "VN"), "null id");
        expectFailure(IllegalArgumentException.class,
                () -> new AccountKey("  ", "VN"), "blank id");
        check(Objects.requireNonNullElse(null, "guest").equals("guest"),
                "default value");
        System.out.println("input validation: PASS");

        System.out.println("sample = " + a);
        System.out.println("checks = " + checks);
    }
}
```

Compile with JDK 17 or higher; `--release 17` confirms the code does not depend on APIs/syntax newer than Java 17:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 ObjectContractTests.java
java ObjectContractTests
```

**Exact stdout:**

```text
equals contract: PASS
hash collections: PASS
input validation: PASS
sample = AccountKey[id=A-1, region=VN]
checks = 18
```

Meaning of the output:

- The `equals contract` group checks key properties across value-equivalent instances, differing-value objects, `null`, and unrelated types.
- The `hash collections` group checks compatible hash codes and meaningful behavior in `HashSet`/`HashMap`, without relying on set iteration order.
- The `input validation` group checks the nullable field, required non-`null` field, and non-blank ID. `expectFailure` only increments the check count if the failure matches the expected exception type.
- The object's `toString` prints values clearly; here it was explicitly overridden. Not every Java class will automatically have such a string representation.
- All **18 checks** pass; if any check fails, the program throws `AssertionError` instead of printing the final PASS summary.

**Limitation of this suite:** A finite dataset cannot prove every property across every possible state. It is an **illustrative standalone test suite** suited for learning and fast execution; production systems should combine dedicated unit tests, generated-data tests, and contract reviews.

## 10. Organizing tests as data tables instead of writing each case ad hoc

With multiple fields like `id` and `region`, build a **test case table**:

| Data 1 | Data 2 | Expected `equals` | Additional checks |
| --- | --- | --- | --- |
| `("A","VN")` | `("A","VN")` | `true` | Both hash codes must match |
| `("A","VN")` | `("A","SG")` | `false` | Do not require hash codes to differ |
| `("A",null)` | `("A",null)` | `true` | `hashCode` does not throw |
| `("A",null)` | `("A","VN")` | `false` | Comparable in both directions |
| `("A","VN")` | `("B","VN")` | `false` | Independent of reference |
| Same object | Itself | `true` | Reflexive |
| An `AccountKey` | `null` | `false` when calling `key.equals(null)` | Does not throw `NullPointerException` |
| An `AccountKey` | A `String` | `false` | Does not throw `ClassCastException` |

Organizing as a table helps catch forgotten cases when adding new fields. If business rules allow region code normalization, add uppercase/lowercase cases, alias codes, or Unicode values per exact rules; do not invent rules before understanding the data model.

For a multi-field class, include at least one test where **only a single field participating in `equals` differs**, ensuring that field is actually inspected. If `equals` omits `region` while `hashCode` still uses `region`, cases with differing regions will expose the inconsistency.

## 11. Advanced testing techniques still valuable today

### 11.1. Property-based testing

Instead of relying solely on a few fixed values, a test suite can **generate many objects** and verify invariants:

```text
For all x:
    x.equals(x) == true

For all x, y:
    x.equals(y) == y.equals(x)

For all x, y, z:
    if x.equals(y) and y.equals(z)
    then x.equals(z)

For all x, y:
    if x.equals(y)
    then x.hashCode() == y.hashCode()
```

This is a **pseudocode test specification**, not executable Java syntax. Property-based testing is useful for generating combinations of `null`, Unicode strings, boundary values, and diverse objects. You need generators that **respect valid data contracts** as well as generators for invalid inputs to test validation. Take care to generate samples containing **many equal pairs**; if every generated value is distinct, implications involving equal objects can pass without testing the critical scenario.

### 11.2. Mutation testing

One way to evaluate test strength is to **intentionally alter the implementation** in a test environment:

- Remove `region` from `equals`.
- Replace `Objects.equals(region,other.region)` with `region.equals(other.region)` to see if `null` tests catch the bug.
- Change the set of fields in `hashCode`.
- Remove an input constraint.
- Make `equals` return different results as call count increases.

A test suite proves its value when contract-breaking changes cause tests to **fail**. Mutation testing does not replace contract analysis; it verifies that tests genuinely detect bugs rather than merely exercising easy branches.

### 11.3. Using JUnit or the project's unit testing framework

The program in section 9 uses `AssertionError` to avoid external dependencies. In a project, each group can be moved into separate tests in the existing framework. The corresponding operations are typically:

```java
// Illustrates JUnit Jupiter syntax; requires appropriate test dependencies.
org.junit.jupiter.api.Assertions.assertEquals(a, b);
org.junit.jupiter.api.Assertions.assertEquals(
        a.hashCode(), b.hashCode());
org.junit.jupiter.api.Assertions.assertThrows(
        NullPointerException.class,
        () -> new AccountKey(null, "VN"));
```

This is an **illustrative snippet depending on an external test library**, not runnable standalone with only the JDK. `AccountKey` must be in scope for the test with a matching constructor. In practice, group test cases with parameterized tests if supported by your project, without adding a framework solely for three simple checks.

### 11.4. Testing contracts after refactoring

Whenever changing `equals` or adding a new field, review everything:

1. Which data defines identity?
2. Are hash codes still compatible?
3. Do keys in `HashMap`/`HashSet` remain immutable?
4. Have `null`/empty input cases changed?
5. Are old and new objects in the system expected to be equivalent?
6. Do any new subtypes, serialization, or data migrations affect the contract?

Tests should express **expected business behavior**, rather than snapshotting a specific numeric hash code from the current version and treating it as a permanently mandated API.

## 12. Does `record` help reduce mistakes?

With Java 16+, a `record` automatically generates `equals`, `hashCode`, and `toString` from its record components:

```java
record AccountKeyRecord(String id, String region) {
    AccountKeyRecord {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
    }
}
```

This is a **Java 17+ example** (requiring `import java.util.Objects;`) and fits when an object primarily stores values. However:

- `record` does not infer business rules: you still must validate `id` and decide whether `region` can be `null`.
- `record` implicitly makes component references `final`, yet if a component is **a mutable list or array**, the object can still be mutated indirectly.
- In particular, for an **array** component, generated `equals` and `hashCode` follow the component's contract, typically based on array reference identity, **not automatically deep-comparing array contents**. If content semantics are desired, remodel or implement intentionally and test both methods.

Thus, records reduce boilerplate and basic mistakes, yet you must still run contract tests and input validation tests. If a project targets Java 7/8, records do not exist; do not use record syntax as compilable examples for those baselines.

## 13. Protecting immutability: don't stop at seeing `final`

A `final` field prevents **reassigning the reference**, not mutating the referenced object. For example:

```java
final class TagKey {
    private final java.util.List<String> tags;

    TagKey(java.util.List<String> tags) {
        this.tags = java.util.List.copyOf(
                Objects.requireNonNull(tags, "tags"));
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof TagKey k
                && tags.equals(k.tags);
    }

    @Override
    public int hashCode() {
        return tags.hashCode();
    }
}
```

This is a **Java 17+ illustrative class** with `import java.util.Objects;`. `List.copyOf` (Java 10+) produces a collection that forbids structural modification via the returned reference and retains an appropriate copy per contract. For immutable `String` elements, this reduces the risk of callers mutating the original list and altering the key's hash. `List.copyOf` **does not deep-copy mutable elements** inside a general list; this example uses `List<String>`, whose elements are also immutable.

If the contract permits `null` elements inside the list, choose a different strategy: `List.copyOf` rejects `null` elements. Do not use it without checking data rules.

An `int[]` field should be **cloned/defensively copied** on input if callers must not mutate the array after passing it into the key. When a getter returns an array, consider copying the output as well. Data participating in `equals`/`hashCode` needs an explicit lifecycle policy.

## 14. Testing mistakes

| Mistake | Consequence | Better testing |
| --- | --- | --- |
| Only testing `a.equals(a)` | Misses symmetry, transitivity, and null bugs | Use at least two or three instances and unrelated types |
| Only testing one direction `a.equals(b)` | Can miss subclass discrepancies | Test both `a.equals(b)` and `b.equals(a)` |
| Skipping `hashCode` because `equals` works | `HashSet`/`HashMap` can fail | Compare hashes of equal pairs and test collections |
| Forcing unequal objects to have distinct hashes | Imposes a requirement Java never guarantees | Allow hash collisions |
| Hardcoding an exact hash number across all JDKs | Couples tests to unnecessary implementation details | Check invariants, not hardcoded hashes |
| Using `==` to test value objects | Only checks reference identity | Use `equals`/`Objects.equals` |
| Calling `Objects.equals` and assuming the class override needs no tests | Does not fix a broken implementation | Test the class's contract |
| Skipping `null` data because it "never happens" | Risk from input, integrations, or API changes | Test valid and invalid inputs per contract |
| Checking only that some exception was thrown, not its type | Can miss errors thrown with the wrong exception type | Assert the exact expected exception type |
| Skipping empty or whitespace-only string checks | Objects constructed in invalid states | Test boundary values and validation |
| Replacing `null` ID with a shared default unintentionally | Distinct keys can become conflated | Reject null when ID is required |
| Using a mutable object as a hash key and then mutating it | Key cannot be looked up properly | Prefer immutable keys, test immutability |
| Only testing hash directly without `HashMap`/`HashSet` | Misses integration bugs | Test insertion, lookup, and deduplication |
| Believing `record` validates all data automatically | Records can still hold invalid values | Add constructor validation and tests |
| Thinking `final List` is deeply immutable | Callers can mutate list or elements if uncopied | Defensive copy per contract |
| Using a single test run to claim absolute proof | Does not cover all paths | Combine reviews, multi-case tests, and property-based tests |

## 15. Self-practice exercises and answers

### Exercise 1 — Distinguishing hash values from equality

Two objects `a` and `b` are **unequal under `equals`** yet share the same `hashCode`. Is the contract violated?

**Answer:** No. Hash collisions are valid. The mandatory rule is **if `equals` is `true`, hashes must match**, with no reverse requirement.

### Exercise 2 — Evaluating a broken implementation

```java
final class User {
    String id;
    String group;

    @Override
    public boolean equals(Object other) {
        return other instanceof User u
                && Objects.equals(id, u.id);
    }

    @Override
    public int hashCode() {
        return Objects.hash(id, group);
    }
}
```

**Question:** What risk do two `User` instances with the same `id` but different `group` values create?

**Answer:** `equals` considers them equal because it only checks `id`, yet `hashCode` also includes `group`, which can differ. When hash codes differ, the contract is violated. Fix `hashCode` to depend only on `id`, or update `equals` to also inspect `group` per business rules, then test both cases.

### Exercise 3 — Checking symmetry

A superclass considers two objects with the same `id` equal; a subclass compares an additional field. Which check must be tested?

**Answer:** Create a superclass object and a subclass object with matching data, and verify both `parent.equals(child)` and `child.equals(parent)`; results must match. If the contract cannot be preserved with inheritance, consider separating value types or making the class `final`.

### Exercise 4 — `null` input for a required key

A constructor receives `null` for `id` and assigns the default `"unknown"` before constructing the key. Why must you be cautious?

**Answer:** Every input missing an `id` can turn into the same `"unknown"` key, causing unintended deduplication or data overwrites in hash collections. If `id` is required, it is more appropriate to reject the input with `Objects.requireNonNull` and test the exact exception type.

### Exercise 5 — An array participating in the contract

`int[] a = {1,2}; int[] b = {1,2};`. When these two arrays should be equal by contents, what should be used in `equals` and `hashCode`?

**Answer:** Use `Arrays.equals(a,b)` and `Arrays.hashCode(a)`; do not use a hash based on the array's own identity. If the array could be mutated by callers, defensively copy it so the hash never changes while the object is used as a key.

### Exercise 6 — Why test `HashMap`?

Two `AccountKey` instances with different references share the same `id` and `region`. After `map.put(a,42)`, what should `map.get(b)` do?

**Answer:** If `a.equals(b)` is `true` and `hashCode` is compatible, `map.get(b)` must find `42`. This test verifies real-world application of the contract, not just comparing a hash number.

### Exercise 7 — Is property-based testing sufficient when generated data is always distinct?

If a generator produces thousands of keys with **no equal pairs at all**, is testing `a.equals(b) ⇒ a.hashCode()==b.hashCode()` trustworthy?

**Answer:** Not enough. The premise is almost always false, so the test can pass without ever checking the crucial case. The generator must deliberately produce pairs with different references yet equal values, as well as null cases, distinct values, and triples for transitivity checks.

### Exercise 8 — `Objects.equals` and `equals(null)`

Why is `Objects.equals(null,null)` `true`, whereas `new AccountKey("X",null).equals(null)` must be `false`?

**Answer:** `Objects.equals` is a utility comparing **two references**, where both being `null` is treated as referentially equivalent. In contrast, `Object.equals` is invoked on **an actual object**; the contract requires that object not to equal `null`.

## 16. Checklist before shipping a value object to production

- [ ] Clearly defined **which fields determine equality** per business rules and which fields may be `null`.
- [ ] `equals` satisfies reflexivity, symmetry, transitivity, consistency, and `x.equals(null) == false`.
- [ ] `hashCode` is consistent with the fields/contract of `equals`; never require distinct objects to have distinct hashes.
- [ ] Tested multiple instances with **different references yet equal values**.
- [ ] Tested cases **differing by one field**, `null`, and unrelated types.
- [ ] Tested `HashSet`, `HashMap`, and key immutability while stored.
- [ ] Tested `null`, empty, boundary validation, and exact exception types in constructors/factories.
- [ ] Managed mutable data participating in the contract via defensive copies or explicit immutability policies.
- [ ] Reviewed `equals`, `hashCode`, and tests upon any change to data model, inheritance, or normalization.
- [ ] Used Java 9/10/11/16/17 APIs/syntax matching the project's baseline.

## 17. Summary

Testing object contracts does not stop at seeing `equals` return true for one pair of values. In modern Java, check **all five properties of `equals`**, the **equal implies same hash** rule, actual behavior in `HashSet`/`HashMap`, and how the object reacts to **valid and invalid inputs**. `java.util.Objects` utilities from Java 7 such as `Objects.equals`, `Objects.hash`, and `Objects.requireNonNull` keep implementations concise, but do not replace contract design and testing.

A trustworthy value object has **clear comparison semantics, compatible hash codes, early input validation, and stable state when used as a key**. The Java 17+ program in section 9 demonstrates 18 directly runnable checks; in larger projects, this can be expanded into unit tests, parameterized tests, and property-based testing following these exact invariants.