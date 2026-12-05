# Open projections with `@Value` and SpEL

## Lesson objectives

A projection interface can provide values that do not exist as-is on the source object, such as a display name combined from a first and last name. Spring Data supports this using `@Value` with the Spring Expression Language, abbreviated as SpEL.

After this lesson, you will be able to:

- Declare an open projection and distinguish it from a closed projection.
- Use `target`, the `args` parameter, and Spring bean references in expressions.
- Choose between short SpEL expressions, default methods, and mapping logic in a service.
- Explain the impact on query optimization capabilities and when evaluation work occurs.
- Handle missing values, expression errors, and source data according to each module's capabilities.

This lesson belongs to the **Projection interface** chapter of the **SPRING_DATA_COMMONS** module. Projections are a shared abstraction at the repository layer; field selection, query generation, and association loading still depend on the persistence module. The examples assume the module in use supports interface projections with the corresponding query form.

## 1. What need does an open projection solve?

Suppose an application has a properly mapped `Customer` aggregate:

```text
Customer
├── id: Long
├── tenantId: String
├── givenName: String
├── familyName: String
├── preferredName: String, nullable
└── address: Address, nullable
    └── city: String, nullable
```

A screen only needs an ID and a display name string. Instead of forcing every caller to concatenate names manually, you can place the computed value on the projection:

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerLabel {

    Long getId();

    @Value("#{target.givenName + ' ' + target.familyName}")
    String getFullName();
}
```

In this first example, assume `givenName` and `familyName` are both non-null. Handling missing data is covered separately below.

Key points to read accurately:

- The annotation is `org.springframework.beans.factory.annotation.Value`.
- `#{...}` encloses a SpEL expression.
- `target` is the source object backing the projection.
- `getFullName()` receives the result evaluated from the expression; it does not require the domain model to already have a `fullName` property.
- The interface does not need to implement this method itself; Spring Data provides a proxy at runtime.

A projection interface with an accessor using `@Value` in this way is considered an open projection. In contrast, a closed projection declares accessors for known properties of the source. See [open projections in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.open).

### 1.1. Do not confuse with Lombok `@Value` or configuration placeholders

Lombok also has an annotation named `Value`, but it is not used to attach SpEL expressions to projections.

Configuration placeholder syntax such as `${app.name}` also does not replace `#{target.givenName}`. The two syntaxes serve different contexts; here you need an expression accessing the projection's source.

A projection interface does not need to be annotated with `@Component` just for the repository to create a proxy for it.

## 2. Using an open projection as a repository return type

Declare a dedicated query method:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    List<CustomerLabel> findByTenantIdOrderByIdAsc(
            String tenantId,
            Pageable pageable);
}
```

In an application with the repository and domain configured:

```java
import java.util.List;

import org.springframework.data.domain.PageRequest;

List<CustomerLabel> rows =
        repository.findByTenantIdOrderByIdAsc(
                tenantId,
                PageRequest.of(0, 20));

for (CustomerLabel row : rows) {
    System.out.println(row.getId());
    System.out.println(row.getFullName());
}
```

For a customer with:

```text
id         = 42
givenName  = "An"
familyName = "Nguyễn"
```

`getFullName()` returns:

```text
An Nguyễn
```

The concatenation order in the example is a display rule chosen by the application. For products supporting multiple naming conventions, do not treat this as a universal personal-name rule.

The repository filters by tenant right in the query. The tenant parameter does not automatically become a variable inside `CustomerLabel`'s expression.

### 2.1. Computed values do not automatically become persisted data

Calling `getFullName()` does not automatically:

- Create a `full_name` column or a new field in a document.
- Write the concatenated string back to the aggregate.
- Update the entity or trigger auditing as a write operation.
- Create an index for the full name.

This is a read and presentation mechanism. If the business requires storing a normalized name or maintaining derived data, you must design the write process and consistency separately.

## 3. Understanding the `target` context accurately

You can visualize the call flow as follows:

```text
Persistence module query
    → source data
    → CustomerLabel proxy
    → caller invokes getFullName()
    → evaluate expression with the corresponding target
    → return string to caller
```

`target.givenName` accesses a property of the source; it does not require the projection itself to declare a `getGivenName()` method.

Therefore, an interface declaring only `getId()` and `getFullName()` can still use `givenName` and `familyName` in SpEL as long as the source data actually provides those properties.

### 3.1. `target` is not an automatic data-fetching query

An expression can only work with the source and evaluation context provided by the infrastructure. It carries no contract saying "for any missing property, automatically query that exact property."

Depending on the module and query form, the source may be built from a domain object or a mapped result structure. Never assume every `target` in every query is a full entity with the exact same runtime type.

This is especially important when:

- Writing queries that select only a subset of fields.
- Using aliases for selected values.
- Passing the entire `target` to a helper bean expecting a specific domain class parameter.
- Using nested properties that depend on an unloaded association.

The properties needed by the expression must match the actual query result. Simply adding `@Value` does not fix a select that is missing data.

### 3.2. Do not use a computed getter name to infer a source property

In the example, the domain has no `fullName`. Replacing the concatenation expression with:

```java
@Value("#{target.fullName}")
String getFullName();
```

does not invent a new calculation. It requires the source to have a readable `fullName` property.

If you want to reuse how the name is formatted, use a suitable helper bean or default method rather than pointing to a nonexistent property.

## 4. Using `args` to accept projection method parameters

A method using SpEL can take parameters:

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerGreeting {

    @Value("#{args[0] + ', ' + target.givenName}")
    String getGreeting(String prefix);
}
```

Suppose the source has `givenName = "An"`:

```java
String first = greeting.getGreeting("Hello");
String second = greeting.getGreeting("Welcome");
```

Result:

```text
Hello, An
Welcome, An
```

In this context:

| Component | Meaning |
| --- | --- |
| `target` | The source of the projection being invoked |
| `args[0]` | The first argument of the `getGreeting(...)` call itself |
| `args[1]` | The second argument if the projection method has one |
| `@beanName` | A Spring bean resolved within the expression context |

Here `args[0]` is **not** the first parameter of the repository query method.

If the repository takes `tenantId` or `Pageable`, those values do not automatically appear in the `args` array when the caller invokes a zero-argument getter.

Nor should you assume a serializer will automatically know which `prefix` to pass into `getGreeting(String)`. When an API response needs a specific greeting, the mapping layer should explicitly invoke the method with the appropriate value.

## 5. Calling Spring beans to keep expressions short

SpEL is suitable for short expressions. When rules require string normalization, fallbacks, or branching, move the logic into Java for readability and testability.

### 5.1. Name-formatting bean

```java
import org.springframework.stereotype.Component;

@Component("customerLabelFormatter")
public class CustomerLabelFormatter {

    public String fullName(String givenName, String familyName) {
        String given = normalize(givenName);
        String family = normalize(familyName);
        String label = (given + " " + family).trim();

        return label.isEmpty() ? "Not updated" : label;
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}
```

Helper rules:

| givenName | familyName | Result |
| --- | --- | --- |
| `" An "` | `" Nguyễn "` | `"An Nguyễn"` |
| `null` | `"Nguyễn"` | `"Nguyễn"` |
| `"An"` | `null` | `"An"` |
| `null` | `null` | `"Not updated"` |
| `"   "` | `""` | `"Not updated"` |

### 5.2. Projection calling the helper

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerFormattedLabel {

    Long getId();

    @Value("#{@customerLabelFormatter.fullName(target.givenName, target.familyName)}")
    String getFullName();
}
```

The expression merely connects the projection to the helper. The name `customerLabelFormatter` matches the declared bean name; the invoked method is public.

The example passes two string values rather than forcing the helper to accept the entire `Customer`. This keeps the helper's contract small and clear: it only requires what is needed to format the name.

You must still ensure the query provides `givenName` and `familyName`. A helper cannot conjure missing data into existence on the source.

`@...` references require a context capable of resolving beans. See [bean references in SpEL](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/bean-references.html). In a manually created projection factory example, merely having a helper object in Java code does not register it in a bean resolver.

### 5.3. A helper bean does not make a projection closed

The projection still has a `@Value` method, even if the expression consists of a single bean call.

Spring Data cannot infer every data dependency inside a Java method just by looking at the bean name. Moving logic out of the SpEL string improves code organization; it does not restore the query optimization characteristics of a closed projection.

The helper should perform a computation with clear inputs and outputs. If it calls repositories or network services itself, a getter that looks like a simple read can turn into repeated I/O work per element.

## 6. Handling nulls and nested properties

### 6.1. Simple fallback with Elvis

Suppose you want to use a preferred name when available:

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerPreferredLabel {

    @Value("#{target.preferredName ?: target.givenName}")
    String getDisplayName();
}
```

For string values, SpEL's Elvis operator `?:` falls back to the right branch when the left branch is null or an empty string. It does not automatically treat whitespace-only strings as empty. See [Spring Framework Elvis semantics](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operator-elvis.html).

| preferredName | givenName | Result |
| --- | --- | --- |
| `"Little An"` | `"An"` | `"Little An"` |
| `null` | `"An"` | `"An"` |
| `""` | `"An"` | `"An"` |
| `"   "` | `"An"` | Whitespace-only string |
| `null` | `null` | `null` |

If the contract requires always returning a non-empty label, add a final fallback policy or use a helper as shown earlier.

### 6.2. Safe navigation for a nullable address

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerCityLabel {

    @Value("#{target.address?.city ?: 'No city specified'}")
    String getCityLabel();
}
```

Here:

- A null `address` makes `?.city` evaluate to null.
- A null or empty `city` produces the default label.
- A whitespace-only `city` still needs an explicit normalization rule if business logic requires it.

Safe navigation guards the specific property access that might encounter null; it does not automatically make the rest of a complex expression null-safe. For multi-level paths, check each segment that could be null. See [safe navigation in SpEL](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operator-safe-navigation.html).

Additionally, null-safe does not mean a nonexistent property is treated as null. A misspelled property or one absent from the source still needs to be corrected against the actual mapping.

### 6.3. Avoid turning missing values into seemingly valid data

A fallback is a presentation decision. A label like "Not updated" does not prove the underlying data has been fixed.

If a name is mandatory business information, enforce it during validation or data-update flows. A projection should only represent the chosen policy for missing values.

## 7. Why do open projections affect query optimization?

With a closed projection, the accessors declare the exact set of properties the proxy needs. The module can use that information to optimize data retrieval.

With a SpEL expression, code can read arbitrary properties on the source, traverse nested properties, or invoke beans. The infrastructure cannot reliably infer all dependencies solely from the getter signatures.

Consequently, you cannot rely on open projections to receive the same attribute-selection optimization as closed projections. This does not mean the database stops using its indexes, filters, or other query optimizations.

### 7.1. Distinguishing three property sets

In the `CustomerLabel` example:

```text
Properties read to compute the name:
    givenName, familyName

Public projection methods:
    getId(), getFullName()

Data actually fetched by the query:
    determined by the query and module
```

These three sets do not necessarily match.

A projection with only two methods does not prove the database reads only two columns. Conversely, a query selecting only the ID does not magically supply enough data for the name-concatenation expression to succeed.

### 7.2. Explicitly declared queries retain their limits

If a query is explicitly written to select only a few fields, `@Value` is not a directive telling the query to expand its select clause for all dependencies.

You need to verify:

1. Which properties the expression requires.
2. Which values the query actually selects.
3. The aliases and property names provided by the projection source.
4. The types passed into any helper and the method return type.

For example, a source exposing only a `display_label` alias does not automatically have the two properties `givenName` and `familyName` for a concatenation expression to use.

### 7.3. Details still belong to each store

In Spring Data JPA, the projection documentation explains how interface projections are constructed and the limits of property selection, especially for nested paths that can cause joins. Do not take a conclusion about JPA SQL statements or column counts and apply it verbatim to document stores. See [projections in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html).

For any specific feature, inspect the generated query and the source data. An interface name or having fewer fields in a response is not enough to conclude query performance.

## 8. When is a default method a better choice?

If the computed value only uses already available accessors, you can use a Java default method:

```java
import java.util.Objects;

public interface CustomerNames {

    Long getId();

    String getGivenName();

    String getFamilyName();

    default String getFullName() {
        String given =
                Objects.toString(getGivenName(), "").trim();
        String family =
                Objects.toString(getFamilyName(), "").trim();

        String label = (given + " " + family).trim();
        return label.isEmpty() ? "Not updated" : label;
    }
}
```

The logic is written in Java and relies entirely on the projection's getters. There is no `@Value` method in this interface.

When all source accessors match the domain, a default method computing from those accessors does not by itself turn the projection into an open projection. The module can still recognize the input properties.

Comparison:

| Approach | Suitable when | Trade-off to accept |
| --- | --- | --- |
| `@Value` with a short expression | You need a simple derived value from the source | Open projection; expression sits in a string |
| `@Value` calling a bean | Rules need a Java helper with clear inputs | Still an open projection with a bean dependency |
| Default method | Only data from declared accessors is needed | Input getters are also exposed on the interface |
| Service-layer mapping | Must coordinate multiple sources, policies, or app context | Adds an explicit transformation step |
| Computing in the store query | Need to filter, sort, or aggregate on derived values in the DB | Depends on the store's query language and capabilities |

Do not add SpEL just to concatenate two strings. Start with the simplest representation that satisfies data requirements and responsibility boundaries.

## 9. Computed getters do not automatically work in derived queries and `Sort`

`getFullName()` is a method on the projection. The example domain has no `fullName` property.

Therefore, declaring a derived query such as:

```java
List<CustomerLabel> findByFullName(String fullName);
```

does not mean the parser will read the `@Value` expression, translate it into a predicate, and search by the concatenated name.

Similarly:

```java
Sort.by("fullName");
```

does not automatically sort by the SpEL expression in `getFullName()`. Sort properties must be valid for the query and mapping supported by the module.

### 9.1. To sort by a combined name, design it at the query layer

Potentially suitable options include:

- Sorting by source properties if that matches the domain meaning.
- Using an expression inside the store query.
- Persisting a display key or normalized key when required and backed by a consistency mechanism.
- Choosing a dedicated read model for search features.

Each approach can produce a different order. For instance, sorting sequentially by `givenName` then `familyName` is not inherently equivalent to every normalized full-name string ordering.

Also consider collation, case sensitivity, accents/diacritics, and null ordering according to the store.

### 9.2. Filtering or sorting after pagination only affects the fetched page

If the repository fetches the first page of 20 customers and the application then sorts by `getFullName()`, the result is merely a reordered version of those 20 items.

It is not the first page of all customers sorted by that rule.

If the feature requires filtering or sorting across the entire dataset before pagination, that condition must be implemented at the appropriate query layer before limiting results.

### 9.3. Do not confuse SpEL in projections with SpEL in queries

Using the same expression language does not mean sharing the same context:

| Location | Role in the scenario under consideration |
| --- | --- |
| `@Value` on a projection method | Computes a value when the projection method is called |
| Expressions in module-supported query declarations | Participates in building or binding queries under the module's contract |

Do not carry `target` or the projection method's `args` array into a query context expecting them to mean the same thing.

## 10. Costs and errors can surface when calling a getter

A projection proxy may be constructed successfully while the expression is only evaluated when the caller invokes the corresponding method.

That makes where work happens important:

```text
Repository returns projection
    → service receives result
    → mapper or serializer invokes getter
    → SpEL reads data, calls helper
    → value is computed or error is surfaced
```

### 10.1. Do not assume getter results are memoized

The fact that infrastructure may cache parsed expressions does not mean the computed result of every getter is cached indefinitely.

Design helpers to tolerate being invoked multiple times. A mapper, a logging statement, and a serializer might all access the value.

Suppose a list has 20 items and each item has its getter called three times. If the helper makes a network call each time, the application could trigger 60 calls instead of a lightweight formatting operation.

This is why getters should remain read-only, have predictable cost, and avoid mutating business state.

### 10.2. Association paths can trigger extra queries

With JPA, reading a lazy association inside an expression may require data that has not been loaded yet. The outcome depends on the fetch plan and when it is accessed:

- Inside an active persistence context, reading it may issue an extra query.
- Outside a valid context, accessing unloaded data may fail.
- Across a list of many items, association reads can create an N+1 loading pattern.

The `?.` operator only handles null at access time. It does not make a lazy association loaded, nor does it replace fetch-plan design.

### 10.3. Expression string errors are not fully checked by the Java compiler

Renaming `givenName` to another property in the domain does not guarantee the compiler will catch every SpEL string still referencing the old name.

Likewise, an incorrect bean name, helper method name, or argument count may only surface when creating or using the projection.

Therefore, include test cases that actually invoke `@Value` methods; merely asserting that the repository returns a non-empty list is not enough.

## 11. Separating internal projections from response DTOs

A closed projection using a default method must declare its input getters. If you pass that object directly to a serializer, the input getters can also become serialized response fields depending on serialization settings.

Conversely, an open projection with fewer getters does not guarantee less source data is fetched.

You can separate the two decisions:

```text
Query and projection:
    supply the data needed to compute accurately

Mapping layer:
    explicitly compute the values to be used

Response DTO:
    keep only the fields belonging to the API contract
```

Example DTO using a Java record in a Java 17 project:

```java
public record CustomerResponse(Long id, String fullName) {

    public static CustomerResponse from(CustomerLabel label) {
        return new CustomerResponse(
                label.getId(),
                label.getFullName());
    }
}
```

Calling `getFullName()` occurs explicitly at the `from` step. If the expression relies on data tied to a persistence context, perform the mapping while that context is still valid.

The DTO does not retain the projection proxy, so later serialization only reads already-extracted values. This also keeps the output contract well-defined when internal projections change.

If you need locale, viewer info, or multi-step policies, the mapping/service layer usually expresses that context much more clearly than a long expression string.

## 12. Practicing the proxy mechanism without a database

You can demonstrate short expressions using Spring Data Commons' `SpelAwareProxyProjectionFactory`.

The snippet below uses `CustomerLabel` declared earlier and a `Map` as the source:

```java
import java.util.Map;

import org.springframework.data.projection.SpelAwareProxyProjectionFactory;

SpelAwareProxyProjectionFactory factory =
        new SpelAwareProxyProjectionFactory();

CustomerLabel label = factory.createProjection(
        CustomerLabel.class,
        Map.of(
                "id", 42L,
                "givenName", "An",
                "familyName", "Nguyễn"));

System.out.println(label.getId());       // 42
System.out.println(label.getFullName()); // An Nguyễn

System.out.println(
        factory.getProjectionInformation(CustomerLabel.class)
                .isClosed());           // false
```

The factory supports projection methods with `@Value`; see [SpelAwareProxyProjectionFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/SpelAwareProxyProjectionFactory.html).

This example lets you observe:

- How an interface is turned into a projection proxy.
- The expression reading values from the source.
- Metadata reporting that the projection is not closed.

It does not verify SQL column counts, repository mapping, lazy loading, or a store's projection capabilities.

For projections calling `@customerLabelFormatter`, you need a factory with an appropriate `BeanFactory` or test within a Spring context where the helper is registered. The standalone factory above only illustrates expressions without bean references.

## 13. Scenarios to verify in the application

| Scenario | What to verify |
| --- | --- |
| Both first and last name are present | String is concatenated in the right order and format |
| One name is null or empty | Fallback matches policy |
| Name contains only whitespace | Normalized as expected or not |
| Call the same projection with two prefixes | `args` comes from the current method call |
| Rename helper bean or property | Error is caught in the getter call flow |
| Query selects only a subset of fields | Source has enough dependencies for the expression |
| Read an association from SpEL | Query count and persistence context scope |
| Call getter multiple times | No unexpected side effects or I/O |
| Return result via API | DTO/serializer emits only the defined fields |
| Paginate and sort by derived value | Order is globally correct across the dataset as required |

When profiling performance, measure query time, mapping work, and getter-call work separately. A measurement wrapping only the repository call may miss SpEL or helper costs that occur later.

### 13.1. Distinguishing commonly conflated causes

| Symptom | Possible cause | How to diagnose |
| --- | --- | --- |
| Computed getter doesn't run as expected | Wrong annotation import or syntax error | Check imports and expression |
| Helper cannot be resolved | Wrong bean name or context lacks a bean resolver | Check bean registration and factory |
| Property read error | Name mismatches source or query lacks data | Compare expression against actual source |
| Helper receives wrong argument type | Assumed `target` is always a specific domain class | Check source type and helper contract |
| Error during serialization | Getter called late and needed unavailable data | Map to DTO within an appropriate scope |
| Query fetches more data than expected | Using open projection or different fetch plan than assumed | Inspect queries, don't infer from getter count |
| Global sort by full name is wrong | Sorted in Java after page limit was applied | Redesign ordering at the query layer |

Do not conclude every getter error means "SpEL is not supported." The issue may lie in the data, query, bean context, or source lifecycle.

## 14. Self-check questions

### Question 1: Is a `fullName` property needed in the domain?

A projection has `@Value("#{target.givenName + ' ' + target.familyName}")` on `getFullName()`. The domain only has `givenName` and `familyName`. Is this valid?

**Answer:** Yes, provided the projection's source supplies both properties and the module supports this projection form. The value is computed by the expression; there is no need to persist a `fullName` property.

### Question 2: Is `args[0]` equal to `tenantId`?

The repository has `tenantId` as its first parameter. The projection declares `getGreeting(String prefix)` using `args[0]`. When calling `getGreeting("Hello")`, what is `args[0]`?

**Answer:** It is `"Hello"`, the argument of the projection method itself. It does not automatically receive repository parameters.

### Question 3: Does moving logic into a bean restore closed-projection optimization?

The expression is reduced to `@customerLabelFormatter.fullName(...)`. Can the infrastructure treat it as a closed projection?

**Answer:** No. The method still uses `@Value`; dependencies hidden inside a Java method do not automatically become a property set that the query engine can infer.

### Question 4: Does Elvis handle whitespace?

`preferredName` is three spaces. Does `target.preferredName ?: target.givenName` automatically fall back to `givenName`?

**Answer:** Not for this string value. Elvis handles null or empty strings; whitespace normalization must be written explicitly.

### Question 5: Can the database sort by a computed getter?

The projection has `getFullName()` using SpEL, and the domain has no corresponding property. Does `Sort.by("fullName")` automatically translate SpEL into a sort clause?

**Answer:** No. You must express the sorting requirement using a mapping/query supported by the store, or choose a suitable data model.

### Question 6: Does a default method always make a projection open?

An interface has `getGivenName()` and `getFamilyName()` matching the domain plus a default method combining the two getters. Does it necessarily lose its closed characteristic?

**Answer:** No. Logic computed from already declared accessors can use a default method without adding `@Value`; the module can still know the input properties.

### Question 7: Is getting a projection proxy enough testing?

The query returned a list, but the application has not called the `@Value` getter yet. Can we assume the expression and helper both work properly?

**Answer:** Not yet. You must actually invoke the computed methods with representative data, and also verify mapping and queries in store integration.

## Key takeaways

- `@Value` on a projection method uses SpEL to provide a derived value; that makes it an open projection.
- `target` is the source, `args` are the projection method call's arguments, and `@name` references a bean.
- Open projections do not provide the same ability to infer required properties as closed projections.
- Short expressions keep code readable; multi-branch logic belongs in Java helpers or the mapping layer.
- Default methods are suitable when only already declared accessors are needed.
- SpEL getters do not automatically become filter criteria, sort orders, or persisted database fields.
- Verify store capabilities, source data, getter invocation timing, and the external DTO contract separately.
