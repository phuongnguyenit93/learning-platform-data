# of, ofNullable, empty, and Choosing Creation by Contract

## Learning Objectives

In Java, not every call is guaranteed to produce a value. Looking up a customer by ID may find nothing; a user may leave out a middle name; a configuration lookup may miss a key. Previously, many APIs returned `null` to express absence, forcing callers to remember `null` checks at every step. **`Optional<T>`** is a container type that clearly expresses a result **may hold one value of type `T` or no value**.

However, how you construct an `Optional` is also a **contract design decision**. The three static methods `Optional.of`, `Optional.ofNullable`, and `Optional.empty` do not differ merely in syntax: they tell the reader whether the system **guarantees the value is non-null**, whether `null` from a legacy API **is permitted to mean absence**, and **when having no data is an intentional result**.

After this lesson, learners will be able to:

- Distinguish the input types and outcomes of `Optional.of(value)`, `Optional.ofNullable(value)`, and `Optional.empty()`.
- Explain accurately why `Optional.of(null)` throws an error while `ofNullable(null)` returns empty.
- Choose a factory by **data contract**, rather than picking `ofNullable` out of habit to mask all `null` values.
- Design APIs that return `Optional<T>` when "not found" is a valid case; distinguish it from invalid input and infrastructure errors.
- Read chains of `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `or`, and `stream` without confusing **creating** with **consuming** an Optional.
- Avoid common mistakes: returning `null` instead of `Optional.empty()`, calling `get()` without checks, nesting `Optional<Optional<T>>`, or comparing Optionals with `==`.
- Apply these patterns to data from repositories, user forms, and legacy APIs, along with the primitive variants `OptionalInt`, `OptionalLong`, and `OptionalDouble`.

> This lesson uses Java 8 and above. `Optional.stream()` and `Optional.or(...)` were added in Java 9; `Optional.isEmpty()` in Java 11; the complete sample program uses `record` and Java 17+ utilities. The snippets are independent illustrations of contracts; they are not necessarily meant to be pasted verbatim into a single file.

## 1. The Problem: `null` Does Not Explain Intent

Suppose a repository has a method:

```java
Customer findById(String id);
```

If it returns `null`, the caller must infer on their own:

- Does the customer not exist?
- Did the query fail and swallow the error?
- Did the database return an invalid record?
- Does the method permit `null` by contract, or is it a programming bug?

Nothing in that signature helps distinguish those situations. If called directly:

```java
String email = repository.findById("u-404").email();
```

a `NullPointerException` can occur far away from the real cause.

A more explicit API can declare:

```java
Optional<Customer> findById(String id);
```

Then the intended meaning is: *for a valid ID, the result may contain a customer or not find one*. The caller must actively handle the possibility of missing data when retrieving the value.

`Optional<T>` addresses **the possibility of absence**. It does not know on its own why data is missing, does not handle database failures, and does not replace validating the input ID.

### 1.1. Optional Is a Container Type, Not a New Null Value

At the model level:

```text
Optional<T>
    ├── Contains one non-null value of T
    └── Contains no value

Example:
Optional<Customer>
    ├── Customer("u-1", ...)
    └── empty
```

Java `Optional` can be used as a two-case choice type, close to `Option<T>` in many functional programming languages. However, it should not be equated with a `Result<T, E>` type that can **carry a specific error code**: `Optional.empty()` reveals no cause.

### 1.2. The Three Most Important Ways to Create One

```java
Optional<String> definitelyPresent = Optional.of("An");

String maybeNickname = null;
Optional<String> possiblyPresent =
    Optional.ofNullable(maybeNickname);

Optional<String> deliberatelyMissing =
    Optional.empty();
```

All three expressions have type `Optional<String>`, yet they express **three different levels of certainty about the data source**.

## 2. Comparison Table of `of`, `ofNullable`, and `empty`

| Factory | Input parameter | When input is non-null | When input is `null` | Contract message |
| --- | --- | --- | --- | --- |
| `Optional.of(value)` | `T value` | Optional containing `value` | **Throws `NullPointerException`** | "This value must exist" |
| `Optional.ofNullable(value)` | `T value` | Optional containing `value` | **Returns empty Optional** | "This source may be absent as null" |
| `Optional.empty()` | None | Not applicable | Not applicable | "Result intentionally has no value" |

The paths can be illustrated as follows:

```mermaid
flowchart TD
    V["Input value"] --> C{"Source contract?"}
    C -->|"Must be non-null"| OF["Optional.of(value)"]
    C -->|"null means absent"| ON["Optional.ofNullable(value)"]
    C -->|"No value to return"| EM["Optional.empty()"]
    OF --> NP{"Is value null?"}
    NP -->|"Yes"| ERR["NullPointerException"]
    NP -->|"No"| SOME["Optional containing value"]
    ON --> Q{"Is value null?"}
    Q -->|"Yes"| NONE["Optional.empty"]
    Q -->|"No"| SOME
    EM --> NONE
```

**Short rule:** `of` asserts *a value is present*; `ofNullable` converts *nullable → Optional*; `empty` intentionally represents *no value*. Choosing the wrong factory can alter the program's failure behavior, not just its syntax.

## 3. `Optional.of(value)`: Input Must Be Non-`null`

Conceptual signature:

```java
public static <T> Optional<T> of(T value);
```

Example:

```java
Optional<Integer> port = Optional.of(8080);
Optional<String> mode = Optional.of("production");

System.out.println(port.isPresent()); // true
System.out.println(mode.orElse("default")); // "production"
```

By using `of`, the author explicitly declares that the input value **must** be present. If violated:

```java
String email = null;

// Optional<String> invalid = Optional.of(email);
// Throws NullPointerException immediately at the of(email) call.
```

This is an **intentional contract failure of the factory**, not a bug in `Optional`. It catches `null` data at a boundary where `null` should never appear.

### 3.1. Why Is `of` More Useful Than `ofNullable` in Some Cases?

Consider data from a function committed to always returning a result:

```java
static String applicationName() {
    return "Learning Platform";
}

Optional<String> name = Optional.of(applicationName());
```

Even though you should not wrap an always-present value in Optional purely for decoration, if an outer API **must return Optional**, using `of` preserves the signal "must not be null". If `applicationName()` accidentally returns `null` after refactoring, `of` flags the violation immediately.

Conversely:

```java
Optional<String> name =
    Optional.ofNullable(applicationName());
```

would turn an unexpected bug into `Optional.empty()`, making callers think that having no application name is a valid business state.

**Do not automatically replace `of` with `ofNullable` to avoid exceptions** if null is actually a data bug that must be fixed.

### 3.2. Generic Type Is Inferred from the Value

```java
Optional<String> text = Optional.of("hello");
Optional<Long> number = Optional.of(42L);
```

Java infers `T` as `String` and `Long`. With primitive types, generics must use wrappers such as `Integer`, `Long`, `Double`; the variants `OptionalInt`, `OptionalLong`, and `OptionalDouble` may be more suitable in numeric pipelines.

### 3.3. `of` Does Not Copy or Freeze Objects

```java
List<String> mutable = new ArrayList<>();
mutable.add("A");

Optional<List<String>> wrapped =
    Optional.of(mutable);

mutable.add("B");

System.out.println(wrapped.orElseThrow());
// [A, B]
```

`Optional` holds a **reference to the list**; it does not snapshot or make the list immutable. If stable data is needed, use immutable data types or make a copy with a clear ownership policy:

```java
Optional<List<String>> safeSnapshot =
    Optional.of(List.copyOf(mutable));
```

`List.copyOf` (Java 10+) returns a list that cannot be modified through standard APIs, though it does not deep-copy mutable elements inside.

## 4. `Optional.ofNullable(value)`: Converting a Potentially Null Source to Optional

Signature:

```java
public static <T> Optional<T> ofNullable(T value);
```

This method handles both cases:

```java
Optional<String> one = Optional.ofNullable("An");
Optional<String> two = Optional.ofNullable(null);

System.out.println(one.isPresent()); // true
System.out.println(two.isEmpty());   // true, Java 11+
```

Here, `null` is converted into the **absent state** rather than throwing an exception.

### 4.1. Appropriate Case: Bridging a Legacy API Where Null Means "Not Found"

Suppose a legacy repository has the contract:

```java
// Legacy: returns null when not found, throws exception if query fails.
Customer findNullableById(String id);
```

A modern adapter can be written:

```java
Optional<Customer> findById(String id) {
    Objects.requireNonNull(id, "id");
    return Optional.ofNullable(
        legacyRepository.findNullableById(id)
    );
}
```

Here using `ofNullable` has a clear purpose: **converting the legacy API's null policy into an explicit result type**. If the repository throws an exception due to a DB error, the exception still propagates; `ofNullable` does not swallow it.

### 4.2. Appropriate Case: Optional Form Fields Allowed to Be Blank

```java
String middleNameFromForm = null;

Optional<String> middleName =
    Optional.ofNullable(middleNameFromForm);

String display = middleName.orElse("(no middle name)");
```

If a middle name is optional information, null at the input boundary can carry a valid meaning. Using `ofNullable` represents that situation clearly for the rest of the program.

However, an **empty string** `""` does not automatically become empty:

```java
Optional<String> blank =
    Optional.ofNullable("");

// blank.isPresent() == true.
```

If the application treats empty or whitespace-only strings as "not provided", **normalization rules** must be added as a separate step:

```java
static Optional<String> normalizedNickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)            // Java 11+
        .filter(s -> !s.isEmpty());
}

normalizedNickname(null);    // empty
normalizedNickname("  ");    // empty
normalizedNickname(" An ");  // Optional containing "An"
```

`ofNullable` only recognizes `null`. It **does not** automatically understand business rules like blank strings, negative values, expired codes, or invalid names.

### 4.3. Using `ofNullable` Can Hide Contract Violations

Suppose a function `loadRequiredSettings()` is designed **never** to return null. Using:

```java
Optional<Settings> settings =
    Optional.ofNullable(loadRequiredSettings());
```

can turn a programming or configuration bug into a seemingly valid "missing settings" state. If the contract requires settings to always exist, **assert that the input is non-null** with `Objects.requireNonNull` (or `Optional.of` if Optional is genuinely required by the API).

The question to ask is not "which factory avoids NPE?" but **"what is null from this source permitted to represent?"**

## 5. `Optional.empty()`: Intentionally Representing No Result

Signature:

```java
public static <T> Optional<T> empty();
```

When you know for sure that **there is no value to return**, use `empty()` rather than creating an `Optional` from `null`:

```java
static Optional<String> couponFor(boolean eligible) {
    if (!eligible) {
        return Optional.empty();
    }

    return Optional.of("WELCOME");
}
```

Here, the ineligible branch is not a technical error; there is simply no discount code under the example rule.

### 5.1. Generic Type of `empty`

```java
Optional<Customer> missingCustomer = Optional.empty();
Optional<Integer> missingAge = Optional.empty();
```

The compiler uses the target type to infer `T`. When a complex generic expression needs an explicit type witness:

```java
Optional<Customer> missing =
    Optional.<Customer>empty();
```

`Optional.empty()` does not contain `null` as a **present value**: it represents **the absence of a value**.

### 5.2. Do Not Assume `empty` Is an Identity Singleton

```java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.ofNullable(null);

System.out.println(a.equals(b)); // true
```

Even though an implementation may reuse a single instance for empty, the Java specification does not guarantee that `Optional.empty()` always returns the **exact same object** in all circumstances. **Do not use `a == b` to check for an empty Optional.**

Instead:

```java
boolean missing = a.isEmpty();      // Java 11+
boolean equivalent = a.equals(b);   // Content-based comparison
```

In Java 8, `!a.isPresent()` can be written instead of `isEmpty()`.

### 5.3. Optional Is a Value-Based Class

`Optional` is considered **value-based**: compare by value (`equals`) and do not rely on instance identity. Do not use an `Optional` as a lock for `synchronized` or rely on `System.identityHashCode` for business logic; performing identity-sensitive operations on value-based classes can produce undesirable behavior.

In design, what matters is **whether a value is present or absent**, not which Optional wrapper instance was allocated.

## 6. Choosing a Factory by Contract, Not Syntactic Tricks

Ask three questions when writing an API that returns `Optional<T>`:

1. **Is the `T` value in the current branch guaranteed non-null?** If yes and the API needs Optional, use `Optional.of(value)`.
2. **Does the value come from a boundary where null means "absent"?** Use `Optional.ofNullable(value)`.
3. **Does the decision path know for certain there is no result?** Use `Optional.empty()`.

Scenario table:

| Scenario | Usually appropriate factory | Explanation |
| --- | --- | --- |
| Valid `new Customer(...)` constructed | `of(customer)` | Required non-null value |
| Legacy repository returns null on not found | `ofNullable(found)` | Convert valid null at boundary |
| `Map.get(key)` where null means missing | `ofNullable(map.get(key))` | 0-or-1 value model |
| Does not meet criteria to issue coupon | `empty()` | Intentionally emit no value |
| Required config value but API returns null due to bug | Usually **report error**, not silent `empty` | Missing required data is not "valid absence" |
| Database error or lost connection | Exception / typed-error `Result` | Should not turn errors into empty |
| Malformed string parsing needs message | `Result`/validation | Empty does not retain the cause |
| Optional field from request, null means omit | `ofNullable(value)` | Matches form semantics |
| String may be empty or whitespace | `ofNullable` then normalize and `filter` | Business rule differs from null check |

A common design mistake:

```java
try {
    return Optional.ofNullable(database.query(id));
} catch (Exception error) {
    return Optional.empty(); // Easily loses failure information!
}
```

If `database.query(id)` fails due to a timeout, turning it into empty makes the caller think **the record was not found**. Instead, define a clear error-handling contract: throw a defined infrastructure exception, return a `Result` type, or preserve error details for the calling layer.

## 7. "Not Found", "Invalid Input", and "Infrastructure Failure" Are Not the Same

A customer lookup receiving an `id` can have at least three outcomes:

- `id` is valid, but no corresponding customer exists.
- `id` is invalid (null, blank, or malformed).
- The query could not be executed because infrastructure failed.

`Optional<Customer>` **can only represent having a customer or not having one**. It does not carry details to distinguish all of those situations.

### 7.1. A Clear API Contract

```java
static Optional<Customer> findCustomer(String id) {
    Objects.requireNonNull(id, "id");
    if (id.isBlank()) {
        throw new IllegalArgumentException("id is blank");
    }

    Customer found = legacyRepository.findNullableById(id);
    return Optional.ofNullable(found);
}
```

In this illustrative contract:

- `id == null`: parameter error, throws `NullPointerException` from `requireNonNull`.
- `id.isBlank()`: parameter error, throws `IllegalArgumentException`.
- No record: repository returns null, adapter returns `Optional.empty()`.
- Record exists: returns `Optional.of(customer)` via `ofNullable`.
- Query failed: infrastructure exception propagates or is converted to a typed error at the appropriate layer.

Exception policies may vary by project, but they must be **consistent and documented**, rather than letting the factory decide the entire semantics on its own.

### 7.2. When Failure Reasons Are Needed, Use an Explicit Sum Type

A conceptual example:

```java
sealed interface LookupResult<T>
    permits Found, NotFound, LookupFailed {}

record Found<T>(T value) implements LookupResult<T> {}

record NotFound<T>() implements LookupResult<T> {}

record LookupFailed<T>(String message)
    implements LookupResult<T> {}
```

With Java 17, a sealed hierarchy + records can express **three variants**; if using `Result<T,E>`, success and failure can be distinguished as data. `Optional<T>` is usually more suitable when **only valid absence exists and detailed diagnostics are unnecessary**.

These example types do not have to replace infrastructure exceptions. Design must also consider retry policies, logging, error information security, and API contracts.

## 8. Return Optional at Boundaries, Never Return `null` Instead of Optional

Once you declare:

```java
Optional<Customer> findCustomer(String id);
```

every return path must supply **a non-null Optional**. This is an extremely important convention. Wrong:

```java
static Optional<String> broken(boolean found) {
    if (!found) {
        return null; // Violates the Optional contract!
    }

    return Optional.of("A");
}
```

Right:

```java
static Optional<String> correct(boolean found) {
    if (!found) {
        return Optional.empty();
    }

    return Optional.of("A");
}
```

If a caller receives `null` instead of `Optional.empty()`, calling `optional.map(...)` or `optional.orElse(...)` can still throw `NullPointerException`. Wrapping in Optional while still returning null for the absent state **defeats the benefit of the return type**.

### 8.1. Optional Is Not a Mandatory Field Type for Every DTO

A pragmatic recommendation in Java APIs is to prefer `Optional<T>` for **return types of methods that may have no result**. Using `Optional` as:

- Parameters of every method,
- Fields in entities or DTOs,
- Elements of all collections,
- Fields serialized directly to JSON,

is not always appropriate. Consider library conventions, frameworks, serialization, and domain meaning. Many public APIs taking `Optional<T>` as parameters force callers to construct Optionals just to call a method; overloads or dedicated domain data types can be clearer.

In particular, Java's `Optional` does not implement `Serializable`; therefore, using it in objects requiring native Java serialization needs careful evaluation. That does not mean every JSON framework lacks Optional support, as frameworks may provide dedicated modules.

### 8.2. Do Not Wrap Every Value in Optional

If a method guarantees it always returns a valid `Customer`, the signature:

```java
Customer currentAuthenticatedCustomer();
```

may be clearer than:

```java
Optional<Customer> currentAuthenticatedCustomer();
```

if having no authenticated customer is **not a valid state** at that application layer. Optional should represent **a genuine possibility in the contract**, not generic defensiveness against all errors.

## 9. Once Optional Is Created: Consuming It Properly

Choosing the factory only decides **whether a value is present or absent**. Next, the Optional consumer must decide **what to do** in each case.

### 9.1. `isPresent` and `ifPresent`

```java
Optional<String> nickname = Optional.of("An");

if (nickname.isPresent()) {
    System.out.println(nickname.orElseThrow());
}

nickname.ifPresent(System.out::println);
```

`ifPresent` takes a `Consumer<T>` and executes only when a value is present. It is convenient for boundary actions like displaying or logging, though not the only option for processing data.

### 9.2. `orElse`: Retrieve Value or Fallback

```java
String displayName = Optional.ofNullable(rawNickname)
    .orElse("Guest");

System.out.println(displayName);
```

`orElse(defaultValue)` returns the present value; if the Optional is empty, it returns the fallback. The fallback value is **evaluated before calling `orElse`** under Java's argument evaluation rules.

### 9.3. `orElseGet`: Create Fallback Only When Actually Needed

```java
String name = Optional.of("An")
    .orElseGet(() -> loadDefaultName());
```

`loadDefaultName()` is not called in this example because the Optional already has a value. Compare:

```java
String name = Optional.of("An")
    .orElse(loadDefaultName());
```

`loadDefaultName()` is called to evaluate the `orElse` argument **even when the fallback is not needed**. For fallbacks involving I/O, large allocations, or side effects, this difference matters greatly.

`orElseGet` does not make the fallback pure; it only **defers** execution until the Optional is empty. In pure business logic, the fallback is also best implemented as a deterministic computation from passed-in data.

### 9.4. `orElseThrow`: Absence Is an Error at a Specific Boundary

```java
Customer customer = findCustomer("u-1")
    .orElseThrow(() ->
        new IllegalStateException("Required customer is missing")
    );
```

If the contract at the call site requires a customer, turning an empty Optional into an exception makes sense. Zero-arg `orElseThrow()` exists from Java 10; the overload taking an exception supplier exists from Java 8.

Do not use `orElseThrow` everywhere if absence is actually a normal outcome that should be handled differently.

### 9.5. Avoid Unchecked `get()`

```java
Optional<String> empty = Optional.empty();

// empty.get() throws NoSuchElementException.
```

`get()` does not eliminate the possibility of absence. Even when you are sure an Optional holds a value, there should be a concrete invariant explaining why. Usually `map`, `orElse`, `ifPresent`, or `orElseThrow` expresses intent better.

## 10. `map`: Transform the Value If It Is Present

`Optional.map` takes a function `T → U`, applying it only when the Optional has a value:

```java
Optional<String> raw = Optional.of("  An  ");

Optional<String> trimmed =
    raw.map(String::trim);

System.out.println(trimmed.orElse("")); // "An"
```

If the Optional is empty:

```java
Optional<String> missing = Optional.<String>empty();

Optional<Integer> length =
    missing.map(String::length);

System.out.println(length.isPresent()); // false
```

`map` preserves **the presence/absence context semantics**. This connects directly to **Functor**: `map(identity)` should preserve the Optional's meaning, and chaining multiple `map` calls corresponds to pure function composition within an appropriate domain.

### 10.1. An Important Detail: Mapper Returning Null

By the contract of Java `Optional.map`, if the mapper returns `null`, the result is an empty Optional:

```java
Optional<String> present = Optional.of("A");

Optional<Integer> result = present.map(value -> null);

System.out.println(result.isEmpty()); // true, Java 11+
```

Thus, `map` behaves like applying `ofNullable` to **the mapper's return value**. However, if the mapper's contract requires a non-null output, a null return may be **masked as absence**. Decide explicitly whether null is allowed to carry that meaning.

### 10.2. `filter` Does Not Turn `false` into a Descriptive Error

```java
Optional<String> nickname =
    Optional.ofNullable(rawNickname)
        .map(String::strip)
        .filter(s -> s.length() >= 2);
```

If the length requirement fails, the Optional becomes empty. From this Optional alone, we cannot tell whether it is empty because **the input was originally null** or because **the string was too short**. If a specific message is needed, use a validation structure or `Result` carrying the reason.

## 11. `flatMap`: Avoiding Nested Optionals

`Optional.flatMap` is used when a function transforms a present value into **another Optional**. Instead of producing two layers of Optional, this operation joins two steps into a single context.

Suppose a transformation already returns `Optional<U>`:

```java
static Optional<Integer> parsePositive(String text) {
    if (text == null || text.isBlank()) {
        return Optional.empty();
    }

    try {
        int value = Integer.parseInt(text);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException error) {
        return Optional.empty();
    }
}
```

If using `map`:

```java
Optional<String> raw = Optional.of("42");

Optional<Optional<Integer>> nested =
    raw.map(MyClass::parsePositive);
```

Here `MyClass` is a **hypothetical class name** containing `parsePositive`; see the standalone program at the end of the lesson for a complete example. The result has two layers of Optional, making consumption harder.

Using `flatMap`:

```java
Optional<Integer> parsed =
    raw.flatMap(MyClass::parsePositive);
```

Read according to the model:

```text
map     : Optional<T> + (T → U)           → Optional<U>
flatMap : Optional<T> + (T → Optional<U>) → Optional<U>
```

### 11.1. Null in `flatMap` Differs from `map`

```java
Optional<String> source = Optional.of("A");

// source.map(s -> null) → Optional.empty()

// source.flatMap(s -> null)
// Throws NullPointerException because flatMap's mapper must
// return a non-null Optional.
```

If a callback is declared to return `Optional<U>`, return `Optional.empty()` when data is missing, **do not return `null`**.

### 11.2. Why Parsing Returning Empty Is Not Always Ideal

The `parsePositive` function above collapses "blank", "not a number", and "non-positive" into a single empty result. This design should only be used when the caller **only needs to know whether a valid positive integer exists**. If errors must be distinguished, use a different result type so information is not lost.

## 12. `Optional.or` and `Optional.stream`: Chaining Alternatives and Pipelines

### 12.1. `or` Selects an Alternative Optional (Java 9+)

```java
Optional<String> preferred = Optional.empty();

Optional<String> chosen = preferred.or(
    () -> Optional.of("fallback name")
);

System.out.println(chosen.orElse("anonymous"));
// "fallback name"
```

`or` differs from `orElse`:

- `orElse` returns **`T`**, not an Optional.
- `or` returns **`Optional<T>`** and only invokes the supplier when the original source is empty.
- The supplier for `or` **must return a non-null Optional**.

Example of prioritized data sources:

```java
Optional<String> displayName =
    preferredNickname()
        .or(() -> nicknameFromProfile())
        .or(() -> Optional.of("Anonymous"));
```

Once a branch produces a value, subsequent suppliers do not need to run. This is a way to compose multiple **optional** sources, not a mechanism to automatically catch exceptions from earlier sources.

### 12.2. `stream` Converts an Optional to a 0/1-Element Stream (Java 9+)

```java
List<Optional<String>> names = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> presentNames = names.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

// ["An", "Bình"]
```

`Optional.stream()` returns:

- A 1-element Stream if a value is present.
- An empty Stream if no value is present.

Thanks to that, `flatMap(Optional::stream)` flattens a list of optional results without dangerous `get()` calls.

From Java 16+, an alternative is `mapMulti` with `optional.ifPresent(out)`; however, which option to pick depends on the JDK version and pipeline readability.

## 13. API Boundaries: `Map.get` and Nullable Data

A common example:

```java
Map<String, String> phoneById = Map.of(
    "u-1", "0900000000",
    "u-2", "0911111111"
);

Optional<String> phone =
    Optional.ofNullable(phoneById.get("u-404"));

// empty because the key does not exist.
```

`Map.get` returns null when there is no mapping. However, for Map types that **permit null values**, `get(key) == null` can have two meanings:

1. The key does not exist.
2. The key exists, but its mapped value is null.

If the two cases must be distinguished, `Optional.ofNullable(map.get(key))` alone is **not enough**. Check `containsKey` or use a clearer data model:

```java
Map<String, String> legacyMap = new HashMap<>();
legacyMap.put("u-1", null);

System.out.println(legacyMap.containsKey("u-1")); // true
System.out.println(legacyMap.get("u-1"));          // null

Optional<String> value =
    Optional.ofNullable(legacyMap.get("u-1"));

// value is empty, losing the fact that the key exists.
```

Do not force all domain-state distinctions into a single Optional when the data has **more than two situations** to separate.

### 13.1. Repositories and Information Boundaries

A repository API may expose:

```java
Optional<User> findById(UserId id);
```

It should handle cases consistently:

- Not found: return empty.
- Found: return an Optional containing a valid User.
- Query failed: report the error per policy, do not pretend it is empty.
- Invalid ID: validate at the boundary before querying.

Using Optional **does not automatically ensure** the result may be disclosed to the caller; authorization checks and security policies must be enforced in the appropriate place.

## 14. Primitive Optionals and Boxing Overhead

Because `Optional<T>` uses generics, primitives like `int` or `long` are boxed into `Integer` or `Long`. Java has three specialized types:

| Type | Create when present | Create empty | Check |
| --- | --- | --- | --- |
| `OptionalInt` | `OptionalInt.of(int)` | `OptionalInt.empty()` | `isPresent()` / `isEmpty()` |
| `OptionalLong` | `OptionalLong.of(long)` | `OptionalLong.empty()` | `isPresent()` / `isEmpty()` |
| `OptionalDouble` | `OptionalDouble.of(double)` | `OptionalDouble.empty()` | `isPresent()` / `isEmpty()` |

Example:

```java
OptionalInt age = OptionalInt.of(25);
OptionalInt unknownAge = OptionalInt.empty();

System.out.println(age.orElse(0)); // 25
System.out.println(unknownAge.orElse(0)); // 0
```

There is no `OptionalInt.ofNullable(...)` overload: primitive `int` cannot accept `null`. If the source is a nullable `Integer`, you can decide explicitly:

```java
Integer boxedAge = null;

OptionalInt age = boxedAge == null
    ? OptionalInt.empty()
    : OptionalInt.of(boxedAge);
```

This avoids misrepresenting primitives as carrying a null state themselves.

### 14.1. When Should `OptionalInt` Be Used?

`IntStream.findFirst()`, `IntStream.max()`, or `IntStream.average()` use the corresponding specialized results. In high-volume primitive pipelines, they help avoid unnecessary boxing. For ordinary domain APIs, however, choosing the right type for **readability and contract clarity** matters more than speculative optimization.

`OptionalDouble.of(Double.NaN)` is still a present Optional (containing NaN), not empty. **Special numeric values** and **absence** are two independent concepts.

## 15. A Business Example: Optional vs Required in a User Profile

Suppose user information consists of:

- User ID: **required**.
- Email: **required**.
- Nickname entered from a form: **optional**.
- Result of looking up a user by ID: **may not exist**.

Different inputs require different ways of creating or validating values.

### 15.1. Required Attributes: Validate, Do Not Turn into Empty

```java
record User(String id, String email) {
    User {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(email, "email");
        if (id.isBlank() || email.isBlank()) {
            throw new IllegalArgumentException(
                "id and email must have content"
            );
        }
    }
}
```

There is no reason to turn a required email into `Optional.empty()` inside this constructor; missing email is an **invariant violation** of `User`.

### 15.2. Optional Attribute: Normalize at the Boundary

```java
static Optional<String> parseNickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
```

`raw == null` or all-whitespace both yield empty per profile policy. If a nickname has a minimum length and must **report an error message**, do not use filter to silently discard invalid values; use explicit validation.

### 15.3. Looking Up a User by ID

```java
static Optional<User> findUser(
    Map<String, User> users,
    String id
) {
    Objects.requireNonNull(users, "users");
    Objects.requireNonNull(id, "id");

    if (id.isBlank()) {
        throw new IllegalArgumentException("id is blank");
    }

    return Optional.ofNullable(users.get(id));
}
```

The method uses `ofNullable` because `Map.get` returns null for missing keys by contract. In a `Map` storing non-null `User` instances, this is a sensible bridge from a nullable API to an Optional API.

### 15.4. Representing the Display Name

```java
static String displayName(
    User user,
    Optional<String> nickname
) {
    Objects.requireNonNull(user, "user");
    Objects.requireNonNull(nickname, "nickname");

    return nickname.orElse(user.email());
}
```

This is a small example accepting Optional as a parameter for illustration. In a real application API, consider using a **typed profile value** with an explicit nickname field or a method taking normalized raw data, rather than forcing every caller to wrap parameters in Optional.

### 15.5. Do Not Use Optional to Mask DB Failures

If a real repository returns `Optional<User>`, API construction should distinguish network errors, timeouts, transaction aborts, and "does not exist". `Optional.empty()` should only represent **defined absence** in the contract, not a catch-all bucket for unhandled failures.

## 16. Complete Java 17+ Program

Save the following code in `OptionalFactoriesDemo.java` and run with JDK 17 or later. The program demonstrates all three factories, nickname normalization, nullable lookup, missing-value handling, and flattening Optionals in a Stream.

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public class OptionalFactoriesDemo {

    record User(String id, String email) {
        User {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(email, "email");
            if (id.isBlank() || email.isBlank()) {
                throw new IllegalArgumentException(
                    "id and email must not be blank"
                );
            }
        }
    }

    static final Map<String, User> USERS = Map.of(
        "u-1", new User("u-1", "an@example.test"),
        "u-2", new User("u-2", "binh@example.test")
    );

    static Optional<User> findUser(String id) {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id is blank");
        }

        // Map.get returns null when the ID is not in the Map.
        return Optional.ofNullable(USERS.get(id));
    }

    static Optional<String> parseNickname(String raw) {
        return Optional.ofNullable(raw)
            .map(String::strip)
            .filter(s -> !s.isEmpty());
    }

    static Optional<String> coupon(boolean eligible) {
        if (!eligible) {
            return Optional.empty();
        }

        // Known non-null value.
        return Optional.of("WELCOME");
    }

    static String labelFor(String id, String rawNickname) {
        Optional<User> user = findUser(id);

        // An ID without a record is valid absence.
        // Here the caller chooses a fallback for display.
        String defaultName = user.map(User::email)
            .orElse("Guest");

        return parseNickname(rawNickname)
            .orElse(defaultName);
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Optional<String> known = Optional.of("An");
        Optional<String> nullable = Optional.ofNullable(null);
        Optional<String> absent = Optional.empty();

        check(known.isPresent(), "of must hold a value");
        check(nullable.isEmpty(), "ofNullable(null) must be empty");
        check(absent.isEmpty(), "empty must be empty");
        check(nullable.equals(absent), "two empty Optionals are equal");

        check(findUser("u-1").isPresent(), "u-1 must be found");
        check(findUser("u-404").isEmpty(), "u-404 must be absent");

        check(parseNickname("  An  ").orElseThrow().equals("An"),
            "nickname must be normalized");
        check(parseNickname("   ").isEmpty(),
            "whitespace-only string must be empty");

        check(coupon(false).isEmpty(), "ineligible must be empty");
        check(coupon(true).orElseThrow().equals("WELCOME"),
            "must return coupon");

        System.out.println(labelFor("u-1", null));
        // an@example.test

        System.out.println(labelFor("u-1", "  Bắp  "));
        // Bắp

        System.out.println(labelFor("u-404", null));
        // Guest

        List<Optional<User>> lookupResults = List.of(
            findUser("u-1"),
            findUser("u-404"),
            findUser("u-2")
        );

        List<String> emails = lookupResults.stream()
            .flatMap(Optional::stream)
            .map(User::email)
            .collect(Collectors.toList());

        System.out.println(emails);
        // [an@example.test, binh@example.test]
    }
}
```

### 16.1. Why Did the Program Choose Three Different Factories?

- `Optional.of("An")`: literal known for certain to be non-null.
- `Optional.ofNullable(null)`: models a nullable source, converting null to empty.
- `Optional.empty()`: intentionally represents having no value.
- `findUser` uses `ofNullable(USERS.get(id))`: Map returns null when a key does not exist.
- `parseNickname` uses `ofNullable(raw)`: form field may be null by contract.
- `coupon(false)` returns `empty()`: business decision not to issue a coupon.
- `coupon(true)` uses `of("WELCOME")`: coupon code is definite and non-null.

The remaining calls use `map`, `filter`, `orElse`, and `Optional::stream` to transform results without forcing callers to invoke `get()` without checks.

### 16.2. What the Example Does Not Address

The example uses an in-memory `Map.of`, with no real database; it does not demonstrate authorization, retries, I/O failures, concurrent updates, or potentially malicious user-supplied input. Those concerns belong at dedicated execution and security boundaries. `Optional` only models **a possibility of missing data**, not the entire business protocol.

## 17. Common Misconceptions

1. **"`Optional.of(null)` creates an empty Optional."** Wrong: it throws `NullPointerException`.
2. **"`Optional.ofNullable(x)` is always the safest choice."** Wrong when null is a contract violation that must be detected rather than treated as absence.
3. **"`Optional.empty()` contains a null value."** Wrong: it represents **no value**.
4. **"Two empty Optionals are always the same object."** Do not rely on identity; use `equals` or `isEmpty`.
5. **"You can return `null` from a method declared `Optional<T>`."** Wrong contract design: callers expect a non-null Optional wrapper.
6. **"Optional eliminates all NullPointerExceptions in Java."** Wrong: external objects can still be null, and mappers and method references can still fail.
7. **"`ofNullable("")` is empty."** Wrong: an empty string is a non-null String, so the Optional is still present.
8. **"`ofNullable` trims whitespace and validates formats automatically."** Wrong: that is separate logic via `map/filter` or validation.
9. **"Optional.empty means the database failed."** Not necessarily; in a lookup contract, empty normally just means not found.
10. **"Optional can replace Result in every case."** Wrong: Optional carries no failure reason.
11. **"`map` and `flatMap` on Optional are always the same."** Wrong when the callback returns `Optional<U>`; `map` creates a nested Optional.
12. **"`Optional.map` with a mapper returning null throws like `flatMap`."** Wrong: `map` turns a null result into empty; `flatMap` requires the mapper to return a non-null Optional.
13. **"`orElse(expensive())` only calls expensive when the Optional is empty."** Wrong: the argument is evaluated upfront, even when present.
14. **"`Optional.get()` is the consumption method to use everywhere."** Wrong: `get()` on empty throws `NoSuchElementException` and can obscure absence-handling intent.
15. **"A null `Map.get` always proves the key does not exist."** Wrong if the Map permits null values.
16. **"Optional makes the inner object immutable automatically."** Wrong: it holds a reference to the value, including mutable objects.
17. **"`OptionalInt` has an `ofNullable` method."** Wrong: primitives cannot accept null; choose between `of` and `empty`.
18. **"`Optional.stream` has existed since Java 8."** Wrong: it was added in Java 9.
19. **"Using Optional for parameters, fields, and DTOs everywhere is always better."** Not a general rule; evaluate API, framework, and data-domain constraints.
20. **"Optional is a substitute for `catch(Exception) -> empty`."** Wrong: swallowing system errors into absence harms observability and causes incorrect handling.

## 18. Practice Exercises

**Exercise 1 — Choosing a factory.** A function just constructed a valid `new User("u-1", ...)` and needs to return `Optional<User>`. Should it use `of` or `ofNullable`? Why?

**Exercise 2 — Nullable source.** A legacy repository returns `null` when not found and throws an exception when the DB fails. Write an adapter returning `Optional<Customer>` that honors the contract.

**Exercise 3 — Intentional absence.** A system only issues a promo code when a customer is eligible. Write `Optional<String> coupon(boolean eligible)` using both `of` and `empty` in the appropriate branches.

**Exercise 4 — Comparing factories.** Predict the outcomes of `Optional.of(null)`, `Optional.ofNullable(null)`, and `Optional.empty()`. With the value `"An"`, how do `of` and `ofNullable` differ in result?

**Exercise 5 — Blank strings.** Why is `Optional.ofNullable("")` not empty? Write a normalization step so that null, empty string, and whitespace-only strings are all treated as absent.

**Exercise 6 — Bug trap.** `loadRequiredConfig()` is contracted to always return a config object, but a bug makes it return null. Why can `ofNullable` hide the bug? Suggest how to detect it early.

**Exercise 7 — Returning null Optional.** Fix the method `Optional<String> findCode(...)` that uses `return null` when not found. State the consequences if left unfixed.

**Exercise 8 — `map` and `flatMap`.** Given `Optional<String> raw = Optional.of("42")` and `parsePositive(String) → Optional<Integer>`, write the two expressions using `map` and `flatMap`, and state their result types.

**Exercise 9 — `map` returning null.** Compare the behavior of `Optional.of("A").map(s -> null)` and `Optional.of("A").flatMap(s -> null)`.

**Exercise 10 — Fallback.** Why does `Optional.of("An").orElse(expensive())` still call `expensive()`? Rewrite it so the fallback is not evaluated unnecessarily.

**Exercise 11 — `Map.get`.** A `HashMap` contains key `"u-1"` with value null. How do you distinguish "key does not exist" from "key exists with null value"? Why cannot a single `Optional<String>` preserve all three states (missing key / null / string present)?

**Exercise 12 — Primitives.** Construct an `OptionalInt` holding 25 and an empty `OptionalInt`. If the source is a nullable `Integer`, how do you convert it to `OptionalInt`?

**Exercise 13 — Error design.** A parser must report "empty string", "not a number", and "out of int range" separately. Why is `Optional<Integer>` insufficient? Propose a result type carrying an error code.

**Exercise 14 — `Optional.stream`.** Given the list `[Optional.of("A"), Optional.empty(), Optional.of("B")]`, use Stream to collect `["A","B"]` without calling `get()`.

**Exercise 15 — Value-based.** Why should you not use `==` to test whether two empty Optionals are equal? Write the proper check.

**Exercise 16 — Parameter contracts.** Analyze the two signatures `sendNotice(String email)` and `sendNotice(Optional<String> email)`. When does the second make the API harder to use? If missing email is a valid state, what modeling options exist besides an Optional parameter?

### Answer Hints

- **Exercise 1:** `Optional.of(user)` when `user` is guaranteed non-null; using `of` asserts the contract.
- **Exercise 2:** `return Optional.ofNullable(legacyRepository.findNullableById(id));` after validating `id` before calling; do not catch all exceptions and turn them into empty.
- **Exercise 3:** `if (!eligible) return Optional.empty(); return Optional.of("WELCOME");`.
- **Exercise 4:** `of(null)` throws `NullPointerException`; the other two return empty. With `"An"`, both `of` and `ofNullable` return an Optional containing `"An"`.
- **Exercise 5:** `""` is a non-null String. Use `Optional.ofNullable(raw).map(String::strip).filter(s -> !s.isEmpty())`.
- **Exercise 6:** `ofNullable` converts the bug into empty; use `Objects.requireNonNull(config, ...)` or `Optional.of(config)` when Optional must be returned, depending on design.
- **Exercise 7:** Replace `return null` with `return Optional.empty()`. Otherwise, callers invoking `map/orElse` on a null wrapper can still get `NullPointerException`.
- **Exercise 8:** `raw.map(MyClass::parsePositive)` yields `Optional<Optional<Integer>>`, while `raw.flatMap(MyClass::parsePositive)` yields `Optional<Integer>`.
- **Exercise 9:** `map` converts the null mapper output into empty; `flatMap` throws `NullPointerException` because the mapper must return an Optional.
- **Exercise 10:** Java evaluates arguments before calling `orElse`; use `orElseGet(() -> expensive())`.
- **Exercise 11:** Use `containsKey` to distinguish missing key from null value; a three-state type is needed if all three states matter.
- **Exercise 12:** `OptionalInt.of(25)` and `OptionalInt.empty()`; for a nullable `Integer x`, use `x == null ? OptionalInt.empty() : OptionalInt.of(x)`.
- **Exercise 13:** Use a sum type such as `Parsed(value) | Invalid(reason)` or `Result<Integer, ParseError>` to retain the cause.
- **Exercise 14:** `values.stream().flatMap(Optional::stream).collect(Collectors.toList())`.
- **Exercise 15:** Optional is value-based, not based on instance identity; use `a.isEmpty()` or `a.equals(b)`.
- **Exercise 16:** If email is always required, `String email` with validation is clearer; if email is optional, you can use overloads, a parameter record with presence state, or a specialized domain value depending on the API.

## Conclusion

**`Optional.of`, `Optional.ofNullable`, and `Optional.empty` all create `Optional<T>` values, yet they declare different contracts.** `of` requires non-null input and fails if violated; `ofNullable` converts a nullable source whose null means "absent" into Optional; `empty` intentionally represents no result. The right choice must start from **data semantics and error-handling responsibilities**, not merely from a desire to avoid `NullPointerException`.

In functional Java programming, Optional puts the possibility of missing data into the return type, combining with `map`, `flatMap`, `filter`, and fallback operations to express computations cleanly. Nevertheless, Optional **does not enforce invariants on its own**, does not replace `Result` when error reasons are required, does not make inner objects immutable, and does not turn I/O into pure functions. Using it at **appropriate boundaries**, keeping contracts consistent, and separating valid absence from system errors makes software easier to reason about, test, and maintain.
