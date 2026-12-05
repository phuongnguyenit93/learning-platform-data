# Sorting, Pagination, and Supported Projections

Query by Example (QBE) determines **which records satisfy the conditions** from a sample object and an `ExampleMatcher`. When displaying results on screen or returning an API response, the application also needs to decide ordering, page size, and which data is exposed outward.

In Spring Data Commons, the abstractions `Sort`, `Pageable`, `Page`, and fluent queries help express these requirements. However, the presence of a method in the shared API does not mean every Spring Data module executes every projection style or every query option identically.

## 1. Objectives and Processing Model

After this lesson, you will be able to:

- Combine an `Example` with sorting or pagination.
- Choose a deterministic ordering when multiple records share the same sort key.
- Read `Page` metadata accurately and understand the cost associated with total result counts.
- Use fluent queries to request projections when supported by the module and version.
- Distinguish query-level projections from transforming results via `Page.map`.
- Design an alternative when the data store does not support a needed capability.

You can break a search request into four questions:

| Component | Question to Answer | Common Abstraction |
| --- | --- | --- |
| Condition | Which records match? | Probe, `ExampleMatcher`, `Example<T>` |
| Order | Which record comes first? | `Sort` |
| Pagination | Which slice of results to fetch? | `Pageable`, `PageRequest` |
| Result shape | Which properties does each element expose? | Fluent projection or DTO mapping |

Sorting, pagination, and projections do not add expressive power for arbitrary filter conditions. If QBE cannot express a numeric range or a complex condition group required by business logic, changing the result shape will not overcome that limit.

## 2. Preparing the Repository and Query Example

The examples use a `Customer` domain with the following properties:

| Property | Java Type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `displayName` | `String` | Display name |
| `email` | `String` | Email address |
| `country` | `String` | Country code |

Assume the domain already has getters, setters, and mapping appropriate for the storage module. The examples omit JPA or MongoDB annotations to avoid equating Commons abstractions with a single data store type.

Repository declaring QBE query capability:

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends Repository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

This is how the interfaces are composed at the API level. The actual module must support QBE and be able to generate the corresponding repository implementation. `Repository` is a marker interface; the example does not automatically add all CRUD methods.

Creating a sample to find customers by country:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues();

Example<Customer> example = Example.of(probe, matcher);
```

Here, `id`, `displayName`, and `email` are null and therefore ignored. If the real domain has additional primitive fields, pre-initialized fields, or other default values, control them with the matcher to avoid adding unintended conditions.

The snippets below assume `customerRepository` and `example` are available. Specific string matching, mapping, and execution capabilities must still align with the module in use.

## 3. Sorting with Sort

### 3.1. Applying Ordering Directly When Fetching QBE Results

`QueryByExampleExecutor` provides an overload accepting `Example` and `Sort`:

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Iterable<Customer> customers =
    customerRepository.findAll(example, sort);
```

Request meaning:

1. Filter by `example`.
2. Sort by `displayName` ascending.
3. When names are equal, break ties by `id` ascending.

At the Commons interface level, this overload returns `Iterable<S>`. Do not cast directly to `List<Customer>` merely because one concrete implementation might return a narrower collection type.

Names in `Sort` are domain property paths, such as `displayName`, not column names like `display_name` or getter names like `getDisplayName`. Nested paths work only when both the mapping and module support them.

### 3.2. Without Sort, No Display Order Is Guaranteed

`Sort.unsorted()` represents requesting no ordering. Do not infer that results will follow insertion order, ID order, or an order observed in a single run.

Deterministic ordering is especially important when paginating. If you sort only by name and multiple customers share the same name, their relative order may be non-deterministic. Adding a unique key such as `id` as the final criterion makes the ordering deterministic for a dataset at query time.

A unique tie-breaker does not create a snapshot across reads. If data changes between two page requests, offset-based pagination can still duplicate or skip records.

### 3.3. Case Sensitivity and Null Ordering Options Must Be Verified

Requirements such as ignoring case during sorting, placing nulls first, or placing nulls last do not behave identically across all data stores.

Similarly, the store's collation can affect the ordering of accented letters. If the UI requires a specific linguistic rule, verify it against the target module and data store; do not inspect only the `Sort` object in Java.

## 4. Pagination with Pageable and PageRequest

### 4.1. Querying an Ordered Page

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20, sort);

Page<Customer> page =
    customerRepository.findAll(example, pageable);
```

The arguments to `PageRequest.of` are, in order:

- Page index, zero-based.
- Maximum number of elements per page.
- Ordering applied to the result set.

`PageRequest.of(0, 20, sort)` requests the first page. `PageRequest.of(1, 20, sort)` requests the second page, corresponding to offset 20 in an offset-based pagination model.

The page number must be non-negative and the page size must be greater than 0. At the API boundary, enforce a maximum page size so a single request cannot accidentally load an excessive amount of data.

For `findAll(example, pageable)`, place the ordering inside `Pageable` itself. Do not fetch results first and sort each page in memory: sorting after slicing a page does not produce correct ordering across the overall result set.

### 4.2. Reading Content and Metadata

```java
List<Customer> content = page.getContent();

int pageIndex = page.getNumber();
int requestedSize = page.getSize();
int returnedSize = page.getNumberOfElements();

long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();

boolean nextPageExists = page.hasNext();
boolean firstPage = page.isFirst();
```

This snippet requires importing `java.util.List`.

Distinguish these three numbers:

| Value | Meaning |
| --- | --- |
| `getSize()` | Requested page size |
| `getNumberOfElements()` | Actual number of elements on the current page |
| `getTotalElements()` | Total number of elements matching the condition per the returned paginated result |

For example, if you request size 20 and the last page only has 7 elements, `getSize()` is still 20 while `getNumberOfElements()` is 7.

An empty page is not enough to conclude the entire query has no matches. The user may have requested a page beyond the end of the result set.

### 4.3. Page May Require Extra Work to Compute Totals

To populate `totalElements` and `totalPages`, the implementation may have to execute a count query in addition to the content query. Some cases can deduce the total or optimize counting; do not assert that every call always emits exactly two queries.

Even when a page holds only a few elements, counting across a large dataset can still be expensive. Observe the actual generated queries and the data store's characteristics.

`Page` extends `Slice`, but assigning the result to a `Slice` variable does not change how the repository executed:

```java
Slice<Customer> slice =
    customerRepository.findAll(example, pageable);
```

This snippet requires importing `org.springframework.data.domain.Slice`. The underlying call is still the method returning `Page`; changing the receiving variable type does not eliminate total-count work.

If the UI only needs to know whether a next page exists, choose an API that genuinely supports `Slice`, result limits, or scrolling in the target module and version. Do not assume every QBE variant exposes those methods.

## 5. Illustrating on a Sample Dataset

Assume the data is as follows:

| id | displayName | country |
| --- | --- | --- |
| 101 | An | VN |
| 102 | An | VN |
| 103 | Binh | VN |
| 104 | Chi | TH |
| 105 | Dung | VN |

With country condition VN, ascending name then ascending ID, and page size 2:

| Page Index | IDs on Page | Total Elements | Total Pages |
| --- | --- | --- | --- |
| 0 | 101, 102 | 4 | 2 |
| 1 | 103, 105 | 4 | 2 |
| 2 | None | 4 | 2 |

The table assumes data does not change between reads and the store sorts the example names in the stated order.

The two records named An are ordered deterministically by ID. Record 104 is excluded by the QBE condition before pagination; it is not included in the matching total.

## 6. Projections via Fluent Query

### 6.1. Projection Describes the Shape of Returned Elements

Suppose a list screen only needs ID, name, and email:

```java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();
    String getEmail();
}
```

This is an example of a closed interface projection: its accessors match properties on the domain. It is distinct from search criteria; the projection does not alter the country condition in `example`.

With Commons versions and modules supporting fluent QBE projections, you can request the result type using `as(...)`:

```java
List<CustomerSummary> summaries =
    customerRepository.findBy(
        example,
        query -> query
            .as(CustomerSummary.class)
            .sortBy(sort)
            .all()
    );
```

This snippet requires importing `java.util.List`. The steps mean:

1. `example` supplies the filter condition.
2. `as(CustomerSummary.class)` requests representing each element as the projection.
3. `sortBy(sort)` supplies the ordering.
4. `all()` executes to fetch all matching results as a list.

`all()` here does not paginate automatically. If the number of matching records is large, use an appropriately bounded variant instead of loading everything merely because each element has fewer properties.

### 6.2. Combining Projection with Pagination

You can request a page of projections in the same callback if the implementation supports it:

```java
Pageable pageable = PageRequest.of(0, 20, sort);

Page<CustomerSummary> summaryPage =
    customerRepository.findBy(
        example,
        query -> query
            .as(CustomerSummary.class)
            .page(pageable)
    );
```

Putting the ordering in `Pageable` keeps the pagination request self-contained in one place. Avoid passing different orderings simultaneously via `sortBy` and `Pageable` unless you have verified the combination rules of the API and implementation in use.

Page metadata still describes the result set satisfying `example`. Switching from `Customer` to `CustomerSummary` does not mean total elements are counted by the number of projection properties.

The fluent query must be used and terminated inside the callback. Return the result such as a list or page; do not keep or return the `query` object to continue executing outside the callback.

### 6.3. as and project Serve Different Roles

In the fluent API, two operations are often confused:

| Operation | Role |
| --- | --- |
| `as(ResultType.class)` | Requests the result representation type |
| `project("propertyA", "propertyB")` | Requests the set of properties to include when querying results |

Illustrative example when the module supports both:

```java
List<CustomerSummary> summaries =
    customerRepository.findBy(
        example,
        query -> query
            .as(CustomerSummary.class)
            .project("id", "displayName", "email")
            .sortBy(sort)
            .all()
    );
```

The strings in `project` are domain property names. They are not arbitrary aliases sent by a client. In the example, both the projection getter properties and the sort keys belong to the requested property set.

`project(...)` does not synthesize a new Java DTO or change the return type on its own. Conversely, using `as(...)` alone is not enough to prove the data store only reads exactly three columns or three fields. How fields are selected, proxies are created, DTOs are constructed, and queries are optimized belongs to the implementation.

If you omit a property that the projection needs, results may not behave as expected. Do not rely on an assumption that every module will automatically fill in any missing properties.

### 6.4. Projection Types Do Not Have Uniform Support

Closed interface projections, open projections with expressions, constructor-based DTOs, and nested projections may be supported differently.

The `CustomerSummary` example is a specific request to verify, not a guarantee that any target type works merely by swapping the argument to `as`. Some modules or versions may reject a projection style with an unsupported error.

Nor does a projection automatically eliminate entity loading, solve all relationship-loading issues, or prove sensitive data was never read from the store. To verify query efficiency, inspect actual data and queries generated by the module.

## 7. Alternative: Fetch a Page and Map to a DTO

If the repository supports paginated QBE but does not support the desired projection style, you can fetch entities and transform the page content to DTOs:

```java
public record CustomerSummaryDto(
    Long id,
    String displayName,
    String email
) {}
```

The example uses Java 17 or newer; a regular DTO class can also replace the record.

```java
Page<Customer> entityPage =
    customerRepository.findAll(example, pageable);

Page<CustomerSummaryDto> responsePage =
    entityPage.map(customer -> new CustomerSummaryDto(
        customer.getId(),
        customer.getDisplayName(),
        customer.getEmail()
    ));
```

`Page.map` converts each element on the page and preserves the corresponding pagination metadata. It does not re-run the QBE query and does not perform projection at the data store.

Comparing the two approaches:

| Criterion | Module-Supported Fluent Projection | Fetch Entity Then Use Page.map |
| --- | --- | --- |
| Desired result type | Requested in fluent query | Constructed from returned elements |
| Depends on module projection support | Yes | No query-level projection support needed |
| Potential to reduce properties read from store | Possible, must verify | Does not occur from mapping alone |
| Page metadata | Provided by paginated query | Preserved when converting elements |
| Conversion work | Implementation handles projection type | Application code constructs DTO |

The `Page.map` approach establishes a clean response contract, though it is not evidence that the query itself became lighter. If reducing read data is a primary requirement, consider a specialized query or a suitable projection mechanism in the module.

## 8. Determining the Exact Support Scope

Before using a capability in production code, separate three layers:

1. **Commons contract:** method names, input types, and return types provided by the project's version.
2. **Module implementation:** the module's ability to execute QBE, sorting, pagination, and each projection style.
3. **Data store characteristics:** collation, indexes, count cost, sort limits, and behavior when data changes.

The table below helps pick an implementation direction without replacing module documentation:

| Need | Starting Point in Commons | What to Verify in the Module |
| --- | --- | --- |
| Ordered QBE results | `findAll(example, sort)` | Supported sort paths and comparison rules |
| Page with total metadata | `findAll(example, pageable)` | Pagination execution, counting, and actual cost |
| Ordered projection | `findBy` with `as`, `sortBy`, `all` | Supported projection types |
| Projection page | `findBy` with `as`, `page` | Whether combining projection and pagination executes |
| Restrict property set | Fluent `project` | Whether properties are actually restricted in the query |
| Only need to know more data exists | Appropriate Slice, limit, or scroll API | Whether a suitable variant exists in the version and module |

Fluent examples use methods that must exist in the Spring Data version your project uses. Do not add a call just because documentation for a different version lists that method.

If a capability is unsupported:

- Choose `Page.map` if the main need is response data shape.
- Use a repository fragment or module-specific custom query when you need strict control over the query and selected properties.
- Choose an appropriate pagination or scrolling mechanism if large offsets or count queries do not meet requirements.

Do not catch arbitrary query errors and silently drop projection or pagination. Mapping errors, connection errors, and syntax errors are not synonymous with missing support; the fallback strategy must be chosen explicitly.

## 9. From UI Request to a Consistent Query

A customer list API might receive:

```text
country=VN
page=0
size=20
sort=name,asc
```

The public sort name `name` does not have to match the Java property name. The application should map through an allowlist:

```text
name  -> displayName
email -> email
```

Then build an ordering with a unique tie-breaker at the end and construct the query:

```java
Sort sort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);

Page<Customer> entityPage =
    customerRepository.findAll(example, pageable);
```

In a real application:

- Normalize and validate input data before creating the probe.
- Allow only sort properties and response properties that the API explicitly supports.
- Use the same conditions and same sorting rules across consecutive page requests.
- Review indexes based on filter patterns, sorting, and the specific data store.
- Apply mandatory access-control and data-scope conditions in the proper mechanism; projections do not replace those constraints.

If clients expect 1-based page display, translate explicitly at the API boundary to `PageRequest`'s 0-based index. Do not mix both conventions in the same contract.

## 10. Common Misconceptions

| Misconception | Consequence | How to Handle |
| --- | --- | --- |
| Setting only page and size, omitting Sort | Ordering across pages may be unstable | Specify explicit ordering, add a unique tie-breaker |
| Sorting the list after fetching one page | Only order within that page is fixed | Put Sort into the query request |
| Using storage column names in Sort | Property resolution may fail | Use domain property names |
| Assigning Page to Slice to avoid counting | Execution does not change | Choose an API that genuinely fits |
| Calling fluent all then slicing manually | Loads the full result set before slicing | Use supported paginated querying |
| Assuming as always reduces columns read | Misjudges query cost | Verify implementation and actual query |
| Assuming Page.map projects at the store | Entity was already queried before mapping | Distinguish application transformation from query projection |
| Swapping projection types freely across modules | May fail at runtime | Lock down projection types supported by the module |
| Assuming sorting by ID creates a snapshot | Pages can still shift when data changes | Pick a consistency or scroll mechanism suited to business needs |

## 11. Self-Check Exercises

1. Why is `Sort.by("displayName")` insufficient to break ties between two customers with the same name?
2. With page size 20, which page does `PageRequest.of(1, 20, sort)` point to, and what offset does it correspond to?
3. Is there a contradiction if a result has `getSize() == 20` yet `getNumberOfElements() == 7`?
4. If `findAll(example, pageable)` returns `Page`, does changing the receiving variable type to `Slice` guarantee no total count runs?
5. When using `as(CustomerSummary.class)`, can you conclude the data store reads only three properties?
6. When a module does not support DTO projections in QBE yet supports entity pagination, how can you still return a page of DTOs?

Answer hints:

1. Two records share the same sort key; a tie-breaker such as a unique ID is needed.
2. The second page, with offset 20 in an offset-based model.
3. No. One value is the requested size, and the other is the actual number of elements returned.
4. No. The variable type does not change which method was invoked.
5. No. You must verify the module's property-selection capability and execution behavior.
6. Query `Page<Customer>` and use `Page.map` to create DTOs, while recognizing that this is a post-read transformation.

When applying QBE, express condition, ordering, pagination, and result shape separately. Then choose the exact API surface supported by the storage module while evaluating cost through actual query behavior.
