# Optional Values, Object Properties, and API or Storage Boundaries

A customer management system stores `id`, display name, and nickname. Each customer **may not have a nickname yet**; a lookup by ID **may not find a customer**; and a partial-update request **may omit the nickname field**, send `null` to clear it, or send a new string to replace it. All three scenarios involve data absence, yet **they do not share the same business meaning**.

In Java, `Optional<T>` expresses a value that **is present or absent**:

~~~java
import java.util.Optional;

Optional<String> nickname = Optional.of("Lan");
Optional<String> noNickname = Optional.empty();

System.out.println(nickname.orElse("Unset"));   // Lan
System.out.println(noNickname.orElse("Unset")); // Unset
~~~

`Optional` is very useful when a **method return value** may lack a valid result. However, placing `Optional` into every **field**, **parameter**, **JSON DTO**, **ORM entity**, or **database column** often creates new problems: serializers do not infer domain semantics automatically, "field omitted" differs from "null sent", and `Optional` does not replace API contract or storage schema design.

This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is applying **pure functions**, **immutable values**, **`map`/`flatMap` composition**, **side-effect separation**, and data modeling to avoid hidden assumptions at application boundaries.

After this lesson, you will be able to:

- Distinguish **no value**, **entity not found**, **nullable attribute**, and **field omitted from request**.
- Choose when to return `Optional<T>`, when to use DTOs, domain types, or typed error results (`Either`/`Result`).
- Use `of`, `ofNullable`, `empty`, `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `orElseThrow`, `or`, and `stream` with proper semantics.
- Analyze the pros and cons of `Optional` as a **field**, **parameter**, `record` component, or collection element.
- Handle boundaries consistently across **REST/JSON**, **SQL/JPA**, **repositories**, **domain models**, and **services**.
- Design partial-update requests covering all **three states**: keep unchanged, clear, and set value.
- Test correctness and edge cases that `Optional.empty()` could otherwise mask.

Examples use Java 17 or later. Examples involving JSON/JPA present **contracts and conceptual adapters**, without assuming a specific framework or unstated library dependencies.

## 1. What Does `Optional<T>` Represent?

In terms of data modeling, `Optional<T>` resembles a sum type with two branches:

~~~text
Optional<T>
   ├── Empty         : no T
   └── Present(value): one non-null T
~~~

In functional languages, this concept is often called `Maybe<T>` or `Option<T>`. Java named it `Optional<T>` and provides methods for operating on presence or absence without repeatedly writing `if (x != null)`.

~~~java
import java.util.Optional;

Optional<Integer> maybeAge = Optional.of(27);

int age = maybeAge
    .filter(value -> value >= 0)
    .orElseThrow(() -> new IllegalArgumentException("Invalid age"));

System.out.println(age); // 27
~~~

**Core limitation:** `Optional<T>` has only **two states**. On its own, it contains no:

- Reason why data is absent.
- Business error code or error message.
- Signal distinguishing **field omitted** from **field explicitly sent as `null`**.
- Version, origin, or loading status.

When those details matter, use a **model with more branches** or explicit metadata fields.

### 1.1. Optional Is Not a Wrapper for `null`

~~~java
Optional<String> absent = Optional.empty();
Optional<String> alsoAbsent = Optional.ofNullable(null);

System.out.println(absent.isEmpty());      // true
System.out.println(alsoAbsent.isPresent()); // false
~~~

`Optional` is present only when it holds a **non-null** value. There is no valid "`Optional.present(null)`" through the standard public API. Therefore, if you must distinguish **intentionally sent `null`** from **omitted field**, a single `Optional<String>` is insufficient.

### 1.2. Not Every "Default Value" Is "Absence"

Values `0`, `false`, `""`, `List.of()`, and `Optional.empty()` are different:

| Representation | Common meaning | Same as absence? |
| --- | --- | --- |
| `0` | Actual numeric quantity of 0 | Not by default |
| `false` | Boolean attribute known to be false | Not by default |
| `""` | Zero-length string | Only if the domain defines it so |
| `List.of()` | List known to be empty | Usually differs from "unknown list" |
| `Optional.empty()` | No `T` value provided | Yes, by Optional contract |
| `null` | Java sentinel capable of carrying multiple meanings | Must be defined at the boundary |

Good design does not automatically turn every empty string or `0` into `Optional.empty()`. That is a **business decision** requiring explicit verification.

## 2. Four Kinds of Absence Commonly Conflated

Suppose a customers table has a nullable `nickname` column.

~~~text
Case A: customer id = C42 does not exist.
Case B: customer C42 exists, nickname = NULL.
Case C: PATCH /customers/C42 omits key "nickname".
Case D: PATCH /customers/C42 includes "nickname": null.
~~~

Four distinct events:

| Situation | Desired representation |
| --- | --- |
| Row/entity not found | `Optional<Customer>.empty()` in repository API |
| Entity exists, attribute unset | `Customer.nickname()` returning `Optional.empty()` or matching domain value |
| Update request **omits** field | Command to **keep** attribute unchanged |
| Request sends `null` under clear-allowing contract | Command to **clear** attribute value |

For cases C and D, writing:

~~~java
Optional<String> requestedNickname = Optional.ofNullable(rawValue);
~~~

turns **both into `Optional.empty()`** when `rawValue` is null—even though one omitted the field and the other sent the field with null. The distinction is **irrecoverably lost** from `requestedNickname` alone.

**Principle:** before converting a nullable value into Optional, determine whether **the data source gives separate semantics to "whether the field is present"**.

## 3. Creating Optional: `empty`, `of`, and `ofNullable`

Three key factories:

~~~java
import java.util.Optional;

Optional<String> noValue = Optional.empty();
Optional<String> known = Optional.of("Java");

String possiblyNull = null;
Optional<String> converted = Optional.ofNullable(possiblyNull);
~~~

| Factory | Input | Result |
| --- | --- | --- |
| `Optional.empty()` | No argument needed | Absent |
| `Optional.of(value)` | **Must be non-null** | Present; `null` throws `NullPointerException` |
| `Optional.ofNullable(value)` | May be `null` | `null` becomes empty, non-null becomes present |

### 3.1. Do Not Use `of` to Convert Nullable Data from a Database

~~~java
String nicknameColumn = null;

// Throws NullPointerException:
// Optional<String> wrong = Optional.of(nicknameColumn);

Optional<String> correct = Optional.ofNullable(nicknameColumn);
~~~

`ofNullable` is right when **SQL `NULL` means the attribute has no value** and we accept mapping that to Optional.

Conversely, when an invariant demands a **non-null** string, `Optional.of` or `Objects.requireNonNull` catches **contract violations** instead of silently converting corrupted data into absence.

### 3.2. Do Not Return `null` Instead of `Optional.empty()`

~~~java
// Broken design:
// Optional<String> findNickname() { return null; }

// Proper design:
Optional<String> findNickname() {
    return Optional.empty();
}
~~~

**The Optional reference itself should never be null.** If an API declares an `Optional<T>` return type, callers should be able to invoke `.map`, `.orElse`, or `.isPresent` without writing `if (optional != null)`.

### 3.3. `Optional` Is Immutable, Yet Does Not Freeze `T`

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> mutableTags = new ArrayList<>(List.of("java"));
Optional<List<String>> tags = Optional.of(mutableTags);

mutableTags.add("fp");
System.out.println(tags.orElseThrow()); // [java, fp]
~~~

You cannot flip an Optional between present and empty, yet **the object it wraps can still mutate**. To protect list structure:

~~~java
Optional<List<String>> safeTags =
    Optional.of(List.copyOf(mutableTags));
~~~

`List.copyOf` does not deep-copy mutable elements. In this example the elements are `String`, which is immutable.

## 4. Consuming Optional: Defaults, Errors, and Side Effects

Given an `Optional<T>`, how absence is handled should reflect the **business contract**.

~~~java
Optional<String> nickname = Optional.empty();

String display = nickname.orElse("No nickname yet");
System.out.println(display);
~~~

Common options:

| Method | When absent |
| --- | --- |
| `orElse(fallback)` | Returns an **eagerly evaluated** value |
| `orElseGet(supplier)` | Invokes the **supplier only when empty** |
| `orElseThrow()` | Throws `NoSuchElementException` |
| `orElseThrow(exceptionSupplier)` | Creates and throws an exception per contract |
| `or(supplier)` | Lazily selects **another Optional** |
| `ifPresent(consumer)` | Runs an action when present; returns no new value |
| `ifPresentOrElse(consumer, runnable)` | Handles both branches with actions |
| `isPresent`/`isEmpty` | Queries status; often needed less when using `map`/`flatMap` |

### 4.1. Eager Evaluation Trap of `orElse`

~~~java
static String expensiveFallback() {
    System.out.println("Computing fallback");
    return "Guest";
}

Optional<String> present = Optional.of("Lan");

String a = present.orElse(expensiveFallback());
// Still prints "Computing fallback", even though a = "Lan".

String b = present.orElseGet(() -> expensiveFallback());
// Does not call fallback; b = "Lan".
~~~

In Java, method arguments are **evaluated before the method call**. `orElse(expensiveFallback())` is therefore not lazy. For fallbacks that are expensive, involve I/O, or have side effects, `orElseGet` is usually better.

**Do not** use `orElseGet` to hide a network call inside pure computation logic; keep data fetching in the service/repository layer responsible for effects.

### 4.2. `orElseThrow`: Absence Is an Error by Caller Contract

~~~java
static String requireNickname(Optional<String> nickname) {
    return nickname.orElseThrow(
        () -> new IllegalStateException("Nickname has not been set")
    );
}
~~~

`Optional.empty()` is not always an error. Throw an exception only when **the calling context demands the value exist**. In a lookup API, empty may be completely normal; in a mandatory business step for a validated ID, empty may signal a broken invariant.

### 4.3. Do Not Overuse `get()`

~~~java
// Risks unexpected NoSuchElementException:
// String value = nickname.get();

String value = nickname.orElse("Default");
~~~

`get()` can be valid when presence is proven, yet invites forgetting the empty branch. Usually `map`, `flatMap`, `orElseGet`, `orElseThrow`, or explicit patterns are safer and communicate intent better.

### 4.4. `ifPresent` Is an Action, Not a Value Transformation

~~~java
nickname.ifPresent(System.out::println);
~~~

`ifPresent` is helpful at **I/O boundaries** or when an action must run, returning `void`. If the goal is computing a new value in the functional core, use `map`:

~~~java
Optional<Integer> length = nickname.map(String::length);
~~~

## 5. Composing with `map`, `filter`, and `flatMap`

One benefit of Optional is chaining computations **without manual empty branching**.

~~~java
Optional<String> input = Optional.of("  Lan  ");

Optional<String> normalized = input
    .map(String::strip)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase);

System.out.println(normalized.orElse("None")); // LAN
~~~

| Operation | Input function type | When Optional is empty |
| --- | --- | --- |
| `map` | `T -> U` | Skips mapper, returns empty |
| `filter` | `T -> boolean` | Skips predicate, returns empty |
| `flatMap` | `T -> Optional<U>` | Skips mapper, returns empty |

### 5.1. `map` with a Mapper Returning `null` Automatically Becomes Empty

~~~java
Optional<String> present = Optional.of("A");
Optional<String> changed = present.map(s -> (String) null);

System.out.println(changed.isEmpty()); // true
~~~

`Optional.map` applies `ofNullable`-like semantics to the mapper's return value. It **never creates an Optional containing null**.

**Trade-off:** this can hide a bug if the mapper **is forbidden from returning null**. When a step must yield a value, validate and raise an error explicitly rather than silently turning invalid nulls into empty.

### 5.2. When Must `flatMap` Be Used?

Suppose:

~~~java
record Address(String city) {}
record Customer(String id, Optional<Address> address) {}

Optional<Customer> maybeCustomer = Optional.of(
    new Customer("C41", Optional.of(new Address("Da Nang")))
);
~~~

If we write:

~~~java
Optional<Optional<Address>> nested =
    maybeCustomer.map(Customer::address);
~~~

we get **two context layers**: whether a customer exists, and whether an address exists. To get a single `Optional<Address>`:

~~~java
Optional<Address> address =
    maybeCustomer.flatMap(Customer::address);

Optional<String> city = address.map(Address::city);
System.out.println(city.orElse("No city")); // Da Nang
~~~

`flatMap` combines two potentially missing steps without creating `Optional<Optional<T>>`. This structured chaining is close to Monad's **bind**, specialized here to **0 or 1 value**.

### 5.3. `flatMap`'s Mapper Must Not Return `null`

~~~java
Optional<String> value = Optional.of("A");

// WRONG: mapper returns null instead of Optional<String>.
// value.flatMap(s -> null); // Throws NullPointerException.

Optional<String> safe =
    value.flatMap(s -> Optional.ofNullable(loadPossiblyNull(s)));
~~~

In the last example, `loadPossiblyNull` is assumed to exist at a data boundary; if it performs I/O, recognize it as an effectful operation rather than a pure calculation merely because it sits inside `flatMap`.

### 5.4. Keeping Processing Branches at the Value Level

~~~java
static Optional<String> nonBlank(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
~~~

`nonBlank` is a **pure** function on `String`: identical input produces identical Optional, mutating no external variables. However, treating `""` as no value is **this function's specific policy**; it is not the universal definition for all Optionals.

## 6. `Optional` Does Not Replace Typed Error Results

Looking up a post by ID:

~~~java
Optional<Post> findById(String id);
~~~

If "no post found" is normal, returning `Optional<Post>` fits. But if the query can **fail because the database lost connection**, `Optional.empty()` must not be used to mask that failure.

~~~text
findById("P1")
   ├── Record exists     -> Optional.of(post)
   ├── No record         -> Optional.empty()
   └── Database failure  -> appropriate error / exception / Result
~~~

Wrong design example:

~~~java
// Anti-pattern: masking infrastructure failure as "not found".
// try {
//     return repository.findById(id);
// } catch (SQLException ex) {
//     return Optional.empty();
// }
~~~

It turns an **infrastructure failure** into **"data does not exist"**, which can cause upper layers to return HTTP 404 instead of 5xx or make incorrect business decisions.

### 6.1. When Multiple States Are Needed, Use an Appropriate Result Type

Depending on the system, you can use:

~~~text
Result<Optional<Customer>, DatabaseError>
       |
       +-- Error(DatabaseError)  : query failed
       +-- Ok(Optional.empty())  : query succeeded, not found
       +-- Ok(Optional.of(...))  : query succeeded, found
~~~

Standard Java does not provide a built-in generic `Result<T,E>` equivalent to `Either` in its core library. You can define one with `sealed interface` and `record`, adopt a chosen library, or use contracted exceptions. What matters is **separating errors from absence**.

## 7. API Boundaries: Optional Fits Potentially Absent Return Types Best

A widely adopted Java guideline: **prefer `Optional<T>` as a return type** for methods returning **at most one value** where absence must be handled by the caller.

~~~java
interface UserRepository {
    Optional<User> findById(String id);
}

record User(String id, String displayName) {}
~~~

With this contract, callers can write:

~~~java
String name = repository.findById("U10")
    .map(User::displayName)
    .orElse("User does not exist");
~~~

`repository` in this snippet is an instance supplied by the infrastructure layer, and `findById` may perform I/O; the `map`/`orElse` chain merely **expresses result handling**, without making the repository call pure.

### 7.1. Not Every Method Needs Optional

| Case | Usually sensible return type | Reason |
| --- | --- | --- |
| Lookup one entity that might not exist | `Optional<Entity>` | Absence is a normal outcome |
| List 0..n items | `List<Entity>` or `Stream<Entity>` | **Empty collection** expresses zero elements |
| Getter for mandatory invariant ID | Non-null `Id` / `String` | No reason to invent meaningless absence |
| Task that can fail with detailed codes | `Result<T,E>` or contracted exception | Optional carries no error details |
| Fields possibly absent in a DTO | Dedicated DTO/schema design | Optional field has no automatic wire contract |
| PATCH that may omit, send null, or send value | 3-state update type | Optional has only 2 branches |

### 7.2. Public APIs and JavaBeans May Need Special Consideration

If a framework inspects properties via getters or fields, do not assume a getter returning `Optional<String>` automatically maps to a **nullable String property** consistently across every framework. Reflection, binding, serialization, and ORM tools vary in support.

Public contracts should explicitly specify **wire format**, **nullability**, **missing semantics**, and **client code generation**, rather than relying solely on a Java generic type.

## 8. Why Is `Optional<T>` Often Awkward as a Parameter?

Example:

~~~java
void sendGreeting(Optional<String> nickname) { ... }
~~~

Callers must write:

~~~java
sendGreeting(Optional.of("Lan"));
sendGreeting(Optional.empty());
~~~

This can make sense in a pure utility operating **on Optional itself as data**, yet for typical business methods it introduces:

- Friction: callers must manually box simple values.
- Ambiguity: callers might **pass `null` instead of `Optional.empty()`**.
- Unclear intent: does empty mean **not provided**, **keep unchanged**, **use default**, or **clear**?
- Insufficient states for partial updates.

### 8.1. Contract-Specific Alternatives

When there are two modes:

~~~java
void sendGreeting() {
    sendGreetingWithName("Guest");
}

void sendGreetingWithName(String name) {
    // ...
}
~~~

When configuration options have multiple flags, use a **value object**:

~~~java
record GreetingOptions(String nickname, boolean formal) {}
~~~

If `nickname` is permitted to be null under a DTO contract, the constructor and handlers must state that explicitly. When three PATCH states are needed, use an **ADT** (multi-variant type) instead of an Optional parameter.

**Do not turn "avoid Optional parameters" into an absolute dogma.** If a higher-order function genuinely accepts an `Optional<T>` to process optional values as data, that signature can be exact. Base the choice on **API responsibility**, not habit.

## 9. Putting Optional in Object Fields: Convenience and Risks

Consider a record:

~~~java
import java.util.Optional;

record Profile(String id, String displayName, Optional<String> nickname) {}
~~~

It has an advantage: callers see `nickname` can be missing without guessing whether a `String` might be null. For **transient internal application models that are never serialized or managed by an ORM**, this can be a deliberate choice.

However, an `Optional` field is **not automatically a good fit for every entity or DTO**:

1. Java's `Optional` **does not implement `Serializable`**. An object graph containing Optional can fail under default Java Object Serialization.
2. JavaBeans/ORM/JPA have no universal contract that an `Optional<T>` field maps directly to a `T NULL` column.
3. JSON mappers need custom rules to distinguish **omitted field**, **null field**, and **Optional.empty**.
4. A record's canonical constructor **does not automatically forbid** passing `null` as the Optional reference itself; `nickname == null` can still happen if a caller violates assumptions.
5. Data inside Optional may be a **mutable object**, even though Optional itself is immutable.
6. Using many Optional fields does not necessarily improve readability: absent states often carry **distinct domain meanings** deserving named types.

### 9.1. If You Decide to Use Optional in a Record, Protect the Invariant

~~~java
import java.util.Objects;
import java.util.Optional;

record ProfileView(
    String id,
    String displayName,
    Optional<String> nickname
) {
    ProfileView {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

This ensures `nickname` always holds a **non-null Optional**. Yet it does not solve **serialization/schema/ORM** issues; treat `ProfileView` as an internal Java model or service return model where those constraints are clear.

### 9.2. Keep a Nullable Field Internally, Return Optional via Accessor

Another design:

~~~java
import java.util.Objects;
import java.util.Optional;

final class CustomerProfile {
    private final String id;
    private final String nickname; // null means nickname not set yet.

    CustomerProfile(String id, String nickname) {
        this.id = Objects.requireNonNull(id, "id");
        this.nickname = nickname;
    }

    String id() {
        return id;
    }

    Optional<String> nickname() {
        return Optional.ofNullable(nickname);
    }
}
~~~

Here **null is encapsulated inside an immutable object's implementation**, while the accessor returns Optional. Advantage: callers never see `null` in the return type; drawback: the internal representation **still uses a nullable field**, requiring clear rules and mapper configuration/testing against the real schema.

**This is not a recommendation to "put null in every domain object."** If presence/absence of a nickname is an important domain concept, represent it with a dedicated type as shown next.

### 9.3. Use Domain Types to Express Meaningful States

Java 17 provides sealed types to model state:

~~~java
sealed interface Nickname permits NoNickname, NamedNickname {}

record NoNickname() implements Nickname {}

record NamedNickname(String value) implements Nickname {
    NamedNickname {
        java.util.Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Nickname must not be blank");
        }
    }
}

record Customer(String id, Nickname nickname) {
    Customer {
        java.util.Objects.requireNonNull(id, "id");
        java.util.Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

There is neither `null` nor an `Optional` field inside `Customer`. The two variants `NoNickname` and `NamedNickname` carry explicit names and can hold invariants and behaviors that a generic Optional cannot convey.

**Trade-off:** more types and adapters to/from database and JSON. Choose this when explicit domain modeling pays off in invariants, extensibility, or reliability.

## 10. `Optional` Is a Value-Based Class: Do Not Depend on Identity

The Java documentation defines `Optional` as a **value-based class**. Treat it as a **value** and never depend on runtime object identity:

~~~java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();

System.out.println(a.equals(b)); // true
~~~

**Do not write**:

~~~java
// Do not rely on:
// a == b
// System.identityHashCode(a) as a durable ID
// synchronized (a) { ... }
~~~

In a given JDK release, two empty variables may happen to point to the same instance; that is **not a contract** business logic may rely on. For present Optionals, `.equals` compares **state and inner value** via `T`'s `equals`; `hashCode` follows the corresponding value contract.

### 10.1. Optional Is Immutable, Yet Does Not Guarantee Inner Data Is Immutable

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

List<String> mutable = new ArrayList<>(List.of("A"));
Optional<List<String>> maybe = Optional.of(mutable);

System.out.println(maybe.orElseThrow()); // [A]
mutable.add("B");
System.out.println(maybe.orElseThrow()); // [A, B]
~~~

This shows `Optional` **does not solve mutable-data issues**. If `T` is a mutable object used inside hash keys or value objects, mutating it can even alter the containing Optional's equality/hash behavior.

## 11. SQL Boundaries: No Row Differs from a NULL Column

A query:

~~~sql
SELECT customer_id, display_name, nickname
FROM customers
WHERE customer_id = ?;
~~~

has at least three business outcomes:

~~~text
0 rows                  -> Customer not found.
1 row, nickname NULL    -> Customer exists, nickname not set.
1 row, nickname "Lan"   -> Customer exists, nickname = "Lan".
~~~

A sensible repository API:

~~~java
record CustomerRow(
    String customerId,
    String displayName,
    String nickname // Nullable per database schema.
) {}

interface CustomerRowRepository {
    Optional<CustomerRow> findById(String id);
}
~~~

`Optional<CustomerRow>` models **row present vs row absent**. Inside a **found row**, `nickname` may be null and is handled in the mapping layer:

~~~java
static Optional<String> nicknameOf(CustomerRow row) {
    return Optional.ofNullable(row.nickname());
}
~~~

**Do not merge both dimensions into a single `Optional<String>` directly in the repository** if callers must distinguish **no row** from **row with null nickname**.

### 11.1. Example Where Two Kinds of Absence Lose Information

~~~java
static Optional<String> findNickname(String id, CustomerRowRepository repo) {
    return repo.findById(id)
        .flatMap(row -> Optional.ofNullable(row.nickname()));
}
~~~

`findNickname` returns empty in **two cases**:

1. No `CustomerRow` exists for the requested ID.
2. A `CustomerRow` exists, yet `nickname` is null.

If your API only asks "is there a nickname?", merging them may **fit the goal**. But if you must return **404 when customer does not exist** and **200 when customer has an empty nickname**, do not rely on that single return type to decide.

### 11.2. SQL `NULL` Columns and Comparison Operators

In standard SQL:

~~~sql
-- Do not use to find NULL nicknames:
SELECT * FROM customers WHERE nickname = NULL;

-- Use the NULL predicate:
SELECT * FROM customers WHERE nickname IS NULL;
~~~

`NULL` participates in **three-valued logic** (true/false/unknown) in SQL. It is not identical to Java's `Optional.empty()`: SQL governs query predicates, joins, aggregates, and schema constraints. Adapters must decide how **SQL NULL maps to absent domain values** per business rules.

### 11.3. Database Boundaries Have Side Effects and Failures

Database queries can fail due to timeouts, lost connections, or permission errors. A repository must not convert all exceptions into `Optional.empty()`; doing so erases the difference between **failed query** and **successful query returning 0 rows**.

This rule preserves the boundary between **Optional-handling logic in application/domain** and **infrastructure I/O**.

## 12. Using Optional with JPA/ORM: Do Not Infer Behavior from Java Signatures

In some ecosystems, repository query methods support `Optional<Entity>` as a return type. That **does not mean** every ORM/JPA provider maps an `Optional<String>` persistent field directly to a `VARCHAR NULL` column without conventions or converters.

~~~java
// Conceptual code: do not assume portable JPA entity support by default.
// @Entity
// class PersonEntity {
//     @Id Long id;
//     Optional<String> nickname; // Do not assume ORM knows how to map this.
// }
~~~

A usually simpler persistence-layer design:

~~~java
// Persistence entity using field types aligned with the schema:
// @Column(nullable = true)
// private String nickname;
~~~

Then the repository/mapper layer converts to an appropriate return type or domain model:

~~~java
Optional<String> nickname = Optional.ofNullable(entity.getNickname());
~~~

This assumes `getNickname()` exists on the entity. That is an **adapter rule**, not a reason to expose null across the entire domain model.

### 12.1. Why Not Use Optional Fields as a Schema Migration Tool?

Replacing:

~~~text
VARCHAR NULL  ->  Optional<String>
~~~

looks tempting, yet schema concerns also include:

- `NOT NULL`/default constraints, unique indexes, foreign keys.
- Rules when a record does not exist.
- Legacy data and migrations.
- Distinguishing updates that **leave a field unchanged** from updates that **set NULL**.
- Driver types and ORM converters.

`Optional` is **part of a Java API**, not a schema migration tool or an automatic signal to alter table columns.

### 12.2. Avoid Exposing Persistence Entities Directly Over REST

An ORM entity can hold lazy-loaded associations, proxies, or persistence-specific fields. Serializing entities directly can trigger lazy-loading errors, circular references, data leaks, and unstable API contracts.

Explicit DTOs help control **which fields appear**, **what null means**, and **which layer is permitted to trigger I/O**.

## 13. JSON: Omitted `field`, `null`, and Value Are Three States

Compare three payloads:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "Lan"}
~~~

For a partial-update endpoint, they can mean respectively:

| JSON | Illustrative PATCH meaning |
| --- | --- |
| `{}` | Do not change nickname |
| `{"nickname":null}` | Clear nickname |
| `{"nickname":"Lan"}` | Set nickname to `Lan` |

**Note:** this is an **illustrative contract**; not every HTTP PATCH, JSON Merge Patch, or JSON Patch follows identical semantics. For example, RFC 7396 (JSON Merge Patch) defines `null` handling with its own rules; RFC 6902 (JSON Patch) expresses edits as an operation list. An API must publish its concrete protocol.

### 13.1. `Map.get` Loses the Absent vs Null Distinction

Suppose JSON is parsed into a map that **retains keys mapped to null**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> payload = new HashMap<>();
payload.put("nickname", null);

System.out.println(payload.containsKey("nickname")); // true
System.out.println(payload.get("nickname"));         // null
System.out.println(payload.get("missing"));          // null
~~~

`get` returns null **for both a missing key and a present key with value null**. Therefore:

~~~java
Optional<Object> value =
    Optional.ofNullable(payload.get("nickname"));
~~~

has already lost information about **key presence**.

When input permits both, the decoder must check `containsKey` **before** converting into Optional or domain values.

### 13.2. JSON Serialization Does Not Automatically Understand Java Optional

JSON mappers may have:

- Modules/features supporting `Optional` (such as Jackson's JDK 8 module).
- Policies for **omitting empty fields**, writing `null`, writing values, or custom inclusion settings.
- Different binding behaviors when deserializing omitted fields versus `null` fields.

Do not assume `Optional.empty()` **always** serializes as an omitted key, **always** as `null`, or **always** as `{}`. Output depends on the **specific library, module, annotations, and configuration**; write integration tests against your real stack.

### 13.3. DTOs Reflect Wire Contracts, Not the Entire Domain Model

A response:

~~~json
{
  "id": "C41",
  "displayName": "Lan",
  "nickname": null
}
~~~

may fit if the API specifies `nickname` is always present and nullable. Another API may specify **omitting `nickname`** when unset. Both are valid **when documented and implemented consistently**; do not infer wire policy solely from Java's `Optional` type.

## 14. PATCH Needs Three States: Keep, Clear, and Set

`Optional<String>` can express only:

~~~text
Empty | Present("Lan")
~~~

Yet PATCH may need:

~~~text
Keep                  : leave unchanged
Clear                 : remove old value
SetValue("Lan")       : replace with new value
~~~

This is a **three-branch sum type**. Java 17 can model it with a sealed interface and records:

~~~java
sealed interface NicknameChange
    permits KeepNickname, ClearNickname, SetNickname {}

record KeepNickname() implements NicknameChange {}
record ClearNickname() implements NicknameChange {}
record SetNickname(String value) implements NicknameChange {
    SetNickname {
        java.util.Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Nickname must not be blank");
        }
    }
}
~~~

Only after decoding **key presence and value/null** from JSON into the right variant does business logic apply:

~~~java
static NicknameChange decodeChange(Map<String, Object> payload) {
    if (!payload.containsKey("nickname")) {
        return new KeepNickname();
    }
    Object raw = payload.get("nickname");
    if (raw == null) {
        return new ClearNickname();
    }
    if (!(raw instanceof String text)) {
        throw new IllegalArgumentException("nickname must be String or null");
    }
    return new SetNickname(text);
}
~~~

`NicknameChange`, `KeepNickname`, etc., and `Map` here belong to the definitions in this example scope; a **complete runnable program** is given in the case study section.

### 14.1. Why Is `Optional<Optional<String>>` Usually Not a Good Solution?

By type arithmetic, `Optional<Optional<T>>` can distinguish:

~~~text
Outer empty                  -> missing information
Outer present(inner empty)   -> information provided that value is absent
Outer present(inner present) -> T provided
~~~

Yet in Java:

- Signatures are hard to read, and `map`/`flatMap` easily **flatten away one state**.
- Deserializing JSON `null` into two Optional layers is **not automatically guaranteed** to yield the three intended cases.
- There are no domain names like `Keep`, `Clear`, `SetNickname`.
- API tooling/serialization may not interpret nested optionals as intended.

For PATCH, an **ADT with domain-named variants** is usually more reliable and extensible. Use `Optional<Optional<T>>` only if you thoroughly understand it and have a matching two-layer contract; never treat it as the default PATCH idiom.

### 14.2. An Optional Field Can Lose Information Before Reaching the Domain

If a web framework deserializes both `{}` and `{"nickname":null}` into `nickname = Optional.empty()` on the request DTO, the domain **cannot recover** which one arrived. Thus, **do not wait until applying PATCH** to separate null from absent; preserve that distinction **starting in the decoder layer**.

## 15. HTTP Responses: From Optional to 200, 404, or Infrastructure Failure

A service looking up a customer:

~~~java
Optional<Customer> found = customerService.findById(id);
~~~

This is conceptual code; `Customer`, `customerService`, and `id` are provided by the application. The HTTP layer can map it according to contract:

~~~text
findById(id) => Optional.of(customer)
    -> HTTP 200 with response DTO

findById(id) => Optional.empty()
    -> HTTP 404 (if endpoint represents looking up a single resource)

findById(id) => database error
    -> infrastructure error handling, possibly HTTP 5xx per API rules
~~~

**Not every `Optional.empty` should become 404.** For `/customers/search?name=...`, an empty result list can still be HTTP 200; for an endpoint returning an optional property on an existing object, empty can represent a **null/absent field inside HTTP 200**.

### 15.1. Keeping HTTP and Domain Layers Decoupled

A layered design:

~~~text
HTTP Request (JSON)
     |
     v
Adapter: decode + validate
     |
     v
Command / Domain model
     |
     v
Service: business rules
     |
     v
Repository (I/O, SQL)
     |
     v
Domain result / Optional<Domain>
     |
     v
Adapter: HTTP status + response DTO
~~~

`Optional` works well at the **interface between layers** when semantics are "0 or 1 result". Yet whether a field appears in JSON, how a `NULL` column is updated, or how errors map to HTTP status codes must be handled by **adapters with explicit contracts**.

### 15.2. One Simple Method Can Hide Two Dimensions of Absence

~~~java
Optional<String> getNickname(String customerId);
~~~

Unclear:

- Does `empty` mean **the customer does not exist**?
- Or **the customer exists without a nickname**?

If callers must distinguish them, prefer:

~~~java
Optional<CustomerView> findCustomer(String customerId);
~~~

with `CustomerView` exposing an optional nickname accessor per contract, or a dedicated multi-branch `LookupResult` type.

## 16. Optional Values in Collections and the Stream API

When a stream holds multiple `Optional<T>` values, `Optional.stream()` (Java 9+) converts each Optional into a **Stream of 0 or 1 element**:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> results = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);

List<String> available = results.stream()
    .flatMap(Optional::stream)
    .toList();

System.out.println(available); // [A, B]
~~~

`Optional.stream()` composes two ideas:

~~~text
List<Optional<T>>
   -> Stream<Optional<T>>
   -> flatMap(Optional::stream)
   -> Stream<T>
   -> collect/toList
~~~

### 16.1. `Optional<List<T>>` vs `List<Optional<T>>`

| Type | Semantics |
| --- | --- |
| `Optional<List<T>>` | **The entire list** may be absent |
| `List<Optional<T>>` | The list is present, yet **each position** may lack a value |
| Empty `List<T>` | List is present and contains zero elements |
| `Optional.empty()` | No list object exists under the Optional contract |

Do not replace `Optional<List<T>>` with `List<T>` arbitrarily if the API must distinguish **list not loaded yet** from **loaded and confirmed empty**. Conversely, if a search returns 0..n matches and "no matches" is completely normal, returning `List.of()` is usually simpler than `Optional<List<T>>`.

### 16.2. A Missing Element Should Not Always Be Dropped

~~~java
List<Optional<Integer>> measurements = List.of(
    Optional.of(10), Optional.empty(), Optional.of(20)
);

List<Integer> values = measurements.stream()
    .flatMap(Optional::stream)
    .toList();
~~~

`values` is `[10, 20]`, **losing the fact** that three measurement slots existed with a missing reading in the middle. When position or timestamp matters, keep `List<Optional<Integer>>` or a model `Measurement(timestamp, availability)` instead of flattening.

**Conclusion:** `flatMap(Optional::stream)` is a handy technique, yet dropping missing values carries **business semantics** that must be accepted intentionally.

## 17. `OptionalInt`, `OptionalLong`, and `OptionalDouble`

Java provides primitive-specialized Optionals:

~~~java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

OptionalInt age = OptionalInt.of(25);
OptionalLong totalCents = OptionalLong.empty();
OptionalDouble average = OptionalDouble.of(8.5);
~~~

Benefits: avoids boxing a primitive into an object wrapper in certain scenarios and provides specialized APIs such as `getAsInt`, `orElse`, and `orElseGet`.

~~~java
OptionalInt maximum = java.util.stream.IntStream.of(3, 7, 2).max();
int largest = maximum.orElseThrow();
System.out.println(largest); // 7
~~~

These types **lack the full generic API** of `Optional<T>`; for instance, they lack generic `map`/`flatMap` overloads like `Optional<T>`. They fit return types of primitive stream aggregations, yet there is no need to turn every nullable `Integer` in a DTO into an `OptionalInt` field.

### 17.1. `OptionalDouble` Does Not Solve Floating-Point Quirks

~~~java
OptionalDouble maybeAverage = java.util.stream.DoubleStream
    .of(1.0, 2.0, 3.0)
    .average();
~~~

It expresses **presence/absence of an average** (especially for empty streams); it does not fix `NaN`, overflow, infinity, or rounding errors. **Arithmetic validity** and **result presence** are two separate questions.

## 18. Performance, Allocation, and Expressiveness

`Optional` is an API-level value type, **not a single-bit storage format** or a zero-allocation guarantee. The JVM optimizes many cases, yet applications should not rely on identity or assume the JIT always eliminates every wrapper object.

Guidelines:

- In **application return types**, the clarity of expressing "0 or 1" usually outweighs tiny costs.
- In **very hot loops**, huge datasets, or primitive arrays, consider primitives/sentinels with clear contracts or `OptionalInt`, backed by proper benchmarks.
- In **ORM entities**, Optional fields often add mapping/serialization complexity that outweighs their benefit.
- In **wire DTOs**, size and omit/null rules depend on the format/schema, not merely a Java generic type.
- In **domain models**, what matters are invariants and state relationships, not "the more Optionals, the more functional".

### 18.1. "Optional Everywhere" Is Not the Goal of Functional Programming

Desired FP mindset:

~~~text
Meaningful data types
    + easy-to-reason transformations
    + explicit dependencies
    + controlled side effects
    + invalid states hard to represent
~~~

`Optional` is just **one tool**. If an attribute has three, four, or more domain states, a multi-variant domain type is better. If a collection can be empty as a normal outcome, wrapping it in Optional is usually unnecessary. If a function always produces a value, returning non-null `T` with invariant validation is clearer.

## 19. Java 17 Case Study: Reading and Updating Nicknames Across Boundaries

Let's build a standalone runnable example clarifying the **data path**:

~~~text
JSON-like input (Map<String,Object>)
    |
    | containsKey + type check
    v
NicknamePatch = Keep | Clear | SetText
    |
    | pure function apply
    v
Customer domain value (immutable)
    |
    | explicit adapter
    v
CustomerRow (nullable column) -> Repository (I/O boundary)

Repository.findById
    |
    v
Optional<Row>  --map(adapter)--> Optional<Customer>
    |
    v
Service / HTTP boundary decides 200, 404, or failure
~~~

Requirements:

1. A **non-existent** customer is represented by `Optional.empty()` from the repository.
2. A customer either has or does not have a nickname. The domain model **never uses `null` for business fields**.
3. The persistence DTO permits `nickname == null` because the SQL column is nullable.
4. Update requests have three states: **omit nickname → keep unchanged**; **send null → clear**; **send valid String → set new value**.
5. Domain state transitions must be **pure functions** returning new immutable objects.
6. The repository owns I/O and mutation; it must never turn I/O errors into "not found".

### 19.1. Complete Illustrative Program

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class OptionalBoundaryDemo {

    // Domain: two meaningful states for the attribute.
    sealed interface Nickname permits Missing, Named {}

    record Missing() implements Nickname {}

    record Named(String value) implements Nickname {
        Named {
            Objects.requireNonNull(value, "value");
            if (value.isBlank()) {
                throw new IllegalArgumentException("Nickname must not be blank");
            }
        }
    }

    // Domain value: no nullable fields.
    record Customer(String id, String displayName, Nickname nickname) {
        Customer {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(displayName, "displayName");
            Objects.requireNonNull(nickname, "nickname");
            if (id.isBlank() || displayName.isBlank()) {
                throw new IllegalArgumentException("Invalid customer data");
            }
        }

        Optional<String> nicknameValue() {
            return nickname instanceof Named named
                ? Optional.of(named.value())
                : Optional.empty();
        }

        Customer withNickname(Nickname next) {
            return new Customer(id, displayName, next);
        }
    }

    // Command: three states that cannot be confused with one another.
    sealed interface NicknamePatch permits Keep, Clear, SetText {}

    record Keep() implements NicknamePatch {}
    record Clear() implements NicknamePatch {}

    record SetText(String value) implements NicknamePatch {
        SetText {
            Objects.requireNonNull(value, "value");
            value = value.strip();
            if (value.isEmpty()) {
                throw new IllegalArgumentException("Nickname must not be blank");
            }
        }
    }

    // Request-side adapter: key presence differs from null value.
    static NicknamePatch decodePatch(Map<String, Object> request) {
        Objects.requireNonNull(request, "request");

        if (!request.containsKey("nickname")) {
            return new Keep();
        }

        Object raw = request.get("nickname");
        if (raw == null) {
            return new Clear();
        }
        if (!(raw instanceof String text)) {
            throw new IllegalArgumentException(
                "nickname must be a string or null"
            );
        }
        return new SetText(text);
    }

    // Functional core: same Customer + Patch -> same Customer.
    static Customer apply(Customer before, NicknamePatch patch) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(patch, "patch");

        if (patch instanceof Keep) {
            return before;
        }
        if (patch instanceof Clear) {
            return before.withNickname(new Missing());
        }
        if (patch instanceof SetText replacement) {
            return before.withNickname(new Named(replacement.value()));
        }
        throw new IllegalStateException("Unsupported PATCH state");
    }

    // Persistence DTO: nullable nickname matching SQL schema.
    record CustomerRow(String id, String displayName, String nickname) {}

    static Customer fromRow(CustomerRow row) {
        Objects.requireNonNull(row, "row");
        Nickname nickname = row.nickname() == null
            ? new Missing()
            : new Named(row.nickname());

        return new Customer(row.id(), row.displayName(), nickname);
    }

    static CustomerRow toRow(Customer customer) {
        Objects.requireNonNull(customer, "customer");
        return new CustomerRow(
            customer.id(),
            customer.displayName(),
            customer.nicknameValue().orElse(null)
        );
    }

    // Contract only; real implementations may use SQL/ORM.
    interface CustomerRepository {
        Optional<CustomerRow> findById(String id);
        void save(CustomerRow row);
    }

    // In-memory adapter simulating storage.
    static final class InMemoryRepository implements CustomerRepository {
        private final Map<String, CustomerRow> rows = new HashMap<>();

        @Override
        public Optional<CustomerRow> findById(String id) {
            return Optional.ofNullable(rows.get(id));
        }

        @Override
        public void save(CustomerRow row) {
            rows.put(row.id(), row);
        }
    }

    // Query: Optional in the repository/service return type.
    static Optional<Customer> findCustomer(
            CustomerRepository repository, String id) {
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(id, "id");

        return repository.findById(id)
            .map(OptionalBoundaryDemo::fromRow);
    }

    // Imperative shell: reads and writes happen here; apply is pure.
    static Optional<Customer> update(
            CustomerRepository repository,
            String id,
            Map<String, Object> request) {
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(id, "id");

        NicknamePatch patch = decodePatch(request);
        Optional<Customer> found = findCustomer(repository, id);
        if (found.isEmpty()) {
            return Optional.empty();
        }

        Customer before = found.orElseThrow();
        if (patch instanceof Keep) {
            return Optional.of(before); // Avoid unnecessary write.
        }

        Customer after = apply(before, patch);
        repository.save(toRow(after));
        return Optional.of(after);
    }

    public static void main(String[] args) {
        InMemoryRepository repository = new InMemoryRepository();
        repository.save(new CustomerRow("C41", "Lan", null));

        // Missing row: Optional.empty().
        System.out.println(findCustomer(repository, "missing").isEmpty());
        // true

        // Row exists, nickname column NULL: customer is still present.
        Customer current = findCustomer(repository, "C41")
            .orElseThrow();
        System.out.println(current.nicknameValue().isEmpty());
        // true

        // JSON-like {} -> keep unchanged.
        update(repository, "C41", Map.of());

        // JSON-like {"nickname":"  Bé Na  "} -> set value.
        Customer changed = update(
            repository,
            "C41",
            Map.of("nickname", "  Bé Na  ")
        ).orElseThrow();
        System.out.println(changed.nicknameValue().orElseThrow());
        // Bé Na

        // Map.of forbids null; use HashMap to simulate JSON null.
        Map<String, Object> clearRequest = new HashMap<>();
        clearRequest.put("nickname", null);

        Customer cleared = update(
            repository, "C41", clearRequest
        ).orElseThrow();
        System.out.println(cleared.nicknameValue().isEmpty());
        // true

        // Missing ID still differs from missing nickname:
        System.out.println(findCustomer(repository, "unknown").isEmpty());
        // true
    }
}
~~~

This is a **standalone Java 17 program**. In production, `CustomerRepository` can be backed by JDBC, JPA, or another library; the example uses `HashMap` to illustrate boundaries without server or framework dependencies.

### 19.2. Notable Design Points

**Non-nullable domain:** `Customer` holds `Nickname` with two subtypes. `Missing` means no nickname; `Named` requires a non-null, non-blank string. `Customer.nicknameValue()` returns Optional for callers wanting convenient Optional handling.

**Nullable row:** `CustomerRow.nickname` can be null because it is the **interface closest to a nullable SQL column**. `fromRow` converts `null` to `Missing`, and `toRow` converts `Missing` back to `null` **intentionally**.

**Three-state PATCH:** `decodePatch` checks `containsKey` before `get`; `Optional.ofNullable` is avoided here because it collapses absent and null. `SetText` normalizes the string before entering the domain.

**Functional core and imperative shell:** `apply(before, patch)` performs no I/O, never mutates `before`, and returns a new value. `update` accesses the repository and is **side-effecting**; those effects live at a named boundary.

**Do not hide persistence errors:** if `repository.save` fails in a real implementation, the method must report the error per infrastructure contract; it must not pretend to return `Optional.empty()`.

**Do not claim atomicity:** the in-memory example does not address race conditions, concurrent updates, or lost updates. Production code may need transactions, optimistic locking/versions, or explicit consistency policies. `Optional` does not provide transactions.

### 19.3. Trace Table Across Boundaries

| Request / situation | Decoded | Effect on domain | Observed outcome |
| --- | --- | --- | --- |
| Lookup missing ID | Not an update request | No entity | `Optional.empty()` |
| Read existing ID, nickname SQL NULL | `fromRow` → `Missing` | Unmodified | Present `Optional<Customer>`; `nicknameValue()` empty |
| PATCH `{}` | `Keep` | Unchanged | No `save` needed |
| PATCH `{"nickname":null}` | `Clear` | `Missing` | Saved row has NULL nickname |
| PATCH `{"nickname":"Lan"}` | `SetText("Lan")` | `Named("Lan")` | Saved row has `"Lan"` string |
| PATCH nickname is a number | Decode fails | Not updated | Validation error |
| Database query/save fails | I/O failure | Must not turn into not-found | Infrastructure error handling |

That is why **putting an Optional on every field** does not solve the whole problem: each **boundary** must preserve the information required by its contract.

## 20. Testing Boundaries with JUnit

In a project using JUnit Jupiter, each property can be tested directly. Place the test in the **same package** as `OptionalBoundaryDemo` and add JUnit to dependencies:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OptionalBoundaryDemoTest {

    @Test
    void missingRowAndMissingFieldAreDifferent() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        assertTrue(
            OptionalBoundaryDemo.findCustomer(repository, "C999").isEmpty()
        );

        Optional<OptionalBoundaryDemo.Customer> found =
            OptionalBoundaryDemo.findCustomer(repository, "C1");
        assertTrue(found.isPresent());
        assertTrue(found.orElseThrow().nicknameValue().isEmpty());
    }

    @Test
    void omittedPatchDoesNotClearExistingNickname() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", "Nấm")
        );

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", Map.of()
            ).orElseThrow();

        assertEquals("Nấm", updated.nicknameValue().orElseThrow());
    }

    @Test
    void explicitNullClearsButAbsentDoesNot() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", "Nấm")
        );

        Map<String, Object> patch = new HashMap<>();
        patch.put("nickname", null);

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", patch
            ).orElseThrow();

        assertTrue(updated.nicknameValue().isEmpty());
    }

    @Test
    void newNicknameIsNormalizedBeforeSaving() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", Map.of("nickname", "  Bé Na  ")
            ).orElseThrow();

        assertEquals("Bé Na", updated.nicknameValue().orElseThrow());
    }

    @Test
    void invalidValueFailsInsteadOfBecomingEmpty() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OptionalBoundaryDemo.update(
                repository, "C1", Map.of("nickname", 123)
            )
        );
    }

    @Test
    void pureApplyDoesNotMutateOriginal() {
        var original = new OptionalBoundaryDemo.Customer(
            "C1", "Lan", new OptionalBoundaryDemo.Named("A")
        );

        var changed = OptionalBoundaryDemo.apply(
            original, new OptionalBoundaryDemo.SetText("B")
        );

        assertEquals("A", original.nicknameValue().orElseThrow());
        assertEquals("B", changed.nicknameValue().orElseThrow());
    }
}
~~~

This is a behavioral test suite independent of `Optional` identity or runtime lambda class names. In practice, add **integration tests** for the HTTP parser and ORM layers to ensure they do not lose the absent/null distinction before data reaches `decodePatch`.

### 20.1. Infrastructure Error Tests Must Differ from Not-Found Tests

A fake repository can throw an exception in `findById` to verify the service **does not convert it to `Optional.empty()`**. When wired to HTTP, database errors normally map to 5xx or a specific error-handling policy, never to "resource does not exist".

### 20.2. PATCH Tests on Real Data Must Cover at Least Three Cases

~~~text
1. {}                   -> keep current nickname
2. {"nickname": null}   -> clear current nickname
3. {"nickname": "Lan"}  -> replace current nickname
~~~

Also test invalid types, blank strings, missing IDs, records whose nickname was already NULL, and concurrent updates if the application supports concurrency.

### 20.3. Testing Immutability and Idempotency

`apply` does not mutate the old Customer. Commands like `Clear` or `SetText("Lan")` applied twice to the same record may yield the **same final value**, yet that **does not automatically make the whole HTTP request idempotent** if `save` writes audit logs, increments versions, emits events, or triggers other effects. Distinguish **pure state transitions** from full infrastructure effects.

## 21. Common Design Mistakes When Crossing Boundaries

### 21.1. Returning `Optional<Optional<T>>` Without Defining Which Layer Means What

~~~java
Optional<Optional<String>> nested = Optional.of(Optional.empty());
~~~

This type can be valid when an application genuinely needs two dimensions of optionality, yet should never arise accidentally from `map` instead of `flatMap`, or substitute for three-state PATCH without a clear codec and documentation.

### 21.2. Using One `Optional<String>` for Every Kind of Missing Data

~~~text
User not found            -> empty
User has null nickname    -> empty
Request omitted field     -> empty
Request sent null field   -> empty
Database timeout          -> empty
~~~

This design erases causes. Some situations can deliberately be **coalesced** if the caller only cares "is there a nickname?", yet **must never be merged** when handling differs.

### 21.3. Using `Optional` as a Multi-Element Collection

`Optional<T>` holds **at most one value**; if a query yields 0..n items, use `List<T>`/`Stream<T>`. Use `Optional<List<T>>` only when **the absence of the collection itself** must be expressed.

### 21.4. Putting Optional Fields on Persistence Entities Without Checking the Framework

A Java type containing `Optional<String>` does not automatically mean the DB column is `VARCHAR NULL` or that JSON omits empty fields. Verify mapping at the **infrastructure layer**, write integration tests, and clarify schemas.

### 21.5. Hiding Effects in `orElseGet` or `map` and Calling It Pure

~~~java
Optional<User> user = cache.findById(id)
    .or(() -> database.findById(id));
~~~

When `findById` returns `Optional<User>`, `Optional.or` lazily calls the database when the cache is empty. That can be a **sensible cache-fallback policy** in a service. Yet using `or` does not change the fact that **database access performs I/O**. Manage errors, races, cache invalidation, and transactions appropriately.

### 21.6. Using `orElse` Instead of `orElseGet` with an I/O Fallback

~~~java
// database.fetchDefault() still runs even if primary is present:
// primary.orElse(database.fetchDefault());

// Called only when empty:
// primary.orElseGet(database::fetchDefault);
~~~

Both expressions can produce the same result yet **differ in effect counts** and performance.

### 21.7. Comparing Optional Identity or Synchronizing on It

`Optional` is value-based. Never use `==` to decide "same Optional value", never store identity hashes as durable keys, and never use `synchronized(optional)` as a locking protocol.

### 21.8. Always Writing `isPresent()` Followed by `get()`

~~~java
if (nickname.isPresent()) {
    System.out.println(nickname.get().strip());
}
~~~

This is not semantically wrong if the Optional does not change between calls, yet it is verbose and encourages forgetting the empty branch. `nickname.map(String::strip).ifPresent(System.out::println)` or a value-returning computation expresses intent better in matching situations.

### 21.9. Turning `Optional.empty` into a Status Code Without Considering the Endpoint

Missing entity on `GET /customers/{id}` may be 404; zero results on `GET /customers?filter=...` may be HTTP 200 with `[]`. There is no single HTTP status mapping for every Optional.

### 21.10. Assuming `Optional.empty` Is a Safe Snapshot of a Changing System

A repository returning empty at query time **does not guarantee** the entity remains non-existent forever. Under concurrent updates or caching, use consistency/transaction policies and handle subsequent operations carefully.

## 22. Decision Table by Boundary

When unsure where to use Optional, first write down the **semantics and number of states** you need to represent.

| Boundary or need | Usually appropriate representation | What not to assume automatically |
| --- | --- | --- |
| Lookup method returning 0 or 1 entity | `Optional<Entity>` return | Empty does not mean database failed |
| Method returning a required value | Non-null `T` + validation | Do not wrap in Optional just "to be safe" |
| Method returning multiple results | `List<T>`, `Stream<T>` | Empty list differs from "failed to load" if tracked separately |
| Accessing an optional attribute on an internal model | Optional accessor or explicit domain type | Does not have to be stored as an `Optional<T>` field |
| Field in an ORM entity | Type supported by ORM/schema; nullable when schema allows | `Optional<T>` field does not automatically map to nullable column |
| DTO class for JSON in/out | Explicit schema + codec/null policy | Empty does not guarantee omit or `null` serialization |
| PATCH with absent/null/value | `Keep` / `Clear` / `SetValue` | `Optional<T>` has only two states |
| SQL query with no row | `Optional<Row>` / query result | Not the same as a row with a NULL column |
| Result with detailed errors | `Result<T,E>` or contracted exception | Do not collapse all failures into empty |
| List of optional values dropping missing ones | `flatMap(Optional::stream)` | Flattening loses missing-position info |
| Potentially missing primitive number | `OptionalInt/Long/Double` when suitable | Does not fix rounding, NaN, or overflow |
| Domain entity with mutable state | Explicit identity keys and state | Do not use Optional fields in place of transactions/versions |

### 22.1. Concrete Trade-offs of Optional Fields

| Choice | Advantage | Drawback |
| --- | --- | --- |
| `record X(Optional<T> field)` | Makes presence/absence explicit in internal Java APIs | Must forbid `null` Optional; mapping/serialization can be tricky |
| `private T nullableField` + `Optional<T>` getter | Helpful with nullable schemas while hiding null externally | Still uses nullable internal representation; must maintain invariant |
| `sealed interface State` with `Absent`/`Present` | Clear domain state names; supports validation and behavior | Adds types/adapters; sometimes overkill for simple fields |
| DTO with nullable `T` matching schema | Simple for certain serializers/ORMs | Java APIs must handle null at the boundary |
| Three-branch PATCH command | Preserves absent/null/value and business intent | Requires careful decoding and testing |

No single pattern fits everywhere. In a small app with internal APIs, an `Optional` field may be fine. In systems needing public JSON contracts, schema migrations, ORMs, or partial updates, **explicit boundary models** usually prevent bugs long-term.

### 22.2. A Memorable Design Rule

~~~text
Optional     -> 0 or 1 value.
Collection   -> 0 to many values.
Result/Either-> success or error with details.
Patch ADT    -> keep / clear / set value.
Domain ADT   -> meaningful states of the domain.
SQL/JSON     -> storage/wire representation, requiring adapters.
~~~

Put **the right type in the right place**. That principle matters far more than eliminating every `null` from Java syntax at any cost.

## 23. Practice Exercises with Solutions

### Exercise 1 — Choosing Optional's Factory

A method receives `String nickname` from a nullable database column. Write the conversion to `Optional<String>`, and contrast it with the case where an invariant requires nickname to always be non-null.

**Solution:**

~~~java
Optional<String> optional = Optional.ofNullable(nickname);

// Use only when a contract requires nickname to be non-null:
// Optional<String> required = Optional.of(nickname);
~~~

`ofNullable` converts null to empty. `of` catches null with `NullPointerException`, which is useful when null is an invariant violation rather than valid absence.

### Exercise 2 — Eager vs Lazy Default

Does the following call `expensive()` when nickname is present?

~~~java
Optional<String> nickname = Optional.of("Lan");
String value = nickname.orElse(expensive());
~~~

**Solution:** **Yes**, because the argument `expensive()` is evaluated before `orElse` is called. To run only when empty:

~~~java
String value = nickname.orElseGet(() -> expensive());
~~~

Here `expensive()` is an application-defined function; if it performs I/O, it still belongs to a boundary effect.

### Exercise 3 — Distinguishing `map` and `flatMap`

Given:

~~~java
record Address(String city) {}
record User(Optional<Address> address) {}
Optional<User> user = Optional.of(
    new User(Optional.of(new Address("Hue")))
);
~~~

What type does `user.map(User::address)` return? How do you obtain `Optional<String>` for the city?

**Solution:** `Optional<Optional<Address>>`. Use:

~~~java
Optional<String> city = user
    .flatMap(User::address)
    .map(Address::city);
~~~

`flatMap` merges the two layers of optionality instead of leaving nested Optionals.

### Exercise 4 — `map` Returning Null

~~~java
Optional<Integer> value = Optional.of(5)
    .map(n -> (Integer) null);
~~~

Does the result throw an error?

**Solution:** `value` is **`Optional.empty()`**, because `Optional.map` converts a mapper's null return into empty. Still, if null is a bug, this mapping can conceal errors; validate per contract.

### Exercise 5 — Search Return Types

A repository looks up one customer by ID (which may not be found), and another method returns all customers matching a filter. What return types should be chosen?

**Solution:** `Optional<Customer> findById(String id)` and `List<Customer> search(Filter criteria)` (or Stream if contract/lifecycle matches). A search yielding 0 results is normally represented by an empty list, without needing `Optional<List<Customer>>`.

### Exercise 6 — SQL Missing Row vs NULL Column

In the `customers` table, ID `"C1"` exists with SQL NULL `nickname`. ID `"C9"` does not exist. If `findById` returns `Optional<CustomerRow>`, how do you distinguish the two cases?

**Solution:** `"C1"` returns a **present `CustomerRow`** with a nullable `row.nickname()`; `"C9"` returns **empty**. Do not flatten to `Optional<String>` if callers must return 404 for missing IDs yet HTTP 200 for a row with a NULL nickname.

### Exercise 7 — Do Optional Fields Serialize Automatically to JSON?

A record has `Optional<String> nickname`. Can you guarantee JSON always emits `"nickname": null` when Optional is empty?

**Solution:** **No.** Output depends on the serializer, Optional support module, and inclusion/null-handling configuration. Publish the schema and test on your real stack; do not infer wire format from Java types alone.

### Exercise 8 — PATCH Absent vs Null

Given three JSON payloads:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "Lan"}
~~~

Suppose the PATCH contract is keep/clear/set. Which domain types represent the three cases?

**Solution:** `Keep`, `Clear`, `SetText("Lan")`. A single `Optional<String>` has only two branches, so it is insufficient when keep unchanged and clear require different behaviors.

### Exercise 9 — Do Not Use `Map.get` to Distinguish Absent vs Null

~~~java
Map<String, Object> payload = new HashMap<>();
payload.put("nickname", null);
~~~

How do you distinguish `"nickname"` present with value null from `"nickname"` omitted?

**Solution:**

~~~java
boolean supplied = payload.containsKey("nickname"); // true
Object value = payload.get("nickname");               // null
~~~

Combine **`containsKey` first** with `get`. `Optional.ofNullable(payload.get("nickname"))` turns both absent and null into empty.

### Exercise 10 — Do Not Hide Infrastructure Errors

A method catches `SQLException` and returns `Optional.empty()`. What is the issue?

**Solution:** Callers cannot distinguish **no data** from **database outage**. Report infrastructure errors via appropriate exceptions or `Result` types; reserve `Optional.empty()` for absence **by contract**.

### Exercise 11 — Optionals in a List

~~~java
List<Optional<Integer>> samples = List.of(
    Optional.of(10),
    Optional.empty(),
    Optional.of(20)
);
~~~

What does `samples.stream().flatMap(Optional::stream).toList()` return? Is there a data-meaning risk?

**Solution:** `[10, 20]`. It drops missing items. If measurement slot index or timestamp matters, dropping elements loses information; keep a structure preserving missing status.

### Exercise 12 — Optional Inside or Outside a List?

Explain the difference between `Optional<List<String>>` and `List<Optional<String>>`.

**Solution:** The first says **the whole collection may be absent**; the second says **the collection is present, yet individual positions may be missing**. Outer `Optional.empty()` does not share the same meaning as an empty `List.of()` if the API distinguishes "not loaded" from "loaded with zero items".

### Exercise 13 — Checking Record Optional Invariants

~~~java
record UserView(Optional<String> nickname) {}
~~~

Why is a constructor non-null check still necessary?

**Solution:** Callers can still call `new UserView(null)`. `Optional<T>` is a reference type, so Java does not prevent an Optional variable from holding null. Use:

~~~java
record UserView(Optional<String> nickname) {
    UserView {
        java.util.Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

### Exercise 14 — Optional Does Not Imply Deep Immutability

Given:

~~~java
List<String> tags = new ArrayList<>(List.of("A"));
Optional<List<String>> maybeTags = Optional.of(tags);
tags.add("B");
~~~

Does `maybeTags.orElseThrow()` see `"B"`?

**Solution:** **Yes**, Optional merely holds a reference to the mutable list. To guard structure, take a snapshot `List.copyOf(tags)` at the boundary, and if elements are mutable, enforce separate deep-copy/invariant policies.

### Exercise 15 — Value-Based Optional

Should you use `a == b` to check if two `Optional.empty()` instances have the same state, or synchronize via `synchronized(a)`?

**Solution:** **No.** `Optional` is a value-based class. Use `a.equals(b)` to compare values, and use a dedicated lock object with a clear lifecycle if synchronization is genuinely needed. Never rely on identity or singleton empty instances.

### Exercise 16 — Decoupling a Service from JSON

A service currently accepts both JSON requests and domain models. Propose how to separate them:

**Suggested solution:** The HTTP adapter **decodes JSON** into `NicknamePatch` (`Keep/Clear/SetText`), the service accepts the **typed command**, invokes a **pure function** creating the updated Customer, and the repository persists it. The service should not guess absent vs null from a lossy `Optional<String>`; domain logic should not know HTTP status codes.

### Exercise 17 — When to Use `OptionalInt`?

What does `IntStream.max()` return on an empty source? When is it appropriate to convert to `int`?

**Solution:** Returns `OptionalInt.empty()`. The caller must pick a default (`orElse`) or require presence (`orElseThrow`); calling `getAsInt()` blindly on an empty stream throws an error. `OptionalInt` represents a potentially absent primitive result, not a wrapper for every numeric field.

### Exercise 18 — Reading Code Combining Cache and Database

~~~java
Optional<User> result = cached.or(() -> repository.findById(id));
~~~

When `cached` is already present, is the repository called? Has the computation become a pure function?

**Solution:** `Optional.or` is **lazy**, skipping the supplier when `cached` is present. When empty, the supplier may call the repository. However, that I/O call remains a boundary side effect; `Optional.or` provides fallback control flow, not purity.

## 24. Checklist When Designing Optional at System Boundaries

Before storing or passing Optional across a layer, verify:

1. **Is there genuinely at most one value?** If 0..n, prefer a collection.
2. **What exactly does empty mean?** Entity not found, attribute unset, not loaded yet, or error?
3. **Are infrastructure failures separated from absence?** Do not swallow exceptions into empty.
4. **Is failure-cause information needed?** Use `Result/Either` or domain types instead of two-state Optional.
5. **Is this a return type, field, or parameter?** Optional fits return types well; fields/parameters need extra care.
6. **Can an Optional field be passed null?** Are constructor validation and invariants in place?
7. **If a field is serialized, is the wire format defined?** Are JSON omit/null/value behaviors tested?
8. **Does the ORM support this field type?** Are nullable columns and converters contracted?
9. **Are missing rows distinguished from NULL columns?** Did you flatten too early?
10. **Does PATCH have three states?** Key absent, key null, and value must be preserved by the decoder.
11. **Are you using `Map.get` instead of `containsKey` when absent/null must differ?**
12. **Are you using `orElse` with an expensive or I/O fallback?** Consider `orElseGet`/`or`.
13. **Are you using `flatMap` properly when mappers return Optional?** Avoid accidental nested Optionals.
14. **Are you dropping missing slots when flattening `Optional.stream`?** Does that match business rules?
15. **Are you treating Optional as a value-based class?** Avoid identity checks, identity hashes, and synchronization.
16. **Is `T` immutable?** Optional does not deep-copy values; control mutable inner objects.
17. **Pure or side-effecting?** Repositories, JSON/HTTP, and storage belong at boundaries; domain state transitions can be pure functions.
18. **Are invalid states swallowed into empty?** Invalid inputs need explicit validation.
19. **Are concurrency, transactions, or versions involved?** Optional does not replace consistency mechanisms.
20. **Have you tested all three PATCH branches, missing rows, NULL columns, repository failures, serialization, and nullability?**

## 25. Summary: Optional Is a Modeling Tool, Not a Schema

`Optional<T>` is highly useful when a computation or query returns **0 or 1 value**. Operators `map`, `filter`, `flatMap`, `or`, and `orElseGet` let you compose steps without writing a web of `if (x != null)` checks. This is a practical application of FP thinking: **putting the possibility of absence into the data type** so branches become visible in API design.

However, **absence** does not have just one meaning. Distinguish:

~~~text
Optional.empty() as return type  -> no result value
SQL missing row                  -> entity does not exist
SQL row with NULL column         -> entity has an unset attribute
JSON field omitted               -> request did not send the field
JSON field with value null       -> request sent null per contract
Failure/timeout                  -> error, not ordinary missing value
~~~

When more than two states are needed, use **domain types or commands with clearly named variants**. At Java–database–JSON boundaries, use explicit adapters to convert representations without losing information before business processing.

**Conclusion:** Good design is not replacing every `null` with `Optional`, but picking **the right type for the right meaning**: `Optional` on APIs returning 0..1 value, collections for 0..n, `Result/Either` for errors with details, domain types for business states, and **PATCH ADTs for keep/clear/set**. Immutable data keeps reasoning stable; the **functional core** processes values, while **HTTP, ORM, queries, and storage** manage side effects at the boundaries. That is the foundation for Java applications to leverage Functional Programming while avoiding subtle missing-data bugs.
