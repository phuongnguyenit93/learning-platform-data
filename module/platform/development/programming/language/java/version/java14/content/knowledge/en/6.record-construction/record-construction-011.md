# Testing `null` Parameters, Invalid Data, and Normalized Values When Constructing a `record`

## 1. Testing goals

A `record` is not just shorthand syntax for storing data. When a record represents input data or a business value, **the constructor must ensure every successfully constructed instance satisfies its invariants**. Tests need to verify three groups of behaviors:

1. **`null`:** required parameters must not be `null`; the constructor rejects such inputs with the appropriate exception.
2. **Invalid data:** empty values, malformed formats, or out-of-range values are rejected; test values right at the boundaries too.
3. **Post-normalization values:** valid inputs written in varying forms (extra whitespace, uppercase letters, lists with elements needing normalization) are stored **in canonical form**. Verify values through accessors and confirm independence from mutable source data.

This article uses **standard Java 16+ `record` syntax**, running on JDK 17/21+ without preview flags. Java 14 was the initial version introducing records in preview; when writing new code, use the stabilized syntax and rules of modern Java.

## 2. Initialization and validation in a compact constructor

Consider an example registration policy with a record:

- `username` is required, stripped of leading/trailing whitespace via `strip()`, converted to lowercase with `Locale.ROOT`, and must then match `[a-z][a-z0-9_]{2,15}` (3–16 ASCII characters, starting with a letter).
- `age` must be within **[13, 120]** (both endpoints valid). This is an **illustrative rule**, not a universal age rule for all applications.
- `skills` must be a non-`null` list; each element must be non-`null` and non-empty after `strip()` and lowercasing. The list may be empty; order and duplicates are preserved because the example policy does not require deduplication.
- The record keeps an **unmodifiable copy** of the list so subsequent caller modifications do not alter the record's state.

A compact constructor works as follows:

```java
record Username(String value) {
    Username {
        value = java.util.Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

This is a **complete record declaration**, though without a `main` method. Inside `Username { ... }`, the variable `value` is the **constructor parameter**. When the constructor completes successfully, Java automatically assigns the final value of this parameter to the corresponding component field. Hence, reassigning `value` inside a compact constructor is the supported way to normalize; you do not need—and are not allowed—to assign `this.value` directly inside the compact constructor body.

### Intentional error classification

- `Objects.requireNonNull(param, "param")` throws `NullPointerException` when a **required parameter is `null`**. The parameter name string aids diagnostics.
- Once confirmed non-null, if the value **violates domain rules** (e.g., whitespace-only string, bad username pattern, age out of bounds), throw `IllegalArgumentException`.
- `List.copyOf(list)` creates an unmodifiable collection and rejects `null` elements. If clear per-element error messages are desired, validate inside a loop before copying.

Choosing exception types is a **design contract**: `NullPointerException` and `IllegalArgumentException` are used in the example for clear distinction, not because Java forces every record to use those exact two. In real projects, tests must reflect the published contract.

## 3. Matrix of test cases to include

| Group | Input data | What to assert |
| --- | --- | --- |
| `null` in record component | `username = null` | Throws `NullPointerException` |
| `null` in collection | `skills = null` | Throws `NullPointerException` |
| `null` inside collection | `skills` contains a `null` element | Throws `NullPointerException` |
| Empty / blank-after-trim username | `"   "` | Throws `IllegalArgumentException` |
| Invalid character in username | `"ada!"` | Throws `IllegalArgumentException` |
| Username too short | `"ab"` | Throws `IllegalArgumentException` |
| Age below lower bound | `12` | Throws `IllegalArgumentException` |
| Age above upper bound | `121` | Throws `IllegalArgumentException` |
| Valid boundaries | `13` and `120` | Constructed successfully |
| Skill element empty after normalization | `List.of("   ")` | Throws `IllegalArgumentException` |
| Valid data needing normalization | `"  ADA_7  "` and `List.of(" Java ", " JVM ")` | `username()` is `"ada_7"`, `skills()` is `["java", "jvm"]` |
| Protection against source mutation | Mutate original list after creating record | Record's `skills()` **does not change** |
| Protection against accessor mutation | Attempt `record.skills().add(...)` | Throws `UnsupportedOperationException` |
| Equality after normalization | Create two records with different input forms but identical canonical values | `equals()` and corresponding `hashCode()` match |

**Important point:** merely asserting "the constructor does not throw" is insufficient for valid cases. You must check **the stored values after normalization**, valid boundaries, shallow immutability, and equality semantics. Conversely, for invalid cases, do not only check log output: assert **that the exception is actually thrown**.

## 4. Complete Java program: record, validation, and self-running test suite

Save all the code below into **`Main.java`**. The example uses tiny test helpers `check(...)` and `expectThrows(...)` to run standalone with only the JDK, without external library dependencies. It **does not** use Java's `assert` statement because `assert` is disabled by default unless run with `-ea`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class Main {
    record Signup(String username, int age, List<String> skills) {
        Signup {
            username = Objects.requireNonNull(username, "username")
                    .strip()
                    .toLowerCase(Locale.ROOT);

            if (!username.matches("[a-z][a-z0-9_]{2,15}")) {
                throw new IllegalArgumentException("Invalid username");
            }

            if (age < 13 || age > 120) {
                throw new IllegalArgumentException("Age must be 13..120");
            }

            Objects.requireNonNull(skills, "skills");
            List<String> cleaned = new ArrayList<>();

            for (String skill : skills) {
                String value = Objects.requireNonNull(skill, "skill")
                        .strip()
                        .toLowerCase(Locale.ROOT);

                if (value.isEmpty()) {
                    throw new IllegalArgumentException("Blank skill");
                }
                cleaned.add(value);
            }

            skills = List.copyOf(cleaned);
        }
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    static void expectThrows(
            Class<? extends Throwable> expected,
            Runnable action
    ) {
        try {
            action.run();
        } catch (Throwable actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Expected " + expected.getSimpleName()
                            + ", got " + actual.getClass().getSimpleName(),
                    actual
            );
        }
        throw new AssertionError(
                "Expected " + expected.getSimpleName() + " but nothing thrown"
        );
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of(" Java ", " JVM "));
        Signup a = new Signup("  ADA_7  ", 13, source);

        // Values must be in canonical form, including valid age boundaries.
        check(a.username().equals("ada_7"), "username normalized");
        check(a.age() == 13, "lower boundary accepted");
        check(a.skills().equals(List.of("java", "jvm")),
                "skills normalized");
        check(new Signup("ada", 120, List.of()).age() == 120,
                "upper boundary accepted");

        // Mutating the source list must not alter the record.
        source.add("external");
        check(a.skills().equals(List.of("java", "jvm")),
                "defensive copy");
        expectThrows(UnsupportedOperationException.class,
                () -> a.skills().add("new"));

        // After normalization, equal components => equal records.
        Signup b = new Signup("ada_7", 13, List.of("java", "jvm"));
        check(a.equals(b), "value equality after normalization");
        check(a.hashCode() == b.hashCode(), "equal hash code");

        // Required nulls: parameters and list elements.
        expectThrows(NullPointerException.class,
                () -> new Signup(null, 13, List.of("java")));
        expectThrows(NullPointerException.class,
                () -> new Signup("ada", 13, null));
        expectThrows(NullPointerException.class,
                () -> new Signup("ada", 13,
                        Arrays.asList("java", null)));

        // Invalid data, out-of-bounds ages, and blank values after normalization.
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("   ", 13, List.of("java")));
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("ada!", 13, List.of("java")));
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("ab", 13, List.of("java")));
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("ada", 12, List.of("java")));
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("ada", 121, List.of("java")));
        expectThrows(IllegalArgumentException.class,
                () -> new Signup("ada", 13, List.of("   ")));

        System.out.println("normalized: "
                + a.username() + ", " + a.age() + ", " + a.skills());
        System.out.println("all checks passed");
    }
}
```

**Compile and run (JDK 17 or higher):**

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Expected stdout when all checks pass:**

```text
normalized: ada_7, 13, [java, jvm]
all checks passed
```

If any `check` fails or an unexpected exception occurs, the program throws `AssertionError`; in that case it **will not** print both success lines at the end. `expectThrows` verifies the exception type using `Class.isInstance`. Testing this sample set serves as a minimal suite for learning constructor mechanics; real projects should place tests in the project's test framework.

### Reading post-construction results properly

- The `username` field is indeed `"ada_7"`, with no leading/trailing spaces and no uppercase letters, because the compact constructor reassigned the **parameter** before Java auto-assigned the record field.
- `age()` preserves `13`; the upper boundary check `120` also passes. Values `12` and `121` are rejected.
- `skills()` contains `"java"`, `"jvm"` in exact order; the originals with spaces/uppercase were normalized.
- `source.add("external")` affects only the original list. The record holds `List.copyOf(cleaned)`, so the record's list remains unchanged.
- The `skills()` accessor returns an unmodifiable list; calling `add` directly on it throws `UnsupportedOperationException`.
- Two `Signup` constructions from differently formatted inputs can produce equal records, because **a record's default `equals` uses the components stored after normalization**.

## 5. Testing with JUnit Jupiter in real projects

When a project has JUnit Jupiter configured, the style below gives each test group a clear name. The example assumes `Signup` is a record type accessible from the test class (e.g., declared in the same package). This is a **test class snippet**, needing placement in the test source set with the corresponding JUnit Jupiter dependency.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

class SignupTest {
    @Test
    void normalizesStoredValues() {
        Signup value = new Signup(
                "  ADA_7  ", 13, List.of(" Java ", " JVM "));
        assertEquals("ada_7", value.username());
        assertEquals(List.of("java", "jvm"), value.skills());
        assertEquals(
                new Signup("ada_7", 13, List.of("java", "jvm")),
                value
        );
    }

    @Test
    void rejectsNullAndInvalidData() {
        assertThrows(NullPointerException.class,
                () -> new Signup(null, 13, List.of()));
        assertThrows(NullPointerException.class,
                () -> new Signup("ada", 13, null));
        assertThrows(NullPointerException.class,
                () -> new Signup("ada", 13,
                        Arrays.asList("java", null)));

        assertThrows(IllegalArgumentException.class,
                () -> new Signup("  ", 13, List.of()));
        assertThrows(IllegalArgumentException.class,
                () -> new Signup("ada!", 13, List.of()));
        assertThrows(IllegalArgumentException.class,
                () -> new Signup("ada", 12, List.of()));
        assertThrows(IllegalArgumentException.class,
                () -> new Signup("ada", 121, List.of()));
    }

    @Test
    void preservesValueAfterCallerMutatesInputList() {
        List<String> supplied = new ArrayList<>(List.of(" Java "));
        Signup value = new Signup("ada", 120, supplied);
        supplied.add("changed");

        assertEquals(List.of("java"), value.skills());
        assertThrows(UnsupportedOperationException.class,
                () -> value.skills().add("other"));
    }
}
```

To compile this test class, declare `Signup` as a standalone record in the same package or adjust references to `Main.Signup` if keeping the record nested inside `Main` from the previous example. Do not copy the test class and run `javac SignupTest.java` alone without JUnit on the classpath; use the configured build system's test command (e.g., `./gradlew test` in a Gradle project with JUnit Platform).

**Note:** JUnit's `assertThrows(IllegalArgumentException.class, ...)` returns the exception object so you can assert the message if it is part of the API contract. Do not force tests to match exact error message wording if messages exist solely for diagnostic support and may change.

## 6. What should be tested at the boundaries?

### 6.1 `null` and empty values are two distinct cases

`null` denotes **no reference**. The string `""` is an existing `String` object that **contains zero characters**; `"   "` contains whitespace characters and becomes empty after `strip()`. Thus these three cases are not interchangeable:

```java
// Statements placed inside test methods:
new Signup(null, 18, List.of());  // NullPointerException
new Signup("", 18, List.of());    // IllegalArgumentException
new Signup("   ", 18, List.of()); // IllegalArgumentException
```

The snippet above **intentionally triggers exceptions**, so it does not run sequentially as a success flow; each call must be wrapped in `assertThrows` or an equivalent `expectThrows` helper. You can also add a `"\t"` case to verify the whitespace-stripping policy. If a system permits `null` on an optional component, document defaulting or `null` semantics clearly; do not blindly apply `requireNonNull` to every field.

### 6.2 Test values just inside and just outside boundaries

If the rule is age within **13–120**, test at a minimum: `12` (invalid), `13` (valid), `120` (valid), `121` (invalid). Testing only a mid-range valid age like `25` fails to catch `<` vs. `<=` or `>` vs. `>=` bugs.

Similarly, the username regex in the example has length 3 to 16; test `"ab"` (2 chars, invalid), `"abc"` (3 chars, valid), an exact 16-char string (valid), and a 17-char string (invalid). Using `matches` checks **the entire string**, rather than finding only a matching substring.

### 6.3 Verify the stored state, not just the input variable

Inside a compact constructor, if you call `username.strip()` **without assigning the result back to `username`**, the passed-in variable does not change by itself because `String` is immutable:

```java
record IncorrectName(String name) {
    IncorrectName {
        name.strip(); // Wrong for the goal: normalized result is discarded
    }
}
```

This is **syntactically valid code that fails the normalization requirement**, because the record still stores the original name. Correct way:

```java
record CorrectName(String name) {
    CorrectName {
        name = java.util.Objects.requireNonNull(name, "name").strip();
    }
}
```

In tests, you must call `new CorrectName(" A ").name()` and assert it returns `"A"`. Only checking that the constructor throws no exception will miss the bug in `IncorrectName`.

### 6.4 Test defensive copies in both directions

There are two ways internal data can be mutated:

1. **Inbound:** after constructing the record, the caller mutates the passed-in list. Tests must prove accessor results remain unchanged.
2. **Outbound:** the caller obtains the list from the accessor and attempts to mutate it. Tests must prove the operation is rejected, or the accessor returns a defensive copy per policy.

`List.copyOf` satisfies both requirements for the **list structure**, yet it is a **shallow copy**. If elements are mutable objects, per-element copying or a different model must be considered. Do not claim every record is deeply immutable.

### 6.5 Test equality on canonical values

With records, normalization affects `equals`/`hashCode` results:

```java
var first = new Signup(" ADA_7 ", 13, List.of(" Java "));
var second = new Signup("ada_7", 13, List.of("java"));
System.out.println(first.equals(second)); // true
```

This snippet goes inside a method with access to `Signup`. The two records are created as separate objects, yet their **post-normalization** components match, so they are equal under default equality. When normalizing collections, also test `hashCode` and remember a record is only shallowly immutable if its components contain mutable structures.

## 7. Common mistakes and how to avoid them

| Mistake | Consequence | How to test / fix |
| --- | --- | --- |
| Only checking that the record can be constructed | Misses unnormalized stored values | Assert every accessor after construction |
| Only testing `null` | Misses empty strings, blanks, bad formats | Create separate cases for each invalid data category |
| Only testing mid-range values | Misses boundary condition bugs | Test exact below-boundary / on-boundary / above-boundary sets |
| Using `value.strip();` without assigning | Original string is still stored | `value = value.strip();` and assert the accessor |
| Calling `strip()` before checking `null` | Throws NPE lacking the expected parameter name | `Objects.requireNonNull` before processing |
| Inferring deep immutability from record `final` fields | Contained lists/arrays can still be mutated | Defensive copy and test both directions |
| Directly assigning `this.component` in compact constructor | Invalid under record construction rules | Reassign component parameter; let Java assign the field |
| Tests call `assert condition;` without `-ea` | Checks may be skipped silently | Use JUnit assertions or a helper throwing `AssertionError` |
| Asserting only the exception message | Brittle tests, may miss the error type | Assert exception type and behavior; check message only if part of contract |
| Using `toLowerCase()` dependent on default locale | Results may vary across environments | Choose `Locale.ROOT` when normalizing language-independent codes/identifiers |
| Assuming `List.copyOf` normalizes every element | Does not trim/lowercase; only copies structure and blocks edits | Normalize each element before `List.copyOf` |

## 8. Applying this in real systems

When using records for DTOs, query results, messages, or business values, write down the **data contract** first: which fields are required, valid ranges, normalization rules, whether empty lists or duplicates are allowed, and which errors are returned. Then:

1. Place consistent invariants in a compact constructor or suitable canonical constructor so **every valid instantiation** passes through validation.
2. Write success tests with **unnormalized** input and assert the stored values; add tests with already-canonical input to verify identical outcomes.
3. Write dedicated tests for `null`, blank, invalid characters, out-of-bounds values, and collections containing `null`.
4. If mutable reference components exist, test the copying strategy and stability of `equals`/`hashCode`.
5. Choose an explicit input-handling policy instead of silently "fixing" inherently invalid data. For instance, an empty name after `strip()` must be rejected under this contract; do not substitute a dummy value.

Some frameworks provide API-layer data validation (such as validation annotations), yet HTTP-boundary validation **does not fully replace** constructor invariants when records are also created by batch jobs, tests, services, or other call paths. When designing records for serializers/deserializers, verify how the framework invokes the canonical constructor and supports records in the version in use.

**Takeaway:** Testing record construction must verify **proper rejection on invalid input** and **proper canonical storage on valid input**. Use `null`, blank, boundary limits, post-normalization values, defensive copying, and equality cases to protect real-world invariants. These rules remain applicable to standard records in modern Java.

### References

- [JEP 395 — Records (standard since Java 16)](https://openjdk.org/jeps/395)
- [Java Language Specification — `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10)
- [Java SE API — `List.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))