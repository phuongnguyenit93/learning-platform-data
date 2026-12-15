# Checking for `null` at Data Boundaries When Designing Read-Only Collections (Java 10+)

## 1. Why Check for `null` Right at the Boundary?

In Java, reference types such as `String`, `List<String>`, or `Map<String, String>` **do not automatically guarantee non-`null` values**. An API receiving data from JSON, a database, service calls, user input, or another module may receive a `null` collection, a collection containing `null` elements, or a Map with `null` keys/values.

When designing an object that owns a **read-only snapshot**, many programs use the Java 10 factories:

```java
var roles = List.copyOf(inputRoles);
var attributes = Map.copyOf(inputAttributes);
```

These lines are examples inside a method, assuming `inputRoles` and `inputAttributes` already have suitable types.

**Key point:** `List.copyOf` and `Map.copyOf` **do not accept `null`** (likewise `Set.copyOf`). They throw `NullPointerException` if the source itself is `null` or the data inside contains an unsupported `null` value. This is a **current Java constraint**, not an old limitation that was later removed.

Proactively checking at the **input boundary** helps:

1. Catch bad data before it travels deep into the domain model.
2. Report contextual messages, such as `roles[2]` or `attributes[mode]`.
3. Define explicitly when `null` must be rejected, defaulted, or skipped.
4. Build unmodifiable snapshots with clear invariants for internal code.
5. Avoid turning a confusing `NullPointerException` at a late processing step into an unexpected failure.

A good policy does not merely “avoid NPEs”: it must **preserve the business meaning of missing or invalid data**.

## 2. Understanding the Four Common Kinds of `null`

Before writing a validator, distinguish where `null` appears.

| Where It Appears | Example | Risk When Creating Read-Only Results |
| --- | --- | --- |
| The collection object itself | `List<String> roles = null;` | `List.copyOf(roles)` throws `NullPointerException` |
| List/Set element | `Arrays.asList("read", null)` | `List.copyOf` / `Set.copyOf` reject `null` elements |
| Map key | `map.put(null, "x")` on `HashMap` | `Map.copyOf(map)` rejects `null` keys |
| Map value | `map.put("mode", null)` on `HashMap` | `Map.copyOf(map)` rejects `null` values |

**Do not wrongly infer that because `HashMap` or `ArrayList` accepts `null`, `copyOf` also accepts it.** Each implementation/factory has its own contract.

Current Java example:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

var list = new ArrayList<String>();
list.add("A");
list.add(null); // ArrayList allows null

var map = new HashMap<String, String>();
map.put("mode", null); // HashMap allows null

// List.copyOf(list); // NullPointerException
// Map.copyOf(map);   // NullPointerException
```

Statements using `var` must sit inside a method or suitable block; imports are shown to indicate the classes involved. The commented `copyOf` statements are **calls that compile yet throw an exception at runtime**.

## 3. Checking the Input Container with `Objects.requireNonNull`

`Objects.requireNonNull` belongs to `java.util.Objects` and is designed to validate that required parameters/data are non-`null`.

```java
static List<String> snapshotRoles(List<String> input) {
    Objects.requireNonNull(input, "roles");
    return List.copyOf(input);
}
```

The snippet above is an illustrative method inside a class and requires importing `java.util.List` and `java.util.Objects`.

When `input == null`, `requireNonNull` throws `NullPointerException` with the message `"roles"` instead of letting the error surface deeper down. For valid inputs, it returns **the input reference itself**.

Common overloads:

```java
Objects.requireNonNull(value);              // NPE if null
Objects.requireNonNull(value, "fieldName"); // NPE with message
Objects.requireNonNull(value, () -> "field " + index); // builds message on demand
```

The overload taking `Supplier<String>` avoids constructing complex messages in the non-error case. Do not overuse lambdas for every short message.

**Distinguish programming errors from business errors:** `NullPointerException` from `requireNonNull` is appropriate when the API contract states a required parameter must not be null. For user input that may be invalid per business rules, the application may choose a dedicated validation error or `IllegalArgumentException`/structured error object. There is no rule that every null value from a request must become an NPE; what matters is the contract and the responsible layer.

## 4. Checking Every Element Before Calling `List.copyOf`

A **non-null** list can still contain null elements. Calling only `Objects.requireNonNull(input)` does not guarantee `List.copyOf(input)` will succeed.

Fail-fast solution with positional message:

```java
static <T> List<T> strictList(List<? extends T> source, String field) {
    Objects.requireNonNull(source, field);
    for (int i = 0; i < source.size(); i++) {
        Objects.requireNonNull(source.get(i), field + "[" + i + "]");
    }
    return List.copyOf(source);
}
```

This is an **illustrative method**, requiring `java.util.List` and `java.util.Objects`. Example:

```java
var roles = strictList(List.of("reader", "writer"), "roles"); // valid
// strictList(Arrays.asList("reader", null), "roles");
// throws NullPointerException with message "roles[1]"
```

For APIs accepting a `Collection` rather than a `List`, iterate with a `for` loop and maintain an incrementing counter following **iteration order**. When the input is actually a `List`, formatting `field[index]` pinpoints the element directly. If the source is a collection with an expensive `get` operation or an unusual view, a single iterator pass may be better while preserving the validator's semantics.

**Important for concurrency:** checking and then calling `copyOf` are two steps. If another thread can mutate the source between the two steps, validation and snapshotting are not atomic. With a shared mutable source, coordinate updates (e.g., same lock) or produce stable input data before validating. `List.copyOf` does not automatically turn a concurrently modified collection into an atomic snapshot.

## 5. Checking Keys and Values Before Calling `Map.copyOf`

A Map has two places to validate: **key** and **value**. This often matters at JSON/configuration boundaries, where keys identify fields.

```java
static <K, V> Map<K, V> strictMap(
        Map<? extends K, ? extends V> source,
        String field) {
    Objects.requireNonNull(source, field);

    for (var entry : source.entrySet()) {
        var key = Objects.requireNonNull(entry.getKey(),
                field + " contains null key");
        Objects.requireNonNull(entry.getValue(),
                field + "[" + key + "]");
    }
    return Map.copyOf(source);
}
```

This is an illustrative method inside a class, requiring `java.util.Map` and `java.util.Objects`. Example:

```java
var props = new HashMap<String, String>();
props.put("mode", null);

// strictMap(props, "properties");
// NullPointerException: properties[mode]
```

Validating each mapping yourself tells you **exactly which field is missing**, rather than getting an NPE without a specific key from `Map.copyOf`.

**The `Map.get` issue:** on a Map allowing null values, `map.get("mode") == null` can mean:

- key `"mode"` does not exist; or
- the key exists and maps to `null`.

Use `map.containsKey("mode")` if business logic must distinguish these two cases. `Map.copyOf` disallows storing null values, so after converting to a `copyOf` result, every existing key is paired with a non-null value.

## 6. Checking `Set.copyOf` and Non-Unique Data

`Set.copyOf`, also introduced in Java 10, requires the input collection to be **non-null and free of null elements**:

```java
var source = java.util.Arrays.asList("A", "B", null);
// var result = Set.copyOf(source); // NullPointerException
```

Unlike a List, a Set does not define index-based order. For error messages, iterate each element and report the field name or record details:

```java
static <T> Set<T> strictSet(Collection<? extends T> source) {
    Objects.requireNonNull(source, "permissions");
    for (var permission : source) {
        Objects.requireNonNull(permission, "permissions contains null element");
    }
    return Set.copyOf(source);
}
```

The snippet above requires `java.util.Collection`, `Objects`, and `Set`.

If the input collection contains elements equal under `equals`, `Set.copyOf` keeps one representative per duplicate group; do not assume uniqueness violations are errors by default. If business logic must **reject duplicate records**, add a separate check before building the Set. `null` and duplicates are **two distinct kinds of constraints** and must not be conflated.

## 7. Do Not Confuse a `copyOf` Snapshot with a Non-Directly-Modifiable View

Compare:

```java
var source = new ArrayList<String>();
source.add("reader");
source.add(null);

var editable = new ArrayList<>(source);
var liveView = Collections.unmodifiableList(source);

// List.copyOf(source); // NullPointerException
```

The snippet requires `java.util.ArrayList`, `java.util.Collections`, and `java.util.List`.

- `new ArrayList<>(source)` creates a modifiable structural copy that **allows null**.
- `Collections.unmodifiableList(source)` returns a view disallowing modification through the view yet **reflecting changes from the backing source**; if the backing list allows null, the view can see null too.
- `List.copyOf(source)` creates an unmodifiable list that **does not reflect later structural source edits** and **rejects null**.

Hence, replacing an old wrapper with `List.copyOf` can be **a data-contract change**, not merely a syntax cleanup.

If you need an **unmodifiable snapshot that must retain meaningful nulls**, one approach is:

```java
List<String> nullableSnapshot =
        Collections.unmodifiableList(new ArrayList<>(source));
```

This creates a private `ArrayList` and wraps a view over that copy. To preserve structural snapshot properties, no other code may hold a reference to and mutate the backing copy. Mutable elements still share references (*shallow copy*).

**Do not secretly filter out nulls just so you can use `List.copyOf`.** If null means “unconfirmed” or “no data,” dropping it can strip away meaning for readers.

## 8. Three Null-Handling Policies at Boundaries

No single policy fits every domain. A design must define what missing values mean.

### 8.1. Policy A: Reject (*reject*)

If `userId`, `role`, or `currencyCode` is required data, **disallow null** and report the error location:

```java
String userId = Objects.requireNonNull(rawUserId, "userId");
```

Only then construct domain objects or read-only collections. This keeps internal state simple: processing methods do not have to keep checking for null on guaranteed fields.

Do not use defaulting to mask errors when missing data should fail the request.

### 8.2. Policy B: Replace with a Default (*default*)

If business rules state “if locale is missing, pick the default locale,” you can use:

```java
String locale = Objects.requireNonNullElse(rawLocale, "vi-VN");
```

`Objects.requireNonNullElse` has existed since Java 9 and remains current. If both the value and the default are null, the method throws `NullPointerException`. Use it when **defaulting is an approved business rule**, not to erase traces of bad data.

Distinguish `null` from an empty string `""` and whitespace-only strings: `requireNonNullElse` **only** handles null; it does not trim, parse, or validate formatting.

### 8.3. Policy C: Drop Null Elements (*filter*)

If an auxiliary event list means “care only about non-null elements,” you can filter before creating an unmodifiable result:

```java
var accepted = java.util.Arrays.asList("reader", null, "writer")
        .stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());

// accepted = [reader, writer]
```

The snippet above requires importing `java.util.Objects` and `java.util.stream.Collectors`. `Collectors.toUnmodifiableList` has existed since Java 10; if nulls **are not filtered**, this collector rejects null.

**Do not overuse `filter(Objects::nonNull)` on required data.** For instance, a null line item in a list of transaction lines is usually an input error, not a line that may be silently skipped and ignored.

## 9. Distinguishing `Optional` from `null` in API Design

`Optional<T>` expresses a potentially absent result without needing `null` as a signal:

```java
Optional<String> maybeName = Optional.ofNullable(rawName);
```

`Optional.ofNullable(null)` returns `Optional.empty()`, whereas `Optional.of(null)` throws `NullPointerException`.

Yet do not replace every required value with `Optional.empty()`. If a field is **required**, turning null into empty without reporting an error can hide bad data. `Optional` fits when absence is an **explicitly defined contract state**.

For example, representing a Map where a key exists with an optional value:

```java
Map<String, Optional<String>> fields = Map.of(
        "nickname", Optional.empty(),
        "language", Optional.of("vi")
);
```

This uses a **non-null** `Optional` object as the value, different from a `null` Map value. However, a Map missing a key and a Map mapping a key to `Optional.empty()` can carry different meanings; the API must explain this clearly.

## 10. Collectors Producing Unmodifiable Collections Also Check for Null

Java 10 added these collectors:

- `Collectors.toUnmodifiableList()`
- `Collectors.toUnmodifiableSet()`
- `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` and the overload with a merge function.

These collectors also **disallow null elements/keys/values** per their respective contracts.

```java
var users = java.util.Arrays.asList("A", null, "B");

// users.stream().collect(Collectors.toUnmodifiableList());
// Throws NullPointerException when collecting.

var cleanedUsers = users.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());
```

Some other List-creating APIs may have **different** null contracts. For example, `Stream.toList()` (since Java 16) returns an unmodifiable list yet does not enforce the same null prohibition as `Collectors.toUnmodifiableList()`. **Do not infer null policies solely from the result being an unmodifiable List**; read the Javadoc of the exact factory/collector used.

With Map collectors, besides checking null, you must also decide the policy when **two keys are equal**: the overload without a merge function can throw `IllegalStateException` on duplicate keys. That is a separate concern, not automatically resolved by null checking.

## 11. Prefer Actionable Error Messages

An exception stating only “`NullPointerException`” is rarely enough to help data authors identify which record is wrong. When validating at boundaries, good messages should state:

- **Field name**: `roles`, `properties`, `userId`.
- **Position**: `roles[1]` for lists.
- **Affected key**: `properties[mode]` for Maps.
- **Rule**: “must not be null” or “required field”.
- **Non-sensitive context**: e.g., row index, field code; avoid putting secret tokens or sensitive content into exceptions/logs.

Validation pattern:

```java
Objects.requireNonNull(roles, "roles");
for (int i = 0; i < roles.size(); i++) {
    Objects.requireNonNull(roles.get(i), "roles[" + i + "]");
}
```

In a domain or service class, consider consolidating rules into the input constructor/factory so every object-creation path passes through validation. If data comes from a request, exceptions can be translated into validation messages suitable for the HTTP/UI layer, yet never “swallow” errors and silently return empty results.

**Null differs from other rules:** a non-null string can still be malformed, empty, or unauthorized. `Objects.requireNonNull` does not replace checking those business invariants.

## 12. Runnable Java 17+ Program: Validate Then Store Snapshot

Create the file `BoundaryValidationDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class BoundaryValidationDemo {

    static final class Settings {
        private final List<String> roles;
        private final Map<String, String> properties;

        Settings(List<String> inputRoles,
                 Map<String, String> inputProperties) {
            Objects.requireNonNull(inputRoles, "roles");
            Objects.requireNonNull(inputProperties, "properties");

            for (int i = 0; i < inputRoles.size(); i++) {
                Objects.requireNonNull(
                        inputRoles.get(i), "roles[" + i + "]");
            }

            for (var entry : inputProperties.entrySet()) {
                var key = Objects.requireNonNull(
                        entry.getKey(), "properties key");
                Objects.requireNonNull(entry.getValue(),
                        "properties[" + key + "]");
            }

            this.roles = List.copyOf(inputRoles);
            this.properties = Map.copyOf(inputProperties);
        }

        List<String> roles() {
            return roles;
        }

        Map<String, String> properties() {
            return properties;
        }
    }

    static void check(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=OK");
        } catch (NullPointerException e) {
            System.out.println(name + "="
                    + e.getClass().getSimpleName()
                    + ":" + e.getMessage());
        }
    }

    public static void main(String[] args) {
        var sourceRoles = new ArrayList<String>(
                List.of("reader", "writer"));
        var sourceProperties = new LinkedHashMap<String, String>();
        sourceProperties.put("mode", "safe");

        var settings = new Settings(sourceRoles, sourceProperties);
        sourceRoles.add("admin");
        sourceProperties.put("mode", "unsafe");

        System.out.println("roles=" + settings.roles());
        System.out.println("properties="
                + new TreeMap<>(settings.properties()));

        check("nullRoles", () -> new Settings(null, Map.of()));
        check("nullRole", () -> new Settings(
                Arrays.asList("reader", null), Map.of()));

        var badProperties = new HashMap<String, String>();
        badProperties.put("mode", null);
        check("nullValue", () -> new Settings(
                List.of("reader"), badProperties));

        var filtered = Arrays.asList("reader", null, "writer")
                .stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("filtered=" + filtered);

        System.out.println("default="
                + Objects.requireNonNullElse(null, "guest"));
    }
}
```

Compile/run:

```bash
javac BoundaryValidationDemo.java
java BoundaryValidationDemo
```

Output:

```text
roles=[reader, writer]
properties={mode=safe}
nullRoles=NullPointerException:roles
nullRole=NullPointerException:roles[1]
nullValue=NullPointerException:properties[mode]
filtered=[reader, writer]
default=guest
```

**Reading the output according to contract:**

1. `Settings` checks that both input collections are non-null, each role element is non-null, and each property key/value is non-null.
2. `List.copyOf` and `Map.copyOf` produce unmodifiable snapshots; afterward `sourceRoles.add("admin")` or `sourceProperties.put("mode","unsafe")` does not change the data structures held by `settings`.
3. `TreeMap` is used **only to print in deterministic key order**; `Map.copyOf` does not guarantee iteration order.
4. The three intentional failures carry **specific positional context** produced by `Objects.requireNonNull`.
5. `filtered` illustrates **intentional** null removal before creating an unmodifiable List.
6. `Objects.requireNonNullElse(null, "guest")` returns the default value `"guest"`; defaulting must be permitted by business rules.

The example uses `var` inside methods and `copyOf`/`toUnmodifiableList` APIs introduced in Java 10; no preview APIs or deprecated technologies are required.

## 13. Designing Classes with a Non-Null Invariant

Ideally, a domain object after successful creation can promise:

> `roles` and `properties` are non-null; every role, key, and value is non-null; neither collection allows structural edits through its API; later changes to the input collections do not alter stored mappings/elements.

This contract reduces repetitive checks inside internal code. When reading `settings.roles()`, business logic does not need branches handling null containers or null elements in every loop.

However, **element values** must still be evaluated: `List.copyOf` and `Map.copyOf` **do not deep-copy** objects. If a list holds `StringBuilder` or a map holds mutable objects, those objects can still change state from outside. If a deeply immutable snapshot is required, use immutable value objects or copy element data per design.

Furthermore, copying from a concurrently updated collection may require separate synchronization. Null checking does not make input thread-safe.

## 14. Common Mistakes

| Situation | Why Is It Wrong / Error-Prone? | How to Handle |
| --- | --- | --- |
| `List.copyOf(input)` when `input == null` | Factory throws `NullPointerException` without a specific field message | `Objects.requireNonNull(input, "input")` at the boundary |
| Checking only `input != null` and assuming elements are valid | Collection may still contain null | Iterate elements and validate with position before copying |
| `Map.copyOf(map)` with null key/value | Factory rejects both forms of null | Check keys and values separately, naming the failing key/field |
| Automatically calling `filter(Objects::nonNull)` on every list | Can silently drop a required record | Filter only when it is a business rule |
| Using `requireNonNullElse` with an invalid default | Default value can mask bad input | Use only for optional fields with approved defaults |
| Assuming `Collections.unmodifiableList` removes null | Unmodifiable view does not imply null-prohibition | Rely on the backing list's contract |
| Assuming `List.copyOf` makes mutable elements immutable | Only shallow-copies references | Choose immutable value objects or proper deep copy |
| Using `map.get(key) == null` to conclude a key is absent on a nullable Map | Null value and missing key both return `null` | Also check `containsKey` when distinction matters |
| Validating source then letting another thread mutate it before `copyOf` | Validation and copy steps are not atomic | Use a stable source or shared synchronization |
| Relying on `Map.copyOf` to preserve `LinkedHashMap` order | Factory promises no iteration order | Sort only on output or use a structure with an order contract |
| Swallowing `NullPointerException` and returning an empty list | Hides real data errors | Report contextual error or handle per defined policy |

## 15. Self-Check Exercises

### Exercise 1: Results of Three Factories

```java
var raw = java.util.Arrays.asList("A", null, "B");
// var a = List.copyOf(raw);
var b = new ArrayList<>(raw);
var c = Collections.unmodifiableList(raw);
```

**Answer:** `List.copyOf(raw)` throws `NullPointerException` due to the null element. `b` accepts null and creates a structurally modifiable copy. `c` is a view disallowing direct edits yet still reflecting the source, and can contain null. Illustrative snippets require importing `java.util.List`, `ArrayList`, `Collections`, or using fully qualified names.

### Exercise 2: Distinguishing Absent Key and Null Value

```java
var map = new HashMap<String, String>();
map.put("mode", null);
boolean a = map.containsKey("mode");
boolean b = map.containsKey("other");
```

**Answer:** `a == true` and `b == false`, even though both `map.get("mode")` and `map.get("other")` return null. `Map.copyOf(map)` throws `NullPointerException` due to the null value.

### Exercise 3: Choosing Reject / Default / Filter

Given three fields: required `userId`, optional `locale` defaulting to `"vi-VN"`, and a `suggestions` list allowing null entries to be skipped, state the policy.

**Answer:** `userId` should validate and reject null; `locale` can use `Objects.requireNonNullElse(rawLocale, "vi-VN")` if business rules allow; `suggestions` can use `filter(Objects::nonNull)` and collect. Choosing three distinct policies is intentional based on **the meaning of each field**.

### Exercise 4: Is the Snapshot Guaranteed Deeply Immutable?

```java
var mutable = new StringBuilder("A");
var source = List.of(mutable);
var snapshot = List.copyOf(source);
mutable.append("B");
```

**Answer:** `snapshot.get(0).toString()` returns `"AB"` because `snapshot` still references the same `StringBuilder`. No structural list edit occurred; this is a consequence of shallow copying.

### Exercise 5: When Can an Error Occur?

Every element of an `ArrayList` was checked to be non-null, yet another thread can mutate the list before `List.copyOf` runs. Does the prior validation guarantee copying will succeed?

**Answer:** No. If a mutable source is accessed/mutated concurrently without coordination, a race condition can occur; validation and copying are not one atomic operation. Use a stable source or synchronize under the same rule to build the snapshot.

## 16. Boundary Application Checklist

Before storing data into an object with read-only collections, verify:

1. **Is the container required to be non-null?** If yes, validate explicitly by name.
2. **Can List/Set elements be null?** If not, check each element before `copyOf`.
3. **Are Map keys and values allowed to be null?** If not, validate both; do not check only `map != null`.
4. **If null has meaning, is the policy reject, default, filter, or an optional-state representation?** Align with business logic.
5. **Do error messages give enough location context to act on?** Prefer `field[index]`, `field[key]`, and structured error codes when needed.
6. **Is the input data stable during validation and copying?** If not, use synchronization or an appropriate snapshot capture point.
7. **Does the result need to preserve order?** `List.copyOf` preserves iteration order, whereas `Set.copyOf`/`Map.copyOf` promise no iteration order.
8. **Are element objects mutable?** Decide whether immutable values/deep copies are needed.
9. **Are you using an unmodifiable view and mistaking it for a snapshot?** Distinguish `Collections.unmodifiable*` from `copyOf`.
10. **Are you ignoring errors by returning empty collections?** That is only valid if explicitly stated in the API contract.

## Conclusion

**Checking for `null` at data boundaries is a contract-design step, not merely exception handling.** In Java 10+, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` create unmodifiable collections and **reject null data** according to their respective rules. `Objects.requireNonNull` enables failing early with clear context; `Objects.requireNonNullElse`, `Optional.ofNullable`, or `filter(Objects::nonNull)` should only be used when permitted by business policy.

Validate the container, elements, Map keys/values, and source stability before creating a snapshot. Once successful, internal objects can rely on clean invariants, cutting down repetitive null checks and preventing data loss caused by overly aggressive defaulting or filtering.

## Official References

- [Java SE 26 — `Objects.requireNonNull` and `requireNonNullElse`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html): checking required non-null parameters and controlled defaulting.
- [Java SE 26 — `List.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): disallows null container or elements, returns an unmodifiable list.
- [Java SE 26 — `Set.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): disallows null, handles duplicate elements per Set contract.
- [Java SE 26 — `Map.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): disallows null keys/values, keeps a snapshot of mappings.
- [Java SE 26 — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): unmodifiable view over a backing list, does not automatically forbid null.
- [Java SE 26 — `Collectors.toUnmodifiableList`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): Java 10 collector producing an unmodifiable List and rejecting null.
- [Java SE 26 — `Optional.ofNullable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html#ofNullable(T)): representing intentional absence.
