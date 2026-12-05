# Default methods for simple derived values

## 1. When a projection needs an extra value for display

An interface projection can declare getters that read data from query results. Sometimes the caller also needs a simple value computed from those getters: a display name from first and last name, a label from two properties, or a line total from unit price and quantity.

If the computation depends solely on data already present in the projection, a Java default method is a direct way to express it:

```java
public interface CustomerNameView {

    String getFirstName();

    String getLastName();

    default String getDisplayName() {
        String firstName = getFirstName();
        String lastName = getLastName();

        firstName = firstName == null ? "" : firstName.trim();
        lastName = lastName == null ? "" : lastName.trim();

        return (lastName + " " + firstName).trim();
    }
}
```

In this example, `firstName` is the given name, `lastName` is the family name, and the application's display convention is **family name first, given name second**. With `lastName = "Nguyễn"` and `firstName = "Minh An"`, the result is `"Nguyễn Minh An"`.

`getDisplayName()` is a Java method with a body, not a request for the framework to look up an extra `displayName` property on the entity. It is computed from the projection's two getters when the caller invokes the method.

Within **SPRING_DATA_COMMONS**, this is a capability of interface projections. Which queries can produce a projection, how data is fetched, and the level of query optimization still depend on the datastore module and version in use.

## 2. Conditions for appropriate use of default methods

A derived value is typically a good fit for a default method when it meets the following criteria:

- Depends only on accessors already exposed by the projection.
- The calculation is short, clear, and deterministic from its input data.
- Does not need to call another repository, an external service, or read global state.
- Does not need to update entities or manage transactions.
- Has explicit rules for missing or invalid data.

Good fits include combining names, formatting short labels, or multiplying two available numeric values. Cases that belong elsewhere include calculating a final price based on active promotions, current user permissions, live exchange rates, or multiple data sources.

Default methods have been available since Java 8. The examples in this lesson use Java 8-compatible syntax, though your project's actual Java version must still meet the requirements of the Spring Data version in use.

## 3. Distinguishing data getters from derived methods

In `CustomerNameView`, the three methods play different roles:

| Method | Role | Required data |
| --- | --- | --- |
| `getFirstName()` | Projection accessor | Mapped property or value `firstName` |
| `getLastName()` | Projection accessor | Mapped property or value `lastName` |
| `getDisplayName()` | Default method computed in Java | Results of the two accessors above |

If the entity lacks a `displayName` property, adding an abstract getter like the following does not automatically define the name-concatenation logic:

```java
public interface IncorrectNameView {
    String getFirstName();
    String getLastName();

    // No method body or mapping mechanism for this value.
    String getDisplayName();
}
```

Simply naming a getter is not enough for the framework to infer a formula. You need a default method, a supported expression mechanism, or a value explicitly produced and mapped by the query.

Data getters must still match the query's mapping contract. A default method cannot fix misspelled property names, missing aliases, or incompatible types on the source getters.

## 4. Repository example using the projection

Suppose the `Customer` domain type is mapped with the following properties:

| Property | Example type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Customer identifier |
| `firstName` | `String` | Given name |
| `lastName` | `String` | Family name |
| `status` | `String` | Customer status |

The `CustomerNameView` projection is a separate interface for read results. The domain type does not need to implement this interface in order to be projected onto it.

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    List<CustomerNameView>
    findByStatusOrderByLastNameAscFirstNameAscIdAsc(String status);
}
```

The example assumes the module and version support derived queries with the corresponding interface projection. Mapping for `Customer` and repository configuration must be set up for your specific datastore.

Usage:

```java
List<CustomerNameView> names =
        repository.findByStatusOrderByLastNameAscFirstNameAscIdAsc("ACTIVE");

for (CustomerNameView name : names) {
    System.out.println(name.getDisplayName());
}
```

The `status` filter and sort criteria are query requirements. The projection describes the accessors needed for the read result. Properties used in filters or sorting do not all have to become public getters on the projection, if the query type and module allow it.

`getDisplayName()` does not run in the database. It is invoked on each projection instance as the loop processes the results.

## 5. How does the proxy execute a default method?

In Spring Data's standard interface projection mechanism, the framework creates a proxy implementing the declared interface. Data getters are backed by the result source, while default methods have a Java method body to execute.

You can visualize the execution flow as follows:

```text
Caller invokes view.getDisplayName()
    → executes default method body
    → calls view.getLastName() and view.getFirstName()
    → proxy supplies data for each accessor
    → Java concatenates strings and returns the derived value
```

There are two consequences:

1. You do not need to write a manual implementation class just to combine two getters.
2. The formula must work through the projection contract, not assume `this` is the entity.

Do not cast the proxy to the domain type to read extra data:

```java
// Do not do this inside a projection.
// Customer customer = (Customer) this;
```

A projection is a view of data. If a computation needs another source property, express that need with a valid accessor and re-evaluate the scope of fetched data.

### 5.1. Do not assume derived values are cached

Every call to a default method can re-execute the method body. Do not rely on the assumption that the framework automatically memoizes the first call's result.

A simple string concatenation formula usually fits this well. An expensive computation, reading the current time, or calling external resources will behave and cost less predictably if the getter is invoked multiple times, such as during logging or serialization.

An interface also does not provide per-instance state fields for self-caching in the way a regular class does. Do not use static variables as a shared cache across different projection instances.

## 6. Relationship to closed projections

A closed projection has data accessors matching properties of the target aggregate. When the data required by the projection is clearly known, Spring Data and the module may have an opportunity to optimize the query.

A default method derived from existing accessors does not by itself turn a projection into an open projection. In the example:

```java
public interface CustomerNameView {
    String getFirstName();
    String getLastName();

    default String getDisplayName() {
        String firstName = getFirstName();
        String lastName = getLastName();

        firstName = firstName == null ? "" : firstName.trim();
        lastName = lastName == null ? "" : lastName.trim();

        return (lastName + " " + firstName).trim();
    }
}
```

The data inputs remain `firstName` and `lastName`; there is no need for a separate source property named `displayName` just to execute this method.

However, **having an optimization opportunity does not guarantee every query reads only those exact two columns**. Actual behavior depends on the module, query form, mapping, associations, and configuration. Explicitly written queries also have their own result shapes to satisfy.

Do not infer SQL or data read volume solely from whether an interface has a default method. When specific performance requirements matter, observe the actual queries of the running system.

## 7. Comparison with expressions and other places to compute values

An open projection can use `@Value` to compute a value via a supported expression. For instance, a getter using an expression that accesses `target` can reference data on the source object beyond the directly declared accessors.

For formulas relying only on a few existing getters, default methods are generally easier to check with Java tooling and avoid expression strings.

| Computation approach | Suitable when | Considerations |
| --- | --- | --- |
| Default method in interface projection | Short value derived from available accessors | Keep computation local, clear, and inexpensive |
| Getter using `@Value` or SpEL | Expression or integration mechanism is needed | Support-dependent; hard to determine full inputs for closed-projection optimization |
| Compute in query | Need to filter, sort, aggregate, or calculate at the datastore | Syntax, aliases, and execution capability depend on the module |
| Service or assembler building DTO | Need multiple sources, business rules, or contextual formatting | Explicit dependency management and processing scope |
| Separately modeled domain property | Value is part of the model and requires lifecycle management | Define source of truth, updates, and consistency |

Do not add `@Value` just to delegate back to a simple Java formula already expressible as a default method. Nor should you push complex business rules into a getter just to keep a response shorter.

## 8. Null-handling rules must be chosen deliberately

The initial name-concatenation formula has a specific contract:

- A `null` component is treated as an empty string for display purposes.
- Leading and trailing whitespace of each component is stripped with `String.trim()`.
- Concatenated in family-name-first, given-name-second order.
- If neither component has content, returns an empty string.

Some examples:

| `firstName` | `lastName` | `getDisplayName()` |
| --- | --- | --- |
| `"Minh An"` | `"Nguyễn"` | `"Nguyễn Minh An"` |
| `" An "` | `" Nguyễn "` | `"Nguyễn An"` |
| `null` | `"Nguyễn"` | `"Nguyễn"` |
| `"An"` | `null` | `"An"` |
| `"  "` | `null` | `""` |
| `null` | `null` | `""` |

This is an example rule, not Spring Data's default name-concatenation rule. If a product requires locale-aware formatting or different name structures, choose an appropriate contract instead of assuming personal names always have two components in the same order.

Nor is `trim()` a complete normalization mechanism for all Unicode whitespace or internal whitespace within a name. If deeper normalization is required, place the rule where it can be reused and clearly tested.

### 8.1. Do not use default values to mask mapping errors

Distinguish genuinely missing data from an improperly mapped accessor. If an explicitly written query fails to return a needed alias or has a misspelled property name, returning an empty string at the end does not mean the query is correct.

When unusually many derived values come back empty, inspect the source getters first. Null handling at the presentation layer does not replace mapping verification and data quality checks.

## 9. Using nullable wrappers in accessors

Spring Data supports certain nullable wrapper types in interface projections, including `java.util.Optional` depending on the integration. For nullable source properties, wrappers help express the absence of a value.

Example assuming the domain type has an `email` property:

```java
import java.util.Optional;

public interface CustomerContactView {

    Optional<String> getEmail();

    default boolean isContactable() {
        return getEmail()
                .map(String::trim)
                .filter(value -> !value.isEmpty())
                .isPresent();
    }
}
```

In a projection contract supporting wrappers, a present source value is wrapped in `Optional`; a `null` source value is represented by an empty `Optional`. A wrapper getter is not designed to return `null` instead of `Optional.empty()`.

Here `isContactable()` only states that there is a non-empty email string after trimming. It does not confirm that the email is validly formatted, verified, or that the user has opted in to contact. Naming and contracts in a real application must accurately reflect the level of guarantee required.

A wrapper does not turn a nonexistent property into a valid one. `getEmail()` still requires a properly mapped data source.

## 10. Simple arithmetic example with `BigDecimal`

An order-line projection can expose unit price and quantity:

```java
import java.math.BigDecimal;

public interface OrderLineView {

    BigDecimal getUnitPrice();

    Integer getQuantity();

    default BigDecimal getLineTotal() {
        BigDecimal unitPrice = getUnitPrice();
        Integer quantity = getQuantity();

        if (unitPrice == null || quantity == null) {
            throw new IllegalStateException(
                    "unitPrice and quantity are required");
        }

        return unitPrice.multiply(
                BigDecimal.valueOf(quantity.longValue()));
    }
}
```

The example assumes both properties are mapped and the contract requires complete data. It fails explicitly on missing values rather than silently treating missing values as zero.

Key points to keep clear:

- Uses `BigDecimal` for illustrative decimal arithmetic without converting through `double` along the way.
- `Integer` allows null checking before use. If the accessor were `int` while the source could be null, an unboxing failure could occur right when calling the getter.
- This result is only unit price times quantity. Taxes, discounts, rounding rules, and currency are not defined here.
- If you need to aggregate across lines or filter by line total in the database, design the corresponding query or processing layer.

A local multiplication can fit a default method well. An entire order pricing engine usually belongs in a dedicated domain contract.

## 11. Derived getters do not automatically become query properties

Suppose the `Customer` domain type has no `displayName` property. Adding `getDisplayName()` to the projection does not automatically give meaning to the following query:

```java
// Do not infer a domain property from a projection's default method.
List<CustomerNameView> findByDisplayName(String displayName);
```

Derived queries are parsed against the domain model and module capabilities, not by reverse-evaluating the Java body of a default method into a database expression.

Similarly, do not assume that:

```java
Sort.by("displayName");
```

will automatically sort in the database using the projection's name-concatenation formula. Explicitly written queries or alias-based sorting may have module-specific support, which must be declared and tested separately; a default method does not create that support.

If you need to filter or sort by a combined name, consider:

1. Expressing the condition or expression in the query using module-supported mechanisms.
2. Modeling a separate source property if the domain truly needs it and has a way to maintain consistency.
3. Computing and processing in memory when the dataset is small enough and the contract permits it.

If you choose in-memory processing after pagination, understand that re-sorting or filtering **one page** is not equivalent to sorting or filtering the entire dataset before slicing a page. Total counts and cross-page ordering are also not automatically adjusted to match the derived getter.

## 12. Keep default methods local and low-dependency

### 12.1. Do not issue queries per projection

A default method should not become a place that fires additional queries to fetch missing data. If each row triggers another data lookup, costs can scale with row count and hide where I/O occurs from the caller.

Instead, design the projection or query to fetch all needed data, or coordinate multiple sources in the service layer.

### 12.2. Do not assume every getter is cheap

A seemingly simple source getter on an interface may involve nested projections or associations. Depending on the module and query construction, traversing deep associations can pull extra data, joins, or lazy loading.

A default method that is only a few lines long yet traverses several associations is not necessarily a cheap local computation. Evaluate every accessor it calls, not just the method body's line count.

### 12.3. Do not let results depend implicitly on time or user context

Values such as age calculated from the current date, user-locale labels, or permission-dependent prices require explicit context. Reading system time or implicit thread state inside a getter makes results harder to test and inconsistent across calls.

If a computation genuinely needs parameters, you can design a Java method with explicit parameters. However, it is no longer a zero-argument getter that serializers or callers can treat as a standard property. For display logic dependent on rich context, a service or DTO assembler usually expresses the responsibility more clearly.

### 12.4. Do not use default methods to mutate data

Projections serve read needs. A default getter should return a derived value rather than mutating an entity, calling `save`, or causing external side effects.

This prevents invoking a getter during logging, debugging, or serialization from accidentally becoming a stateful business operation.

## 13. Distinguishing default methods in projections vs. repositories

Both use Java syntax, but their roles differ:

| Location | Example responsibility | Data the method operates on |
| --- | --- | --- |
| Projection interface | Combine names, build labels from getters | Data of a single read result object |
| Repository interface | Coordinate or delegate existing repository operations | Query methods and data-access operations |

Adding a default method to a projection does not create a new query method, nor does it add a service's transaction interceptor. If a source getter depends on an active session or lazy association, resource scope must still be managed where data is accessed and consumed.

Also never place repository or service dependencies into a projection interface via static fields to simulate injection. When external dependencies are needed, pick an appropriate processing layer or an integration mechanism with an explicit contract.

## 14. Verifying formulas and verifying integration are two different levels

### 14.1. Verifying a default method body in Java

You can create a small implementation to observe the formula without a database:

```java
CustomerNameView view = new CustomerNameView() {
    @Override
    public String getFirstName() {
        return "Minh An";
    }

    @Override
    public String getLastName() {
        return "Nguyễn";
    }
};

System.out.println(view.getDisplayName()); // Nguyễn Minh An
```

This example checks the Java behavior of the default method. It does not prove that a real query maps `firstName` and `lastName` correctly.

### 14.2. Observing projection proxies from in-memory data

You can demonstrate the proxy mechanism with Spring Data Commons' `ProjectionFactory`:

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.data.projection.ProjectionFactory;
import org.springframework.data.projection.SpelAwareProxyProjectionFactory;

ProjectionFactory factory = new SpelAwareProxyProjectionFactory();

Map<String, Object> source = new HashMap<>();
source.put("firstName", "Minh An");
source.put("lastName", "Nguyễn");

CustomerNameView view =
        factory.createProjection(CustomerNameView.class, source);

System.out.println(view.getDisplayName()); // Nguyễn Minh An
```

Even though this factory supports SpEL, `CustomerNameView` in the example still uses a Java default method and has no `@Value` getter.

This level of verification shows that the proxy and default method work together over a `Map` source. It does not prove database queries, aliases, performance, or transactions of a real repository.

### 14.3. Cases to verify when integrating into a project

| Case | What to confirm |
| --- | --- |
| Both name components have values | Correct order and spacing per contract |
| One component is null or empty | No unexpected exceptions occur |
| Neither component has content | Empty result or fallback policy matches requirements |
| Data with Vietnamese diacritics | Values are preserved intact without losing accents |
| Calling the default method multiple times | Consistent result and cost; no side effects |
| Query returning the real interface projection | Source getters map accurately |
| Explicitly written query | Aliases or mapping satisfy required accessors |
| Getter traversing an association | Resource usage and data access count are acceptable |
| Used alongside pagination or sorting | Java-computed values are not mistaken for query properties |
| Exposing projection in a response | Serializer represents getters according to the API contract |

Do not infer query optimization simply from the display output looking right. If there is a requirement to limit fetched data, inspect both the query and the module's behavior.

## 15. Common mistakes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Framework looks for a nonexistent property | Derived getter left abstract with no mapping | Write a default method or define an explicit value source |
| Name concatenation throws `NullPointerException` | Calling `String` methods directly on nullable values | Define a null policy and apply it before concatenating |
| Output contains literal `"null"` | Direct string concatenation with a null component | Normalize formula inputs |
| Derived value is always empty | Source getter has no data or wrong mapping | Inspect each getter and raw query results |
| Query by `displayName` is invalid | Confused a Java getter with a domain property | Design query criteria per module capabilities |
| Calling getter increases query count | Accessing associations or hidden dependencies | Narrow getter scope and redesign data sources |
| Repeated computation is slow | Assumed derived getter is memoized | Keep formula small or materialize results at the right layer |
| Wrong display order across pages | Re-sorted after fetching individual pages | Define sorting in the query before pagination |
| Response includes extra source getters | Serializer emits both accessors and derived getters | Choose a DTO or configure response serialization explicitly |

## 16. Self-assessment scenarios

### A. Adding only a display name getter

The entity only has `firstName` and `lastName`. The projection adds `String getDisplayName()` with no method body.

Explain why the framework does not automatically know the concatenation formula. Rewrite it as a default method with an explicit null policy.

### B. Searching by a derived getter

After creating `getDisplayName()`, the development team adds `findByDisplayName(...)` to the repository.

Distinguish a domain property from a Java projection method. Propose where to express the search condition if filtering by the combined name is needed.

### C. Default method accessing nested associations

A derived getter reads `getAddress().getCountry().getName()` for each customer and is called while exporting many records.

List the assumptions regarding missing data, resources, and data access that must be checked. Explain why a few lines of Java are not enough to conclude the computation is cheap.

### D. Calculating order total inside a getter

The team wants a getter to fetch exchange rates, active discounts, and shipping fees from multiple services.

Identify which factors go beyond simple derivation from accessors. Choose where to place the logic so dependencies and testing requirements remain clear.

### E. Sorting after fetching a single page

The application fetches the second page ordered by `id`, then sorts the page's projections by `getDisplayName()` and presents them as if all customers were sorted by name.

Explain the actual scope that was sorted and what must change if the requirement is name ordering across the entire dataset.

### F. Proxy test passes but repository returns wrong values

The example creating a projection from a `Map` produces the right display name. An explicitly written query in the application returns missing or wrong source values.

Identify what the in-memory example verified and what still needs integration testing with the datastore module.

## 17. Adoption workflow

1. Select the source getters matching the data the projection needs.
2. Place short formulas in a default method if they depend solely on those getters.
3. Define behavior for null, empty strings, and invalid data.
4. Keep computations free of side effects, extra I/O, and implicit context dependencies.
5. Clearly distinguish Java-computed values from properties used in queries.
6. Verify the formula and actual repository data mapping separately.
7. Evaluate transactions, nested associations, and performance according to the module in use.

Default methods let an interface projection provide derived values right alongside source accessors. The most effective approach is keeping formulas small, input contracts clear, and query responsibilities in the data-access layer where they belong.
