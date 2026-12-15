# Java 11 — Optional.isEmpty and Distinguishing Absence from null

**Topic:** Java 11 → Data Utilities. This lesson focuses on `java.util.Optional<T>`, specifically the `isEmpty()` method introduced in **Java 11**, and how to properly distinguish "no result", "a Java reference equal to `null`", "a missing data key", and "a key present with a null value". These principles remain widely applied in API design, JSON handling, partial updates, and application testing today.

**Objectives:** After this lesson, learners can check an empty Optional with `isEmpty()`, choose appropriately among `of`/`ofNullable`/`empty`, handle missing values without recklessly calling `get()`, avoid confusing `null` with `Optional.empty()`, and preserve all three states when business logic requires it.

## 1. At Least Three Concepts Must Be Distinguished

### 1.1. What Is `null`?

In Java, `null` is a special value of **reference types**: a variable does not refer to any object. Calling a method through a `null` variable usually causes `NullPointerException`. For example:

~~~java
String name = null;
// name.length(); // Uncommenting this line throws NullPointerException.
~~~

`null` by itself **does not tell you why there is no object**: the user has not entered it, data has not been loaded, the value was cleared, there is a programming bug, or it is a valid value in an external format. The meaning must come from the **data contract**.

### 1.2. What Does `Optional<T>` Represent?

`Optional<T>` is a container that **either holds or does not hold a non-null value**:

- **Present:** contains a non-null `T` value.
- **Empty:** contains no value.

It has only **two states** and does not carry a built-in reason for why data is missing. A valid `Optional` object itself should never be `null`; doing `Optional<String> x = null;` defeats the design's purpose.

~~~java
Optional<String> found = Optional.of("Linh");  // Has a value.
Optional<String> absent = Optional.empty();     // Has no value.
Optional<String> fromNull = Optional.ofNullable(null); // Empty.
~~~

Calling `Optional.of(null)` throws `NullPointerException` right at creation. `Optional.ofNullable(value)` selects present when `value != null`, and empty when `value == null`. Hence `Optional.ofNullable(null)` **does not preserve a "present but holding null" state**.

### 1.3. "Absent" and "Explicitly Sent null" Can Differ

Consider a user update payload:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "Linh"}
~~~

If the API specifies: omitting `nickname` = **keep existing**, sending `null` = **clear nickname**, sending a string = **set new nickname**, then these are **three business states**. A single `Optional<String>` cannot represent all three states because `ofNullable(null)` collapses into `empty()`. Do not use Optional to accidentally conflate "do not update" with "clear".

Comparison table:

| Situation | Possible Meaning | `Optional.ofNullable(value)` |
| --- | --- | --- |
| Record not found | No search result | Empty — appropriate. |
| Java field has value `null` | Unknown/no data, per contract | Empty — loses the reason. |
| Key missing from PATCH payload | No request to change the field | Empty if only reading `get`. |
| Key present with JSON `null` | May request clearing the value | Also empty if only getting Java `null`. |
| Empty string `""` | **Has** a string, of length 0 | Present with the empty string. |
| Whitespace-only string | **Has** a string; validity is a separate rule | Present with that string. |
| Empty list | **Has** a list object, size 0 | Present with the empty list. |
| Number 0 or boolean `false` | Valid value in the data domain | Present when using the appropriate object type. |

**Rule:** Optional describes **presence/absence of a result**. Distinguishing **missing property / property with null value / property with an actual value** belongs to the schema, parser, DTO, and business contract.

## 2. `Optional.isEmpty()` — The API Added in Java 11

~~~java
Optional<String> nickname = Optional.empty();

System.out.println(nickname.isEmpty());   // true
System.out.println(nickname.isPresent()); // false
~~~

- `isEmpty()` returns `true` when the Optional holds no value. Method **Since: 11**.
- `isPresent()` returns `true` when the Optional holds a value, existing prior to Java 11.
- For the same valid Optional object, `x.isEmpty() == !x.isPresent()` is always true.
- `OptionalInt`, `OptionalLong`, and `OptionalDouble` also have `isEmpty()` since Java 11, applying to their corresponding primitive values.
- When the **Optional variable itself is null**, calling `isEmpty()` still throws `NullPointerException`; `isEmpty()` is not an "all-purpose null check".

Short branching example:

~~~java
Optional<String> result = findDisplayName(userId);
if (result.isEmpty()) {
    return "User not found";
}
return result.orElseThrow();
~~~

This is an **illustrative snippet**: assume `findDisplayName` and `userId` are defined, and the enclosing method returns `String`. After the `isEmpty()` branch returns, `orElseThrow()` retrieves the present value; this pattern is useful when an early return is needed. If no branching is needed, you can write it more concisely as `return findDisplayName(userId).orElse("User not found");`, depending on the contract.

**There is no need to write `if (!optional.isPresent())` on Java 11** when `isEmpty()` expresses the intent more clearly. However, `isPresent()` remains completely valid and is sometimes clearer when checking the value-present branch; it has not been removed or deprecated.

## 3. Creating Optional Correctly and Understanding the Contract

| Java 11 API | When to Use | If Input Is null |
| --- | --- | --- |
| `Optional.empty()` | Explicitly indicate no result | Takes no input. |
| `Optional.of(value)` | Contract guarantees `value` is non-null | Throws `NullPointerException` to expose contract violation. |
| `Optional.ofNullable(value)` | Source data may be null and you want to convert it to "no result" | Returns `Optional.empty()`. |

Repository or lookup example:

~~~java
public Optional<String> findNickname(long userId) {
    String nickname = lookupNullableNickname(userId); // Source API may return null.
    return Optional.ofNullable(nickname);
}
~~~

This is an illustrative snippet; `lookupNullableNickname` is an API to be provided. When using `ofNullable`, the designer **deliberately decides that null and not-found share the same meaning** in the new contract. If null is valid business data that must be distinguished, this conversion loses information and requires changing the return type or contract.

**Never return `null` from a method declared to return `Optional<T>`.** When there is no data, return `Optional.empty()`. If a value is mandatory and missing is considered an error, the contract may require throwing a specific exception instead of returning Optional.

## 4. Retrieving and Transforming Values Without Hiding Errors

### 4.1. `orElse`, `orElseGet`, `orElseThrow`

~~~java
String display = nickname.orElse("Guest");
String lazy = nickname.orElseGet(() -> loadDefaultName());
String required = nickname.orElseThrow(
    () -> new IllegalArgumentException("Missing nickname"));
~~~

This is an **illustrative snippet**, assuming `nickname` is `Optional<String>` and `loadDefaultName` returns `String`.

- `orElse(value)` takes a precomputed fallback value. **The argument expression is evaluated before** calling the method, even when the Optional is present. Thus `optional.orElse(expensiveCall())` will still execute `expensiveCall()`.
- `orElseGet(supplier)` invokes the supplier only when the Optional is empty; prefer it if the fallback involves I/O, computation, or side effects.
- `orElseThrow(supplier)` throws a business-appropriate exception when data is absent. The no-arg `orElseThrow()` form is also available on JDK 11 and throws `NoSuchElementException` when empty.
- `get()` still exists but throws `NoSuchElementException` when empty and is easily called without checking. **Prefer `orElseThrow()` when retrieving a mandatory value**, or use `map`/`ifPresent` when flow-based handling is possible.

**Do not turn every Empty into a fake value** like `"N/A"` or `0` if business logic needs to distinguish "not found". A fallback is only valid when the contract permits a default value.

### 4.2. `map`, `filter`, `flatMap`

~~~java
Optional<String> cleaned = Optional.ofNullable(rawName)
    .map(String::strip)
    .filter(name -> !name.isBlank());
~~~

This is an illustrative snippet with `rawName` of type `String`. Here, treating null, empty, and whitespace-only strings as "no valid name" is a **specific validation decision**, not the default definition of Optional. Both `strip()` and `isBlank()` exist in Java 11.

- `map(f)` invokes `f` only if a value is present, returning an Optional of the result. If the mapper returns `null`, the result becomes **Empty** (per `ofNullable` rules), so beware of potential information loss.
- `filter(predicate)` keeps the value if the predicate is true; otherwise returns Empty.
- `flatMap(f)` is used when the mapper **already returns an Optional**, avoiding `Optional<Optional<T>>`; a `flatMap` mapper **must not return null**, or it throws `NullPointerException`.
- `ifPresent(action)` executes an action when present. `ifPresentOrElse(action, emptyAction)` (introduced before Java 11) executes one of two branches when side effects are needed.
- `or(supplier)` selects an **alternative Optional** when empty; the supplier must return a non-null Optional.
- `stream()` turns a present Optional into a single-element stream, and an empty one into an empty stream; useful with `flatMap(Optional::stream)` when processing collections. All of these APIs are available on JDK 11.

For multi-step transformation chains, use `map`/`flatMap` instead of repeatedly calling `isPresent()` followed by `get()`. However, when managing multiple states or side effects, an explicit `if` block can still be easier to read.

## 5. Complete Java 11 Example: Empty Optional vs. Key with null

The following standalone example **requires no Internet, Maven, or third-party libraries** and compiles on JDK 11. It demonstrates two distinct domains:

1. The `findNickname` method returns Optional because a record may not exist.
2. `HashMap` stores three cases: **key absent / key present with null / key present with a string**. `Optional.ofNullable(map.get(key))` would erase the distinction between the first two cases.

Save the file with the exact name **`OptionalPresenceDemo.java`**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class OptionalPresenceDemo {
    private OptionalPresenceDemo() {
    }

    static Optional<String> findNickname(long userId) {
        if (userId == 42L) {
            return Optional.of("Linh");
        }
        return Optional.empty();
    }

    static String describeField(Map<String, String> fields, String key) {
        if (!fields.containsKey(key)) {
            return "ABSENT";
        }
        String value = fields.get(key);
        if (value == null) {
            return "EXPLICIT_NULL";
        }
        return "VALUE(" + value + ")";
    }

    public static void main(String[] args) {
        Optional<String> found = findNickname(42L);
        Optional<String> missing = findNickname(7L);

        System.out.println("found.isEmpty=" + found.isEmpty());
        System.out.println("missing.isEmpty=" + missing.isEmpty());
        System.out.println("found=" +
                found.map(String::toUpperCase).orElse("UNKNOWN"));
        System.out.println("fallback=" +
                missing.orElseGet(() -> "Guest"));

        Map<String, String> fields = new HashMap<>();
        fields.put("nickname", "Linh");
        fields.put("middleName", null);

        System.out.println("nickname=" +
                describeField(fields, "nickname"));
        System.out.println("middleName=" +
                describeField(fields, "middleName"));
        System.out.println("unknown=" +
                describeField(fields, "unknown"));
        System.out.println("collapsed=" +
                Optional.ofNullable(fields.get("middleName")).isEmpty());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OptionalPresenceDemo.java
java OptionalPresenceDemo
~~~

**Exact stdout:**

~~~text
found.isEmpty=false
missing.isEmpty=true
found=LINH
fallback=Guest
nickname=VALUE(Linh)
middleName=EXPLICIT_NULL
unknown=ABSENT
collapsed=true
~~~

**Step-by-step explanation:**

- `findNickname(42L)` returns a present Optional; `findNickname(7L)` returns Empty. Hence `isEmpty()` is `false` and `true` respectively.
- `map(String::toUpperCase)` transforms `"Linh"` into `"LINH"`; `orElse("UNKNOWN")` does not replace the data because the value is present.
- `orElseGet(() -> "Guest")` supplies the fallback because user 7 has no nickname.
- `HashMap` allows null values; `containsKey("middleName")` remains `true` even though `get("middleName") == null`. For `"unknown"`, `containsKey` is `false`.
- `Optional.ofNullable(fields.get("middleName"))` becomes Empty. Using this to process PATCH requests loses whether the user explicitly sent null or not.
- `Map.of(...)` or map implementations **that disallow null** are unsuitable when illustrating the "key present with null value" state. Do not assume every `Map` supports null.

`describeField` reads `containsKey` and then `get` on a `HashMap` that is not concurrently modified. If multiple threads modify data during reads, a snapshot/synchronization strategy or appropriate data structure is required; two independent calls do not automatically form an atomic transaction.

## 6. API Design: Using Optional at the Right Boundary

### 6.1. Return Types Are the Typical Place

Methods like `findUser(id)`, `findConfig(key)`, and `findFirst()` may or may not have a result; returning `Optional<User>` makes absence explicit:

~~~java
Optional<User> findUserById(long id);
~~~

This is an **illustrative signature**, assuming class `User` exists in the application. The caller can write:

~~~java
User user = repository.findUserById(id)
    .orElseThrow(() -> new UserNotFoundException(id));
~~~

This is an illustrative snippet where `repository`, `id`, and the custom exception are defined by the application. A fallback or a 404 at the HTTP layer may be used depending on the contract. **Do not** turn `Optional.empty()` into "API network failure" or "DB broken": errors other than data absence should normally be represented via exceptions or a result type with an explicit error branch.

### 6.2. Parameters and Fields: Be Deliberate, Don't Force Everything into Optional

For mandatory parameters, use type `T` and check `Objects.requireNonNull(value, "value")` if null is an API usage error. If a parameter has a default value, use overloads, an options object, or a clear nullable contract; avoid forcing callers to write `Optional.of(value)` for every parameter just because some cases might omit it.

For fields in entities/DTOs, putting `Optional<T>` into every field can complicate mappers, JSON serializers, ORMs, and validation. JDK documentation notes that Optional is **primarily intended as a method return type**. Let the framework/DTO express nullability according to the schema; only use Optional as a field or parameter when the contract and ecosystem genuinely support it.

Remember that `Optional` is a **value-based class**. Do not use `==` for identity comparison, do not synchronize on Optional instances, and do not rely on `Optional.empty()` being a singleton. Compare values/states via `equals`, `isEmpty`, `isPresent`; synchronize on a dedicated lock. `Optional` should also not be treated as an automatic JSON serialization mechanism.

### 6.3. Empty Does Not Replace Exceptions or Error Information

| Situation | Typically Appropriate Representation |
| --- | --- |
| Valid ID lookup with no matching record | Empty `Optional<User>`. |
| Negative ID or malformed input format | Explicit validation error/exception. |
| Database timeout | Exception or result type carrying error state. |
| Record found, but an optional sub-field may be null | Per the field/DTO schema; do not conflate with "record not found". |
| API sends a request to clear a field | Explicit update state, not merely an empty Optional. |

This principle keeps observability and error handling accurate: "no result" is a normal business branch; "data source unreachable" needs to be reported, logged, and potentially retried separately.

## 7. Handling PATCH Payloads or Configurations with Three States

Suppose an API receives a partial update:

- **ABSENT:** key missing → keep existing data.
- **EXPLICIT_NULL:** key present with null → clear/reset field.
- **VALUE:** key present with a valid value → write the new value.

With a `Map<String, String>` that permits null, a safe read within the same snapshot is:

~~~java
if (!payload.containsKey("nickname")) {
    // Do not change nickname.
} else {
    String newName = payload.get("nickname");
    if (newName == null) {
        // Clear nickname if API contract allows it.
    } else {
        // Validate and update to newName.
    }
}
~~~

This is an illustrative snippet: `payload` is a map capable of storing null, and comments indicate business actions; it is not a standalone program. Sending null means "clear" **only when the API contract defines it that way**. Some systems treat null as an error, disallow clearing, or assign different semantics.

**If modeling as a domain type, name the three branches explicitly.** For example, with Java 11 you can use an enum and class instead of confusing nested types:

~~~java
enum ChangeKind { UNCHANGED, CLEAR, SET }

final class FieldChange<T> {
    final ChangeKind kind;
    final T value;

    private FieldChange(ChangeKind kind, T value) {
        this.kind = kind;
        this.value = value;
    }

    static <T> FieldChange<T> unchanged() {
        return new FieldChange<>(ChangeKind.UNCHANGED, null);
    }

    static <T> FieldChange<T> clear() {
        return new FieldChange<>(ChangeKind.CLEAR, null);
    }

    static <T> FieldChange<T> set(T value) {
        return new FieldChange<>(
            ChangeKind.SET, java.util.Objects.requireNonNull(value));
    }
}
~~~

This is an **illustrative type definition**; for production use, add appropriate validation, getters/handler methods, and access modifiers. The design point is that **`kind` explicitly states the meaning**; `value == null` alone is insufficient to decide. If the schema only has two states (data present or not found), this three-state type is unnecessary, and Optional is simpler.

**Regarding JSON:** Java SE 11 does not include a built-in JSON parser. Well-maintained libraries like Jackson help check whether a field **is present or absent** and whether it has a JSON null according to the library's API; do not parse JSON with regex. Ensure the parser/DTO preserves that distinction if an endpoint requires PATCH semantics. Note: `Map.getOrDefault(key, default)` uses the fallback when the **key is missing**; if the key is present and mapped to null, it returns null, so always understand each method's contract.

## 8. Combining Optional with Streams and Real-World Data

### 8.1. Filtering Out Absent Lookup Results

Suppose you have a list of user IDs and the `findNickname` method from the complete program above:

~~~java
List<String> names = ids.stream()
    .map(OptionalPresenceDemo::findNickname)
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
~~~

This is an illustrative snippet with `ids` as `List<Long>`, importing `java.util.List`, `java.util.stream.Collectors`, and `java.util.Optional`. `Optional.stream()` returns one element when present, and zero elements when empty. On JDK 11 use `Collectors.toList()` or `Collectors.toUnmodifiableList()` (when immutability is needed); **do not use `Stream.toList()` if compiling directly with JDK 11** because that method was introduced after Java 11.

### 8.2. Avoiding Information Loss When a Mapper Returns null

~~~java
Optional<String> name =
    Optional.of("user").map(value -> (String) null);

System.out.println(name.isEmpty()); // true
~~~

This forms a small illustrative snippet when placed inside a method with Optional imported. `map` produces Empty if the mapping result is null. If null carries a special meaning (such as "found but deleted"), **do not chain `map` and then interpret Empty as "not found"**; normalize the contract before building the pipeline.

### 8.3. Empty Values Differ from an Empty Optional

~~~java
System.out.println(Optional.of("").isEmpty());          // false
System.out.println(Optional.of(" ").isEmpty());         // false
System.out.println(Optional.of(java.util.List.of()).isEmpty()); // false
~~~

A blank string, an empty list, or the value 0 does not automatically turn an Optional into Empty. If you want to reject blank data, apply `filter`/validation intentionally. Do not use `Optional` to hide domain validation rules.

### 8.4. Primitive Optionals

When looking up a potentially absent number without boxing, Java provides `OptionalInt`, `OptionalLong`, and `OptionalDouble`. They all have `isEmpty()` in Java 11:

~~~java
OptionalInt count = OptionalInt.empty();
System.out.println(count.isEmpty()); // true
System.out.println(count.orElse(0));  // 0
~~~

This is an illustrative snippet requiring `import java.util.OptionalInt`. **Note:** `orElse(0)` is only valid if a fallback of 0 is permitted by the contract; in many domains "not measured" is different from "measured as 0".

## 9. Testing Absence and null Scenarios

Unit tests should clearly express the **contract**, especially for data with three states. Avoid tests that only assert "does not throw NullPointerException", as the code may have silently collapsed two distinct meanings.

| Case | Input | Expected Verification |
| --- | --- | --- |
| Result present | `findNickname(42L)` | Present; `isEmpty() == false`; value `"Linh"`. |
| No result | `findNickname(7L)` | Empty; `isEmpty() == true`. |
| Created from null | `Optional.ofNullable(null)` | Empty. |
| Mandatory creation from null | `Optional.of(null)` | Throws `NullPointerException`. |
| Key exists with null | `Map.put("name", null)` | `containsKey("name") == true` while `get("name") == null`. |
| Key does not exist | Do not `put` that key | `containsKey("name") == false` and `get("name") == null` (with HashMap). |
| Empty string | `Optional.of("")` | Present, not Empty. |
| Expensive fallback | Present + `orElseGet` | Supplier is not invoked. |
| Mapper returns null | `map(x -> null)` | Empty; does not retain "present-null". |

If the project uses a **JDK 11-compatible JUnit Jupiter 5.x**, you can write the following standalone tests (the test snippet requires the JUnit 5 dependency and `OptionalPresenceDemo.java` in the same package):

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OptionalPresenceDemoTest {
    @Test
    void optionalEmptyMeansNoResult() {
        assertTrue(OptionalPresenceDemo.findNickname(7L).isEmpty());
        assertFalse(OptionalPresenceDemo.findNickname(42L).isEmpty());
        assertEquals("Linh",
            OptionalPresenceDemo.findNickname(42L).orElseThrow());
    }

    @Test
    void mapKeepsAbsentAndExplicitNullDistinct() {
        Map<String, String> data = new HashMap<>();
        data.put("nickname", null);
        assertEquals("ABSENT",
            OptionalPresenceDemo.describeField(data, "unknown"));
        assertEquals("EXPLICIT_NULL",
            OptionalPresenceDemo.describeField(data, "nickname"));
        assertTrue(Optional.ofNullable(data.get("nickname")).isEmpty());
    }

    @Test
    void emptyStringIsAValue() {
        assertFalse(Optional.of("").isEmpty());
        assertThrows(NullPointerException.class,
            () -> Optional.of(null));
    }
}
~~~

The sample methods in `OptionalPresenceDemo` are declared package-private (`static` without `private`), so tests can call them when placed in the same default package as in the demo. In a real project, place them in an explicit package and keep tests in the same package or access them via public API; do not arbitrarily widen access modifiers just for testing. Configure your build tool so Surefire or the Gradle test task executes JUnit Jupiter via JUnit Platform.

For an actual PATCH API, add tests verifying the three distinct outcomes: **keep** the value when the key is missing, **clear** on explicit null (if allowed), **update** when a value is provided, plus a validation test for invalid types/values. That provides stronger protection than merely asserting an Optional is non-null.

## 10. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| `Optional<String> result = null;` | Calling `isEmpty` still causes NPE and violates the Optional contract. | Always return an `Optional.of/empty/ofNullable` object. |
| `Optional.of(valueNullable)` | Throws NPE if value is null. | Use `ofNullable` **only when** null and absence mean the same thing; otherwise keep an explicit state type. |
| Unchecked `optional.get()` | Empty throws `NoSuchElementException`. | Use `orElseThrow`, `orElseGet`, `map`, or a checked branch. |
| `optional.orElse(expensiveCall())` | `expensiveCall()` is still evaluated even when present. | Use `orElseGet(() -> expensiveCall())` when lazy fallback is needed. |
| Treating `payload.get(key) == null` as "key missing" | A Map can contain a mapping to null. | Check `containsKey` when distinction is required. |
| Using `Optional.ofNullable(payload.get(key))` for three-state PATCH | Empty erases the distinction between ABSENT and EXPLICIT_NULL. | Use an explicit presence flag/enum/result type. |
| Treating `""`, `false`, `0`, or an empty collection as absence | These are valid values of their data types. | Apply domain validation instead of relying on isEmpty. |
| Using `==` on two Optionals | Optional is value-based and should not be compared by identity. | Compare via `equals` or inspect state. |
| Converting every lookup error to `Optional.empty()` | Hides timeouts, access errors, and bugs. | Use Empty only for contract-defined "not found"; real errors must take an error path. |
| Using `Stream.toList()` in a Java 11 lesson | That API does not exist on JDK 11. | Use `collect(Collectors.toList())` or `toUnmodifiableList()`. |

## 11. Design Decision Checklist

Before using Optional, answer these questions:

1. Is the API expressing a **result that may not exist**, or handling a field with a **valid null value**?
2. Is there a need to distinguish **field missing**, **field with null**, and **field with value**? If so, preserve the distinction starting at the parser/DTO.
3. If data is missing, is a fallback appropriate, or should an error/404 be returned? If the fallback is costly, use `orElseGet`.
4. Is `Optional.empty()` accidentally hiding network errors, exceptions, or invalid data?
5. Are blank data, 0, false, or empty lists valid values? If they should be excluded, have the validation rules been documented and tested?
6. Does the code preserve Java 11 compatibility? `isEmpty()` works; choose other APIs according to the target version.
7. Do unit tests verify the present branch, empty branch, and **source-data present-null** when required by business logic?

## 12. Self-Practice Exercises

**Exercise 1 — Predict:** for `Optional.of(" ")`, predict `isEmpty()` before and after `map(String::strip).filter(s -> !s.isBlank())`. Explain why the result changes due to validation rather than Optional itself.

**Exercise 2 — Error check:** replace `Optional.ofNullable(null)` with `Optional.of(null)` and observe the exception. Explain when an early NPE is right because an input is mandatory.

**Exercise 3 — PATCH data:** run the sample program, then replace `fields.get("middleName")` with `fields.get("unknown")` in the `collapsed` line. Both become Empty, yet `describeField` yields different outputs. Design a three-state `FieldChange` and write tests to prevent accidental data deletion.

**Exercise 4 — Lazy fallback:** write a supplier that increments a counter; compare invocation counts between `orElse(expensiveCall())` and `orElseGet(() -> expensiveCall())` when the Optional is present.

**Exercise 5 — API:** design `Optional<User> findUser(long id)` and the handling branch when the user does not exist; show a different error-reporting path when the database times out. Explain why Empty must not be used for all exceptions.

**Official, long-term API references:** [Optional in Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html), [Map in Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Map.html), [Optional in current Java SE](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html).

**Key takeaway:** `Optional.isEmpty()` asks "does this Optional lack a **non-null value**?". It **cannot** replace distinguishing "field not sent" from "field sent with null". Choose Optional for optional results; use a schema, presence indicator, or explicit stateful domain type when semantics require more than two states.
