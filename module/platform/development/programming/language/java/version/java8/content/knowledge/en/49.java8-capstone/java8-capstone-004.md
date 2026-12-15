# Designing Absent-Result APIs with Optional in Java

A search method may fail to find an object. If it returns `null`, the caller must know an implicit convention and remember to check before use. If it throws an exception whenever no result is found, normal control flow is turned into an error. **`Optional<T>` lets an API express clearly in its return type that a result may be present or absent.**

`Optional<T>` was introduced in Java 8. It is a container that either holds a non-null value or is empty. This API is designed primarily for **method return types**, where "no result" is a normal possibility and returning `null` is error-prone. A method returning `Optional<User>` explicitly tells the caller that the result may not exist; the caller must decide how to handle absence before obtaining the `User`.

`Optional` does not handle the database on its own, does not turn exceptions into empty, does not validate data, and does not replace domain design. It is a **contract for the presence of a value**. This lesson focuses on API design, repository/service implementation, chaining transformations, common pitfalls, and methods added in Java 9, 10, 11, and later. All introduced APIs remain supported in modern JDKs.

## 1. What Problem Does Optional Solve?

Suppose a repository looks up a user by ID. If not found, legacy code often returns `null`:

~~~java
public User findById(long id) {
    // No user found, return null.
    return null;
}
~~~

The caller must remember to check:

~~~java
User user = repository.findById(42L);
if (user != null) {
    System.out.println(user.getName());
}
~~~

If the caller forgets the check, a `NullPointerException` can occur on another line, far from where the value originated. The API also fails to communicate clearly whether returning `null` is an intentional convention or a bug.

With `Optional`:

~~~java
public Optional<User> findById(long id) {
    User user = lookup(id);
    return Optional.ofNullable(user);
}
~~~

The caller sees the possibility of absence directly in the signature:

~~~java
repository.findById(42L)
        .ifPresent(user -> System.out.println(user.getName()));
~~~

`Optional<User>` has two states:

- **Present:** contains a non-null `User` object.
- **Empty:** contains no object.

There is no valid third state where "the `Optional` variable itself is `null`." A method whose return type is `Optional<T>` must return a non-null `Optional` instance, whether a result exists or not.

### 1.1. Optional is a contract, not a cure-all for every null

`Optional` is useful when a value **may legitimately not exist in the domain**:

- Looking up a user by ID may find nothing.
- Looking up an optional configuration entry may be unset.
- Looking up a cache entry may miss.
- Finding the first value matching a condition may yield nothing.
- Looking up a secondary email address may find none provided.

`Optional` does not automatically make every reference in Java null-safe. If an API requires a non-null object, require the caller to pass a non-null value and enforce that condition. If the database goes down, connection failures must still be handled as errors; never pretend that means "user not found."

## 2. Contract of a Method Returning Optional

Oracle describes `Optional` as a value-based class primarily intended for method return types where there is a clear need to represent "no result." Consequently, an API typically looks like:

~~~java
public Optional<User> findById(long id);
public Optional<Configuration> findConfiguration(String key);
public Optional<String> preferredDisplayName();
~~~

### 2.1. An Optional method must never return null

This is a design bug:

~~~java
public Optional<User> findById(long id) {
    if (id < 0) {
        return null; // Wrong: caller receives a null Optional.
    }
    return Optional.empty();
}
~~~

Then the caller still has to check `optional != null`, defeating the purpose of the API.

Proper convention:

~~~java
public Optional<User> findById(long id) {
    if (id < 0) {
        return Optional.empty();
    }
    return Optional.ofNullable(databaseLookup(id));
}
~~~

However, is `id < 0` really "not found" or invalid input? The API must decide based on the domain. If a negative ID is invalid input, it may throw `IllegalArgumentException`. `Optional.empty()` should represent expected absence, not lump every situation into an empty result.

### 2.2. When to use Optional vs. when to throw an exception?

| Situation | Typical Appropriate API Outcome | Why |
| --- | --- | --- |
| No record for a valid ID | `Optional.empty()` | Not found is a normal result |
| Record exists | `Optional.of(value)` | Result is present |
| Malformed input ID | `IllegalArgumentException` or defined input error type | Caller supplied invalid data |
| Database connection lost | Infrastructure / repository exception | Operational failure, not "no record" |
| User lacks read permission | Authorization error or explicitly defined masking policy | Must not accidentally turn security failures into empty |
| A calculation cannot be performed | Exception or domain result type with error status | Do not conflate failure with absence |
| Query list has no elements | Empty collection | No need for `Optional<List<T>>` in typical cases |

A helpful rule of thumb: **Optional expresses absence; exceptions express failure.** An API can use both: returning `Optional<T>` when no record exists while throwing an exception when the query cannot be executed.

### 2.3. Do not change public APIs arbitrarily

Changing a signature from:

~~~java
User findById(long id);
~~~

to:

~~~java
Optional<User> findById(long id);
~~~

is a contract and return-type change. Existing callers must update their source; binary compatibility also breaks because the return type is part of the JVM method descriptor. For released libraries, add a new method or follow versioning/major-release policies rather than treating this as a harmless internal refactor.

## 3. Creating Optional Correctly

Three basic factory methods have existed since Java 8:

| Creation | When to Use | Behavior |
| --- | --- | --- |
| `Optional.of(value)` | Guaranteed `value` is non-null | Throws `NullPointerException` if `value` is `null` |
| `Optional.ofNullable(value)` | Data source may return `null` | `null` becomes `Optional.empty()` |
| `Optional.empty()` | No result | Creates an empty `Optional` |

### 3.1. `Optional.of`

~~~java
User user = new User("Lan");
Optional<User> result = Optional.of(user);
~~~

Use `of` when `null` violates an invariant and should be caught immediately. Passing `null` throws `NullPointerException`; this catches bugs at the boundary instead of letting an invalid `Optional` travel deep into the system.

### 3.2. `Optional.ofNullable`

~~~java
User user = legacyDao.findUser(id); // Legacy API may return null.
Optional<User> result = Optional.ofNullable(user);
~~~

This is the bridge from legacy nullable APIs to an `Optional` contract. If `user` is `null`, the result is empty. If non-null, the `Optional` holds the user.

### 3.3. `Optional.empty`

~~~java
if (!recordExists) {
    return Optional.empty();
}
~~~

Use `empty()` when absence is already known. Do not compare with `result == Optional.empty()` because the API does not guarantee `empty()` always returns the same singleton object. Use `isPresent()`/`isEmpty()` or `Optional` operations.

### 3.4. An Optional never contains null

`Optional.ofNullable(null)` creates empty. `Optional.of(null)` throws `NullPointerException`. No valid `Optional` is ever "present with a null value."

A `map` mapper returning `null` also produces an empty `Optional`, because the result is wrapped as if via `Optional.ofNullable`. By contrast, a `flatMap` mapper must return a non-null `Optional`; returning `null` throws `NullPointerException`.

## 4. Core Operations in Java 8

`Optional<T>` provides operations to inspect, transform, and choose fallbacks. Choose the operation that matches intent rather than calling `get()` immediately.

### 4.1. `isPresent` and `ifPresent`

~~~java
Optional<User> found = repository.findById(id);

if (found.isPresent()) {
    System.out.println(found.get().getName());
}
~~~

The snippet above is valid, though `get()` is only safe because presence was checked. If you only want to run an action when present, write more concisely:

~~~java
repository.findById(id)
        .ifPresent(user -> sendWelcomeMessage(user));
~~~

`ifPresent(Consumer)` invokes the consumer if a value is present; otherwise it does nothing. The consumer should not be used to swallow exceptions or create hard-to-trace side effects. If the caller needs a transformed value to continue a pipeline, `map`/`flatMap` are usually more suitable.

### 4.2. `get`: know it can throw an exception

~~~java
User user = optional.get();
~~~

If the `Optional` is empty, `get()` throws `NoSuchElementException`. The name `get()` can misleadingly feel like an ordinary getter even though it can fail. The Javadoc recommends preferring `orElseThrow()` when retrieving a value and wanting to signal throwing behavior clearly.

In new code, avoid using `get()` as a way to bypass handling absence. Use it only after a proven presence check, or express the flow with other `Optional` operations.

### 4.3. `orElse`: provide a default value

~~~java
String displayName = optionalName.orElse("Guest");
~~~

If present, returns the inner value; if empty, returns `other`. The argument may be `null` per the API, though a non-null fallback is usually preferred to preserve application invariants.

**Important:** Java evaluates arguments before calling a method. Therefore `orElse(createDefault())` calls `createDefault()` even when the `Optional` already has a value.

### 4.4. `orElseGet`: fallback computed on demand

~~~java
String displayName = optionalName.orElseGet(
        () -> loadDefaultDisplayName());
~~~

The `Supplier` is invoked only when the `Optional` is empty. Use `orElseGet` when creating the fallback is expensive, performs I/O, or has side effects that should run only when a value is genuinely missing.

| Expression | When `Optional` is present | When `Optional` is empty |
| --- | --- | --- |
| `orElse(create())` | `create()` is still called beforehand | Returns the created value |
| `orElseGet(() -> create())` | `Supplier` is not called | Calls `create()` and returns result |

Do not mechanically replace every `orElse` with `orElseGet`. For a constant or cheap expression, `orElse` is often clearer.

### 4.5. `orElseThrow`

When absence is an error condition for the caller:

~~~java
User user = repository.findById(id)
        .orElseThrow(() -> new UserNotFoundException(id));
~~~

The overload taking `Supplier<? extends X>` has existed since Java 8. The `Supplier` is called only when empty. This clearly marks the boundary where control flow transitions from "the result may be absent" to "the caller requires a result."

If the exception is checked, the enclosing method must declare or handle it per Java rules. If an unchecked domain exception is used, callers can catch it at the appropriate boundary.

### 4.6. `map`: transform the inner value

~~~java
Optional<String> name = repository.findById(id)
        .map(User::getName);
~~~

If empty, the mapper is not called and the result remains empty. If present, the mapper is applied and the result is wrapped in a new `Optional`.

Use `map` when the transformation function returns an ordinary value `U`, such as `User -> String`, `String -> Integer`, or `Order -> BigDecimal`.

If the mapper returns `null`, `map` produces an empty `Optional`. That can be handy when integrating legacy nullable APIs, but you should avoid intentionally returning `null` from mappers in new code because it loses the reason for absence.

### 4.7. `flatMap`: avoid nested Optionals

Suppose `User.primaryEmail()` already returns `Optional<String>`:

~~~java
Optional<Optional<String>> nested =
        repository.findById(id).map(User::primaryEmail);
~~~

The result is a nested `Optional`. That is rarely what the caller wants.

Use `flatMap`:

~~~java
Optional<String> email = repository.findById(id)
        .flatMap(User::primaryEmail);
~~~

`flatMap` takes a transformation function whose return type is already an `Optional` and flattens one level. This is how you chain lookup steps where each step can independently be absent.

**Quick distinction:**
- `map(T -> U)` produces `Optional<U>`.
- `flatMap(T -> Optional<U>)` returns `Optional<U>` directly.

### 4.8. `filter`: keep the value when a condition holds

~~~java
Optional<User> activeUser = repository.findById(id)
        .filter(User::isActive);
~~~

If empty, the predicate does not run. If present and the predicate returns `true`, the value is kept; if `false`, the result becomes empty.

`filter` is useful for validating conditions before continuing a pipeline. Do not use predicates with hidden side effects or expensive queries callers would not expect.

### 4.9. Chaining pipelines

~~~java
String emailDomain = repository.findById(id)
        .filter(User::isActive)
        .flatMap(User::primaryEmail)
        .map(String::toLowerCase)
        .map(value -> value.substring(value.indexOf('@') + 1))
        .orElse("unknown");
~~~

The pipeline reads like a chain of conditions: find user, keep only if active, get email if present, normalize email, extract domain, and fall back if any step yields no value. In production, ensure the email format is valid before calling `substring`; `Optional` does not validate data on its own.

## 5. Optional in Repository and Service Design

A repository API often uses `Optional` to express "a record might not exist":

~~~java
public interface UserRepository {
    Optional<User> findById(long id);
}
~~~

The service can translate this contract into behavior suited to the use case:

~~~java
public UserProfile getProfile(long id) {
    return userRepository.findById(id)
            .map(UserProfile::from)
            .orElseThrow(() -> new UserNotFoundException(id));
}
~~~

At the repository layer, "no row" can be empty. At the service layer, a use case "get profile that must exist" can convert empty into a domain exception. Each layer thus has a clear responsibility.

### 5.1. Do not turn infrastructure errors into empty

Suppose a database query fails due to a connection timeout. If the repository catches every exception and returns `Optional.empty()`, the caller will mistakenly think the ID does not exist.

~~~java
// Avoid: every failure is turned into absence.
public Optional<User> findById(long id) {
    try {
        return Optional.ofNullable(dao.select(id));
    } catch (Exception ex) {
        return Optional.empty();
    }
}
~~~

Return empty only when the query succeeded and the record truly does not exist. Connection failures, SQL errors, mapping errors, or system errors must follow the repository's error contract.

### 5.2. `find` and `get` APIs can differ

A library may offer two methods:

~~~java
Optional<User> findById(long id); // absence is a normal outcome
User getById(long id);            // throws a domain exception if missing
~~~

Both methods should be documented clearly. Do not name a method `get` while returning `Optional` and expecting callers to guess. Choose names that express semantics.

### 5.3. Separate absence from authorization

If a user is not permitted to read a record, whether to return empty or an authorization error must follow the threat model. Some systems intentionally avoid disclosing whether a record exists; others must distinguish 403 from 404. `Optional` does not decide that policy. Never accidentally use empty to bypass permission checks or mask security errors.

## 6. When Should You Not Use Optional?

`Optional` is not a default wrapper for every reference variable.

### 6.1. Do not use Optional for empty collections

Instead of:

~~~java
Optional<List<User>> findAllActiveUsers();
~~~

usually use:

~~~java
List<User> findAllActiveUsers();
~~~

Return an empty list when there are no elements. `Optional<List<User>>` creates two layers of absence: no list, and a list with no users. If those two states genuinely carry distinct domain meanings, explain that clearly; otherwise it makes the API harder to use.

Likewise, `Set`, `Map`, `Stream`, or arrays should normally have an empty representation rather than wrapping a collection in `Optional`.

### 6.2. Avoid Optional as a method parameter

A method like:

~~~java
void updateEmail(Optional<String> email);
~~~

forces callers to construct an `Optional` at every call site and introduces an extra state of "a `null` `Optional` parameter." It is usually clearer to use:
- Separate methods for actions with vs. without a value.
- Overloads for two cases with different semantics.
- A command/request object with explicit nullability rules.
- Appropriate nullability annotations if `null` is genuinely part of the contract.

For required inputs, accept `String` and reject `null` per contract. For optional inputs, distinguish clearly between "field omitted", "clear existing value", and "set new value"; a single `Optional` parameter cannot always express all three states clearly.

### 6.3. Avoid Optional as a field

`Optional` is designed primarily for return types. Using it as a field in entities or DTOs can cause trouble with serialization, persistence, reflection, and framework binding; `Optional` does not implement `Serializable`. Some frameworks have adapters for it, but do not assume all frameworks treat it uniformly.

A common approach is to keep an internal nullable field with clear invariants and expose an `Optional` accessor:

~~~java
public final class User {
    private final String secondaryEmail; // May be null per internal invariant.

    public Optional<String> secondaryEmail() {
        return Optional.ofNullable(secondaryEmail);
    }
}
~~~

This is a design choice, not a rigid rule for every framework. If your system uses records, ORMs, or serializers with explicit `Optional` support, check their specific contracts and behavior first.

### 6.4. Do not use Optional when absence cannot occur

If a method always returns a valid value, `Optional<T>` forces callers to handle an impossible state. For example, if `getCurrentVersion()` guarantees a version always exists, return `Version` directly instead of `Optional<Version>`.

### 6.5. Do not use Optional to represent multiple domain states

If a result has three or more states such as `FOUND`, `NOT_FOUND`, `DISABLED`, and `PENDING_REVIEW`, `Optional` is insufficiently expressive. Use an explicit domain result type, such as an enum plus payload or a sealed result type on a suitable Java version. `Optional` only answers "is a value present or not?"

## 7. Optional and Nullability in APIs

A method returning `Optional` must always return a non-null `Optional` object. If a caller receives an `Optional<T>` whose reference itself is `null`, that is a contract violation.

### 7.1. Do not wrap an Optional inside an Optional

~~~java
Optional<Optional<User>> result;
~~~

This structure usually indicates an unflattened pipeline or duplicated modeling of absence. Use `flatMap` to chain `Optional` steps; if multiple business states exist, create a named result type.

### 7.2. Converting from nullable APIs

~~~java
Optional<String> name = Optional.ofNullable(legacyObject.getName());
~~~

This is a reasonable boundary when integrating legacy code. There is no need to force every internal method to return `Optional` if the existing contract already manages nullability cleanly. What matters is making it clear at API boundaries who is responsible for checking `null`.

### 7.3. Optional does not replace nullability annotations

In large codebases, annotations like `@Nullable` and `@NonNull` support static analysis, IDEs, and parameter/field contracts. `Optional` primarily expresses absence on return types. The two tools cover different scopes and can coexist.

## 8. Optional Classes for Primitive Types

Java 8 includes three specialized classes:

- `OptionalInt`
- `OptionalLong`
- `OptionalDouble`

They avoid representing primitives via `Optional<Integer>`, `Optional<Long>`, or `Optional<Double>` in appropriate APIs.

~~~java
OptionalInt count = OptionalInt.of(5);
int value = count.orElse(0);

OptionalLong sequence = OptionalLong.empty();
long next = sequence.orElse(-1L);

OptionalDouble ratio = OptionalDouble.of(0.75);
double result = ratio.orElse(0.0);
~~~

Primitive classes provide corresponding operations such as `isPresent`, `getAsInt`, `getAsLong`, `getAsDouble`, `orElse`, `orElseGet`, and `orElseThrow`. They do not have `ofNullable`, because primitives cannot be `null`.

### 8.1. When to use primitive Optional?

Use them when an API genuinely produces an optional primitive result, such as searching for an index that may not exist, a measurement not yet recorded, or an optional timestamp/sequence.

Do not convert every number into a primitive `Optional` solely to avoid sentinel values. If `-1` is already a clear and well-supported domain contract, weigh the cost of changing the API. If a sentinel can easily be confused with a valid value, a primitive `Optional` expresses intent more clearly.

### 8.2. `Optional<T>` and boxing

`Optional<Integer>` holds an `Integer` reference; `OptionalInt` stores the primitive value and presence flag according to the implementation. If an API deals with many numeric values where absence is part of the contract, primitive `Optional`s avoid unnecessary boxing and clarify types.

Do not micro-optimize without measuring. Choose types first for semantics and API ergonomics; validate performance on real workloads.

## 9. Methods Added Across Java Versions

`Optional` was introduced in Java 8 and gained operations in later releases. Do not mistake Java 9+ methods for available APIs when a project still compiles against Java 8.

| Method | Version | Meaning |
| --- | --- | --- |
| `empty`, `of`, `ofNullable` | Java 8 | Create an `Optional` |
| `isPresent`, `get`, `ifPresent` | Java 8 | Check/retrieve/run action |
| `orElse`, `orElseGet`, `orElseThrow(Supplier)` | Java 8 | Fallback or throw exception |
| `map`, `flatMap`, `filter` | Java 8 | Transform and filter |
| `ifPresentOrElse` | Java 9 | Present and empty branches |
| `or(Supplier<Optional<T>>)` | Java 9 | Supply an alternative `Optional` when empty |
| `stream()` | Java 9 | Convert `Optional` to a 0- or 1-element Stream |
| `orElseThrow()` no-arg | Java 10 | Retrieve value or throw `NoSuchElementException` |
| `isEmpty()` | Java 11 | Check empty state |

### 9.1. `ifPresentOrElse` from Java 9

~~~java
optionalUser.ifPresentOrElse(
        user -> System.out.println(user.getName()),
        () -> System.out.println("No user found"));
~~~

It clarifies both branches when callers need to handle present and empty. On Java 8, use `ifPresent` or `isPresent` + `else`.

### 9.2. `or` from Java 9

~~~java
Optional<Config> config = readLocalConfig()
        .or(() -> readEnvironmentConfig())
        .or(() -> readDefaultConfig());
~~~

`or` accepts a supplier returning another `Optional`. The supplier is invoked only if the preceding `Optional` is empty. This chains multiple fallback sources without creating `Optional<Optional<T>>`.

### 9.3. `stream` from Java 9

~~~java
Stream<User> users = userIds.stream()
        .map(repository::findById)
        .flatMap(Optional::stream);
~~~

`Optional.stream()` returns a stream of 0 elements if empty or 1 element if present. It turns `Stream<Optional<T>>` into `Stream<T>`.

On Java 8, you can write:

~~~java
Stream<User> users = userIds.stream()
        .map(repository::findById)
        .filter(Optional::isPresent)
        .map(Optional::get);
~~~

If Java 8 source compatibility is required, do not use `Optional::stream` or newer methods.

### 9.4. No-arg `orElseThrow` from Java 10

~~~java
User user = optionalUser.orElseThrow();
~~~

If empty, this method throws `NoSuchElementException`. Java 8 already has the overload taking an exception supplier:

~~~java
User user = optionalUser.orElseThrow(
        NoSuchElementException::new);
~~~

For domain APIs, the supplier overload lets you throw more specific and contextual exceptions.

### 9.5. `isEmpty` from Java 11

~~~java
if (optionalUser.isEmpty()) {
    System.out.println("No user");
}
~~~

On Java 8, write `!optionalUser.isPresent()`. Do not call `isEmpty()` in source that must compile on Java 8.

## 10. Optional in Streams and Pipelines

`Optional` and `Stream` have different purposes:

- `Optional` represents at most one possibly absent value.
- `Stream` represents a sequence of 0..n elements and lazy processing operations.

### 10.1. Finding the first element

~~~java
Optional<User> firstActive = users.stream()
        .filter(User::isActive)
        .findFirst();
~~~

`findFirst()` returns `Optional` because the stream may be empty. `findAny()` also returns `Optional` and can be helpful when the first element specifically is not required, especially in parallel streams.

### 10.2. Converting an Optional to a Stream

From Java 9:

~~~java
Stream<Permission> permissions = optionalRole.stream()
        .flatMap(role -> role.permissions().stream());
~~~

If the role is absent, the resulting stream is empty. If present, its permissions are emitted. Distinguish `Optional.stream()` from `Stream.of(optional)`: the latter creates a stream containing the `Optional` object itself, not a stream of its inner value.

### 10.3. Do not use Optional to replace collections

If a method returns multiple results, return a collection or stream. `Optional` is only suitable for 0 or 1 value. Returning `Optional<Stream<T>>` requires a very specific domain reason; ordinarily an empty stream already represents zero elements.

## 11. Optional with Maps and Nullable Data Sources

`Map.get(key)` can return `null` when a key does not exist; if the map permits `null` values, `null` can also mean the key exists with a `null` value. When writing:

~~~java
Optional<Value> value = Optional.ofNullable(map.get(key));
~~~

the two states "key absent" and "key present with `null` value" are collapsed into empty. If the domain needs to distinguish them, use `containsKey(key)` or forbid `null` values in the map as an invariant.

Similarly, `ResultSet.getString(...)` can return `null` for SQL NULL. `Optional.ofNullable` fits if the API represents an optional column value; still, separate SQL NULL, missing rows, and SQL errors into their proper contract cases.

**`Optional` is not a tool that automatically translates data-source semantics.** Understand nullable sources before wrapping them.

## 12. Performance and Safe Usage

`Optional` is a value-based class. Never synchronize on it:

~~~java
synchronized (Optional.empty()) {
    // Never use Optional as a monitor.
}
~~~

Never compare by identity:

~~~java
if (optional == Optional.empty()) {
    // Violates contract.
}
~~~

Use `isPresent`, `isEmpty`, or `equals` if value comparison is genuinely needed. Do not rely on `toString()` to serialize or parse state; its display format is not a wire format.

`Optional` is not meant to replace every field or parameter. Creating many temporary `Optional`s in hot code can add overhead depending on the runtime and escape analysis; do not jump to performance conclusions without benchmarking. For primitives, consider `OptionalInt`, `OptionalLong`, `OptionalDouble`. Prioritize clear contracts first, then measure real workloads.

## 13. Common Mistakes When Designing Optional APIs

1. **Returning `null` instead of `Optional.empty()`.** Callers still have to null-check and the contract breaks.
2. **Using `Optional` for every getter.** Use it only when absence is meaningful; return guaranteed values directly.
3. **Throwing exceptions for every "not found" case.** When absence is a normal outcome, `Optional` lets callers handle it naturally.
4. **Turning all exceptions into `Optional.empty()`.** Database, network, or mapping failures are not "no result."
5. **Using `Optional<List<T>>` for regular lists.** An empty collection already represents no elements.
6. **Using `Optional` as a parameter without reason.** Adds a null state and clutters call sites.
7. **Using `Optional` as an entity/DTO field.** Can cause issues with serialization/persistence; `Optional` is not `Serializable`.
8. **Calling `get()` without checking.** Empty throws `NoSuchElementException`; prefer pipelines or `orElseThrow`.
9. **Using `orElse` for expensive fallbacks.** The argument is evaluated eagerly; use `orElseGet` for lazy evaluation.
10. **Using `map` when the mapper already returns `Optional`.** Produces nested `Optional`s; use `flatMap`.
11. **A `flatMap` mapper returning `null`.** Contract requires a non-null `Optional`; `null` throws `NullPointerException`.
12. **Predicates/mappers with side effects.** Makes pipelines hard to predict and test; keep functions pure when possible.
13. **Using `Optional` to represent multiple states.** Use a domain result type when there are multiple outcomes.
14. **Using `Optional` to mask authorization.** Access control must follow an explicit policy.
15. **Comparing `Optional.empty()` with `==`.** The API does not guarantee a singleton; use state-checking methods.
16. **Synchronizing on `Optional`.** It is a value-based class; never use it as a monitor.
17. **Using `Optional.stream()` in Java 8 source.** This method was added in Java 9.
18. **Using `isEmpty()` in Java 8 source.** This method was added in Java 11.
19. **Changing a public API return type without versioning.** Existing callers may fail to compile or link.
20. **Not documenting the semantics of empty.** Callers do not know whether empty means not found, unconfigured, or not applicable.
21. **Wrapping nullable values without understanding the source.** Can conflate missing keys with `null` values or SQL NULL.
22. **Using `Optional` instead of nullability annotations everywhere.** `Optional` is primarily for return types; annotations serve a different scope.

## 14. Complete Java Program: OptionalApiDemo

The `OptionalApiDemo.java` program below runs on Java 8. It demonstrates:
- A repository returning `Optional<User>` when finding by ID.
- `map` to extract the name and `filter` to keep valid values.
- `flatMap` chaining an email lookup that may also be absent.
- `isPresent` checking state.
- Eager `orElse` vs. lazy `orElseGet`.
- `orElseThrow(Supplier)` converting absence into a contextual exception.
- `OptionalInt` representing a possibly absent primitive value.

### 14.1. Source Code

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.OptionalInt;

public final class OptionalApiDemo {
    private OptionalApiDemo() {
    }

    private static final class User {
        private final int id;
        private final String name;
        private final String primaryEmail;

        private User(int id, String name, String primaryEmail) {
            this.id = id;
            this.name = name;
            this.primaryEmail = primaryEmail;
        }

        private String name() {
            return name;
        }

        private Optional<String> primaryEmail() {
            return Optional.ofNullable(primaryEmail);
        }
    }

    private static final class UserRepository {
        private final Map<Integer, User> users =
                new HashMap<Integer, User>();

        private UserRepository() {
            users.put(1, new User(1, "Lan", "lan@example.test"));
            users.put(2, new User(2, "Minh", null));
        }

        public Optional<User> findById(int id) {
            return Optional.ofNullable(users.get(id));
        }
    }

    private static String createFallback() {
        System.out.println("fallback-created");
        return "guest";
    }

    public static void main(String[] args) {
        UserRepository repository = new UserRepository();

        String name = repository.findById(1)
                .map(User::name)
                .filter(value -> !value.isEmpty())
                .orElse("unknown");
        System.out.println("name=" + name);

        String email = repository.findById(2)
                .flatMap(User::primaryEmail)
                .orElse("no-email");
        System.out.println("email=" + email);

        boolean missing = repository.findById(99).isPresent();
        System.out.println("missingUserPresent=" + missing);

        String eager = Optional.of("cached").orElse(createFallback());
        System.out.println("eager=" + eager);

        String lazy = Optional.of("cached").orElseGet(
                OptionalApiDemo::createFallback);
        System.out.println("lazy=" + lazy);

        try {
            repository.findById(99).orElseThrow(
                    () -> new NoSuchElementException("user not found"));
        } catch (NoSuchElementException ex) {
            System.out.println("notFound=" + ex.getMessage());
        }

        OptionalInt age = OptionalInt.of(25);
        System.out.println("age=" + age.orElse(0));
    }
}
~~~

### 14.2. Compile and Run

Save the code to `OptionalApiDemo.java`, then run:

~~~bash
javac --release 8 -encoding UTF-8 -Xlint:-options OptionalApiDemo.java
java OptionalApiDemo
~~~

`--release 8` instructs the compiler to enforce Java 8 APIs and language level on a modern JDK. `-Xlint:-options` merely suppresses the warning that release target 8 is older on a newer JDK; it does not alter source code or allowed APIs.

### 14.3. Verified Output

~~~text
name=Lan
email=no-email
missingUserPresent=false
fallback-created
eager=cached
lazy=cached
notFound=user not found
age=25
~~~

### 14.4. Explaining the Output

- `name=Lan`: the repository found user 1; `map` extracted the name, `filter` kept the non-empty name, and `orElse` returned the present value.
- `email=no-email`: user 2 exists, but the secondary email is missing; `flatMap` chained the email `Optional` and the fallback was used.
- `missingUserPresent=false`: ID 99 does not exist, so the repository returned empty.
- `fallback-created` appears before `eager=cached`: the argument `createFallback()` was evaluated eagerly when calling `orElse`, even though the `Optional` held `"cached"`.
- No second `fallback-created` line appears before `lazy=cached`: the `orElseGet` supplier was not invoked when the `Optional` was present.
- `notFound=user not found`: `orElseThrow` constructed an exception only on the empty branch; the program caught it to continue.
- `age=25`: `OptionalInt` returned the primitive value.

The program uses Java 8 APIs; it does not use `Optional.stream()`, `or()`, `ifPresentOrElse()`, no-arg `orElseThrow()`, or `isEmpty()`.

## 15. API Design Checklist

- [ ] Is absence a normal outcome of the method?
- [ ] Does the signature use `Optional<T>` specifically on a method return type?
- [ ] Does the method always return a non-null `Optional`?
- [ ] When a value is present, is that value always non-null?
- [ ] Does empty have clear semantics: not found, unconfigured, or not applicable?
- [ ] Are infrastructure and business errors kept separate rather than turned into empty?
- [ ] Is invalid input handled by an explicit contract?
- [ ] Do collection-returning APIs return empty collections when there are no elements?
- [ ] Are `Optional` parameters/fields avoided unless framework and domain give clear justification?
- [ ] Are nested `Optional`s avoided via `flatMap`?
- [ ] Are `map`/`flatMap`/`filter` chosen to match the function types?
- [ ] Is `orElseGet` used for fallbacks needing lazy evaluation?
- [ ] Is `orElseThrow` used when callers require a mandatory value?
- [ ] Are unchecked `get()` calls avoided?
- [ ] Are `OptionalInt`/`OptionalLong`/`OptionalDouble` used when primitive absence is part of the contract?
- [ ] Are identity comparisons and synchronization on `Optional` avoided?
- [ ] Have public APIs considered source/binary compatibility when changing return types?
- [ ] Does Java 8-compatible source avoid Java 9+ methods?
- [ ] Does Javadoc explain empty conditions, nullability, and exceptions?
- [ ] Do unit/integration tests cover present, empty, invalid input, and infrastructure failures?

**Key takeaway:** `Optional` represents a possibly absent value in a return type. Use `of` when the value must be non-null, `ofNullable` when adapting nullable sources, and `empty` when absence is a valid outcome. Use `map`, `flatMap`, `filter`, `orElseGet`, and `orElseThrow` to express control flow. Do not turn system errors into empty, do not mechanically wrap collections, and never return `null` from an `Optional`-returning method. A well-designed API tells the caller clearly what "no result" means.

## Official Documentation

- [Oracle Java SE 26 — Optional API: factory methods, map/flatMap/filter, fallback, value-based semantics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 26 — OptionalInt API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html)
- [Oracle Java SE 26 — OptionalLong API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalLong.html)
- [Oracle Java SE 26 — OptionalDouble API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalDouble.html)
- [Oracle Java SE 26 — Stream API: findFirst/findAny and stream pipelines](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Dev.java — Using Optionals: composition, primitive specializations and Java version additions](https://dev.java/learn/api/streams/optionals/)
- [Oracle Java API Specifications — requirements for clear public API contracts](https://www.oracle.com/java/technologies/javase/api-specifications.html)