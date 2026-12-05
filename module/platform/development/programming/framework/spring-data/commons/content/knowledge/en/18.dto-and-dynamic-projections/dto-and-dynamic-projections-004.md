# Dynamic Projections via Class<T> Parameters

## 1. One query condition, multiple result views

An application may need to read the same set of customers in several ways:

- A list screen needs only first and last names.
- A contact workflow needs first name and email.
- Another business flow needs the full domain object.

If each result shape is fixed in its own signature, the repository can end up with many nearly identical query methods. Dynamic projections allow the caller to choose the result type when invoking a single query method, by passing the corresponding class token.

The core declaration pattern is:

```java
<T> List<T> findByStatus(String status, Class<T> projectionType);
```

Three parts link together:

1. `<T>` declares the method's type parameter.
2. `List<T>` states that each result element has type T.
3. `Class<T>` provides the concrete target type at the call site.

For example, passing `CustomerNameView.class` produces a `List<CustomerNameView>` result.

Within **SPRING_DATA_COMMONS**, this is the contract supporting projection selection on repository query methods. How the data store module executes the query, creates the projection or DTO, and optimizes fetched data must still be verified against the module and version in use.

## 2. Class<T> is a class token, not customer data

`CustomerNameView.class` is a Class object describing a Java type. It is not a CustomerNameView instance and not a value to compare against a data column in this example.

With a contract-compliant dynamic projection signature, the framework uses the class token to determine which result type to construct. The caller does not need to manually build an interface proxy or instantiate an empty DTO and pass it into the repository.

You can picture the processing flow:

```text
Caller chooses the target type
    → passes query condition along with Class<T>
    → Spring Data recognizes the projection selection parameter
    → module executes the appropriate query
    → maps results to the supported target type
    → returns List<T>, Optional<T>, or declared wrapper
```

Selecting the result type does not automatically alter the `status` predicate, tenant filter, data limits, or sorting rules of the query. If two use cases have different business criteria, they still need query contracts reflecting those differences.

## 3. Data model and result types

Suppose the `Customer` domain type is mapped with these properties:

| Property | Illustrative type | Role |
| --- | --- | --- |
| `id` | `Long` | Customer identifier |
| `firstName` | `String` | First name |
| `lastName` | `String` | Last name |
| `email` | `String` | Contact email |
| `status` | `String` | Status |

The domain type has corresponding accessors. Specific mapping details are determined by the data store module.

### 3.1. Interface projection for a name list

```java
public interface CustomerNameView {
    String getFirstName();
    String getLastName();
}
```

The accessors must match mapped data. In the standard interface projection path, Spring Data generates a proxy implementing this interface.

If you add a default method derived from the two getters, such as concatenating a display name, that method still computes in Java on the projection. Dynamic projection does not automatically translate default method bodies into database expressions.

### 3.2. DTO for a contact workflow

```java
public final class CustomerContactDto {

    private final String firstName;
    private final String email;

    public CustomerContactDto(String firstName, String email) {
        this.firstName = firstName;
        this.email = email;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getEmail() {
        return email;
    }
}
```

The example uses a single constructor to make input data clear. With mechanisms that infer DTO fields from constructor parameter names, parameter-name metadata must be retained, such as via the `-parameters` compiler option per project configuration.

A constructor with the right parameter count but mismatched names or types is not enough to guarantee a DTO projection works.

If the DTO has multiple constructors, you need a constructor selection mechanism supported by the version and module. `org.springframework.data.annotation.PersistenceCreator` can be used to mark the constructor under a supporting mechanism; that annotation does not automatically fix wrong property names or invalid type conversions.

### 3.3. Domain type

The caller can also choose `Customer.class` in a query that supports returning domain objects. In that case T is Customer, not a projection interface with only a few getters.

Returning domain objects brings along the module's data-access contract, including concerns like managed entities, lazy associations, or sessions if applicable. A class token does not automatically turn a domain object into a detached DTO.

## 4. Repository with a dynamic query method

```java
import java.util.List;

import org.springframework.data.repository.Repository;

public interface CustomerReads extends Repository<Customer, Long> {

    <T> List<T>
    findByStatusOrderByLastNameAscFirstNameAscIdAsc(
            String status,
            Class<T> projectionType);
}
```

The example assumes the module and version support derived queries, dynamic projections, and the selected result types. Properties used in the method name must exist in the domain model.

`status` is the data filter condition. `projectionType` is the result-type selection parameter when properly recognized. The `OrderBy...` clause preserves query-level ordering, with id as tiebreaker.

Callers use the same method in three ways:

```java
List<CustomerNameView> names =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", CustomerNameView.class);

List<CustomerContactDto> contacts =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", CustomerContactDto.class);

List<Customer> customers =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", Customer.class);
```

These are three separate query calls. The framework does not fetch one shared result set and produce three views from the same snapshot across those three calls.

If data changes between calls or they execute under different consistency boundaries, result counts and contents can differ. Dynamic projections select the result shape; they do not automatically provide snapshotting or shared caching.

## 5. Compile-time type binding

In the call:

```java
Class<CustomerNameView> resultType = CustomerNameView.class;

List<CustomerNameView> names =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", resultType);
```

T is resolved as CustomerNameView. The compiler binds the class token's type to the element type of List.

The following assignment violates the type contract:

```java
// Does not compile under this generic contract.
List<CustomerContactDto> contacts =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", CustomerNameView.class);
```

Do not use raw Class, raw List, or unchecked casts to bypass this error. Those actions do not convert CustomerNameView into CustomerContactDto and discard useful API type safety.

### 5.1. Why must Class<T> be passed?

Java's generic type information is largely erased at runtime. The framework cannot inspect the left-hand variable of an assignment in source code to tell which projection type the caller wants.

A class token provides explicit runtime data about the target type. Inside a generic method, you cannot write `T.class` instead of a class token; T is not a concrete class name with such a literal in Java.

### 5.2. Compiling does not guarantee mappability

The `<T>` signature does not describe all constraints a projection must satisfy. A caller can pass a Java type without a suitable mapping, and the compiler will still infer T as that type.

Actual result construction depends on interface accessors, DTO constructors, domain types, and the query engine. Thus, being able to pass a class token in Java does not prove the framework can build a valid projection for that class.

In application design, choose result types verified as supported for the specific use case.

## 6. Distinguishing the projection-selection type from query bind parameters

An important detail of Spring Data is that Class parameters are inspected to determine whether they are dynamic projection parameters.

With the pattern:

```java
<T> List<T> findByStatus(String status, Class<T> projectionType);
```

Class<T> is bound to the result type T. When recognized as a dynamic projection parameter, it is used as type-selection metadata, **and is no longer treated as a normal bind parameter for use in the query or SpEL**.

Consequences:

- `status` remains a value for filtering data.
- `projectionType` does not become a comparison predicate in the query.
- You cannot assume you can reference that class token via a query variable or SpEL expression like an ordinary business argument.
- Renaming the parameter or adding a parameter-naming annotation does not automatically alter this special role.

The variable name `projectionType` is chosen to convey intent to readers. Recognition relies not merely on that variable name, but on the method's type contract.

### 6.1. When you genuinely need a Class as a query argument

If a module query needs to receive a Class value as a business parameter, separate it from the projection-selection parameter. A form such as `Class<?>` can be used to avoid generic coupling with the dynamic projection's T, under the contract supported by the framework.

| Parameter declaration | Interpretation in the corresponding context |
| --- | --- |
| `Class<T>` matching dynamic result T | Can be recognized as the projection-selection parameter and excluded from bind parameters |
| `Class<?>` intended for a real query argument | Does not express the same T binding; query and module must still support binding this value |

Do not change Class<T> to Class<?> in a method and expect it to keep selecting projections under the same contract. Also do not add an extra Class<?> parameter to a derived query unless a condition or query mechanism actually uses it.

These two roles must be kept cleanly designed: one is result metadata, the other is query input data.

## 7. Element shape and result wrapper are two separate layers

Dynamic projections choose T, while wrappers such as List, Optional, or Page describe cardinality and result metadata.

| Illustrative signature | Meaning |
| --- | --- |
| `<T> List<T> ...(..., Class<T> type)` | Multiple elements of type T |
| `<T> Optional<T> ...(..., Class<T> type)` | Zero or one element of type T |
| `<T> Page<T> ...(..., Pageable pageable, Class<T> type)` | Page of elements of type T plus pagination metadata |

Each form must still be supported by the module. A class token does not turn a multi-row query into a single-row query and does not fabricate Page metadata from a List.

### 7.1. Example: finding one customer by id

You can add a method:

```java
import java.util.Optional;

<T> Optional<T> findProjectedById(Long id, Class<T> projectionType);
```

Usage:

```java
Optional<CustomerNameView> name =
        repository.findProjectedById(42L, CustomerNameView.class);
```

The name `findProjectedById` is a distinct query name; the `Id` part must match the domain property in the example. The word Projected helps communicate intent, not a special keyword that turns projection on.

Using a distinct name also avoids confusion with redeclaring CRUD's base `findById(ID)` method. Merely changing the return type of a base CRUD method does not automatically create a dynamic projection.

A query returning Optional must still satisfy the cardinality contract. If the predicate can match multiple rows, passing a class token does not automatically pick one row or silently discard extras.

## 8. Combining with pagination

When the module supports both pagination and dynamic projections, the repository can include a method:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

<T> Page<T> findByStatus(
        String status,
        Pageable pageable,
        Class<T> projectionType);
```

The caller selects the projection and requests a page:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.asc("lastName"),
                Sort.Order.asc("id")));

Page<CustomerNameView> page = repository.findByStatus(
        "ACTIVE", pageable, CustomerNameView.class);
```

Each parameter has its own role: status filters, Pageable controls page and sort, and Class<T> selects the element type.

Keep several boundaries clear:

- Sort must be valid for the domain and query form per the module's capabilities; derived getter names on a projection do not automatically become database sort properties.
- Page may require a count query to provide the total element count; changing T does not automatically eliminate that cost.
- Whether sort fields absent from the result shape can be used must be verified with the specific query and module.
- Do not change the generic to `Page<List<T>>` to mean a page of T. That would declare each element of the page to be a List.

If Slice or another wrapper form is needed, verify support for it rather than extrapolating from the Page example.

## 9. Interface projections and DTOs have different instantiation mechanisms

Dynamic projections unify how types are chosen at the call site, but they do not give all target types the same mapping mechanism.

| Target type | Mechanism to understand | Points to verify |
| --- | --- | --- |
| Interface projection | Proxy providing accessors backed by result source | Property names, aliases, and getter types |
| Class DTO | Instance creation via supported constructor or mapping mechanism | Constructor, parameter names, data types |
| Record DTO | Uses record structure and corresponding constructor when supported | Java version, module, and result shape |
| Domain type | Reads domain object per data-store contract | Mapping, transactions, and session-bound data if any |

Example of a record option if the project uses a Java version supporting records and a module supporting corresponding DTOs:

```java
public record CustomerNameRecord(String firstName, String lastName) {
}
```

When appropriate, callers can pass `CustomerNameRecord.class` as the class token. This is an additional target option, not a requirement that every project switch to records.

Class DTOs do not automatically support nested interface-proxy projections. If a DTO contains a complex field, you must know how the query or mapping populates that field; generic T does not supply arbitrary recursive mapping.

## 10. Explicitly written queries must be evaluated individually

Derived queries illustrate the dynamic projection contract cleanly. With queries written using annotations or module-specific APIs, the result shape may already be fixed inside the query body.

For instance, a JPQL constructor expression names a concrete target:

```text
select new com.example.CustomerContactDto(c.firstName, c.email)
from Customer c
where c.status = :status
```

The DTO class name in the expression is hardcoded. Do not assume that merely passing CustomerNameView.class will cause the framework to rewrite the class name and entire constructor argument list in every situation.

Some modules and versions have query-rewriting or result-adaptation mechanisms, yet you must verify the exact capabilities of your case. Points to examine include:

- Does the query return domain objects, tuples, scalars, or concrete DTO instances?
- Does an interface projection have the required aliases or source properties?
- Does the DTO constructor match the returned values and types?
- Is the class token actually recognized as a dynamic projection parameter?
- Does the explicitly written query allow all intended target types to coexist?

For native queries, column names, aliases, driver-returned types, and result-mapping mechanisms can also affect outcomes. Class<T> is not a universal converter that fixes arbitrary SQL results.

The Query annotation belongs to the respective module. Do not take one module's annotation or query syntax and treat it as a universal Commons contract.

## 11. Optimization limits and data lifecycle

### 11.1. Changing the class token is not a promise about column count

Closed interface projections or DTOs can let the infrastructure know which inputs are needed and optimize fetched data. However, the actual data fetched depends on the module, query form, mapping, relationships, and version.

An interface with only two getters is not enough to conclude a query will always read only two columns. An explicitly written query that fetches the whole entity and adapts the result also behaves differently from a query selecting only a few values.

If performance is a goal, inspect the actual query and fetched data alongside verifying the result type.

### 11.2. Projections do not automatically detach everything from a session

A DTO containing only fully materialized simple values is generally suitable for crossing application layer boundaries. However, nested interface projections, entities, or values tied to lazy associations still need evaluation per module.

Do not treat Class<T> as a mechanism to extend transactions. Data-access scope must cover any accessors actually invoked.

### 11.3. Return type does not change data scale

List<T> can still contain a very large number of elements. A smaller projection can reduce per-element data, yet it does not limit row count or make processing constant-memory.

For large datasets, combine limits, pagination, scrolling, or streaming supported by the data store. Those options have their own contracts and are not replaced by swapping the class token.

## 12. Placing type selection at the use-case boundary

A repository with generic T enables query reuse. At the application layer, you can still keep methods with fixed types and clear business meaning:

```java
import java.util.List;
import java.util.Objects;

public class CustomerReadService {

    private final CustomerReads repository;

    public CustomerReadService(CustomerReads repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public List<CustomerNameView> activeNames() {
        return repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", CustomerNameView.class);
    }

    public List<CustomerContactDto> activeContacts() {
        return repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc(
                "ACTIVE", CustomerContactDto.class);
    }
}
```

In the example, the service selects known types. Callers of the service do not need to know Java class names or projection mechanics to read customer names.

Rules such as tenant scope, data filters, and feature permissions remain part of the application contract. Passing a class token does not automatically supply those conditions.

If an endpoint needs to select a response shape, map the product choice to supported use cases or DTOs. There is no need to expose internal class names directly in a public contract.

## 13. Common mistakes

### 13.1. Only changing a base method's return type

Redeclaring CRUD's `findById(ID)` with a projection return type does not automatically create a projection query. Dynamic projections need a matching signature and query execution path, not merely a new generic on paper.

### 13.2. Changing Class<T> to Class<?> to silence generic errors

Doing so breaks the type binding used by the dynamic projection pattern. Fix the type contract or class token rather than dropping the link between input and output.

### 13.3. Trying to bind the projection selection parameter into the query

Once Class<T> has been recognized by the framework as a projection selection parameter, it is no longer a regular query parameter. Do not rely on it as a data filter variable or business SpEL variable.

### 13.4. Treating every class as a valid projection

Generic T only guarantees a type relationship at the call site. It does not guarantee that an arbitrary class has a constructor, getters, or mapping compatible with the domain.

### 13.5. Assuming Class<T> determines filter predicates

The class token determines the element shape in this contract. The query must still express the selection criteria. Picking a DTO with fewer fields does not replace other business conditions.

### 13.6. Checking only result count

A List of the expected size does not prove elements mapped properly. Exercise interface or DTO accessors and verify values, nulls, and data types.

## 14. How to verify when integrating into a project

Test data should distinguish target types: accented names, distinct emails, multiple customers sharing a last name, and at least one record not matching the status.

| Case | What to verify |
| --- | --- |
| Passing CustomerNameView.class | Elements received work with interface accessors |
| Passing CustomerContactDto.class | DTO holds correct first name and email from source data |
| Passing Customer.class | Domain objects returned per module contract |
| No matching records | Empty List or Optional per signature |
| Nullable values present | Interface or DTO handles them per data contract |
| Multi-row query with Optional | Does not silently mask cardinality violations |
| Using Pageable | Contents, sorting, and metadata match |
| DTO with multiple constructors | Correct constructor selected per supported configuration |
| Explicitly written query | Aliases and constructors match each intended target type |
| Modifying one projection type | Does not break other types using the same query |

You can check Java syntax or DTO constructors in memory. However, to verify dynamic projections, you need real repository calls with actual class tokens against your project's module and configuration.

When query optimization is a goal, also observe fetched data volume or generated queries, not merely the final JSON comparison. Calls selecting different types should be tested under controlled data conditions rather than assuming queries at different times always return the exact same snapshot.

## 15. Quick diagnostic table

| Symptom | Likely cause to check | How to check |
| --- | --- | --- |
| Cannot assign result to target variable | Class token does not match variable's T | Compare Class<T> type and result element type |
| Query tries to bind a nonexistent parameter | Role of projection selection parameter confused | Inspect generics and actual query parameter set |
| DTO fails to instantiate | Constructor, parameter names, or types mismatch | Inspect constructor metadata and source results |
| Interface getter returns wrong or missing value | Property name or alias mismatch | Cross-check getter with query and mapping |
| One target type works, another fails | Query only fits one result shape | Check instantiation path of each target type separately |
| Query still fetches excessive data | Query form or mapping not optimized as expected | Observe the module's actual executed query |
| Error accessing association outside service | Resource or session scope expired | Check projection data and transaction boundaries |
| Generics bypassed with raw types | Type checks suppressed without actual conversion | Restore generic signature and use matching token |
| Class<?> stops selecting result type | Lost T binding contract | Separate projection selection parameter from query arguments |

## 16. Self-assessment scenarios

### A. Same criteria, two screens

Screen A needs firstName and lastName; screen B needs firstName and email. Both read ACTIVE customers in the same order.

Design a dynamic projection query method, two result types, and two calls with matching compile-time types. State the conditions required for screen B's DTO to be instantiated correctly.

### B. Trying to use type in SpEL

A query has Class<T> recognized as the projection selection parameter, yet the query expression tries to read that parameter as business data.

Explain why this assumption is wrong. Distinguish selecting a projection from a query genuinely needing a Class argument and the corresponding generics usage.

### C. DTO gains a field

CustomerContactDto gets a new constructor parameter without a corresponding source property or alias.

Explain why the Java call may still compile while query mapping fails. Identify which part of the contract needs updating or redesigning.

### D. Fixed constructor query

A prewritten JPQL query uses `select new ...CustomerContactDto(...)`, while a caller wants to pass CustomerNameView.class.

Explain why you cannot assume the class token will automatically replace the constructor expression. Point out the query capabilities and rewrite mechanisms that must be checked per module and version.

### E. Selecting entity instead of projection

A service passes Customer.class and returns the result outside a transaction; the caller then accesses a lazy association.

Explain what belongs to the class token's responsibility and what belongs to the data lifecycle. Propose an appropriate result shape if external layers need self-contained data.

### F. Compiles with an incompatible class

A caller passes an arbitrary Java class whose structure does not align with Customer and claims generic T proves the query will work.

Distinguish compiler guarantees from runtime mapping requirements. Propose how to keep supported result types explicit at the use-case boundary.

## 17. Adoption workflow

1. Identify which result shapes are genuinely needed for the same query criteria.
2. Design interface accessors or DTO constructors matching the domain and module capabilities.
3. Declare the generic method linking the result's T and Class<T>.
4. Keep the special class token separate from ordinary query bind parameters.
5. Pick the class token explicitly at each use case and preserve compile-time types.
6. Test each target type, result wrapper, and nullable values.
7. Evaluate actual queries, pagination metadata, and data lifecycle when relevant requirements apply.

Dynamic projections allow reusing a single query contract across multiple read views. Their value comes from the explicit link between the class token and result type, combined with verified mapping capabilities of the data store module in use.