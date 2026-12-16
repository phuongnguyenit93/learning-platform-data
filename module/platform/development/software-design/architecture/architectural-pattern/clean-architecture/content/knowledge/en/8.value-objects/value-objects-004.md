# Designing Immutability, Equality, and Consistent hashCode

## 1. What Problem Do Value Objects Solve in Clean Architecture?

In Clean Architecture, the inner rings hold **business policies** and must stay independent of HTTP frameworks, ORMs, databases, or external SDKs. A **Value Object** is a way to express a domain concept right in the inner ring: a course code, an amount of money, a time interval, or a set of choices is identified by **its value and semantics**, rather than a separate object identity.

For example, two course codes created from `"clean-101"` and `"CLEAN-101"` can be treated as the same code if the business specifies that course codes are case-insensitive. Conversely, two enrollment records with identical data are not necessarily the same **entity**: they may carry two distinct identities and lifecycles.

A well-designed Value Object satisfies three closely related requirements:

1. **Immutability:** after valid initialization, the state that determines the value does not change.
2. **Value equality:** two objects with the same business meaning are compared by value, regardless of whether they share the same memory address.
3. **Hash consistent with equality:** if two objects are equal according to `equals()`, they must produce the same `hashCode()`, so they behave properly in `HashMap`, `HashSet`, and hash-based structures.

After this lesson, learners will be able to design Java classes or `record`s representing Value Objects; normalize and validate data at initialization time; implement `equals`/`hashCode` correctly; avoid pitfalls with mutable collections, arrays, and numeric types; write equality-contract tests; and keep Value Objects on the policy side when wiring controllers, database adapters, use cases, and the composition root.

## 2. Distinguishing Value Objects from Entities

| Criterion | Value Object | Entity |
| --- | --- | --- |
| How it is identified | By business-meaningful value | By stable identity throughout its lifecycle |
| Examples | `CourseCode("CLEAN-101")`, `Money(VND, 50000)` | `Course` with `courseId`, `Enrollment` with `enrollmentId` |
| Mutability | Usually immutable; changes by creating a new value | State can mutate through business behavior |
| Comparison | Two instances with the same value are equal | Two entities with the same ID can be the same entity even when attributes differ |
| Scope of rules | Validating/normalizing the value and behavior of that value itself | Protecting rules, state, and lifecycle of a business object |

Example:

~~~text
Course A: id = 17, code = CourseCode("CLEAN-101")
Course B: id = 29, code = CourseCode("CLEAN-101")

A and B are two different entities because their ids differ.
A.code and B.code are two equal Value Objects per the course code policy.
~~~

An **entity ID** can also be wrapped into a Value Object, such as `CourseId(UUID)`. Two `CourseId`s with the same UUID are equal by value; the `Course` entity uses that ID to maintain identity. Do not confuse having a Value Object represent an ID with the entity itself becoming a Value Object.

### When Should You Create a Value Object?

A data type may warrant a Value Object if:

- It has **distinct business meaning**, such as monetary amounts paired with currency, course codes with formatting rules, or contact emails per product policy.
- It has **invariants** that must be upheld everywhere it is used: no nonsensical states like an empty code or a date range ending before it starts.
- It has **custom comparisons and operations**: adding money of the same currency, determining whether two normalized codes are equal, or computing overlaps between time intervals.
- Using raw `String`, `long`, or `double` makes it easy for developers to mix up parameter order or units.

There is no need to create a class for every `String` in the system. Before adding an abstraction, identify the actual policy it encapsulates.

## 3. The Contract of equality and hashCode

In Java, if you define a Value Object as an ordinary class, the default `Object.equals()` compares identity, and the default `Object.hashCode()` does not reflect domain value semantics. Both methods must be overridden based on **the exact same chosen value attributes**.

### 3.1. Five Properties of equals

By the `equals` contract, for non-null references `x`, `y`, `z`:

| Property | Meaning | Example |
| --- | --- | --- |
| **Reflexive** | `x.equals(x)` is true | A `CourseCode` equals itself |
| **Symmetric** | `x.equals(y)` and `y.equals(x)` yield the same result | Both comparison directions of normalized codes |
| **Transitive** | If `x=y` and `y=z`, then `x=z` | Three input variations of the same course code |
| **Consistent** | Repeated comparisons with unchanged state return the same result | Does not depend on random timing or mutable global state |
| **Non-null** | `x.equals(null)` is false | `null` is not a valid course code |

### 3.2. Mandatory Relationship Between equals and hashCode

The most important rule:

> If `a.equals(b)` is true, then `a.hashCode() == b.hashCode()` must be true.

The converse **is not required**: two different objects can share the same hash (*hash collision*). A hash is an `int` used for bucketing/distribution in data structures, not a unique identifier or cryptographic hash.

For an object whose `equals`-participating data does not change, `hashCode` must also remain **stable during its use**. In particular, if an object is used as a `HashMap` key and a hash-participating field is mutated afterward, the map may no longer find that key.

~~~text
Equality:    same business value  => equals == true
Hash rule:   equals == true        => same hashCode
False:       same hashCode         => equals == true
~~~

You must use **the same set of attributes, the same normalization, and the same comparison semantics** for both equality and hashing. Do not implement `equals` using only `amount` while `hashCode` includes `currency`.

### 3.3. Why Does This Affect Real Functionality?

~~~java
Set<CourseCode> codes = new HashSet<>();
codes.add(CourseCode.of(" clean-101 "));
codes.add(CourseCode.of("CLEAN-101"));

System.out.println(codes.size()); // 1 when equals/hashCode are right
~~~

If equality relies solely on identity, the set can treat two codes with the same meaning as two distinct elements. If `equals` and `hashCode` contradict each other, `HashSet.contains` or `HashMap.get` may fail even when an “equal” object is present. That is a real behavioral bug, not merely a syntax issue.

## 4. Immutability Includes Nested Data Inside

An immutable Value Object must have observable state that cannot change after creation. Simply declaring fields `private final` or using a Java `record` **is not enough** if a field points to a mutable object.

### 4.1. Fundamental Techniques

1. Create instances through constructors/factories with validation; never allow an instance to exist in a half-valid state.
2. Provide no setters that mutate attributes participating in equality.
3. Use immutable types for internal fields: `String`, `LocalDate`, other Value Objects, primitives.
4. For `List`, `Set`, `Map`, `Date`, `byte[]`, or mutable objects, perform **defensive copying** on input and output.
5. Value-changing operations return **a new instance**; do not modify the old instance.
6. Consider `final class` or `record` to prevent subclasses from altering equality semantics.

### 4.2. Wrong Example: A record Still Holding a Mutable List

~~~java
record UnsafeLearningPath(List<String> courseCodes) {}

List<String> input = new ArrayList<>(List.of("CLEAN-101"));
UnsafeLearningPath path = new UnsafeLearningPath(input);

Set<UnsafeLearningPath> paths = new HashSet<>();
paths.add(path);

input.add("JAVA-102"); // Mutates the value inside path.
// path.hashCode() may have changed after insertion into HashSet.
// paths.contains(path) may return false.
~~~

A record auto-generates `equals`/`hashCode`, yet it only holds a **reference** to the `List`; it does not copy the list automatically. If the list mutates, the content-based hash mutates as well. Never use such an object as a hash key with a stable lifecycle.

`Collections.unmodifiableList(input)` only creates an **unmodifiable view through that view**; if other code retains `input` and mutates it, the view sees the new contents too. `List.copyOf(input)` creates a structurally immutable snapshot (or reuses a source already known to be unmodifiable) and rejects additions/modifications via the list API.

However, `List.copyOf` only handles **structure**: if each element is a mutable object, element contents can still change. A composite Value Object is only safe when **every element affecting equality is also immutable**, or has been appropriately deep-copied.

## 5. Java 17 Example: CourseCode Normalized at Creation

In the learning platform, suppose course codes follow these conventions:

- Consist of 2 to 8 ASCII letters, a hyphen, and exactly 3 digits; for example `CLEAN-101`.
- Leading/trailing whitespace is stripped.
- Codes are **case-insensitive** by business decision; stored in uppercase.
- Two codes with the same canonical form must be equal.

These are **illustrative rules of the learning platform**, not a universal rule for all code types or emails. Normalization must be chosen based on domain semantics before writing code.

Illustrative file **src/main/java/example/domain/CourseCode.java**:

~~~java
package example.domain;

import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class CourseCode {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z]{2,8}-[0-9]{3}");

    private final String value;

    private CourseCode(String canonicalValue) {
        this.value = canonicalValue;
    }

    public static CourseCode of(String raw) {
        Objects.requireNonNull(raw, "courseCode");

        String canonical = raw.strip().toUpperCase(Locale.ROOT);
        if (!FORMAT.matcher(canonical).matches()) {
            throw new IllegalArgumentException("INVALID_COURSE_CODE");
        }
        return new CourseCode(canonical);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        return other instanceof CourseCode that &&
            value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
~~~

Because `CourseCode` is `final` and `value` is a normalized `final String`:

- Instances have no API that mutates state.
- Comparison uses the single canonical attribute.
- Hashing uses **the same canonical attribute**.
- `Locale.ROOT` avoids locale-dependent case-conversion differences from the environment's default locale.
- The factory rejects invalid inputs; core code does not need to repeat format checks across every use case.

Example:

~~~java
CourseCode a = CourseCode.of(" clean-101 ");
CourseCode b = CourseCode.of("CLEAN-101");
CourseCode c = CourseCode.of("JAVA-102");

assert a.equals(b);
assert a.hashCode() == b.hashCode();
assert !a.equals(c);
~~~

An important caveat: `toUpperCase(Locale.ROOT)` is a case-folding rule **permitted by the course code business rules**, not to be applied arbitrarily to emails, passwords, or third-party identifiers. Normalization can collapse two distinct input strings into the same value; that must be an intentional decision synchronized across the UI, database, and integrating systems.

## 6. Using Records for Values Built from Immutable Components

Java `record`s suit many Value Objects because they generate the constructor, accessors, `equals`, `hashCode`, and `toString` from their components. **Records do not automatically validate business rules or deep copy**; we still must write validation and normalization where needed.

### 6.1. Money: Both Amount and Currency Determine Equality

Example storing money as an **agreed integer count of minor units** per currency, avoiding direct `double` addition when precision is required:

Illustrative file **src/main/java/example/domain/Money.java**:

~~~java
package example.domain;

import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

public record Money(long minorUnits, String currencyCode) {
    public Money {
        Objects.requireNonNull(currencyCode, "currencyCode");
        currencyCode = currencyCode.strip().toUpperCase(Locale.ROOT);
        Currency.getInstance(currencyCode); // Verify valid ISO code.
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currencyCode.equals(other.currencyCode)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currencyCode
        );
    }
}
~~~

~~~java
Money x = new Money(100_000, "vnd");
Money y = new Money(100_000, "VND");
Money usd = new Money(100_000, "USD");

assert x.equals(y);           // true: same amount and normalized currency
assert x.hashCode() == y.hashCode();
assert !x.equals(usd);        // Currency must not be ignored
~~~

With `Money`, the domain must clearly define the **minor unit of each currency** and how APIs/UIs convert it—for example, VND typically has no fractional part, whereas USD typically uses cents. `Money(100, "USD")` in this representation means 100 cents, not 100 dollars. This is a storage and conversion contract that adapters must follow. `Math.addExact` detects `long` overflow; if the domain handles excessively large values, choose another representation.

Negative values can make sense for refunds or balance adjustments. If the domain only permits **non-negative selling prices**, create a separate `NonNegativePrice` Value Object or enforce the price invariant at the appropriate place, rather than assuming every `Money` must be positive.

### 6.2. The BigDecimal Pitfall: compareTo and equals Do Not Share the Same Semantics

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assert a.compareTo(b) == 0; // Numerically equal
assert !a.equals(b);        // Different scale: BigDecimal.equals is false
~~~

Because `BigDecimal.equals` considers **scale**, two numerically equal values can be treated as distinct in a `HashSet`. If a Value Object chooses `compareTo() == 0` for equality yet uses the raw `BigDecimal.hashCode()`, it can **violate the equals/hashCode contract**.

Common solutions are **normalizing scale according to domain rules** before storing (e.g., `setScale(2, RoundingMode.UNNECESSARY)` if the domain fixes two decimal places), using `stripTrailingZeros()` where appropriate, or representing money as integer minor units as shown above. Each choice must be checked against currency types, rounding rules, and edge values like `0`, `1000`, and negative numbers. Do not force every currency to two decimal places.

## 7. Composite Value Objects: List, Set, and the Meaning of Order

Suppose a **learning path** is a list of course codes in a mandatory order. Then two paths with the same codes in a **different order** are not equal.

Illustrative file **src/main/java/example/domain/LearningPath.java**:

~~~java
package example.domain;

import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public record LearningPath(List<CourseCode> courses) {
    public LearningPath {
        Objects.requireNonNull(courses, "courses");
        courses = List.copyOf(courses); // Structurally immutable snapshot.
        if (courses.isEmpty()) {
            throw new IllegalArgumentException("EMPTY_LEARNING_PATH");
        }
        if (new HashSet<>(courses).size() != courses.size()) {
            throw new IllegalArgumentException("DUPLICATE_COURSE");
        }
    }
}
~~~

Because `CourseCode` is an immutable Value Object, the list after `List.copyOf` will keep its values unchanged. The record derives equality/hash from `List.equals`/`List.hashCode`, which accounts for **element positions**.

~~~java
List<CourseCode> source = new ArrayList<>(
    List.of(CourseCode.of("CLEAN-101"))
);

LearningPath path = new LearningPath(source);
source.add(CourseCode.of("JAVA-102"));

assert path.courses().size() == 1; // Unchanged by source.
~~~

If the domain defines a skill set **where order does not matter**, you can choose `Set<SkillCode>` with an immutable snapshot instead of `List`. However, `Set.copyOf` silently drops duplicates, so if duplicates are invalid input, validate before calling it. **Ordering, duplication, and normalization are value-semantics decisions**, not merely data structure details.

## 8. Arrays and Binary Data: Must Copy and Compare by Content

A `record Digest(byte[] bytes)` does not automatically become a proper Value Object: Java arrays are mutable, and default `equals` on arrays checks identity rather than content. You must guard **inputs**, **outputs**, and **equality/hash**.

Illustrative file **src/main/java/example/domain/ContentDigest.java**:

~~~java
package example.domain;

import java.util.Arrays;
import java.util.Objects;

public final class ContentDigest {
    private final byte[] bytes;

    public ContentDigest(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone(); // Do not expose the internal array.
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        return other instanceof ContentDigest that &&
            Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

~~~java
byte[] raw = { 1, 2, 3 };
ContentDigest original = new ContentDigest(raw);
raw[0] = 99;

byte[] exposed = original.bytes();
exposed[1] = 88;

ContentDigest same = new ContentDigest(new byte[] { 1, 2, 3 });
assert original.equals(same);
assert original.hashCode() == same.hashCode();
~~~

For sensitive data such as authentication tokens or passwords, **do not use this `equals` example as a security design**: constant-time comparison, secret storage, and dedicated memory lifecycle management may be required. Java's `hashCode()` is also **not a cryptographic hash** for verifying content, digital signatures, or integrity against adversaries.

## 9. Relating to the Dependency Rule: Value Objects in the Inner Ring, Mappers in the Outer Ring

Value Objects are the **language and rules of the domain**. Controllers, ORMs, serializers, or API clients should not arbitrarily dictate their equality semantics.

~~~mermaid
flowchart LR
    Request["HTTP JSON / path"] --> Controller["HTTP controller<br/>input adapter"]
    Controller -->|"CourseCode.of(raw)"| UseCase["Use case"]
    UseCase -->|"CourseCode"| RepositoryPort["CourseCatalog port<br/>owned by core"]
    RepositoryAdapter["SQL repository adapter"] -. "implements" .-> RepositoryPort
    RepositoryAdapter --> DB[("Database VARCHAR")]
    UseCase --> Domain["CourseCode / Money<br/>Value Objects in core"]
~~~

An example use-case contract can use `CourseCode` instead of an arbitrary string:

~~~java
// Core/application types, no ORM dependencies.
public record FindCourseCommand(CourseCode code) {}

public interface CourseCatalog {
    Optional<CourseSummary> findByCode(CourseCode code);
}

public record CourseSummary(CourseCode code, String title) {}
~~~

**Data flow on both sides of the boundary:**

1. **HTTP adapter:** reads the string from URL/body, handles request-shape errors, calls `CourseCode.of(raw)`; input errors can be mapped to HTTP 400 per the API contract.
2. **Use case:** receives a validated `CourseCode`, uses its equality and domain methods; knows nothing about HTTP or database column names.
3. **Repository adapter:** uses `code.value()` to bind SQL parameters, maps column values back via `CourseCode.of(row.course_code)`; handles schema-mismatched data explicitly.
4. **Composition root:** wires the repository adapter into the use case via the `CourseCatalog` interface.

An important rule: if course codes are **unique by normalized value**, beyond in-memory equality, the database must have a **unique constraint or index aligned with the same normalization policy**. An in-memory `HashSet` in a use case cannot prevent two concurrent transactions from inserting two duplicate rows in the database.

### 9.1. Choosing Where to Check Invariants

| Check | Primary Owner |
| --- | --- |
| `CourseCode` string format and normalization | Value Object factory/constructor in the domain |
| Rejecting addition of `Money` with different currencies | Method on the Value Object |
| Whether a learner is eligible to enroll in a course | Entity/use case per application policy |
| Course code does not yet exist on creation, race protection | Use case + repository/unique constraint and proper transaction |
| JSON missing a field or unparseable | HTTP adapter; domain still guards state when called from other sources |
| Database column renamed or different enum code | Persistence adapter/mapping, without altering Value Object equality arbitrarily |

A mapper can convert representations, but **must never create an unvalidated Value Object by bypassing the factory**. If the database contains invalid legacy values, define an explicit migration/compatibility rule instead of silently letting invalid state into the core.

## 10. Testing the Contract Properly, Not Just One Equal Pair

Essential tests for Value Objects include: validation, canonicalization, immutability, `equals` properties, relationship with `hashCode`, and behavior in hash collections. The code below uses **JUnit 5 and Java 17**; the classes from earlier sections are the corresponding source files.

Illustrative file **src/test/java/example/domain/ValueObjectsTest.java**:

~~~java
package example.domain;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ValueObjectsTest {
    @Test
    void courseCodeRespectsEqualityContract() {
        CourseCode a = CourseCode.of(" clean-101 ");
        CourseCode b = CourseCode.of("CLEAN-101");
        CourseCode c = CourseCode.of("Clean-101");
        CourseCode different = CourseCode.of("JAVA-102");

        assertEquals(a, a);             // Reflexive
        assertEquals(a, b);             // Same normalized value
        assertEquals(b, a);             // Symmetric
        assertEquals(b, c);
        assertEquals(a, c);             // Transitive
        assertNotEquals(a, different);
        assertNotEquals(a, null);
        assertEquals(a.hashCode(), b.hashCode());
        assertEquals(a.hashCode(), c.hashCode());
        assertEquals(a, b);             // Consistent while state is unchanged
    }

    @Test
    void hashCollectionsSeeEquivalentValuesAsSameKey() {
        Set<CourseCode> set = new HashSet<>();
        assertTrue(set.add(CourseCode.of("clean-101")));
        assertFalse(set.add(CourseCode.of(" CLEAN-101 ")));
        assertEquals(1, set.size());

        Map<CourseCode, String> catalog = new HashMap<>();
        catalog.put(CourseCode.of("CLEAN-101"), "Clean Architecture");
        assertEquals("Clean Architecture",
            catalog.get(CourseCode.of(" clean-101 ")));
    }

    @Test
    void rejectsInvalidCourseCodeBeforeItEntersDomain() {
        assertThrows(IllegalArgumentException.class,
            () -> CourseCode.of("not a course code"));
        assertThrows(IllegalArgumentException.class,
            () -> CourseCode.of(""));
        assertThrows(NullPointerException.class,
            () -> CourseCode.of(null));
    }

    @Test
    void moneyIncludesCurrencyInEqualityAndAddition() {
        Money vnd1 = new Money(100_000, "vnd");
        Money vnd2 = new Money(100_000, "VND");
        Money usd = new Money(100_000, "USD");

        assertEquals(vnd1, vnd2);
        assertEquals(vnd1.hashCode(), vnd2.hashCode());
        assertNotEquals(vnd1, usd);
        assertEquals(new Money(150_000, "VND"),
            vnd1.plus(new Money(50_000, "VND")));
        assertThrows(IllegalArgumentException.class,
            () -> vnd1.plus(usd));
        assertThrows(ArithmeticException.class,
            () -> new Money(Long.MAX_VALUE, "VND")
                .plus(new Money(1, "VND")));
    }

    @Test
    void learningPathCopiesCollectionAndIsOrderSensitive() {
        CourseCode first = CourseCode.of("CLEAN-101");
        CourseCode second = CourseCode.of("JAVA-102");
        List<CourseCode> source = new ArrayList<>(List.of(first));
        LearningPath path = new LearningPath(source);

        source.add(second);
        assertEquals(List.of(first), path.courses());
        assertThrows(UnsupportedOperationException.class,
            () -> path.courses().add(second));

        assertNotEquals(
            new LearningPath(List.of(first, second)),
            new LearningPath(List.of(second, first)));
        assertThrows(IllegalArgumentException.class,
            () -> new LearningPath(List.of(first, first)));
    }

    @Test
    void digestProtectsItsByteArrayAndUsesContentEquality() {
        byte[] input = { 1, 2, 3 };
        ContentDigest key = new ContentDigest(input);
        Set<ContentDigest> set = new HashSet<>();
        set.add(key);

        input[0] = 9;
        byte[] read = key.bytes();
        read[1] = 8;

        ContentDigest same = new ContentDigest(new byte[] { 1, 2, 3 });
        assertEquals(key, same);
        assertEquals(key.hashCode(), same.hashCode());
        assertTrue(set.contains(same));
    }

    @Test
    void bigDecimalNumericCompareIsNotBigDecimalEquals() {
        BigDecimal a = new BigDecimal("10.0");
        BigDecimal b = new BigDecimal("10.00");
        assertEquals(0, a.compareTo(b));
        assertNotEquals(a, b);
    }
}
~~~

This test suite can be run with whatever build tool the Java project has configured for JUnit 5. For stronger coverage across many values, property-based testing can generate pairs or triples of instances and verify symmetry, transitivity, and hash consistency. Even so, **random testing does not replace defining the right equality semantics**.

For the database, add **integration tests** verifying representation mapping, unique constraints, and how data is read back through the repository adapter. Those tests belong to the outer layer; they are not a reason to bring drivers or JPA annotations into Value Objects.

## 11. Common Pitfalls When Designing equality and hashCode

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Overriding `equals` only, forgetting `hashCode` | Equal keys can land in different buckets | Override both based on the same values |
| `equals` ignores currency while `hashCode` includes currency | Violates equal ⇒ same hash rule | Include all components that define value |
| Using `==` for `String` or `BigDecimal` | Compares references rather than value semantics | Use proper comparison and canonical policy |
| Using `BigDecimal.compareTo` in `equals` with raw `BigDecimal.hashCode` | Two equivalent numbers may have different hashes | Normalize representation or choose another representation |
| Record holding mutable `List`, `Date`, `byte[]` | Silent value/hash mutation after becoming a key | Defensive copy, use immutable components |
| Record holding an array and relying on auto-generated `equals`/`hashCode` | Arrays are compared by identity | Dedicated class with `Arrays.equals`/`Arrays.hashCode` |
| Different normalization across creation, DB load, and API | Two equivalent inputs become two different keys | One canonical core factory; adapters use it consistently |
| Using `double` for money or careless approximate comparison | Rounding drift; hard to keep equality/hash consistent | Minor units or decimal with scale rules |
| Subclassing and adding fields to `equals` | Easily breaks symmetry/transitivity between parent/child classes | Prefer `final` classes or `record`s |
| Using `hashCode` as a storage identifier or secure hash | Collisions; implementation/hash changes across versions | Use business IDs or purpose-built cryptographic hashes |

### 11.1. Do Not Use equals for Every Kind of Comparison

Distinguish **exact domain equality** from **ordering or equivalence by a criterion**:

- Two `Money` values can be ordered only when they share the same currency.
- Two monetary values in different currencies can be converted via an exchange rate, yet the converted result is **behavior taking an exchange rate and timestamp**, not a global equality definition.
- Two objects with test scores differing by 0.01 may look “close” for display, but `equals` must not secretly apply an epsilon. An “approximately equal” relation is generally **not transitive**, so it cannot serve as the foundation for `equals`/`hashCode`.

For example, with a threshold of 0.1, `a = 0.00` is close to `b = 0.08`, `b` is close to `c = 0.16`, yet `a` is not close to `c`. Using “close” as `equals` breaks **transitivity**.

### 11.2. What Does a Stable Hash Code Mean?

For an immutable Value Object, the same instance must return a consistent hash **during its lifetime in use**. `Object.hashCode()` must never be treated as a stable serializable key for distributed caches, databases, signatures, or API contracts. Changing Value Object structure, hashing algorithms, or software versions can alter the hash.

If a content hash is needed for long-term storage, that is a separate problem: you must define **canonical serialization, a cryptographic hash algorithm, encoding, and versioning**. Do not repurpose Java's `hashCode()` for that.

## 12. Process for Designing Value Objects in Real Systems

A workflow to apply when refactoring existing code:

1. **Interview the business domain:** when are two values considered equal? Are case, ordering, units, or scale significant? Do not infer this from the initial data type.
2. **Choose the internal representation:** canonical string, integer minor units, `LocalDate`, or a list of immutable Value Objects. Keep only fields needed for value semantics.
3. **Protect immutability at initialization:** validate, canonicalize, defensively copy; provide no setters for value-defining data.
4. **Define equality before computing hash:** list the exact components being compared, then use those same components to compute the hash.
5. **Make business behavior explicit:** addition, conversion, and creating variants should return new instances and guard units/rules.
6. **Test the contract:** reflexive, symmetric, transitive, non-null, consistent, equals ⇒ hash; test with `HashSet`/`HashMap`, verify mutating source inputs does not affect keys.
7. **Test adapters and storage:** do serialization and loading restore the same canonical value, and do schemas/unique indexes share the same semantics?
8. **Check dependencies:** Value Objects in the core import no HTTP frameworks, ORMs, or SDKs; adapters translate technical details at boundaries.

### Practice Questions

1. A system treats `CourseCode("clean-101")` and `CourseCode("CLEAN-101")` as the same code. Where should normalization happen, and which field should `equals/hashCode` be based on?
2. Why might `record Tags(List<String> tags)` be unsafe as a `HashMap` key?
3. If `Money.equals` compares only the amount while `hashCode` includes currency, which property is violated?
4. Why shouldn't `equals` be replaced by comparing two floating-point numbers within a 0.1 tolerance?
5. Two `Enrollment` entities have the same learner, course, and status, but different IDs. Should Value Object equality be used to claim they are the same entity?
6. Should replacing `PostgreSQL` with another database change `CourseCode.equals()`? Which part is responsible for mapping representation?

**Hints:** (1) core factory, based on the canonical value; (2) a mutable internal `List` changes the hash; (3) equal ⇒ same hash; (4) approximate equality is not transitive; (5) no, entities have separate identity; (6) no, the persistence adapter changes mapping while value policy remains unchanged.

## 13. Conclusion

A good **Value Object** makes domain semantics explicit: data is validated and normalized at initialization, state stays immutable throughout its lifecycle, and two instances are equal when they share the **same business value**. In Java, `equals` must obey the equality properties; `hashCode` must use the same semantics so hash-based collections work reliably.

When Value Objects live in the inner ring of Clean Architecture, controllers and persistence adapters are only responsible for converting representations across boundaries. This separation gives entities and use cases more reliable data, reduces comparison and silent-mutation bugs, and lets you replace frameworks, databases, or protocols without rewriting core value rules.
