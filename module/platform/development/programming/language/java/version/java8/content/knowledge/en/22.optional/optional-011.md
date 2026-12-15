# Optional: Limits When Used for Fields, Parameters, and Data Models in Java

**Parent topic:** Optional — Java Stream/Java 8. **Focus:** `java.util.Optional<T>` is very useful when a method **may fail to return a value**, yet that does not mean every field, parameter, entity, DTO, or JSON property should be wrapped in `Optional`. This lesson distinguishes **what Java syntax permits** from **recommended design choices**, reasonable exceptions, and framework integration requirements.

**Scope:** `Optional` has existed since Java 8 and remains a current API. Complete examples use **JDK 17+**; `record` and `sealed interface` in the examples work from Java 17. Notes on databases, JSON, and mapping tools are framed around integration contracts without assuming any single library's behavior is universal across projects.

## 1. What Does Optional Represent?

`Optional<T>` is a container **holding one non-null value or no value**. It represents two states of a 0–1 result:

| Situation | Representation | Meaning |
| --- | --- | --- |
| User found | `Optional.of(user)` | Exactly one result exists |
| Not found | `Optional.empty()` | No result exists |
| Legacy API returning nullable object | `Optional.ofNullable(value)` | Null is converted into empty |
| A valid value equal to 0 | `Optional.of(0)` | **Has value 0**, not empty |
| Valid empty string | `Optional.of("")` | **Has empty string**, not empty |

`Optional.of(null)` throws `NullPointerException`. `Optional.ofNullable(null)` returns empty. **The Optional-holding variable itself should never be null**: `Optional<User> maybeUser = null` introduces a third state outside the two-state contract callers expect to use.

According to the API docs, `Optional` is a **value-based class**. Do not rely on object identity, do not compare with `==` to test empty, and do not use it as a `synchronized` monitor. Use `isPresent()`, `isEmpty()` (Java 11+), or `map`/`flatMap`/`orElse` transformations. To compare two Optionals by value, use `equals`.

**Key direction:** Optional is primarily intended for **method return types** when "no result" is a valid outcome and returning `null` is error-prone. Optional **does not** replace exceptions, carry failure causes, or automatically repair every nullable design.

## 2. Quick Decision Table: Where Does Optional Fit?

| Location | Typical recommendation | Reason |
| --- | --- | --- |
| Method returning **0 or 1** result | **Prefer `Optional<T>`** | Signature communicates possible absence |
| Method returning **0 to n** results | **Empty collection** | Empty `List<T>` already expresses 0 elements |
| Required data field, non-null invariant | **Direct `T` field** | Optional adds an unnecessary layer |
| Optional field in persisted entity/DTO | **Evaluate nullability and framework contract** | Serializers/ORMs/mappers/validators have specific conventions |
| Optional parameter in a general API | **Usually prefer overloads, request types, or explicit nullability policy** | Avoids forcing every caller to construct wrappers |
| Cases genuinely needing an Optional field in an internal model | **Can be used intentionally** | Guarantee the Optional field itself is non-null and verify toolchain |
| PATCH update: keep / clear / set | **Domain type with three states or presence tracking** | A single `Optional<T>` normally encodes only two states |
| Result can be success, not found, unauthorized, network error | **Multi-state result model / exception** | Optional does not retain cause details |

These are **context-dependent design guidelines**, not compiler prohibitions. Java allows `Optional<T>` fields and parameters; what to evaluate is clarity, interoperability, and data semantics.

## 3. Typical Recommended Case: Method Return Types

Example of a repository looking up a user by ID:

```java
Optional<User> findById(String id);
```

This is an **illustrative declaration** assuming type `User` is defined. It informs callers that "not found" is a possible outcome. A method returning `User` directly may require callers to read docs to know when `null` can occur.

A clearer contract:

- `id` is **required non-null**: when a caller passes null, the method can throw `NullPointerException` or `IllegalArgumentException` per API convention.
- No user matching ID: return `Optional.empty()`.
- User found: return `Optional.of(user)`.
- Database error or connection timeout: raise an appropriate error; **do not** return empty as if the query succeeded with no matching record.

`Optional` does not distinguish "not found" from "not permitted to read" if both are encoded as empty; when business requirements need that distinction, use a richer result type.

### 3.1. Java 17+ Example: Optional at the Query Boundary, Not as a Field

Create the file **`OptionalBoundaryDemo.java`**:

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class OptionalBoundaryDemo {
    // Simulates data received from a source allowing null email.
    record User(String id, String email) {
        public User {
            Objects.requireNonNull(id, "id");
        }

        Optional<String> emailIfPresent() {
            return Optional.ofNullable(email);
        }
    }

    private static final List<User> USERS = List.of(
            new User("u1", "lan@example.com"),
            new User("u2", null)
    );

    static Optional<User> findById(String id) {
        Objects.requireNonNull(id, "id");
        return USERS.stream()
                .filter(user -> user.id().equals(id))
                .findFirst();
    }

    public static void main(String[] args) {
        Optional<User> found = findById("u1");
        Optional<User> missing = findById("u9");

        System.out.println("Found: "
                + found.map(User::id).orElse("missing"));
        System.out.println("Missing user: " + missing.isEmpty());
        System.out.println("Email u2: "
                + findById("u2")
                        .flatMap(User::emailIfPresent)
                        .orElse("not set"));
        System.out.println("Zero is present: "
                + Optional.of(0).isPresent());
        System.out.println("Blank is present: "
                + Optional.of("").isPresent());
    }
}
```

Compile and run:

```bash
javac --release 17 OptionalBoundaryDemo.java
java OptionalBoundaryDemo
```

**Stdout:**

```text
Found: u1
Missing user: true
Email u2: not set
Zero is present: true
Blank is present: true
```

**Analysis:**

1. `findById` returns `Optional<User>` to express 0–1 results without returning `null` at the repository boundary.
2. `User` intentionally has a nullable `String` field `email` because this **simulates legacy data**. That does not mean every domain model should allow nulls: if email is required, validate in the constructor and keep a non-null invariant.
3. The accessor `emailIfPresent()` brings the nullable value safely across the boundary using `Optional.ofNullable`. `flatMap` chains two potentially empty lookups without producing `Optional<Optional<String>>`.
4. `Optional.of(0)` and `Optional.of("")` are both present. A rule that "blank strings are missing data" must be expressed explicitly via `filter`/validation, rather than arising automatically from Optional.
5. `List.of` does not permit null elements; the elements here are two non-null `User` objects. Having a null `email` component in the second record **does not** cause `List.of` to fail.

In real systems, the repository could be JDBC, JPA, or a remote client. The example only demonstrates the **return contract**, without imposing a specific persistence technology.

## 4. Limits When Placing Optional as an Entity Field

### 4.1. Optional Fields Are Permitted by Java, Yet Add a Layer of State

Compare two ways of representing a property in a class:

```java
// Model A: nullable property (when permitted by the data contract).
private String nickname;

// Model B: field must always hold a valid container.
private Optional<String> nickname = Optional.empty();
```

These two lines are **field illustration snippets in separate classes**, not a standalone compilable file. With Model B, the program must ensure **`nickname = null` is never assigned**, including via reflection, deserialization, or mappers. Otherwise, "Optional may be empty" plus "Optional field may be null" forces logic to check null on the wrapper as well.

Model A is simpler for many storage mappers, though it requires users of the model to know the nullability rules. An accessor can make the consumption boundary cleaner:

```java
public Optional<String> nicknameIfPresent() {
    return Optional.ofNullable(nickname);
}
```

This is a **method snippet in a class holding field `String nickname`**. It returns Optional on *read*, while letting the persistence model keep a representation compatible with the framework.

### 4.2. ORM/JPA and Database Mapping

Do not assume an `Optional<String>` field is automatically treated by an ORM as a `VARCHAR` column for the inner `String`. Mapping support, access strategies, attribute converters, setters, proxies, and dirty checking depend on the framework, version, and configuration.

Points to verify when designing entities:

- Which entity owns the nullable/`NOT NULL` invariant of the field?
- Is the Optional field mapped/persisted properly, or does the mapper treat `Optional` as an unrelated object type?
- When loading records from the DB, can setters/constructors/binders leave the Optional field **null**?
- When does validation run? Can the mapper bypass constructors?
- Are setting null, clearing the field, and omitting an update kept distinct?

Many repository APIs return `Optional<Entity>` from **single-entity lookup methods**. That **does not imply** the entity itself should wrap every optional property in `Optional<...>`. Those two data levels play different roles.

### 4.3. Serializable and Data-Binding Frameworks

`java.util.Optional` **does not implement `java.io.Serializable`**. Therefore, do not assume an object with an Optional field automatically works with Java object serialization just because its other fields implement Serializable. That is a technical constraint when a system still relies on Java serialization contracts, not a recommendation to use legacy serialization in new projects.

JSON, ORMs, mappers, Bean Validation, and schema generators may offer **dedicated support** for Optional, depending on library, version, and modules/configuration. For example, some JSON libraries require a specific module for Optional types; without it, JSON output may differ from expectations or fail mapping. Verify with round-trip tests covering **present field, absent field, null field, and valid value**.

Do not treat a particular library's behavior (such as whether an empty field is omitted or serialized as `null`) as a rule of Java Optional. Those are **serialization rules**, not the contract of `Optional<T>`.

## 5. Is an Optional Field Ever the Right Choice?

**Possibly**, when an internal model is designed with clear invariants, all tools touching it support it, and two states (present/empty) are truly sufficient. For instance, an internal record used strictly within Java logic:

```java
record InternalQuery(Optional<String> prefix) {
    public InternalQuery {
        Objects.requireNonNull(prefix, "prefix");
    }
}
```

This is a **record declaration placed inside a class with `import java.util.Optional;` and `import java.util.Objects;`**, not a standalone file. The constructor requires the **container** to be non-null. Callers must construct `new InternalQuery(Optional.empty())` or `new InternalQuery(Optional.of("AB"))`; passing null throws `NullPointerException`.

Advantage of this choice: the invariant "prefix present/absent" is visible in the record's type, fitting callers that already operate with Optional. Trade-off: every caller must wrap values and every serializer/mapper must support it. If only a simple request is needed or the same type is sent to JSON/DB, using `String prefix` with an explicit nullable contract or a request object with dedicated state-checking methods may be more convenient.

Thus, the guideline **"Optional is primarily for return types" does not mean "Optional fields are always wrong"**. Base the decision on usage scope, interoperability cost, and the invariants the model must uphold.

## 6. Limits When Passing Optional as a Method Parameter

Java permits:

```java
void sendReport(Optional<String> recipient);
```

This is an **illustrative declaration**. For common APIs, however, this pattern has three drawbacks:

1. Callers that already hold a `String` must manually create `Optional.of(value)`; callers with no value must create `Optional.empty()` — adding ceremony at call sites.
2. The `Optional<String> recipient` parameter itself can still be passed `null`; Java does not forbid `sendReport(null)`.
3. When parameters have multiple states or related options, a single Optional wrapper fails to express full request validation and invariants.

### 6.1. Use Overloading When There Is a Simple Default

Create the file **`OptionalParameterDemo.java`**:

```java
import java.util.Objects;

public class OptionalParameterDemo {
    static String greeting() {
        return greeting("Guest");
    }

    static String greeting(String name) {
        return "Hello, " + Objects.requireNonNull(name, "name");
    }

    record SearchOptions(boolean includeDisabled, int pageSize) {
        public SearchOptions {
            if (pageSize < 1) {
                throw new IllegalArgumentException("pageSize must be positive");
            }
        }
    }

    static String describe(SearchOptions options) {
        Objects.requireNonNull(options, "options");
        String filter = options.includeDisabled() ? "All" : "Active only";
        return filter + ", pageSize=" + options.pageSize();
    }

    public static void main(String[] args) {
        System.out.println(greeting());
        System.out.println(greeting("Lan"));
        System.out.println(describe(new SearchOptions(false, 20)));
    }
}
```

Run:

```bash
javac --release 17 OptionalParameterDemo.java
java OptionalParameterDemo
```

**Stdout:**

```text
Hello, Guest
Hello, Lan
Active only, pageSize=20
```

The overloaded method `greeting()` expresses omitting the name, while `greeting(String)` states an explicit non-null requirement. For multiple related parameters, `SearchOptions` groups configuration into a type enforcing invariants (positive `pageSize`). Real-world APIs can use request builders, default configurations, or another domain type as appropriate.

**There is no single rule for every API:** if an internal Java library has a contract accepting `Optional<T>` from callers and doing so genuinely makes call sites clearer, Optional parameters remain valid. In that case, check non-nullity of the container with `Objects.requireNonNull(optional)` and document present/empty semantics.

### 6.2. Nullable Parameters and Annotations

Some codebases choose potentially null `String` parameters paired with nullability annotations such as `@Nullable` from a library/policy used by the project. **Java SE does not define a single universal `@Nullable` annotation across all frameworks**; identify which annotations your static analyzers, IDE, and binding tools understand.

When choosing a nullable contract, document clearly: what `null` means, whether there is a default value, and which component validates it. Do not use `null` carelessly; equally, do not wrap in `Optional` merely to avoid defining a contract.

## 7. Data Models: Distinguishing "Optional Property" From "Optional Lookup Result"

A **lookup result** is 0 or 1 `User`; `Optional<User> findById(...)` models that well.

A **User entity**, on the other hand, has its own attributes and invariants. For `email`:

- If email is **mandatory**, constructors/validation should ensure a valid email. There is no need for `Optional<String>` to wrap an always-present value.
- If email **may be missing** in stored data, options include a nullable field with a clear contract and an Optional accessor, or a controlled Optional field when the toolchain supports it.
- If email has multiple business states (unverified, hidden by privacy, user deleted, failed to load from external service), an empty Optional **does not tell which state occurred**. A domain type carrying explicit details is needed.
- If the external boundary is JSON, omitting the field, sending `null`, and sending `""` can have distinct meanings. Verify the JSON contract independently of Java type choices.

### 7.1. Why Is `Optional<List<T>>` Usually Unnecessary?

For methods finding multiple items:

```java
List<Order> findOrders(String customerId);
```

This is an illustrative signature assuming type `Order` is defined. `List.of()` or an empty list represents **a successful query with 0 records**. `Optional<List<Order>>` introduces an extra "no list" state that usually adds no useful meaning.

Yet if the system must distinguish **never queried** from **queried and returned an empty list**, `Optional<List<T>>` can make sense in a specific model. Name and document both states clearly; in some situations, an enum or dedicated state type is clearer.

## 8. Why Optional Is Insufficient for JSON PATCH and Three-State Updates

This is a critical limitation in **data models requiring partial updates**.

Example of an email update request:

1. **Do not send the email property** → keep existing value.
2. **Send email: null** → clear email.
3. **Send email: "new@example.com"** → set new value.

A regular `Optional<String>` holds only **present(value)** or **empty**. If the deserializer collapses "property absent" and "property is null" into `Optional.empty()`, two distinct requests become indistinguishable.

**Illustrative JSON examples:**

```json
{}
```

```json
{"email": null}
```

```json
{"email": "new@example.com"}
```

Do not assume an arbitrary JSON library turns these three payloads into three distinct Java states. You need **presence tracking** at the parsing layer or a domain type distinguishing the three actions, followed by validation before applying the update.

### 8.1. Java 17+: Using a Domain Type Distinguishing Keep, Clear, Set

Create the file **`EmailPatchDemo.java`**:

```java
import java.util.Objects;

public class EmailPatchDemo {
    sealed interface EmailChange permits Keep, Clear, SetEmail {}

    record Keep() implements EmailChange {}
    record Clear() implements EmailChange {}

    record SetEmail(String value) implements EmailChange {
        public SetEmail {
            Objects.requireNonNull(value, "value");
        }
    }

    static String apply(String current, EmailChange change) {
        Objects.requireNonNull(change, "change");

        if (change instanceof Keep) {
            return current;
        }
        if (change instanceof Clear) {
            return null;
        }
        return ((SetEmail) change).value();
    }

    static String display(String email) {
        return email == null ? "<none>" : email;
    }

    public static void main(String[] args) {
        String current = "lan@example.com";

        System.out.println("Keep: "
                + display(apply(current, new Keep())));
        System.out.println("Clear: "
                + display(apply(current, new Clear())));
        System.out.println("Set: "
                + display(apply(current, new SetEmail("new@example.com"))));
    }
}
```

Run:

```bash
javac --release 17 EmailPatchDemo.java
java EmailPatchDemo
```

**Stdout:**

```text
Keep: lan@example.com
Clear: <none>
Set: new@example.com
```

**Explanation:**

- `sealed interface` (standardized in Java 17) restricts the variants of an email action. `record Keep`/`Clear`/`SetEmail` express the three choices directly in the type system.
- `SetEmail` rejects `null`; real production code should also validate email format and appropriate business limits.
- `apply` returns a nullable `String` solely to simulate the stored email value when **Clear** is applied. This is a controlled boundary; do not equate it with returning `Optional` from lookup methods.
- The JSON ingestion layer must determine **whether the field was present** and whether it was null, then translate into `Keep`/`Clear`/`SetEmail`. A `sealed interface` alone does not configure serializers or guarantee HTTP mapping.
- For projects running on Java versions older than 17, the same semantics can be expressed using an enum and a validated request class; sealed/record features are not strictly required.

This model properly handles the **three-state** requirement. Do not try squeezing everything into `Optional.empty()`, because the distinction between "not sent" and "wants to clear" will be lost.

## 9. Nullable, Absent, and Invalid Are Not Synonymous

Distinguish at least four categories of states:

| State | Meaning | Common handling |
| --- | --- | --- |
| **Absent** | No value/result | Empty Optional, empty collection, Keep action depending on contract |
| **Present, valid** | Valid value exists | `Optional.of(value)`, domain field of type `T` |
| **Present yet invalid** | Value exists but violates invariant | Validation error/exception, do not silently convert to absent |
| **External error** | Unable to load/query | Report informative error; do not pretend "not found" |

Example of email `""`: Optional considers this **present**. If business rules forbid empty strings, check explicitly:

```java
Optional<String> nonBlankEmail = Optional.ofNullable(input)
        .map(String::trim)
        .filter(s -> !s.isEmpty());
```

This is an **in-method snippet** where `input` is a potentially null String. It fits when the goal is to treat optional blank input as no email. If the rule requires email to be non-empty, **return a validation error** instead of silently converting a bad email into absent. The right choice depends on the contract.

In particular, database `NULL`, JSON `null`, a missing JSON field, and `Optional.empty()` may correlate, yet they **are not the same concept**. Do not convert carelessly back and forth across multiple application layers.

## 10. Framework Factors to Test Before Choosing an Optional Field

When planning to use Optional in a serialized entity/DTO/record, write a **round-trip test** and verify:

1. **Serialization:** when the field is present, does JSON/XML/schema emit the expected value or an unintended wrapper object?
2. **Deserialization:** how are a missing property, `null`, `""`, and an actual value distinguished?
3. **Initialization:** can the mapper/ORM leave the Optional field `null`, even if the constructor sets a default?
4. **Database:** is the field mapped to the right column type and `NULL`? Do updates respect constraints and dirty checking?
5. **Validation:** are annotations/validators applied to the inner `T` element inside Optional or to the container? Does the tool support unwrapping?
6. **API generation:** how do OpenAPI/GraphQL/IDL/schema generators view the optional field—do they emit wrapper types in generated clients?
7. **Backward compatibility:** does replacing `String` with `Optional<String>` in a public DTO/record alter constructor signatures, accessors, getters, or the active JSON contract?
8. **Performance:** are millions of Optionals allocated as long-lived fields in an object graph, or only temporarily as method returns? Evaluate when there is real bottleneck evidence.

**Several libraries ship modules supporting Optional**, so using it in DTOs is not automatically wrong. Still, support must be verified against the exact version and configuration in use. The core rule is **never guess framework behavior from Java's Optional type alone**.

## 11. Designing APIs Without Accidentally Exposing Nullable Internals

A practical API can separate boundaries as follows:

```java
// Storage layer: nullable due to schema/legacy.
String emailColumn;

// Query layer: entity may or may not be found.
Optional<User> findUserById(String id);

// Domain layer: email attribute may be absent.
Optional<String> emailIfPresent();

// Update layer: three distinct actions.
EmailChange emailChange;
```

These lines are **disconnected signature and field sketches**, not a standalone Java program. What matters is choosing types reflecting **semantics at each layer**:

- Whether an entity is found: `Optional<User>`.
- Whether an email read from storage exists: Optional accessor or explicit nullable contract.
- Email update action: `EmailChange` type distinguishing Keep/Clear/Set.
- Zero orders in a successful query: empty `List<Order>`.
- Required user ID parameter: validated `String id`, not wrapped in `Optional<String>`.
- Query failure: dedicated error, not `Optional.empty()`.

There is no need to "standardize" on Optional across every layer. **Semantic consistency** matters more than uniform wrapper syntax.

## 12. Common Misconceptions and Mistakes

1. **"Java forbids Optional fields."** False: the compiler allows them; the issue is that the API recommends Optional primarily for return types along with integration constraints.
2. **"All nullable fields should be changed to `Optional<T>`."** False: ORM, serializers, domain invariants, and nullability contracts must be considered.
3. **"`Optional<String> field` can never be null."** False: the Optional field itself can still be assigned null or mis-initialized by a mapper; validate container non-nullity when used.
4. **"You can put `Optional<T>` in a parameter so Java automatically forbids passing null."** False: `method(null)` still compiles with an Optional parameter type; you must check it.
5. **"`Optional.empty()` represents a null value contained inside."** False: an empty Optional contains no value; `Optional.of(null)` throws NPE.
6. **"JSON absent and JSON null are always identical."** False: protocols/contracts can distinguish them; use presence tracking if it matters.
7. **"PATCH can just use Optional for Keep/Clear/Set."** Not necessarily: a single Optional usually has only two states, merging two different actions.
8. **"The mapper will automatically persist Optional to a String column."** No universal guarantee; ORM configuration and converters must be verified.
9. **"Optional implements Serializable."** False: Java's `Optional` does not implement `java.io.Serializable`.
10. **"A repository returning `Optional<User>` means every property of `User` must be Optional."** False: Optional wraps the **entity lookup result**, not internal field design.
11. **"`Optional<List<T>>` is always better than `List<T>`."** In most multi-result queries, an empty list suffices; use `Optional<List>` only when a separate distinction exists.
12. **"`Optional.of(0)` and `Optional.of("")` are empty."** False: both are present; validate content separately.
13. **"Returning empty when the DB times out simplifies the API."** Hides critical errors; distinguish not found from query failure.
14. **"Optional has the same identity every time it is empty."** Do not rely on identity; it is a value-based class.
15. **"Call `Optional.get()` everywhere since the field exists."** If the field can be empty, `get()` throws `NoSuchElementException`; use `orElse`/`orElseThrow` appropriately or enforce invariants at construction.
16. **"There is a single `@Nullable` annotation defined by Java SE."** There is no single Java SE standard across all tools; use annotations matching your project toolchain.
17. **"`Optional<T>` represents all success/failure outcomes."** It only represents value presence/absence and holds no error code, cause, or action.
18. **"Using Optional in fields definitely improves performance."** It is a wrapper object with allocation and boundary trade-offs; measure performance rather than assuming.
19. **"Changing a public `String` field to `Optional<String>` does not alter the API."** Constructor signatures, accessors, serializers, and clients can break; check compatibility.
20. **"A record with an `Optional` field is always safe for data binding."** A record constructor can protect invariants, yet frameworks still must support serialization/deserialization per contract.

## 13. Checklist Before Putting Optional Into a Model

When reviewing an `Optional<T>` declaration, ask:

1. **Is this a method result or stored state?** If a 0–1 result, Optional usually fits.
2. **Is "does not exist" a normal outcome?** If it is an error, preserve error info via exceptions or a result type.
3. **Do we need to distinguish missing, null, blank, and invalid?** A single-layer Optional cannot represent all those states.
4. **Why place the wrapper on the field instead of an accessor?** Is there a concrete domain reason or just an urge to avoid nullable?
5. **Is the object sent through ORM, JSON, validation, reflection, or schema generators?** Have you verified Optional support?
6. **Who guarantees the Optional field/parameter itself is non-null?** Constructor, validator, method precondition, or framework?
7. **Would parameters be simpler with overloads, defaults, or a request type?** Consider the caller's experience.
8. **Are 0–1 or 0–n results needed?** Use Optional for 0–1, and an empty collection for 0–n in normal cases.
9. **Is this a PATCH or a full create/update?** For PATCH, explicitly model Keep/Clear/Set and JSON mapping.
10. **Compatibility and test impact?** Test null/absent/present/invalid cases, round-trip serialization, mappers, constructors, and legacy clients.

## 14. Self-Check Exercises

1. Why is `Optional<User> findById(String id)` usually a better fit for Optional than `Optional<String> email` as a JPA entity field?
2. If an API takes `Optional<String> nickname` as a parameter, can a caller pass `null`? What should be done to preserve the invariant?
3. A method returning `List<Order>` can return an empty list. When is `Optional<List<Order>>` needed, and when is it just an unnecessary wrapper?
4. Why can JSON `{}` and `{"email":null}` carry different meanings in PATCH? Is a single empty Optional enough?
5. When an internal record chooses an `Optional<String>` field, what should its constructor check?
6. If a serializer does not understand Optional, should you guess the JSON representation or read the docs and write a round-trip test?
7. When a required email field is set to null due to a mapping bug, should you turn it into `Optional.empty()` or report an invariant violation?
8. If the domain distinguishes deleted user, locked user, unauthorized, and not found, does a single `Optional<User>` carry enough information?

**Hints:** (1) a 0–1 return type directly reflects a lookup outcome; entities involve different mapping/nullability/invariant concerns. (2) null can still be passed; use `Objects.requireNonNull` or redesign. (3) `Optional<List>` is needed only when "no list" differs from "empty list". (4) missing key differs from clearing key; use presence tracking or a tri-state type. (5) the Optional container itself must be non-null. (6) test it. (7) report an error because the invariant is violated. (8) no; use a richer result type or explicit error contract.

**Conclusion:** `Optional<T>` is strongest when used at **boundaries returning potentially absent results**. In **fields, parameters, and data models**, it is legal yet not the default choice: you must understand invariants, ORM/serializer compatibility, null values, multi-state data, and API call contracts. Rather than "wrapping everything in Optional", choose data types that **express the exact meaning** at each layer.

## Official API Documentation (Knowledge Still Applicable)

- `Optional<T>` — description of value-based semantics and intended use for return types: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html
- `Objects.requireNonNull` — enforcing invariants on parameters/fields: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html
- `List` and collection contracts: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html
- `java.lang.Record` — record model and constructors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html
- `java.lang.SealedClass` / sealed classes specification: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html
