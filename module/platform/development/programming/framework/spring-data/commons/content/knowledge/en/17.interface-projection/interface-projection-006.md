# Optional and nullable wrappers in accessors

## 1. Accessors can explicitly express absent values

An interface projection may read properties where the data allows null. For example, a customer exists but has no email yet. If the getter returns `String`, the caller must simply remember that the value can be null:

```java
public interface CustomerEmailView {
    String getEmail();
}
```

With a nullable wrapper, the read contract expresses absence directly in the return type:

```java
import java.util.Optional;

public interface CustomerEmailView {
    Optional<String> getEmail();
}
```

Spring Data Commons supports nullable wrappers on interface projection getters: a non-null backing value is placed in a present wrapper; a null backing value is placed in an empty wrapper. See [Commons — Nullable Wrappers](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.nullable-wrappers).

In this example, the accessor still reads the `email` property. `Optional` describes how the value is returned to the caller; it does not rename the property or require adding an `optionalEmail` property.

## 2. Documented supported wrappers

The Commons documentation lists the following types for projection accessors:

| Full type | Library ecosystem | Common absent representation |
|---|---|---|
| `java.util.Optional<T>` | JDK | `Optional.empty()` |
| `com.google.common.base.Optional<T>` | Guava | `Optional.absent()` |
| `scala.Option<T>` | Scala | `None` |
| `io.vavr.control.Option<T>` | Vavr | `Option.none()` |

For Java applications already using the JDK, `java.util.Optional` is a convenient choice because no extra library is required just for this wrapper. If a project already standardizes on Guava, Scala, or Vavr, stay consistent with that ecosystem.

Do not assume from the word "optional" that every similar type is supported by converters. For example, `OptionalInt`, `OptionalLong`, `OptionalDouble`, or a custom `MaybeValue<T>` class do not automatically belong to the list above. Verify capabilities specifically for the version in use.

### 2.1. Two `Optional` classes in different packages are not the same type

Java can encounter import collisions between the JDK and Guava. When illustrating multiple options, fully qualified names are clearer:

```java
public interface GuavaEmailView {
    com.google.common.base.Optional<String> getEmail();
}

public interface ScalaEmailView {
    scala.Option<String> getEmail();
}

public interface VavrEmailView {
    io.vavr.control.Option<String> getEmail();
}
```

These are alternative interfaces, assuming the corresponding library is on the classpath. The example does not ask you to add all three libraries to a single project.

Guava uses `absent()` and has a different API from the JDK; you cannot merely swap imports and keep every `orElse` or `flatMap` call unchanged. See [Guava Optional](https://guava.dev/releases/33.4.8-jre/api/docs/com/google/common/base/Optional.html). Scala and Vavr also have their own contracts, documented respectively at [Scala Option](https://www.scala-lang.org/api/2.13.16/scala/Option.html) and [Vavr Option](https://docs.vavr.io/#_option).

Support at the accessor means the framework knows how to construct the corresponding wrapper from a backing value. It does not make the APIs of those libraries identical.

## 3. No record is different from a null property

There are two wrapper placements that are often confused:

```java
Optional<CustomerContactView> findContactById(Long id);
```

and:

```java
Optional<String> getEmail();
```

The outer wrapper on the repository method represents whether a result record was found. The inner wrapper on the getter represents whether a property on that result has a value.

### 3.1. Projection and repository example

Suppose `Customer` is a mapped domain type for the store in use, with the following properties:

| Property | Domain type | Meaning |
|---|---|---|
| `id` | `Long` | Non-null identifier of an existing record |
| `segment` | `String` | Customer segment used as query criterion |
| `email` | `String` | Nullable |
| `emailVerified` | `Boolean` | Nullable: true or false |
| `creditLimit` | `BigDecimal` | Possibly unset |

Projection declaration:

```java
import java.math.BigDecimal;
import java.util.Optional;

public interface CustomerContactView {

    Long getId();

    Optional<String> getEmail();

    Optional<Boolean> getEmailVerified();

    Optional<BigDecimal> getCreditLimit();
}
```

Repository declaring dedicated queries:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    Optional<CustomerContactView> findContactById(Long id);

    List<CustomerContactView> findBySegmentOrderByIdAsc(String segment);
}
```

The example assumes the store module and version support interface projections on these query paths. The repository's domain type remains `Customer`; the projection is the shape of the read data.

### 3.2. State matrix

| Query data | Outer repository wrapper | `getEmail()` getter |
|---|---|---|
| Customer not found | Empty | No projection to invoke getter on |
| Customer exists, `email = null` | Present projection | Empty |
| Customer exists, `email = ""` | Present projection | Present with empty string |
| Customer exists, normal email | Present projection | Present with email value |

Declaring `id` in the projection helps the example show clearly that the record exists even when `email` is null. Do not take the result of a query selecting only a single nullable scalar and assume it conveys all states like this projection query does.

A repository returning `Optional<T>` still carries an at-most-one-result contract. If a query returns multiple results when only one is allowed, `Optional` does not mean "pick the first element automatically"; the documentation notes `IncorrectResultSizeDataAccessException`. See [Repository Query Return Types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

For list queries, no matching rows is represented by an empty list under the repository contract. Within a non-empty list, individual projections can still have empty wrapper accessors. See [Null Handling of Repository Methods](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html).

## 4. Null is distinct from empty string, false, and zero

A nullable wrapper does not attach business meaning to a value by itself. It strictly represents the presence of the backing value.

Suppose we have customers in the `RETAIL` segment:

| id | email | emailVerified | creditLimit |
|---|---|---|---|
| 21 | `an@example.test` | false | 0 |
| 22 | null | null | null |
| 23 | `""` | true | 500000 |
| 24 | `"   "` | false | null |

Expected read results:

| Getter | Domain value | Wrapper state |
|---|---|---|
| `getEmail()` | null | Empty |
| `getEmail()` | `""` | Present |
| `getEmail()` | `"   "` | Present |
| `getEmailVerified()` | false | Present with value `false` |
| `getEmailVerified()` | null | Empty |
| `getCreditLimit()` | 0 | Present with value zero |
| `getCreditLimit()` | null | Empty |

Therefore:

- `Optional.empty()` for email is not synonymous with every unusable email.
- `Optional.of(false)` differs from having no verification information yet.
- A credit limit of 0 differs from an undetermined credit limit.

If the business needs to distinguish "not collected," "user deleted," "hidden due to permissions," or "not loaded," a plain empty wrapper does not carry enough reason. In that case, you need a result model with explicit status fields.

### 4.1. Do not collapse states too early

The following snippet may fit a specific policy:

```java
boolean verified =
        contact.getEmailVerified().orElse(false);
```

However, it merges two cases: knowing it is false vs. having no information. If the screen needs to tell them apart, preserve all three states:

```java
String verificationLabel = contact.getEmailVerified()
        .map(value -> value ? "Verified" : "Unverified")
        .orElse("Verification status unavailable");
```

Similarly, only use `creditLimit.orElse(BigDecimal.ZERO)` when business rules allow treating an unset limit as zero. Choosing a default is an application decision, not a rule imposed by the wrapper.

## 5. Reading `Optional` according to intent

### 5.1. Separating missing customer errors from absent email

```java
CustomerContactView contact = repository.findContactById(id)
        .orElseThrow(() ->
                new IllegalArgumentException(
                        "Customer not found: " + id));

String emailLabel = contact.getEmail()
        .orElse("No email");
```

This flow handles two situations in two steps: a missing customer raises an error; an existing customer with a null email is represented with a label.

Choosing the exception type and API response belongs to the application. The example only illustrates keeping the two meanings separate.

### 5.2. Display normalization is a separate step

If a screen wants to treat empty and whitespace-only strings as having no email, apply that policy after reading:

```java
String emailLabel = contact.getEmail()
        .map(String::trim)
        .filter(value -> !value.isEmpty())
        .orElse("No email");
```

Here, it is the application's `map` and `filter` that turn an empty string into an empty state in the processing chain. The underlying projection getter does not automatically trim or discard empty strings.

Nor does this operation update the stored email. If data needs lasting normalization, enforce it through write flows and proper validation rules.

### 5.3. When the goal is simply getting an email if available

You can chain the two wrappers with `flatMap`:

```java
Optional<String> email =
        repository.findContactById(id)
                .flatMap(CustomerContactView::getEmail);
```

This expression returns empty in both cases: either the customer does not exist, or the customer exists with a null email. That fits when the caller only cares about "an available email."

If you need to distinguish the two cases, keep the outer wrapper or handle the customer first as in section 5.1. Flattening intentionally discards one piece of information.

Conversely, calling `map(CustomerContactView::getEmail)` on the outer wrapper produces two nested layers of `Optional` when the customer exists. The two styles have different meanings.

### 5.4. Avoid calling `get` without verifying a value is present

```java
// May throw if the backing value is null.
String email = contact.getEmail().get();
```

Pick the behavior matching your need: `orElse` for a default value, `ifPresent` for an action only when present, or `orElseThrow` for a required condition.

If the fallback value is expensive to compute, `orElseGet` invokes the supplier only when the wrapper is empty. Contract details for `map`, `flatMap`, `get`, and related methods are described in [Java Optional API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html).

## 6. `Optional` in a projection does not force the entity to use `Optional`

Given a domain property:

```java
private String email;

public String getEmail() {
    return email;
}
```

a projection can still declare:

```java
Optional<String> getEmail();
```

The projection layer handles representing the return value using the supported wrapper. You do not need to change the entity field to `Optional<String>` just to achieve this.

Keep the contracts separate:

| Contract | Question to answer |
|---|---|
| Schema and mapping | Does persisted storage allow null? |
| Domain | What does null mean in business terms? |
| Projection accessor | Does the caller receive a nullable value or a wrapper? |
| Repository | Can the query find no records or multiple records? |
| Output API | How are absent values represented to clients? |

A wrapper getter does not create a `NOT NULL` constraint, alter the schema, or validate email values. Conversely, a database constraint does not guarantee that every custom query returns the exact alias and value expected by the getter.

Project nullability annotations help describe type contracts, but they do not replace the rule converting backing values to nullable wrappers. Use annotations appropriate for your application's version and configuration.

### 6.1. Getters must still match properties

Correct declaration:

```java
Optional<String> getEmail();
```

Misspelled name when the domain has no matching property:

```java
Optional<String> getEmai();
```

A misspelled getter does not become a new optional field automatically. Depending on the store and query path, errors may surface during query construction, result processing, or accessor invocation.

Especially with explicitly declared queries, a missing alias can leave the projection's input value wrong. Seeing an empty wrapper is not enough to conclude the database column is null; check mapping and queries first.

### 6.2. Nullable wrappers do not automatically turn a projection open

If the accessor still reads the `email` property directly, changing `String` to `Optional<String>` does not introduce an arbitrary computed expression. You do not need to write SpEL just to wrap nulls.

The ability to narrow fetched data still depends on projection shape, query type, and the store module. Nullable wrapper support is part of the result contract, not an independent guarantee on column counts or query counts.

## 7. Conversion boundaries and cases requiring separate checks

### 7.1. Interface proxies and DTO constructors are two different mechanisms

This lesson covers interface projection getters. Do not infer that every DTO constructor with an `Optional<String>` parameter automatically receives a nullable column via the same mechanism.

If you choose a class projection or record DTO, verify constructor mapping and store capabilities. When needed, the application can fetch an appropriate type and map it explicitly to the output DTO.

### 7.2. Do not return null instead of a wrapper

If you write a manual projection implementation or adapter, uphold the contract:

```java
Optional<String> email = Optional.ofNullable(rawEmail);
```

Do not write:

```java
Optional<String> email = null;
```

For nullable values, `Optional.ofNullable` fits; `Optional.of(null)` throws an exception. Framework handling for standard getters cannot fix a hand-written implementation that returns null.

An empty wrapper is a valid object on which `isPresent()` can be called; a null wrapper reference still fails when a method is invoked on it.

### 7.3. Mapping to output data explicitly

An application may choose a DTO for external communication:

```java
import java.math.BigDecimal;

public record CustomerContactResponse(
        Long id,
        String email,
        Boolean emailVerified,
        BigDecimal creditLimit) {
}
```

Example mapping at the API boundary:

```java
CustomerContactResponse response =
        new CustomerContactResponse(
                contact.getId(),
                contact.getEmail().orElse(null),
                contact.getEmailVerified().orElse(null),
                contact.getCreditLimit().orElse(null));
```

This DTO intentionally uses nullable values. If the API contract requires omitting absent fields or adding status-reason fields, design the DTO and serialization configuration accordingly.

Do not assume every serializer turns all `Optional` types into the exact same JSON. Output shape must be verified in the application; internal wrapper types do not replace API contract design.

## 8. Practical scenarios to observe

You can use the sample rows from section 4 as a small test set. The outcomes below are expectations to verify in the target project, not test output from an unspecified store.

| Scenario | Expectation |
|---|---|
| ID does not exist | Outer repository wrapper is empty |
| Customer exists, email is null | Projection is present, email getter is empty |
| Email is an empty string | Getter is present with an empty string |
| Email is whitespace-only | Getter is still present before application normalization |
| `emailVerified = false` | Wrapper is present with value `false` |
| `emailVerified = null` | Wrapper is empty |
| `creditLimit = 0` | Wrapper is present with value zero |
| Misspelled getter or missing alias | Investigate mapping; do not interpret as missing business data |
| List query finds no rows | Empty list |
| Single query returns multiple rows | Do not use `Optional` to mask result-size errors |
| Using Guava, Scala, or Vavr | Matching dependency is present and actual wrapper type aligns |
| Mapping to response | Output shape matches the chosen API contract |

When verifying, inspect both wrapper presence and the inner value. Checking only "no `NullPointerException`" is not enough to ensure the application still distinguishes `false`, zero, and unknown.

## 9. Choosing accessor contracts in practice

Use `Optional<T>` on an accessor when property absence is a meaningful part of the read model and callers should handle it explicitly. Documented supported wrappers express that while keeping the domain property name intact.

Choosing defaults, normalizing strings, and collapsing states belong to business logic. One screen might display "No email," while a notification flow might require an email to exist and fail if missing. The same projection can serve both workflows without imposing a single default.

A clear contract keeps three questions distinct: whether a record exists, whether a property has a value, and whether an existing value satisfies business rules. Nullable wrappers address the second question; repositories and application logic complete the other two.
