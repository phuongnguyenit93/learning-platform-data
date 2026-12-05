# sortBy, limit, as, and project

Fluent queries let you configure how a query executes right at the repository call site. Once search criteria are defined, the application still needs to decide the result order, how many records to fetch, the return type, and which properties to include. The four methods `sortBy`, `limit`, `as`, and `project` serve these decisions.

In Spring Data Commons, these methods belong to the `FluentQuery` abstraction and its execution variants. Each specific store module is responsible for translating configuration into queries, mapping results, and implementing the supported operations. Do not assume every data store has the same level of support merely because they share the Commons interfaces.

This lesson uses the synchronous QBE flow via `QueryByExampleExecutor.findBy`. The examples assume the dependency version provides the illustrated methods and the underlying store supports them. When an operation is not implemented—such as limiting results in a particular API combination—you may encounter `UnsupportedOperationException`; do not resolve this by silently ignoring the configuration.

## 1. Separating Search Criteria from Result Retrieval

With Query by Example, the probe and `ExampleMatcher` define the criteria. The `findBy` callback defines how results are fetched for those criteria:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName"))
                .limit(10)
                .all());
```

You can read this chain in three steps:

1. Use `example` to select customers matching the criteria.
2. Configure sorting and limiting on the fluent query.
3. Call `all()` to execute the list-retrieval operation with that configuration.

The name `all()` does not mean ignoring the configured limit. In a `limit(10).all()` combination supported by the store, the result is a list of at most 10 elements, possibly fewer if there are not enough matching records.

The four methods serve distinct roles:

| Method | Question Addressed | Executes the Query Itself? |
| --- | --- | --- |
| `sortBy(Sort)` | What order should the results have? | No |
| `limit(int)` | At most how many results should be retrieved for an applicable operation? | No |
| `as(Class<R>)` | What type should the results be mapped to? | No |
| `project(...)` | Which properties or paths should be included in the projection? | No |

Only a terminal method such as `all()`, `first()`, `one()`, or `page(...)` selects how results are fetched. Counting and existence-checking operations have different goals from fetching a bounded list.

## 2. Model and Repository Used in Examples

Assume the customer model has the following Java properties:

| Property | Type | Purpose |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `fullName` | `String` | Full name |
| `email` | `String` | Email |
| `city` | `String` | City |
| `status` | `String` | Business status |
| `active` | `Boolean` | Whether active or not |
| `createdAt` | `Instant` | Creation timestamp metadata |
| `version` | `Long` | Version metadata |

`Customer` has a no-arg constructor along with corresponding getters and setters. Storage mapping must be added according to the store, such as a JPA entity or MongoDB document; the table above is not a ready-to-use mapping for every data store.

The repository exposes QBE capability:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

Building criteria to find active customers in Huế:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCity("Huế");
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withIgnorePaths("id", "createdAt", "version");

Example<Customer> example = Example.of(probe, matcher);
```

The following examples use this `example` variable and a Spring-provided `repository`. Using `Boolean` lets other requests use `null` to represent not filtering by `active`. Metadata fields are ignored because they are not search criteria for this problem.

## 3. sortBy: Configuring Order by Domain Properties

`sortBy` accepts a `Sort` object:

```java
import java.util.List;
import org.springframework.data.domain.Sort;

List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").ascending())
                .all());
```

Ascending or descending order can be specified per property:

```java
Sort order = Sort.by(
        Sort.Order.asc("fullName"),
        Sort.Order.asc("id"));

List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(order).all());
```

In this example, `fullName` is the primary sort key. `id` breaks ties among customers with the same name.

### Why Is a Tie-Breaker Key Needed When Using limit?

Suppose many people share the same `fullName` and the application fetches the first 10. If sorted only by name, the database may return records with the same name in an underspecified order. When records sit around the 10th-row boundary, the returned subset can vary across executions even though the application did not request a different order.

Adding a unique property such as `id` establishes a total order within the dataset under consideration. This does not guarantee invariant results if records are concurrently inserted, updated, or deleted; it resolves ties when sort keys are equal.

### Chained sortBy Calls Accumulate

Sort properties are appended to the existing sort configuration:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName"))
                .sortBy(Sort.by("id"))
                .all());
```

This order reads as `fullName` first, then `id`. Do not make a new `sortBy` call expecting it to always wipe out all previous sorting. When a clear order is needed, it is usually better to build a complete `Sort` and pass it once.

Names used in `Sort` are domain properties like `fullName`, not SQL column names like `full_name`, nor automatically property names on another output DTO. Nested paths, string comparison rules, null placement, and support for sort hints must be checked against the store and mapping.

If accepting sort requests from a UI, map supported choices to known domain properties. Letting users choose sorting does not mean any arbitrary field name string is a valid path or reasonable in query cost.

## 4. limit: Retrieving a Result Set with a Maximum Size

`limit` configures the maximum number of results for fetch operations that support limiting:

```java
List<Customer> topTen = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .limit(10)
                .all());
```

The expectation of this example is:

```text
Filter by Example
-> sort by fullName, id
-> take at most 10 records
-> return List<Customer>
```

This logical sequence differs from reading the whole list and then calling `subList`. Fluent query configuration lets the store apply the limit during appropriate query execution, instead of forcing the application to load every record just to slice a portion.

### Limiting Is Not Pagination

`limit(10)` does not produce a page number, offset, `totalElements`, or total page count. It fits needs such as suggestion lists, leading records under a chosen order, or a screen requiring at most N elements.

If the UI needs page three and the total count of matching records, an appropriate pagination operation is required. Do not stack `limit` calls to simulate an offset.

### Validating Limits from Input

The examples in this lesson use positive integers. A service layer can enforce business bounds:

```java
static int validateLimit(int requestedLimit) {
    if (requestedLimit < 1 || requestedLimit > 100) {
        throw new IllegalArgumentException(
                "Limit must be between 1 and 100");
    }
    return requestedLimit;
}
```

Do not pass negative numbers. Also do not use `0` as a default way to request an empty list without checking the API contract and store in use. If business rules require returning an empty list without querying, the service layer can decide that directly.

If the application determines the limit from multiple configuration sources, compute one final value before calling `limit`, rather than relying on multiple method calls to encode business rules.

## 5. as: Choosing the Result Representation Type

`as` changes the result type of the fluent query. For example, an interface projection for a customer card:

```java
public interface CustomerCard {
    Long getId();
    String getFullName();
    String getEmail();
}
```

With a store that supports this kind of projection:

```java
List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.as(CustomerCard.class)
                .all());
```

After `as(CustomerCard.class)`, the result element type in the chain becomes `CustomerCard`, so `all()` returns the corresponding list. The search criteria still come from `Example<Customer>`; it does not switch to querying a collection or table named `CustomerCard`.

### as Is Not a Java Type Cast

Do not interpret `as(CustomerCard.class)` as performing `(CustomerCard) customer` on a loaded entity. The store and projection infrastructure determine how results are constructed in the requested type.

Similarly, `as(String.class)` does not automatically mean “fetch only email”. To get a supported representation, define an appropriate projection or DTO and ensure the store can map to it.

Constructor-based DTOs, records, interface projections, and nested projections do not share the same support across every combination of store and version. The fact that Java accepts a `Class<R>` at compile time does not prove that type can be mapped when the query runs.

If using a DTO or record, verify parameter names, constructors, data types, and mapping rules required by the store. This lesson uses an interface projection to illustrate intent; it does not prescribe a single DTO rule across all modules.

## 6. project: Selecting Properties Participating in the Projection

`project` takes the property names or property paths to include in the projection:

```java
List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.as(CustomerCard.class)
                .project("id", "fullName", "email")
                .all());
```

You can use the collection overload when the property list is built ahead of time:

```java
List<String> fields = List.of("id", "fullName", "email");

List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.as(CustomerCard.class)
                .project(fields)
                .all());
```

The strings are paths on the domain model. `project("email")` does not declare an alias, a SQL expression, or an aggregate calculation.

### project Does Not Change the Generic Result Type

Consider this example:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.project("fullName", "email")
                .all());
```

In terms of the fluent query's declared type, the result is still `Customer`, because `as` has not been called to switch to another type. `project` does not synthesize a new class with just two properties, nor does it convert the result into a `Map`.

Meanwhile:

```java
List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.as(CustomerCard.class)
                .project("id", "fullName", "email")
                .all());
```

simultaneously expresses both intents: using `CustomerCard` as the output type and selecting the properties matching that type.

### Projections and the Amount of Data Actually Read

Projection support and query optimization capabilities depend on the store and projection kind. Do not conclude that adding `project("email")` always generates a single-column SQL query or a document read fetching only one field.

The store may still need identifiers, sort keys, or mapping metadata. A complex projection may also require more data than a simpler one. Inspect the actual executed query if the goal is to reduce data read and transfer volume.

Do not omit properties required by a projection from the selection list and rely on a blanket assumption that getters will return null, be lazily fetched, or always fail. Mapping behavior must be verified per store. In the `CustomerCard` example, the selection list includes all three properties declared by the interface.

A result that may contain only partial data is not a safe basis for calling `save` and expecting a full entity update. For screens reading only partial information, use an output type that reflects that intent clearly and keep update flows separate per application rules.

## 7. Comparing as and project

| Aspect | `as(CustomerCard.class)` | `project("id", "fullName", "email")` |
| --- | --- | --- |
| Focus | Output representation type | Properties in the projection |
| Changes generic result type | Yes, to `CustomerCard` | No |
| Defines new filter criteria | No | No |
| Defines new ordering | No | No |
| Provides arbitrary conversion by itself | No; requires supported mapping | No |
| Guarantees reading only that exact column/field set | Not a general guarantee | Must verify implementation and actual query |

The two methods complement each other. `as` answers what type the application receives; `project` specifies which properties to include in the projection. Both must be understood alongside the mapping and store.

If the goal is an API exposing only three properties, the response type or projection should expose exactly those three properties. Do not rely on `project` over a full entity as the sole mechanism controlling which fields may be exposed to users.

## 8. Combining All Four Methods

Practical requirement:

> Find active customers in Huế, sort by name then id, take at most 10 people, and return cards containing id, name, and email.

With `example` and `CustomerCard` already defined:

```java
Sort order = Sort.by(
        Sort.Order.asc("fullName"),
        Sort.Order.asc("id"));

List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.sortBy(order)
                .limit(10)
                .as(CustomerCard.class)
                .project("id", "fullName", "email")
                .all());
```

Read the configuration by role:

```text
Example<Customer>
    Condition: city = Huế AND active = true

sortBy(order)
    Order: fullName ascending, id ascending

limit(10)
    At most 10 results for the list fetch operation

as(CustomerCard.class)
    Output element type: CustomerCard

project(id, fullName, email)
    Properties requested in the projection

all()
    Execute list retrieval according to configuration
```

None of the four configuration calls adds a new predicate to `Example`. For instance, selecting `email` in `project` does not exclude customers with a null email. If business rules require email to be non-null, use an appropriate filtering mechanism; do not assign that meaning to projection.

The order of methods in the chain is not the order of Java loops over an already-loaded list. It is an accumulation of configuration for the store to execute when the terminal method is reached. Sorting must apply to the matching records before picking the leading subset under the limit.

## 9. Using the Return Value of Configuration Methods

Fluent methods return the configured query object. Continue chaining or reassign the returned value; do not rely on in-place mutation side effects.

Error-prone example:

```java
List<Customer> customers = repository.findBy(example, q -> {
    q.sortBy(Sort.by("fullName"));
    q.limit(10);
    return q.all();
});
```

Two return values are discarded. Do not expect `q.all()` at the end to use the configurations just invoked.

Clear way to write it:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .limit(10)
                .all());
```

If you need separate steps, keep the returned configuration in a local variable and execute within the callback. Do not return the fluent query object outside the callback for later execution. `findBy` requires the query function to return the operation's result; it is not a factory emitting an independent query builder to store and use elsewhere.

When `as` changes the result type, continue using the fluent query object of the new type. Do not keep a variable of the old type expecting the compiler to automatically change that variable's element type.

## 10. Choosing the Right Terminal Method

The four configuration methods must be read together with the terminal operation:

| Need | Common Operation | Points to Note |
| --- | --- | --- |
| Fetch a list of at most N elements | `limit(N).all()` | Requires store limit support; specify deterministic order |
| Fetch the first element in order | `sortBy(...).first()` | The first element is not an assertion that the criteria match uniquely |
| Require at most one matching result | `one()` | Multiple results are a result-size error per the operation contract |
| Fetch a page with metadata | `page(Pageable)` | Use appropriate pagination configuration |
| Count matching records | `count()` | Do not infer from the size of a top-N list |
| Check whether results exist | `exists()` | No need to fetch a list just to check emptiness |

If business logic needs to verify that an email is unique, do not use `limit(1).all()` and interpret “fetched one person” as “only one person matched”. Limiting the number of returned elements and uniqueness of the record set are two different questions. Critical uniqueness constraints at the data layer must also be designed with the store's appropriate mechanism.

Likewise, when you need the leading person under an order, express it with `first()` and an explicit sort order. Do not choose `one()` if multiple matching records are a valid case.

### Total Count and Retrieved Element Count

```java
List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .limit(10)
                .as(CustomerCard.class)
                .project("id", "fullName", "email")
                .all());

long totalMatches = repository.findBy(example, q -> q.count());
int returnedCount = cards.size();
```

`returnedCount` is the size of the fetched list, whereas `totalMatches` is retrieved by a separate count operation over the criteria without a limit attached inside the callback. Do not use a `limit(...).count()` chain assuming every store counts exactly N elements just like `all()`.

Two repository calls are two separate operations. If data changes between them, the total count and the list may reflect different points in time. Consistency levels must be designed via transactions and the data store, not guaranteed by fluent syntax.

## 11. When a Page Is Needed, Configure Pagination Explicitly

If the requirement is a page of 10 customers along with total element count metadata, you can use:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

Page<CustomerCard> page = repository.findBy(
        example,
        q -> q.as(CustomerCard.class)
                .project("id", "fullName", "email")
                .page(PageRequest.of(
                        0,
                        10,
                        Sort.by("fullName").and(Sort.by("id")))));
```

Here page number, size, and order are expressed in `PageRequest`. The example does not stack a separate `limit` or another sort order on the fluent query.

Do not assume `limit(5).page(pageableSize20)` has a portable combination rule across all versions and stores. `page(...)` has its own contract for offset, page size, sorting, and metadata; check the implementation if you are forced to combine overlapping configurations.

Also do not read a page of entities and filter further in Java while keeping `totalElements` unchanged. When additional business criteria apply, move those criteria into the appropriate query so metadata is computed over the true result set.

## 12. Paths, Projections, and Store Capabilities

In real applications, check the following points against the specific store in use:

| Topic | What to Confirm |
| --- | --- |
| `sortBy` on regular properties | Valid path names and actual sort order |
| `sortBy` on relationships or nested properties | Path traversal, joins, nulls, and cost |
| `limit` | API exists in dependencies and terminal operation supports it |
| Interface projection | Getter mapping rules, properties, and return types |
| DTO or record via `as` | Support for the result type and constructor |
| `project` with nested paths | Selected data structure and auxiliary data the store must read |
| Sorting by a field not exposed in output | Store may still need that field to execute or map |
| Projection combined with metadata | Whether identifier, version, or technical attributes are required |

For example, an output type exposing only name and email may still need to sort by id at the query layer. That does not mean id must be exposed in the response, nor does it prove the store does not need to read id.

In relational models, projections do not automatically specify fetch joins or association loading strategies. In document models, an embedded path inside the same document differs from a reference to another document. Commons configurations must always be checked against how data is actually stored.

If optimization is the goal, inspect the generated query, number of records read, amount of data transferred, and indexes matching the criteria and sort order. Do not judge performance merely by the brevity of a method chain.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Called `sortBy` but results are not in expected order | Ignored return value or sort keys do not break ties | Chain configuration calls and add a tie-breaker key |
| Top-N list fluctuates on records with identical names | Sorted only by a non-unique property | Add `id` or an appropriate unique key |
| Fetched max 10 but UI needs page three | Confused `limit` with pagination | Use `page` API and appropriate `Pageable` |
| Projected two fields but result type is still `Customer` | `project` does not change generic result type | Select a projection with `as` if a different output type is needed |
| Passed an arbitrary DTO to `as` and failed at runtime | Store cannot map that type or constructor | Use a supported type and valid mapping configuration |
| Projection getter lacks expected data | `project` list missed a property or mapping mismatched | Align output type with the property list |
| Used column names in sort or project | Confused storage names with domain property names | Use domain paths per the API contract |
| Called `limit` and store threw unsupported error | Combination of dependency, store, and operation is unsupported | Choose an implemented limiting or pagination API |
| Fetched one record and assumed data is unique | Limit hid other matching records | Distinguish `first` requirement from uniqueness check |
| Used `project` as sole control over the full response | Entity types and serializers may still expose other properties | Design explicit response types and access controls |

## 14. Interpreting a Fluent Query Chain Yourself

Given a chain like this:

```java
List<CustomerCard> cards = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .limit(10)
                .as(CustomerCard.class)
                .project("id", "fullName", "email")
                .all());
```

You should be able to answer five questions:

1. Which properties is `example` filtering on, and are there unintended conditions from metadata or default values?
2. Does the sort order break ties for duplicate keys, and is it supported by the store?
3. Is `10` a list limit or a pagination requirement with metadata?
4. Is `CustomerCard` a result type the store can map?
5. Does the `project` list align with the output type, and does the actual query meet data-reading goals?

Once those answers are clear, the fluent query chain becomes an inspectable specification of search criteria, ordering, result scale, and output shape. Keeping each role distinct helps evolve repositories without attributing capabilities to `sortBy`, `limit`, `as`, or `project` that go beyond their contract.
